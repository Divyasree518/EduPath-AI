"""End-to-end tests for AI Resume Analyzer (PDF/DOCX upload, spaCy NLP, scoring, Gemini, MySQL)."""

from io import BytesIO
import json
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
import uuid

from docx import Document
import pytest

from backend import create_app
from backend.services.gemini_service import generate_resume_ai_feedback
from backend.utils.auth_helpers import clear_revoked_tokens
from backend.utils.file_parser import MAX_RESUME_BYTES, UPLOAD_ROOT
from database.db import execute_query, execute_write


@pytest.fixture()
def app():
    clear_revoked_tokens()
    flask_app = create_app("testing")
    yield flask_app
    clear_revoked_tokens()


@pytest.fixture()
def client(app):
    with app.test_client() as test_client:
        yield test_client


def _register_student(client, name: str):
    email = f"resume_test_{uuid.uuid4().hex[:10]}@edupath.test"
    res = client.post(
        "/api/auth/register",
        json={
            "full_name": name,
            "email": email,
            "password": "ResumePass123",
            "confirm_password": "ResumePass123",
        },
    )
    assert res.status_code == 201
    data = res.get_json()["data"]
    return {
        "user": data["user"],
        "email": email,
        "headers": {"Authorization": f"Bearer {data['token']}"},
    }


def _cleanup_student(email: str):
    row = execute_query("SELECT id FROM users WHERE email = %s LIMIT 1", (email,), fetch_one=True)
    if row:
        uid = int(row["id"])
        files = execute_query("SELECT stored_filename FROM resumes WHERE user_id = %s", (uid,))
        for f in files:
            sf = f.get("stored_filename")
            if sf:
                p = UPLOAD_ROOT / sf
                if p.is_file():
                    p.unlink()
    execute_write("DELETE FROM users WHERE email = %s", (email,))


def _build_valid_pdf_bytes(lines: list[str]) -> bytes:
    """Create a minimal valid single-page PDF document with embedded text lines."""
    text_cmds = ["BT", "/F1 11 Tf", "50 750 Td", "14 TL"]
    for idx, line in enumerate(lines):
        escaped = line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        if idx == 0:
            text_cmds.append(f"({escaped}) Tj")
        else:
            text_cmds.append(f"T* ({escaped}) Tj")
    text_cmds.append("ET")
    stream_bytes = "\n".join(text_cmds).encode("latin-1", errors="ignore")

    objects = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n",
        f"4 0 obj\n<< /Length {len(stream_bytes)} >>\nstream\n".encode("ascii") + stream_bytes + b"\nendstream\nendobj\n",
        b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
    ]

    pdf = bytearray(b"%PDF-1.4\n")
    offsets = []
    for obj in objects:
        offsets.append(len(pdf))
        pdf.extend(obj)
    xref_pos = len(pdf)
    pdf.extend(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode("ascii"))
    for off in offsets:
        pdf.extend(f"{off:010d} 00000 n \n".encode("ascii"))
    pdf.extend(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii")
    )
    return bytes(pdf)


def _build_valid_docx_bytes(lines: list[str]) -> bytes:
    doc = Document()
    for line in lines:
        doc.add_paragraph(line)
    buf = BytesIO()
    doc.save(buf)
    return buf.getvalue()


SAMPLE_RESUME_LINES = [
    "Kavya Menon",
    "kavya.menon@example.edu | +91 9876543210",
    "Education",
    "B.Tech in Computer Science & AI, NIT — CGPA: 8.85",
    "Skills",
    "Python, SQL, JavaScript, Flask, Scikit-learn, TensorFlow, MySQL, Docker, Git, spaCy",
    "Projects",
    "- Built an NLP Resume Matcher using Python, spaCy, and Scikit-learn achieving 91% accuracy across 2,500 resumes.",
    "- Designed a Flask + MySQL analytics backend reducing API latency by 40%.",
    "Work Experience",
    "- Machine Learning Intern at DataLabs: Engineered automated feature pipelines in Pandas and Docker, improving throughput by 25%.",
    "Certifications",
    "- AWS Certified Cloud Practitioner",
]


def test_unauthorized_resume_endpoints_rejected(client):
    assert client.post("/api/resume/upload").status_code == 401
    assert client.post("/api/resume/analyze", json={"resume_id": 1}).status_code == 401
    assert client.get("/api/resume/history").status_code == 401
    assert client.get("/api/resume/1").status_code == 401
    assert client.delete("/api/resume/1").status_code == 401


