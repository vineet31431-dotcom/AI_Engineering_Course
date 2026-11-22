from pathlib import Path
from zipfile import ZipFile

samples_dir = Path("samples")
samples_dir.mkdir(exist_ok=True)

# 1. Empty file (Triggers: "Resume file is empty.")
(samples_dir / "empty.pdf").write_bytes(b"")

# 2. Fake PDF without %PDF- header (Triggers: "Invalid PDF file signature.")
(samples_dir / "fake_header.pdf").write_text("This is just plain text, not a PDF.")

# 3. Valid %PDF- header, but corrupted body
# (Triggers: "Could not read the PDF document.")
(samples_dir / "corrupt_body.pdf").write_bytes(
    b"%PDF-1.4\n%%corrupted_garbage_bytes_12345"
)

# 4. Fake DOCX that isn't even a ZIP archive
# (Triggers: "Invalid or corrupted DOCX file.")
(samples_dir / "fake_zip.docx").write_text("Not a real zip or docx file.")

# 5. Valid ZIP archive, but missing Word XML files
# (Triggers: "Invalid DOCX document structure.")
with ZipFile(samples_dir / "missing_xml.docx", "w") as zf:
    zf.writestr("random.txt", "hello world")

print("Test files created in samples/!")
