"""End-to-end tests for AI-Powered Interview Preparation Assistant (Phase 8)."""

import io
import json
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
import uuid

import pytest

from backend import create_app
from backend.services.interview_bank import HR_TOPICS, TECHNICAL_TOPICS
from backend.services.interview_service import (
    _evaluate_answer_with_gemini_or_fallback,
    _generate_questions_with_gemini_or_fallback,
    _validate_ai_evaluation_payload,
    _validate_ai_questions_payload,
)
from backend.utils.auth_helpers import clear_revoked_tokens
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
    email = f"iv_test_{uuid.uuid4().hex[:10]}@edupath.test"
    res = client.post(
        "/api/auth/register",
        json={
            "full_name": name,
            "email": email,
            "password": "InterviewPass123",
            "confirm_password": "InterviewPass123",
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
    execute_write("DELETE FROM users WHERE email = %s", (email,))


def test_modes_model_status_and_auth_guards(client):
    ms = client.get("/api/interview/model-status")
    assert ms.status_code == 200
    assert ms.get_json()["data"]["engine_ready"] is True

    modes_res = client.get("/api/interview/modes")
    assert modes_res.status_code == 200
    modes_data = modes_res.get_json()["data"]
    assert set(TECHNICAL_TOPICS).issubset(set(modes_data["technical_topics"]))
    assert set(HR_TOPICS).issubset(set(modes_data["hr_topics"]))
    assert {m["id"] for m in modes_data["modes"]} == {"technical", "hr", "resume", "career"}

    # Auth guards
    assert client.post("/api/interview/start", json={}).status_code == 401
    assert client.get("/api/interview/history").status_code == 401
    assert client.get("/api/interview/1").status_code == 401
    assert client.post("/api/interview/1/answer", json={}).status_code == 401
    assert client.post("/api/interview/1/complete").status_code == 401
    assert client.get("/api/interview/1/feedback").status_code == 401


def test_invalid_inputs_and_resume_required_rejected(client):
    student = _register_student(client, "Validation Interview Student")
    try:
        # Invalid interview_type
        assert (
            client.post(
                "/api/interview/start",
                headers=student["headers"],
                json={"interview_type": "voice_only", "difficulty": "beginner", "question_count": 3},
            ).status_code
            == 400
        )
        # Invalid difficulty
        assert (
            client.post(
                "/api/interview/start",
                headers=student["headers"],
                json={"interview_type": "technical", "difficulty": "impossible", "question_count": 3},
            ).status_code
            == 400
        )
        # Out-of-bounds question count
        assert (
            client.post(
                "/api/interview/start",
                headers=student["headers"],
                json={"interview_type": "technical", "difficulty": "beginner", "question_count": 25},
            ).status_code
            == 400
        )
        # Resume-based mode without uploaded resume rejected honestly
        res_no_cv = client.post(
            "/api/interview/start",
            headers=student["headers"],
            json={"interview_type": "resume", "difficulty": "beginner", "question_count": 3},
        )
        assert res_no_cv.status_code == 400
        assert res_no_cv.get_json()["error"]["code"] == "RESUME_REQUIRED"

        # Start valid HR session and test short-answer / zero-answer completion validation
        hr_res = client.post(
            "/api/interview/start",
            headers=student["headers"],
            json={"interview_type": "hr", "focus_topic": "Teamwork", "difficulty": "intermediate", "question_count": 2},
        )
        assert hr_res.status_code == 201
        session = hr_res.get_json()["data"]
        qid = session["questions"][0]["id"]

        # Too-short answer rejected
        short_ans = client.post(
            f"/api/interview/{session['id']}/answer",
            headers=student["headers"],
            json={"question_id": qid, "answer_text": "ok"},
        )
        assert short_ans.status_code == 400

        # Cannot complete before any answer submitted
        assert client.post(f"/api/interview/{session['id']}/complete", headers=student["headers"]).status_code == 400
        # Cannot fetch feedback before completion
        assert client.get(f"/api/interview/{session['id']}/feedback", headers=student["headers"]).status_code == 400
    finally:
        _cleanup_student(student["email"])


def test_technical_career_and_resume_interview_persistence_and_isolation(client):
    client.application.config["GEMINI_API_KEY"] = ""
    student_a = _register_student(client, "Interview Student A")
    student_b = _register_student(client, "Interview Student B")

    try:
        # 1. Start Technical Interview on Python at Intermediate difficulty (2 questions)
        tech_res = client.post(
            "/api/interview/start",
            headers=student_a["headers"],
            json={
                "interview_type": "technical",
                "focus_topic": "Python",
                "difficulty": "intermediate",
                "question_count": 2,
            },
        )
        assert tech_res.status_code == 201
        sess = tech_res.get_json()["data"]
        sid = sess["id"]
        assert sess["interview_type"] == "technical"
        assert sess["difficulty"] == "intermediate"
        assert len(sess["questions"]) == 2
        q1, q2 = sess["questions"]
        assert q1["topic"] == "Python"
        assert len(q1["expected_concepts"]) >= 3

        # 2. Submit detailed answer for Q1 & brief answer for Q2; verify deterministic rubric scoring
        ans1 = (
            "Python decorators wrap another callable inside a higher-order function using a closure and "
            "functools.wraps to preserve metadata. For example, in a Flask API we enforce JWT token validation before running routes."
        )
        r1 = client.post(
            f"/api/interview/{sid}/answer",
            headers=student_a["headers"],
            json={"question_id": q1["id"], "answer_text": ans1},
        )
        assert r1.status_code == 200
        ev1 = r1.get_json()["data"]["question"]["evaluation"]
        assert ev1["is_ai_evaluated"] is False
        assert ev1["evaluation_source"] == "rule_based_fallback"
        assert ev1["score"] >= 70
        assert len(ev1["covered_concepts"]) >= 3

        ans2 = "Deep copy duplicates nested data while shallow copy only copies top level references."
        r2 = client.post(
            f"/api/interview/{sid}/answer",
            headers=student_a["headers"],
            json={"question_id": q2["id"], "answer_text": ans2},
        )
        assert r2.status_code == 200
        ev2 = r2.get_json()["data"]["question"]["evaluation"]

        # 3. Complete session & verify exact average score calculation + persistence in MySQL
        comp = client.post(f"/api/interview/{sid}/complete", headers=student_a["headers"])
        assert comp.status_code == 200
        fb = comp.get_json()["data"]["feedback"]
        expected_avg = round((ev1["score"] + ev2["score"]) / 2, 1)
        assert fb["overall_score"] == expected_avg
        assert fb["answered_count"] == 2
        assert fb["is_ai_evaluated"] is False
        assert fb["evaluation_source"] == "rule_based_fallback"

        # Editing completed session must be rejected
        assert (
            client.post(
                f"/api/interview/{sid}/answer",
                headers=student_a["headers"],
                json={"question_id": q1["id"], "answer_text": "Trying to edit completed answer text here."},
            ).status_code
            == 400
        )

        # Dashboard integration reflects Phase 8 interview progress
        ov_a = client.get("/api/dashboard/overview", headers=student_a["headers"]).get_json()["data"]
        assert ov_a["summary"]["interviews_attempted"] == 2
        assert ov_a["summary"]["interview_avg_score"] == expected_avg

        # 4. Upload a real resume for Student A and test Resume-Based Interview grounding
        resume_text = (
            "Alice Student\nalice@example.com\n"
            "SKILLS\nPython, Flask, MySQL, Scikit-learn\n"
            "PROJECTS\nEduPath Career Matcher - Built Flask REST API with MySQL and TF-IDF ranking achieving 88% relevance.\n"
        )
        up = client.post(
            "/api/resume/upload",
            headers=student_a["headers"],
            data={"file": (io.BytesIO(resume_text.encode("utf-8")), "alice_resume.pdf")},
            content_type="multipart/form-data",
        )
        # Note: invalid raw text isn't valid PDF magic bytes; test resume_service persistence via DOCX or direct valid text helper?
        # Wait: let's insert a valid DOCX bytes resume or analyze a valid DOCX!
        assert up.status_code == 400  # rejects fake PDF cleanly

        import docx
        buf = io.BytesIO()
        doc = docx.Document()
        doc.add_paragraph("Student A\nSKILLS\nPython, Flask, MySQL\nPROJECTS\nFraud Guard ML Pipeline - Trained Scikit-learn classifier.")
        doc.save(buf)
        buf.seek(0)
        up_ok = client.post(
            "/api/resume/upload",
            headers=student_a["headers"],
            data={"file": (buf, "student_a.docx")},
            content_type="multipart/form-data",
        )
        assert up_ok.status_code == 201
        rid = up_ok.get_json()["data"]["resume_id"]
        assert client.post("/api/resume/analyze", headers=student_a["headers"], json={"resume_id": rid}).status_code == 200

        res_iv = client.post(
            "/api/interview/start",
            headers=student_a["headers"],
            json={"interview_type": "resume", "difficulty": "intermediate", "question_count": 2},
        )
        assert res_iv.status_code == 201
        res_sess = res_iv.get_json()["data"]
        assert res_sess["questions"][0]["interview_category"] == "Resume-Based Interview"
        assert "student_a.docx" in res_sess["questions"][0]["question_text"]
        assert client.delete(f"/api/resume/{rid}", headers=student_a["headers"]).status_code == 200

        # 5. Career-Based mode works
        car_iv = client.post(
            "/api/interview/start",
            headers=student_a["headers"],
            json={"interview_type": "career", "target_career": "Machine Learning Engineer", "difficulty": "advanced", "question_count": 3},
        )
        assert car_iv.status_code == 201
        assert car_iv.get_json()["data"]["target_career"] == "Machine Learning Engineer"

        # 6. History & Student B strict isolation checks
        hist_a = client.get("/api/interview/history", headers=student_a["headers"]).get_json()["data"]
        assert hist_a["total"] == 3

        assert client.get("/api/interview/history", headers=student_b["headers"]).get_json()["data"]["total"] == 0
        assert client.get(f"/api/interview/{sid}", headers=student_b["headers"]).status_code == 404
        assert client.get(f"/api/interview/{sid}/feedback", headers=student_b["headers"]).status_code == 404
        assert client.post(
            f"/api/interview/{sid}/answer",
            headers=student_b["headers"],
            json={"question_id": q1["id"], "answer_text": "Unauthorized submission test attempt."},
        ).status_code == 404
        assert client.post(f"/api/interview/{sid}/complete", headers=student_b["headers"]).status_code == 404
    finally:
        _cleanup_student(student_a["email"])
        _cleanup_student(student_b["email"])


def test_gemini_json_validation_and_fallback(app):
    # Invalid AI question payload rejected
    assert _validate_ai_questions_payload({"questions": [{"question": "Too short"}]}, 2, "technical", "beginner") is None

    # Valid AI question payload passes and strips URLs
    valid_q_payload = {
        "questions": [
            {
                "question": "Explain Python generators vs https://bad-site.example.com lists for memory streaming.",
                "topic": "Python",
                "difficulty": "intermediate",
                "interview_category": "Technical Interview",
                "expected_concepts": ["yield", "lazy evaluation", "memory efficiency"],
                "evaluation_criteria": ["Clear lazy iteration explanation", "Tradeoff accuracy"],
            }
        ]
    }
    clean_qs = _validate_ai_questions_payload(valid_q_payload, 1, "technical", "intermediate")
    assert clean_qs is not None
    assert "https://" not in clean_qs[0]["question_text"]

    # Invalid AI evaluation payload rejected cleanly
    assert _validate_ai_evaluation_payload({"score": 150}, ["yield"]) is None

    q_obj = {
        "topic": "Python",
        "difficulty": "intermediate",
        "interview_category": "Technical Interview",
        "question_text": "Explain Python generators.",
        "expected_concepts": ["yield", "iterator", "memory"],
        "evaluation_criteria": ["Lazy evaluation accuracy"],
    }
    ctx = {
        "role_title": "Python Developer",
        "existing_skills": ["Python"],
        "required_skills": ["Python", "Flask", "SQL"],
        "missing_skills": ["Flask"],
        "weak_interview_topics": [],
        "resume": {"has_resume": False, "file_name": None, "projects": [], "skills": [], "experience": [], "certifications": [], "text_excerpt": ""},
    }

    # Mocked Gemini failure triggers transparent rule-based fallback
    with app.app_context():
        app.config["GEMINI_API_KEY"] = "fake-key-for-test"
        with patch("google.genai.Client", side_effect=RuntimeError("API quota exceeded")):
            qs, q_src = _generate_questions_with_gemini_or_fallback(ctx, "technical", "intermediate", 2, "Python")
            assert q_src == "rule_based"
            assert len(qs) == 2

            ev = _evaluate_answer_with_gemini_or_fallback(
                q_obj,
                "Generators use yield to produce items lazily as an iterator and save memory.",
            )
            assert ev["evaluation_source"] == "rule_based_fallback"
            assert ev["is_ai_evaluated"] is False
            assert ev["score"] >= 60

        # Valid mocked Gemini evaluation succeeds and sets is_ai_evaluated=True
        fake_eval_resp = SimpleNamespace(
            text=json.dumps(
                {
                    "score": 91,
                    "rubric_scores": {
                        "technical_correctness": 92,
                        "concept_understanding": 90,
                        "relevance": 95,
                        "completeness": 88,
                        "clarity": 90,
                        "communication_quality": 90,
                    },
                    "covered_concepts": ["yield", "iterator", "memory"],
                    "missing_concepts": [],
                    "strengths": ["Clear explanation of lazy evaluation via yield."],
                    "weaknesses": ["Could mention StopIteration briefly."],
                    "correct_answer_explanation": "Generators yield items on demand without allocating a full list.",
                    "improvement_suggestions": ["Include a generator expression example."],
                }
            )
        )
        fake_client = MagicMock()
        fake_client.models.generate_content.return_value = fake_eval_resp
        with patch("google.genai.Client", return_value=fake_client):
            ev_ai = _evaluate_answer_with_gemini_or_fallback(
                q_obj,
                "Generators use yield to act as memory-efficient lazy iterators.",
            )
            assert ev_ai["evaluation_source"] == "gemini_ai"
            assert ev_ai["is_ai_evaluated"] is True
            assert ev_ai["score"] == 91.0
            assert fake_client.models.generate_content.call_args.kwargs["model"] == "gemini-3.5-flash-lite"
