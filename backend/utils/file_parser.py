"""Secure resume file validation, storage, and text extraction (PDF & DOCX)."""

from io import BytesIO
import os
from pathlib import Path
import uuid

from werkzeug.utils import secure_filename

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
UPLOAD_ROOT = PROJECT_ROOT / "uploads" / "resumes"


def get_upload_root() -> Path:
    """Resolve active upload directory (supports Render Persistent Disk via UPLOAD_DIR)."""
    configured = (os.getenv("UPLOAD_DIR") or "").strip()
    return Path(configured) if configured else UPLOAD_ROOT

MAX_RESUME_BYTES = 5 * 1024 * 1024  # 5 MB
ALLOWED_EXTENSIONS = {".pdf", ".docx"}
ALLOWED_MIME_TYPES = {
    ".pdf": {"application/pdf", "application/x-pdf"},
    ".docx": {
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "application/zip",
        "application/octet-stream",
    },
}


class FileValidationError(Exception):
    """Raised when an uploaded resume fails security, format, or readability checks."""

    def __init__(self, message: str, status_code: int = 400, code: str = "INVALID_FILE"):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code


def _validate_magic_bytes(ext: str, raw_bytes: bytes) -> bool:
    if ext == ".pdf":
        return raw_bytes.lstrip().startswith(b"%PDF-")
    if ext == ".docx":
        return raw_bytes.startswith(b"PK\x03\x04")
    return False


def validate_and_extract_upload(file_storage, user_id: int) -> dict:
    """Validate an uploaded PDF/DOCX resume, extract text, and store securely on disk."""
    if file_storage is None or not getattr(file_storage, "filename", ""):
        raise FileValidationError("No resume file provided.", status_code=400, code="MISSING_FILE")

    original_raw_name = file_storage.filename
    safe_original_name = secure_filename(original_raw_name)
    if not safe_original_name:
        raise FileValidationError("Invalid filename.", status_code=400, code="INVALID_FILENAME")

    ext = Path(safe_original_name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise FileValidationError(
            "Unsupported file type. Only PDF (.pdf) and Word (.docx) resumes are allowed.",
            status_code=400,
            code="UNSUPPORTED_FILE_TYPE",
        )

    mimetype = (getattr(file_storage, "mimetype", "") or "").lower().split(";")[0].strip()
    if mimetype and mimetype not in ALLOWED_MIME_TYPES[ext]:
        raise FileValidationError(
            f"Invalid MIME type '{mimetype}' for {ext} file.",
            status_code=400,
            code="INVALID_MIME_TYPE",
        )

    raw_bytes = file_storage.read(MAX_RESUME_BYTES + 1)
    if not raw_bytes:
        raise FileValidationError("Uploaded file is empty.", status_code=400, code="EMPTY_FILE")

    if len(raw_bytes) > MAX_RESUME_BYTES:
        raise FileValidationError(
            "File size exceeds the maximum allowed limit of 5 MB.",
            status_code=413,
            code="FILE_TOO_LARGE",
        )

    if not _validate_magic_bytes(ext, raw_bytes):
        raise FileValidationError(
            f"File contents do not match a valid {ext.upper()} document.",
            status_code=400,
            code="INVALID_FILE_SIGNATURE",
        )

    extracted_text = extract_text_from_bytes(ext, raw_bytes)
    cleaned_text = normalize_extracted_text(extracted_text)
    if len(cleaned_text) < 20:
        raise FileValidationError(
            "Could not extract readable text from the document. Ensure the PDF/DOCX is not blank or image-only.",
            status_code=422,
            code="UNREADABLE_DOCUMENT",
        )

    upload_root_resolved = get_upload_root().resolve()
    user_dir = (upload_root_resolved / f"user_{int(user_id)}").resolve()
    if upload_root_resolved not in user_dir.parents:
        raise FileValidationError("Invalid storage path.", status_code=500, code="STORAGE_ERROR")

    user_dir.mkdir(parents=True, exist_ok=True)
    stored_filename = f"{uuid.uuid4().hex}{ext}"
    dest_path = (user_dir / stored_filename).resolve()

    if user_dir not in dest_path.parents:
        raise FileValidationError("Path traversal attempt blocked.", status_code=400, code="INVALID_PATH")

    dest_path.write_bytes(raw_bytes)

    return {
        "original_filename": safe_original_name[:255],
        "stored_filename": f"user_{int(user_id)}/{stored_filename}",
        "file_size": len(raw_bytes),
        "mime_type": mimetype or ("application/pdf" if ext == ".pdf" else "application/vnd.openxmlformats-officedocument.wordprocessingml.document"),
        "extracted_text": cleaned_text,
    }


def extract_text_from_bytes(ext: str, raw_bytes: bytes) -> str:
    """Extract text from PDF or DOCX bytes without executing any file contents."""
    try:
        if ext == ".pdf":
            from pypdf import PdfReader

            reader = PdfReader(BytesIO(raw_bytes))
            pages_text = []
            for page in reader.pages:
                txt = page.extract_text() or ""
                if txt.strip():
                    pages_text.append(txt)
            return "\n".join(pages_text)

        if ext == ".docx":
            from docx import Document

            doc = Document(BytesIO(raw_bytes))
            parts = [p.text for p in doc.paragraphs if p.text and p.text.strip()]
            for table in doc.tables:
                for row in table.rows:
                    row_cells = [cell.text.strip() for cell in row.cells if cell.text and cell.text.strip()]
                    if row_cells:
                        parts.append(" | ".join(row_cells))
            return "\n".join(parts)
    except Exception as exc:
        raise FileValidationError(
            f"Unable to parse {ext.upper()} document. The file may be corrupted or encrypted.",
            status_code=422,
            code="CORRUPT_DOCUMENT",
        ) from exc

    raise FileValidationError("Unsupported document extension.", status_code=400, code="UNSUPPORTED_FILE_TYPE")


def normalize_extracted_text(text: str) -> str:
    """Normalize whitespace while preserving line breaks for section detection."""
    if not text:
        return ""
    lines = [" ".join(line.split()) for line in text.replace("\r\n", "\n").replace("\r", "\n").splitlines()]
    non_empty = [line for line in lines if line]
    return "\n".join(non_empty)


def delete_stored_file(stored_filename: str | None) -> None:
    """Safely remove a stored resume file from UPLOAD_ROOT if it exists."""
    if not stored_filename:
        return
    try:
        upload_root_resolved = get_upload_root().resolve()
        candidate = (upload_root_resolved / stored_filename).resolve()
        if upload_root_resolved in candidate.parents and candidate.is_file():
            candidate.unlink()
    except OSError:
        # Non-fatal cleanup failure should not break record deletion
        pass