def test_invalid_and_empty_resume_files_rejected(client):
    student = _register_student(client, "File Guard Student")
    try:
        # Unsupported extension (.txt)
        res_txt = client.post(
            "/api/resume/upload",
            headers=student["headers"],
            data={"file": (BytesIO(b"Plain text resume"), "resume.txt")},
            content_type="multipart/form-data",
        )
        assert res_txt.status_code == 400
        assert res_txt.get_json()["error"]["code"] == "UNSUPPORTED_FILE_TYPE"

        # Spoofed PDF extension with invalid signature
        res_spoof = client.post(
            "/api/resume/upload",
            headers=student["headers"],
            data={"file": (BytesIO(b"Not actually a pdf"), "fake.pdf")},
            content_type="multipart/form-data",
        )
        assert res_spoof.status_code == 400
        assert res_spoof.get_json()["error"]["code"] == "INVALID_FILE_SIGNATURE"

        # Empty file (0 bytes)
        res_empty = client.post(
            "/api/resume/upload",
            headers=student["headers"],
            data={"file": (BytesIO(b""), "empty.pdf")},
            content_type="multipart/form-data",
        )
        assert res_empty.status_code == 400
        assert res_empty.get_json()["error"]["code"] == "EMPTY_FILE"

        # Oversized file (> 5 MB)
        oversized = b"%PDF-1.4\n" + (b"A" * (MAX_RESUME_BYTES + 10))
        res_big = client.post(
            "/api/resume/upload",
            headers=student["headers"],
            data={"file": (BytesIO(oversized), "huge.pdf")},
            content_type="multipart/form-data",
        )
        assert res_big.status_code == 413
        assert res_big.get_json()["error"]["code"] == "FILE_TOO_LARGE"
    finally:
        _cleanup_student(student["email"])


def test_pdf_upload_nlp_scoring_history_isolation_and_delete(client):
    student_a = _register_student(client, "PDF Student A")
    student_b = _register_student(client, "PDF Student B")

    try:
        pdf_bytes = _build_valid_pdf_bytes(SAMPLE_RESUME_LINES)
        up_res = client.post(
            "/api/resume/upload",
            headers=student_a["headers"],
            data={
                "file": (BytesIO(pdf_bytes), "../../kavya_resume.pdf"),
                "target_role": "Machine Learning Engineer",
            },
            content_type="multipart/form-data",
        )
        assert up_res.status_code == 201
        up_data = up_res.get_json()["data"]
        resume_id = up_data["resume_id"]
        assert up_data["file_name"] == "kavya_resume.pdf"
        assert "Kavya Menon" in up_data["extracted_preview"]

        # Analyze uploaded PDF
        an_res = client.post(
            "/api/resume/analyze",
            headers=student_a["headers"],
            json={"resume_id": resume_id, "target_role": "Machine Learning Engineer"},
        )
        assert an_res.status_code == 200
        detail = an_res.get_json()["data"]

        # Verify NLP extraction & deterministic score
        extracted = detail["analysis"]["extracted"]
        scoring = detail["analysis"]["scoring"]
        assert extracted["full_name"] == "Kavya Menon"
        assert extracted["email"] == "kavya.menon@example.edu"
        assert extracted["phone"] is not None
        assert "Python" in extracted["programming_languages"]
        assert "Flask" in extracted["frameworks"]
        assert "MySQL" in extracted["databases"]
        assert len(extracted["education"]) >= 1
        assert len(extracted["projects"]) >= 1
        assert len(extracted["work_experience"]) >= 1
        assert len(extracted["certifications"]) >= 1
        assert 60 <= detail["ats_score"] <= 100

        # Deterministic score repeatability check
        an_res_2 = client.post(
            "/api/resume/analyze",
            headers=student_a["headers"],
            json={"resume_id": resume_id, "target_role": "Machine Learning Engineer"},
        )
        assert an_res_2.get_json()["data"]["ats_score"] == detail["ats_score"]

        # Verify DB persistence
        db_row = execute_query(
            "SELECT stored_filename, ats_score, analysis_result FROM resumes WHERE id = %s",
            (resume_id,),
            fetch_one=True,
        )
        assert db_row is not None
        assert float(db_row["ats_score"]) == detail["ats_score"]
        stored_path = UPLOAD_ROOT / db_row["stored_filename"]
        assert stored_path.is_file()

        # Verify history & detail for Student A
        hist_a = client.get("/api/resume/history", headers=student_a["headers"]).get_json()["data"]
        assert hist_a["total"] == 1
        assert hist_a["resumes"][0]["id"] == resume_id

        get_a = client.get(f"/api/resume/{resume_id}", headers=student_a["headers"])
        assert get_a.status_code == 200

        # Verify Student B cannot access or delete Student A's resume
        assert client.get("/api/resume/history", headers=student_b["headers"]).get_json()["data"]["total"] == 0
        assert client.get(f"/api/resume/{resume_id}", headers=student_b["headers"]).status_code == 404
        assert client.post("/api/resume/analyze", headers=student_b["headers"], json={"resume_id": resume_id}).status_code == 404
        assert client.delete(f"/api/resume/{resume_id}", headers=student_b["headers"]).status_code == 404

        # Verify delete removes both DB record and stored file
        del_res = client.delete(f"/api/resume/{resume_id}", headers=student_a["headers"])
        assert del_res.status_code == 200
        assert not stored_path.exists()
        assert client.get(f"/api/resume/{resume_id}", headers=student_a["headers"]).status_code == 404
    finally:
        _cleanup_student(student_a["email"])
        _cleanup_student(student_b["email"])


