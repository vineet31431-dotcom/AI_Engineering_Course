from dataclasses import dataclass
from os import PathLike, stat_result
from pathlib import Path
from types import TracebackType
from typing import Callable, NoReturn, Protocol, Self, TypeAlias
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

import pytest
from docx import Document

import resume_parser
from resume_parser import ResumeExtractionError

_FilePath: TypeAlias = str | PathLike[str]


class _ResumeParserAPI(Protocol):
    def extract_docx(self, file_path: _FilePath) -> str: ...

    def extract_pdf(self, file_path: _FilePath) -> str: ...

    def extract_resume(self, file_path: _FilePath) -> str: ...

    def normalize_text(self, resume_text: object) -> str: ...

    def validate_docx(self, file_path: _FilePath) -> None: ...


_parser: _ResumeParserAPI = resume_parser


@dataclass
class _FakeZipInfo:
    file_size: int
    compress_size: int


def create_docx_archive(
    file_path: Path,
    files: dict[str, str | bytes],
    compression: int = ZIP_STORED,
) -> None:
    with ZipFile(file_path, "w", compression=compression) as archive:
        for filename, content in files.items():
            archive.writestr(filename, content)


def test_missing_file() -> None:
    with pytest.raises(FileNotFoundError):
        _parser.extract_resume(Path("missing_resume.pdf"))


def test_unsupported_file_format(tmp_path: Path) -> None:
    file_path = tmp_path / "resume.txt"
    file_path.write_text("Sample resume")

    with pytest.raises(ValueError, match="Unsupported file format"):
        _parser.extract_resume(file_path)


@pytest.mark.parametrize("extension", [".pdf", ".docx"])
def test_empty_file(tmp_path: Path, extension: str) -> None:
    file_path = tmp_path / f"resume{extension}"
    file_path.write_bytes(b"")

    with pytest.raises(ResumeExtractionError, match="empty"):
        _parser.extract_resume(file_path)


def test_invalid_pdf_signature(tmp_path: Path) -> None:
    file_path = tmp_path / "resume.pdf"
    file_path.write_bytes(b"This is not a PDF file")

    with pytest.raises(ResumeExtractionError, match="signature"):
        _parser.extract_resume(file_path)


def test_invalid_docx_archive(tmp_path: Path) -> None:
    file_path = tmp_path / "resume.docx"
    file_path.write_bytes(b"This is not a DOCX file")

    with pytest.raises(ResumeExtractionError, match="corrupted"):
        _parser.extract_resume(file_path)


