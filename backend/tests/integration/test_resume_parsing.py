"""Integration tests for /api/v1/resumes/parse upload validation, parsing, and privacy."""

from io import BytesIO
import logging
import zipfile

import docx
import fitz
from fastapi import status
from fastapi.testclient import TestClient
import pytest

from app.core.config import Settings


def _get_auth_headers(client: TestClient) -> dict[str, str]:
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": "parser.tester@university.edu",
            "password": "StrongPassword123",
            "full_name": "Parser Tester",
        },
    )
    assert resp.status_code == status.HTTP_201_CREATED
    token = resp.json()["tokens"]["access_token"]
    return {"Authorization": f"Bearer {token}"}


def _make_pdf_bytes(text: str = "Aarav\nTECHNICAL SKILLS\nPython, FastAPI\nPROJECTS\nResume Tool") -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    if text:
        page.insert_text((72, 72), text)
    return doc.tobytes()


def _make_docx_bytes(text: str = "TECHNICAL SKILLS\nPython, SQL") -> bytes:
    document = docx.Document()
    for line in text.splitlines():
        document.add_paragraph(line)
    buf = BytesIO()
    document.save(buf)
    return buf.getvalue()


def test_parse_pdf_endpoint_success_and_no_raw_text_in_logs(
    client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    headers = _get_auth_headers(client)
    secret_marker = "CONFIDENTIAL_RESUME_LINE_XYZ_999"
    pdf_bytes = _make_pdf_bytes(
        f"Jane Doe\njane@example.com\nTECHNICAL SKILLS\nPython\nPROJECTS\n{secret_marker}"
    )

    with caplog.at_level(logging.INFO, logger="careerlens"):
        resp = client.post(
            "/api/v1/resumes/parse",
            headers=headers,
            files={"file": ("../../evil/path/my_resume.pdf", pdf_bytes, "application/pdf")},
        )

    assert resp.status_code == status.HTTP_200_OK
    data = resp.json()
    assert data["source_filename"] == "my_resume.pdf"
    assert data["file_type"] == "pdf"
    assert secret_marker in data["extracted_text"]
    assert "jane@example.com" not in data["masked_preview_text"]
    assert data["layout_signals"]["page_count"] == 1
    assert len(data["sections"]) >= 2

    # Ensure raw resume content was never logged
    combined_logs = "\n".join(rec.getMessage() for rec in caplog.records)
    assert secret_marker not in combined_logs
    assert "jane@example.com" not in combined_logs


def test_parse_docx_endpoint_success(client: TestClient) -> None:
    headers = _get_auth_headers(client)
    docx_bytes = _make_docx_bytes("EDUCATION\nB.Tech CS\nPROJECTS\nCareerLens")
    resp = client.post(
        "/api/v1/resumes/parse",
        headers=headers,
        files={
            "file": (
                "candidate.docx",
                docx_bytes,
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )
    assert resp.status_code == status.HTTP_200_OK
    data = resp.json()
    assert data["file_type"] == "docx"
    assert "B.Tech CS" in data["extracted_text"]
    assert {s["section_type"] for s in data["sections"]} >= {"education", "projects"}


def test_parse_rejects_empty_and_unsupported_files(client: TestClient) -> None:
    headers = _get_auth_headers(client)

    empty_resp = client.post(
        "/api/v1/resumes/parse",
        headers=headers,
        files={"file": ("empty.pdf", b"", "application/pdf")},
    )
    assert empty_resp.status_code == status.HTTP_400_BAD_REQUEST
    assert empty_resp.json()["error"]["code"] == "EMPTY_FILE"

    txt_resp = client.post(
        "/api/v1/resumes/parse",
        headers=headers,
        files={"file": ("resume.txt", b"Plain text resume", "text/plain")},
    )
    assert txt_resp.status_code == status.HTTP_400_BAD_REQUEST
    assert txt_resp.json()["error"]["code"] == "UNSUPPORTED_FILE_TYPE"


def test_parse_rejects_invalid_signatures_and_corrupt_documents(client: TestClient) -> None:
    headers = _get_auth_headers(client)

    # Spoofed MIME & extension: plain text disguised as .pdf
    fake_pdf = client.post(
        "/api/v1/resumes/parse",
        headers=headers,
        files={"file": ("spoofed.pdf", b"This is plain text, not PDF", "application/pdf")},
    )
    assert fake_pdf.status_code == status.HTTP_400_BAD_REQUEST
    assert fake_pdf.json()["error"]["code"] == "INVALID_FILE_SIGNATURE"

    # Generic ZIP archive disguised as .docx (valid PK header, missing word/document.xml)
    zip_buf = BytesIO()
    with zipfile.ZipFile(zip_buf, "w") as zf:
        zf.writestr("hello.txt", "not a docx")
    fake_docx = client.post(
        "/api/v1/resumes/parse",
        headers=headers,
        files={
            "file": (
                "not_a_docx.docx",
                zip_buf.getvalue(),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )
    assert fake_docx.status_code == status.HTTP_400_BAD_REQUEST
    assert fake_docx.json()["error"]["code"] == "INVALID_FILE_SIGNATURE"

    # Corrupt PDF (valid %PDF- prefix, garbage body)
    corrupt_pdf = client.post(
        "/api/v1/resumes/parse",
        headers=headers,
        files={"file": ("broken.pdf", b"%PDF-1.7\n%corrupted-binary-body", "application/pdf")},
    )
    assert corrupt_pdf.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
    assert corrupt_pdf.json()["error"]["code"] == "CORRUPT_DOCUMENT"

    # Corrupt DOCX (valid PK\x03\x04 prefix, truncated zip)
    corrupt_docx = client.post(
        "/api/v1/resumes/parse",
        headers=headers,
        files={"file": ("broken.docx", b"PK\x03\x04corrupted-zip-data", "application/octet-stream")},
    )
    assert corrupt_docx.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
    assert corrupt_docx.json()["error"]["code"] == "CORRUPT_DOCUMENT"


def test_parse_rejects_oversized_file_over_8mb(
    client: TestClient, test_settings: Settings
) -> None:
    headers = _get_auth_headers(client)
    oversized = b"%PDF-1.4\n" + (b"0" * (test_settings.max_upload_bytes + 1))

    resp = client.post(
        "/api/v1/resumes/parse",
        headers=headers,
        files={"file": ("huge.pdf", oversized, "application/pdf")},
    )
    assert resp.status_code == status.HTTP_413_CONTENT_TOO_LARGE
    assert resp.json()["error"]["code"] == "FILE_TOO_LARGE"


def test_parse_rejects_missing_text_password_protected_and_malformed_requests(
    client: TestClient,
) -> None:
    headers = _get_auth_headers(client)

    # Blank PDF (no text)
    blank_pdf = _make_pdf_bytes("")
    blank_resp = client.post(
        "/api/v1/resumes/parse",
        headers=headers,
        files={"file": ("blank.pdf", blank_pdf, "application/pdf")},
    )
    assert blank_resp.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
    assert blank_resp.json()["error"]["code"] == "MISSING_TEXT"

    # Password-protected PDF
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Protected resume")
    locked_pdf = doc.tobytes(
        encryption=fitz.PDF_ENCRYPT_AES_256,
        user_pw="user123",
        owner_pw="owner123",
    )
    locked_resp = client.post(
        "/api/v1/resumes/parse",
        headers=headers,
        files={"file": ("locked.pdf", locked_pdf, "application/pdf")},
    )
    assert locked_resp.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
    assert locked_resp.json()["error"]["code"] == "PASSWORD_PROTECTED_DOCUMENT"

    # Malformed request (missing 'file' form field)
    malformed = client.post("/api/v1/resumes/parse", headers=headers)
    assert malformed.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
    assert malformed.json()["error"]["code"] == "VALIDATION_ERROR"

    # Unauthorized request
    unauth = client.post(
        "/api/v1/resumes/parse",
        files={"file": ("resume.pdf", _make_pdf_bytes(), "application/pdf")},
    )
    assert unauth.status_code == status.HTTP_401_UNAUTHORIZED