def test_docx_upload_and_absent_sections_not_invented(client):
    student = _register_student(client, "DOCX Student")
    try:
        # Sparse DOCX intentionally omitting Certifications and Work Experience
        docx_bytes = _build_valid_docx_bytes(
            [
                "Vikram Patel",
                "vikram@college.edu",
                "Skills",
                "Python, SQL, Flask",
            ]
        )
        an_res = client.post(
            "/api/resume/analyze",
            headers=student["headers"],
            data={
                "file": (BytesIO(docx_bytes), "vikram_cv.docx"),
                "target_role": "Machine Learning Engineer",
            },
            content_type="multipart/form-data",
        )
        assert an_res.status_code == 200
        data = an_res.get_json()["data"]
        extracted = data["analysis"]["extracted"]
        scoring = data["analysis"]["scoring"]

        assert extracted["full_name"] == "Vikram Patel"
        assert extracted["email"] == "vikram@college.edu"
        assert extracted["certifications"] == []
        assert extracted["work_experience"] == []
        assert "Certifications" in scoring["missing_sections"]
        assert "Work Experience / Internships" in scoring["missing_sections"]
        assert data["ats_score"] < 60
    finally:
        _cleanup_student(student["email"])


def test_gemini_feedback_integration_and_rule_fallback(app):
    extracted = {"technical_skills": ["Python", "Flask"], "projects": ["Built API"]}
    scoring = {
        "overall_score": 72.0,
        "missing_target_skills": ["Docker"],
        "missing_sections": ["Certifications"],
        "recommendations": ["Add Docker project."],
    }

    with app.app_context():
        # Rule-based fallback when GEMINI_API_KEY is empty
        app.config["GEMINI_API_KEY"] = ""
        fallback = generate_resume_ai_feedback("Python Flask resume", extracted, scoring, "Machine Learning Engineer")
        assert fallback["source"] == "rule_based"
        assert fallback["gemini_used"] is False
        assert len(fallback["personalized_suggestions"]) >= 1

        # Gemini structured JSON response when key is configured
        app.config["GEMINI_API_KEY"] = "test-gemini-key"
        fake_json = json.dumps(
            {
                "personalized_suggestions": ["Highlight Docker deployment metrics."],
                "missing_skill_recommendations": ["Add a containerized ML API project."],
                "project_description_improvements": ["State dataset size and latency."],
                "professional_summary_improvement": "ML Engineer skilled in Python and Flask.",
                "ats_recommendations": ["Use standard section headings."],
            }
        )
        mock_client = MagicMock()
        mock_client.models.generate_content.return_value = SimpleNamespace(text=fake_json)

        with patch("google.genai.Client", return_value=mock_client):
            ai_res = generate_resume_ai_feedback("Python Flask resume", extracted, scoring, "Machine Learning Engineer")

        assert ai_res["source"] == "gemini"
        assert ai_res["gemini_used"] is True
        assert ai_res["personalized_suggestions"] == ["Highlight Docker deployment metrics."]
        assert mock_client.models.generate_content.call_args.kwargs["model"] == "gemini-3.5-flash-lite"