def test_pdf_at_size_limit(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    file_path = tmp_path / "resume.pdf"
    file_path.write_bytes(b"%PDF-12345")

    monkeypatch.setattr(resume_parser, "MAX_PDF_FILE_SIZE", 10)
    monkeypatch.setattr(resume_parser, "extract_pdf", _valid_resume_text)

    assert _parser.extract_resume(file_path) == "Valid resume"


def test_pdf_exceeds_size_limit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    file_path = tmp_path / "resume.pdf"
    file_path.write_bytes(b"%PDF-123456")

    monkeypatch.setattr(resume_parser, "MAX_PDF_FILE_SIZE", 10)

    with pytest.raises(ResumeExtractionError, match="5 MB"):
        _parser.extract_resume(file_path)


def test_docx_at_size_limit(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    file_path = tmp_path / "resume.docx"
    file_path.write_bytes(b"x" * 10)

    monkeypatch.setattr(resume_parser, "MAX_DOCX_FILE_SIZE", 10)
    monkeypatch.setattr(resume_parser, "validate_docx", _skip_docx_validation)
    monkeypatch.setattr(resume_parser, "extract_docx", _valid_resume_text)

    assert _parser.extract_resume(file_path) == "Valid resume"


def test_docx_exceeds_size_limit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    file_path = tmp_path / "resume.docx"
    file_path.write_bytes(b"x" * 11)

    monkeypatch.setattr(resume_parser, "MAX_DOCX_FILE_SIZE", 10)

    with pytest.raises(ResumeExtractionError, match="2 MB"):
        _parser.extract_resume(file_path)


class FakePDFPage:
    def extract_text(self) -> str | None:
        return "Sample resume text"


class FakePDFReader:
    def __init__(
        self, file_path: Path, page_count: int, encrypted: bool = False
    ) -> None:
        self.is_encrypted = encrypted
        self.pages = [FakePDFPage() for _ in range(page_count)]
        self.closed = False

    def close(self) -> None:
        self.closed = True


def _reader_factory(
    reader: FakePDFReader,
) -> Callable[[_FilePath], FakePDFReader]:
    def create_reader(_file_path: _FilePath) -> FakePDFReader:
        return reader

    return create_reader


def _valid_resume_text(_file_path: _FilePath) -> str:
    return "Valid resume"


def _skip_docx_validation(_file_path: _FilePath) -> None:
    pass


def _empty_resume_text(_file_path: _FilePath) -> str:
    return ""


def test_pdf_with_two_pages_is_accepted(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    file_path = tmp_path / "resume.pdf"
    file_path.write_bytes(b"%PDF-")

    reader = FakePDFReader(file_path, 2)

    monkeypatch.setattr(
        resume_parser,
        "PdfReader",
        _reader_factory(reader),
    )

    result = _parser.extract_pdf(file_path)

    assert result == "Sample resume text\nSample resume text"
    assert reader.closed is True


def test_pdf_with_three_pages_is_rejected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    file_path = tmp_path / "resume.pdf"
    file_path.write_bytes(b"%PDF-")

    reader = FakePDFReader(file_path, 3)

    monkeypatch.setattr(
        resume_parser,
        "PdfReader",
        _reader_factory(reader),
    )

    with pytest.raises(ResumeExtractionError, match="too many pages"):
        _parser.extract_pdf(file_path)

    assert reader.closed is True


def test_docx_with_too_many_entries_is_rejected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    file_path = tmp_path / "resume.docx"

    create_docx_archive(
        file_path,
        {
            "[Content_Types].xml": b"content",
            "word/document.xml": b"document",
            "extra.txt": b"extra",
        },
    )

    monkeypatch.setattr(resume_parser, "MAX_DOCX_ENTRIES", 2)

    with pytest.raises(ResumeExtractionError, match="too many"):
        _parser.validate_docx(file_path)


def test_docx_with_oversized_entry_is_rejected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    file_path = tmp_path / "resume.docx"

    create_docx_archive(
        file_path,
        {
            "[Content_Types].xml": b"content",
            "word/document.xml": b"A" * 11,
        },
    )

    monkeypatch.setattr(
        resume_parser,
        "MAX_DOCX_SINGLE_FILE_SIZE",
        10,
    )

    with pytest.raises(ResumeExtractionError, match="excessively large"):
        _parser.validate_docx(file_path)


def test_docx_with_excessive_total_size_is_rejected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    file_path = tmp_path / "resume.docx"

    create_docx_archive(
        file_path,
        {
            "[Content_Types].xml": b"A" * 6,
            "word/document.xml": b"B" * 6,
        },
    )

    monkeypatch.setattr(
        resume_parser,
        "MAX_DOCX_SINGLE_FILE_SIZE",
        10,
    )
    monkeypatch.setattr(
        resume_parser,
        "MAX_DOCX_UNCOMPRESSED_SIZE",
        10,
    )

    with pytest.raises(ResumeExtractionError, match="uncompressed size"):
        _parser.validate_docx(file_path)


def test_docx_with_high_compression_ratio_is_rejected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    file_path = tmp_path / "resume.docx"

    create_docx_archive(
        file_path,
        {
            "[Content_Types].xml": b"A" * 1000,
            "word/document.xml": b"B" * 1000,
        },
        compression=ZIP_DEFLATED,
    )

    monkeypatch.setattr(
        resume_parser,
        "MAX_DOCX_COMPRESSION_RATIO",
        5,
    )

    with pytest.raises(ResumeExtractionError, match="compression ratio"):
        _parser.validate_docx(file_path)


def test_docx_missing_required_file_is_rejected(tmp_path: Path) -> None:
    file_path = tmp_path / "resume.docx"

    create_docx_archive(
        file_path,
        {
            "[Content_Types].xml": b"content",
        },
    )

    with pytest.raises(ResumeExtractionError, match="structure"):
        _parser.validate_docx(file_path)


def test_docx_archive_read_error_is_wrapped(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    file_path = tmp_path / "resume.docx"
    file_path.write_bytes(b"some content")

    def raise_os_error(_path: _FilePath) -> NoReturn:
        raise OSError("Simulated archive read failure")

    monkeypatch.setattr(resume_parser, "ZipFile", raise_os_error)

    with pytest.raises(ResumeExtractionError, match="corrupted"):
        _parser.validate_docx(file_path)


def test_pdf_extracted_text_exceeds_limit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    file_path = tmp_path / "resume.pdf"
    file_path.write_bytes(b"%PDF-")

    reader = FakePDFReader(file_path, 1)

    reader.pages[0].extract_text = lambda: "A" * 11

    monkeypatch.setattr(resume_parser, "PdfReader", _reader_factory(reader))
    monkeypatch.setattr(resume_parser, "MAX_TEXT_LENGTH", 10)

    with pytest.raises(ResumeExtractionError, match="text exceeds"):
        _parser.extract_pdf(file_path)

    assert reader.closed is True


def test_docx_extracted_text_exceeds_limit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:

    from docx import Document

    file_path = tmp_path / "resume.docx"

    doc = Document()
    doc.add_paragraph("A" * 11)
    doc.save(str(file_path))

    monkeypatch.setattr(resume_parser, "MAX_TEXT_LENGTH", 10)

    with pytest.raises(ResumeExtractionError, match="text exceeds"):
        _parser.extract_docx(file_path)


def test_normalized_text_exceeds_limit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(resume_parser, "MAX_TEXT_LENGTH", 10)

    resume_text = "A" * 11

    with pytest.raises(ResumeExtractionError, match="exceeds"):
        _parser.normalize_text(resume_text)


@pytest.mark.parametrize("invalid_input", [None, 123, [], {}, b"resume"])
def test_normalize_text_rejects_non_string_input(invalid_input: object) -> None:
    with pytest.raises(TypeError, match="must be a string"):
        _parser.normalize_text(invalid_input)


def test_encrypted_pdf_is_rejected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    file_path = tmp_path / "resume.pdf"
    file_path.write_bytes(b"%PDF-")

    reader = FakePDFReader(file_path, 1, encrypted=True)

    monkeypatch.setattr(resume_parser, "PdfReader", _reader_factory(reader))

    with pytest.raises(ResumeExtractionError, match="Encrypted"):
        _parser.extract_pdf(file_path)

    assert reader.closed is True


def test_pdf_with_no_extractable_text(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    file_path = tmp_path / "resume.pdf"
    file_path.write_bytes(b"%PDF-")

    reader = FakePDFReader(file_path, 1)
    reader.pages[0].extract_text = lambda: None

    monkeypatch.setattr(resume_parser, "PdfReader", _reader_factory(reader))

    assert _parser.extract_pdf(file_path) == ""
    assert reader.closed is True


def test_pdf_parser_unexpected_error_is_wrapped(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    file_path = tmp_path / "resume.pdf"
    file_path.write_bytes(b"%PDF-")

    def raise_error(_path: _FilePath) -> NoReturn:
        raise RuntimeError("Unexpected parser failure")

    monkeypatch.setattr(resume_parser, "PdfReader", raise_error)

    with pytest.raises(ResumeExtractionError, match="Could not read the PDF"):
        _parser.extract_pdf(file_path)


def test_docx_parser_unexpected_error_is_wrapped(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    file_path = tmp_path / "resume.docx"

    def raise_error(_path: _FilePath) -> NoReturn:
        raise RuntimeError("Unexpected DOCX failure")

    monkeypatch.setattr(resume_parser, "Document", raise_error)

    with pytest.raises(ResumeExtractionError, match="Could not read the DOCX"):
        _parser.extract_docx(file_path)


def test_resume_without_extractable_text_is_rejected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    file_path = tmp_path / "resume.pdf"
    file_path.write_bytes(b"%PDF-")

    monkeypatch.setattr(resume_parser, "extract_pdf", _empty_resume_text)

    with pytest.raises(ResumeExtractionError, match="No extractable text"):
        _parser.extract_resume(file_path)


def create_valid_docx(file_path: Path) -> None:
    document = Document()

    # Header
    document.sections[0].header.paragraphs[0].text = "Alex Morgan - Resume"

    # Normal paragraph
    document.add_paragraph("Python Developer")

    # Table
    table = document.add_table(rows=1, cols=2)
    table.cell(0, 0).text = "Skill"
    table.cell(0, 1).text = "Python"

    document.save(str(file_path))


def test_extract_docx_extracts_header_paragraph_and_table(
    tmp_path: Path,
) -> None:
    file_path = tmp_path / "valid_resume.docx"
    create_valid_docx(file_path)

    extracted_text = _parser.extract_docx(file_path)

    assert "Alex Morgan - Resume" in extracted_text
    assert "Python Developer" in extracted_text
    assert "Skill" in extracted_text
    assert "Python" in extracted_text


def test_extract_resume_successfully_processes_valid_docx(
    tmp_path: Path,
) -> None:
    file_path = tmp_path / "valid_resume.docx"
    create_valid_docx(file_path)

    extracted_text = _parser.extract_resume(file_path)

    assert isinstance(extracted_text, str)
    assert "Alex Morgan - Resume" in extracted_text
    assert "Python Developer" in extracted_text
    assert "Python" in extracted_text


def test_extract_resume_successfully_processes_valid_pdf(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    file_path = tmp_path / "valid_resume.pdf"
    file_path.write_bytes(b"%PDF-1.4\nFake PDF content")

    fake_reader = FakePDFReader(file_path, page_count=2)

    monkeypatch.setattr(resume_parser, "PdfReader", _reader_factory(fake_reader))

    extracted_text = _parser.extract_resume(file_path)

    assert isinstance(extracted_text, str)
    assert "Sample resume text" in extracted_text
    assert fake_reader.closed is True


def test_extract_docx_extracts_all_table_rows(tmp_path: Path) -> None:
    file_path = tmp_path / "multirow_resume.docx"

    document = Document()

    table = document.add_table(rows=1, cols=2)

    table.cell(0, 0).text = "Skill"
    table.cell(0, 1).text = "Level"

    row = table.add_row()
    row.cells[0].text = "Python"
    row.cells[1].text = "Advanced"

    row = table.add_row()
    row.cells[0].text = "SQL"
    row.cells[1].text = "Intermediate"

    document.save(str(file_path))

    extracted_text = _parser.extract_docx(file_path)

    assert "Skill" in extracted_text
    assert "Python" in extracted_text
    assert "Advanced" in extracted_text
    assert "SQL" in extracted_text
    assert "Intermediate" in extracted_text


def test_extract_pdf_preserves_page_content_and_order(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    file_path = tmp_path / "ordered_resume.pdf"
    file_path.write_bytes(b"%PDF-")

    reader = FakePDFReader(file_path, 2)

    reader.pages[0].extract_text = lambda: "First page content"
    reader.pages[1].extract_text = lambda: "Second page content"

    monkeypatch.setattr(resume_parser, "PdfReader", _reader_factory(reader))

    extracted_text = _parser.extract_pdf(file_path)

    assert extracted_text == ("First page content\nSecond page content")

    assert reader.closed is True


def test_corrupted_pdf_with_valid_signature_is_rejected(
    tmp_path: Path,
) -> None:
    file_path = tmp_path / "corrupted.pdf"

    file_path.write_bytes(b"%PDF-1.4\nThis is not a valid PDF structure.")

    with pytest.raises(ResumeExtractionError, match="Could not read the PDF"):
        _parser.extract_resume(file_path)


def test_docx_with_corrupted_xml_is_rejected(tmp_path: Path) -> None:
    file_path = tmp_path / "corrupted_xml.docx"

    create_docx_archive(
        file_path,
        {
            "[Content_Types].xml": b"<Types><Invalid XML",
            "word/document.xml": b"<document><Invalid XML",
        },
    )

    with pytest.raises(ResumeExtractionError, match="Could not read the DOCX"):
        _parser.extract_resume(file_path)


def test_pdf_page_extraction_error_is_wrapped(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    file_path = tmp_path / "page_error.pdf"
    file_path.write_bytes(b"%PDF-")

    reader = FakePDFReader(file_path, 1)

    def raise_error() -> NoReturn:
        raise RuntimeError("Simulated page extraction failure")

    reader.pages[0].extract_text = raise_error

    monkeypatch.setattr(resume_parser, "PdfReader", _reader_factory(reader))

    with pytest.raises(ResumeExtractionError, match="Could not read the PDF"):
        _parser.extract_pdf(file_path)

    assert reader.closed is True


def test_file_stat_error_is_handled(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    file_path = tmp_path / "resume.pdf"
    file_path.write_bytes(b"%PDF-")

    original_stat = Path.stat

    def raise_os_error(self: Path, *, follow_symlinks: bool = True) -> stat_result:
        if self == file_path:
            raise OSError("Simulated file access failure")

        return original_stat(self, follow_symlinks=follow_symlinks)

    monkeypatch.setattr(Path, "stat", raise_os_error)

    with pytest.raises(OSError, match="Simulated file access failure"):
        _parser.extract_resume(file_path)


def test_whitespace_only_pdf_is_rejected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    file_path = tmp_path / "resume.pdf"
    file_path.write_bytes(b"%PDF-")

    class WhitespacePDFPage:
        def extract_text(self) -> str:
            return "   \n\t  "

    class WhitespacePDFReader:
        def __init__(self, file_path: Path) -> None:
            self.is_encrypted = False
            self.pages = [WhitespacePDFPage()]

        def close(self) -> None:
            pass

    monkeypatch.setattr(resume_parser, "PdfReader", WhitespacePDFReader)

    with pytest.raises(
        ResumeExtractionError,
        match="No extractable text found",
    ):
        _parser.extract_resume(file_path)


def test_whitespace_only_docx_is_rejected(tmp_path: Path) -> None:
    file_path = tmp_path / "resume.docx"

    document = Document()
    document.add_paragraph("   \n\t   ")

    document.save(str(file_path))

    with pytest.raises(
        ResumeExtractionError,
        match="No extractable text found",
    ):
        _parser.extract_resume(file_path)


def test_docx_with_zero_compressed_size_is_rejected(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FakeArchive:
        def __enter__(self) -> Self:
            return self

        def __exit__(
            self,
            exc_type: type[BaseException] | None,
            exc_value: BaseException | None,
            traceback: TracebackType | None,
        ) -> None:
            pass

        def infolist(self) -> list[_FakeZipInfo]:
            return [
                _FakeZipInfo(
                    file_size=100,
                    compress_size=0,
                )
            ]

        def namelist(self) -> list[str]:
            return ["[Content_Types].xml", "word/document.xml"]

    def open_archive(_file_path: _FilePath) -> FakeArchive:
        return FakeArchive()

    monkeypatch.setattr(
        resume_parser,
        "ZipFile",
        open_archive,
    )

    with pytest.raises(
        ResumeExtractionError,
        match="Invalid DOCX compression information",
    ):
        _parser.validate_docx(Path("fake.docx"))


def test_docx_with_zero_size_archive_entry_is_accepted(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FakeArchive:
        def __enter__(self) -> Self:
            return self

        def __exit__(
            self,
            exc_type: type[BaseException] | None,
            exc_value: BaseException | None,
            traceback: TracebackType | None,
        ) -> None:
            pass

        def infolist(self) -> list[_FakeZipInfo]:
            return [_FakeZipInfo(file_size=0, compress_size=0)]

        def namelist(self) -> list[str]:
            return ["[Content_Types].xml", "word/document.xml"]

    def open_archive(_file_path: _FilePath) -> FakeArchive:
        return FakeArchive()

    monkeypatch.setattr(
        resume_parser,
        "ZipFile",
        open_archive,
    )

    _parser.validate_docx(Path("fake.docx"))


def test_extract_docx_skips_empty_table_rows(tmp_path: Path) -> None:
    file_path = tmp_path / "empty_row.docx"

    document = Document()
    table = document.add_table(rows=2, cols=2)

    table.cell(0, 0).text = "Python"
    table.cell(0, 1).text = "SQL"

    # Second row remains empty.
    document.save(str(file_path))

    extracted_text = _parser.extract_docx(file_path)

    assert "Python | SQL" in extracted_text
    assert extracted_text.count("\n") == 0
