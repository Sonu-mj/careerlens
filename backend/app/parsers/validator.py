"""Strict in-memory upload validation: filename, size, extension, and file signatures."""

from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
import re
from typing import Literal
import zipfile

from fastapi import UploadFile, status

from app.core.exceptions import AppException

ALLOWED_EXTENSIONS = {".pdf", ".docx"}
PDF_MAGIC = b"%PDF-"
ZIP_MAGIC = b"PK\x03\x04"
OLE_MAGIC = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"

MAX_DOCX_UNCOMPRESSED_BYTES = 32 * 1024 * 1024  # 32 MB zip-bomb ceiling
MAX_DOCX_COMPRESSION_RATIO = 100.0
_CHUNK_SIZE = 64 * 1024


@dataclass(frozen=True)
class ValidatedUpload:
    """In-memory validated upload payload."""

    filename: str
    file_type: Literal["pdf", "docx"]
    raw_bytes: bytes


def sanitize_filename(raw_name: str | None) -> str:
    """Strip directory paths and unsafe characters from an uploaded filename."""
    base = Path(raw_name or "resume").name
    cleaned = re.sub(r"[^A-Za-z0-9._\- ]+", "_", base).strip(" .")
    return cleaned[:200] or "resume"


def _validate_pdf_signature(raw_bytes: bytes) -> None:
    if len(raw_bytes) < len(PDF_MAGIC):
        raise AppException(
            code="INVALID_FILE_SIGNATURE",
            message="The uploaded file is not a valid PDF document.",
            status_code=status.HTTP_400_BAD_REQUEST,
            details=[{"field": "file", "issue": "Missing %PDF- header signature."}],
        )
    header_window = raw_bytes[:16].lstrip()
    if not header_window.startswith(PDF_MAGIC):
        raise AppException(
            code="INVALID_FILE_SIGNATURE",
            message="File signature does not match PDF format.",
            status_code=status.HTTP_400_BAD_REQUEST,
            details=[{"field": "file", "issue": "Invalid PDF magic bytes."}],
        )


def _validate_docx_signature(raw_bytes: bytes) -> None:
    if raw_bytes.startswith(OLE_MAGIC):
        raise AppException(
            code="PASSWORD_PROTECTED_DOCUMENT",
            message="Password-protected or encrypted DOCX documents cannot be processed.",
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        )

    if not raw_bytes.startswith(ZIP_MAGIC):
        raise AppException(
            code="INVALID_FILE_SIGNATURE",
            message="File signature does not match DOCX format.",
            status_code=status.HTTP_400_BAD_REQUEST,
            details=[{"field": "file", "issue": "Invalid DOCX ZIP signature."}],
        )

    try:
        with zipfile.ZipFile(BytesIO(raw_bytes)) as archive:
            names = set(archive.namelist())
            if "EncryptionInfo" in names or "EncryptedPackage" in names:
                raise AppException(
                    code="PASSWORD_PROTECTED_DOCUMENT",
                    message="Password-protected DOCX documents cannot be processed.",
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                )

            if "[Content_Types].xml" not in names or "word/document.xml" not in names:
                raise AppException(
                    code="INVALID_FILE_SIGNATURE",
                    message="The uploaded ZIP archive is not a valid DOCX document.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                    details=[
                        {"field": "file", "issue": "Required DOCX XML entries are missing."}
                    ],
                )

            total_uncompressed = sum(info.file_size for info in archive.infolist())
            compressed_size = max(1, len(raw_bytes))
            if (
                total_uncompressed > MAX_DOCX_UNCOMPRESSED_BYTES
                or (total_uncompressed / compressed_size) > MAX_DOCX_COMPRESSION_RATIO
            ):
                raise AppException(
                    code="CORRUPT_DOCUMENT",
                    message="The DOCX archive exceeds safe decompression limits.",
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                )
    except AppException:
        raise
    except zipfile.BadZipFile as exc:
        raise AppException(
            code="CORRUPT_DOCUMENT",
            message="The uploaded DOCX file appears corrupted and cannot be opened.",
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        ) from exc


async def read_and_validate_upload(
    upload_file: UploadFile,
    *,
    max_upload_bytes: int,
) -> ValidatedUpload:
    """Read upload stream in memory, enforcing size, extension, and magic-byte signatures."""
    if not upload_file.filename:
        raise AppException(
            code="MISSING_FILENAME",
            message="Uploaded file must include a valid filename.",
            status_code=status.HTTP_400_BAD_REQUEST,
            details=[{"field": "file", "issue": "Filename is required."}],
        )

    safe_name = sanitize_filename(upload_file.filename)
    ext = Path(safe_name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise AppException(
            code="UNSUPPORTED_FILE_TYPE",
            message="Only .pdf and .docx resume files are supported.",
            status_code=status.HTTP_400_BAD_REQUEST,
            details=[{"field": "file", "issue": f"Unsupported extension '{ext or 'none'}'."}],
        )

    chunks: list[bytes] = []
    total_size = 0
    while True:
        chunk = await upload_file.read(_CHUNK_SIZE)
        if not chunk:
            break
        total_size += len(chunk)
        if total_size > max_upload_bytes:
            max_mb = round(max_upload_bytes / (1024 * 1024), 2)
            raise AppException(
                code="FILE_TOO_LARGE",
                message=f"File exceeds the maximum allowed upload size of {max_mb:g} MB.",
                status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                details=[{"field": "file", "issue": f"Maximum size is {max_mb:g} MB."}],
            )
        chunks.append(chunk)

    if total_size == 0:
        raise AppException(
            code="EMPTY_FILE",
            message="The uploaded file is empty.",
            status_code=status.HTTP_400_BAD_REQUEST,
            details=[{"field": "file", "issue": "File contains 0 bytes."}],
        )

    raw_bytes = b"".join(chunks)
    if ext == ".pdf":
        _validate_pdf_signature(raw_bytes)
        file_type: Literal["pdf", "docx"] = "pdf"
    else:
        _validate_docx_signature(raw_bytes)
        file_type = "docx"

    return ValidatedUpload(filename=safe_name, file_type=file_type, raw_bytes=raw_bytes)
