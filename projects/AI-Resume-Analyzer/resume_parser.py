from collections.abc import Callable
from os import PathLike
from pathlib import Path
from typing import TypeAlias
from zipfile import ZipFile

from docx import Document
from pypdf import PdfReader

_FilePath: TypeAlias = str | PathLike[str]

# Resource limits
MAX_PDF_FILE_SIZE = 5 * 1024 * 1024  # 5 MB
MAX_DOCX_FILE_SIZE = 2 * 1024 * 1024  # 2 MB

MAX_PDF_PAGES = 2
MAX_TEXT_LENGTH = 12_000

# DOCX archive limits
MAX_DOCX_ENTRIES = 500
MAX_DOCX_UNCOMPRESSED_SIZE = 10 * 1024 * 1024  # 10 MB
MAX_DOCX_SINGLE_FILE_SIZE = 5 * 1024 * 1024  # 5 MB
MAX_DOCX_COMPRESSION_RATIO = 100


class ResumeExtractionError(ValueError):
    """Raised when a resume cannot be safely extracted."""


# Validate DOCX archive
def validate_docx(file_path: _FilePath) -> None:
    try:
        with ZipFile(file_path) as archive:
            entries = archive.infolist()

            if len(entries) > MAX_DOCX_ENTRIES:
                raise ResumeExtractionError("DOCX contains too many archive entries.")

            total_uncompressed_size = 0

            for entry in entries:
                total_uncompressed_size += entry.file_size

                if entry.file_size > MAX_DOCX_SINGLE_FILE_SIZE:
                    raise ResumeExtractionError(
                        "DOCX contains an excessively large file."
                    )

                if entry.file_size > 0:
                    if entry.compress_size == 0:
                        raise ResumeExtractionError(
                            "Invalid DOCX compression information."
                        )

                    compression_ratio = entry.file_size / entry.compress_size

                    if compression_ratio > MAX_DOCX_COMPRESSION_RATIO:
                        raise ResumeExtractionError(
                            "DOCX compression ratio is too high."
                        )

            if total_uncompressed_size > MAX_DOCX_UNCOMPRESSED_SIZE:
                raise ResumeExtractionError(
                    "DOCX uncompressed size exceeds the allowed limit."
                )

            required_files = {
                "[Content_Types].xml",
                "word/document.xml",
            }

            if not required_files.issubset(archive.namelist()):
                raise ResumeExtractionError("Invalid DOCX document structure.")

    except ResumeExtractionError:
        raise

    except Exception as exc:
        raise ResumeExtractionError("Invalid or corrupted DOCX file.") from exc


# DOCX reading
def extract_docx(file_path: _FilePath) -> str:
    try:
        doc = Document(str(file_path))
        lines: list[str] = []

        # Extract header text
        for section in doc.sections:
            for para in section.header.paragraphs:
                if para.text.strip():
                    lines.append(para.text.strip())

        # Extract text from paragraphs
        for para in doc.paragraphs:
            if para.text.strip():
                lines.append(para.text.strip())

        # Extract table text
        for table in doc.tables:
            for row in table.rows:
                unique_cells = dict.fromkeys(
                    cell.text.strip() for cell in row.cells if cell.text.strip()
                )

                if unique_cells:
                    lines.append(" | ".join(unique_cells))

        extracted_text = "\n".join(lines)

        if len(extracted_text) > MAX_TEXT_LENGTH:
            raise ResumeExtractionError(
                "Extracted resume text exceeds the allowed limit."
            )

        return extracted_text

    except ResumeExtractionError:
        raise

    except Exception as exc:
        raise ResumeExtractionError("Could not read the DOCX document.") from exc


# PDF reading
def extract_pdf(file_path: _FilePath) -> str:
    reader: PdfReader | None = None

    try:
        reader = PdfReader(Path(file_path))

        if reader.is_encrypted:
            raise ResumeExtractionError("Encrypted PDFs are not supported.")

        pages = reader.pages

        if len(pages) > MAX_PDF_PAGES:
            raise ResumeExtractionError("PDF contains too many pages.")

        extracted_lines: list[str] = []
        total_text_length = 0

        for page in pages:
            page_text = page.extract_text() or ""

            total_text_length += len(page_text)

            if total_text_length > MAX_TEXT_LENGTH:
                raise ResumeExtractionError(
                    "Extracted resume text exceeds the allowed limit."
                )

            if page_text:
                extracted_lines.append(page_text)

        return "\n".join(extracted_lines)

    except ResumeExtractionError:
        raise

    except Exception as exc:
        raise ResumeExtractionError("Could not read the PDF document.") from exc

    finally:
        if reader is not None:
            reader.close()


# Normalize extracted text
def normalize_text(resume_text: object) -> str:
    if not isinstance(resume_text, str):
        raise TypeError("Resume text must be a string.")

    clean_lines = [line.strip() for line in resume_text.splitlines() if line.strip()]

    clean_text = "\n".join(clean_lines)

    if len(clean_text) > MAX_TEXT_LENGTH:
        raise ResumeExtractionError("Normalized resume text exceeds the allowed limit.")

    return clean_text


# Extract resume
def extract_resume(file_path: _FilePath) -> str:
    file_path = Path(file_path)

    if not file_path.is_file():
        raise FileNotFoundError(f"File not found: {file_path}")

    extension = file_path.suffix.lower()

    handlers: dict[str, Callable[[Path], str]] = {
        ".docx": extract_docx,
        ".pdf": extract_pdf,
    }

    extractor = handlers.get(extension)

    if extractor is None:
        raise ValueError(f"Unsupported file format: {extension}")

    # Check file size before parsing
    file_size = file_path.stat().st_size

    if file_size == 0:
        raise ResumeExtractionError("Resume file is empty.")

    if extension == ".pdf":
        if file_size > MAX_PDF_FILE_SIZE:
            raise ResumeExtractionError("PDF exceeds the 5 MB limit.")

    elif extension == ".docx":
        if file_size > MAX_DOCX_FILE_SIZE:
            raise ResumeExtractionError("DOCX exceeds the 2 MB limit.")

        validate_docx(file_path)

    if extension == ".pdf":
        with file_path.open("rb") as file:
            file_header = file.read(5)

        if file_header != b"%PDF-":
            raise ResumeExtractionError("Invalid PDF file signature.")

    # Extract and normalize text
    raw_text = extractor(file_path)
    normalized_text = normalize_text(raw_text)

    if not normalized_text:
        raise ResumeExtractionError("No extractable text found in the resume.")

    return normalized_text
