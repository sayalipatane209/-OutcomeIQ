from pathlib import Path
import sys
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[1]
ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(BACKEND_DIR))

from app.main import app
from app.core.config import get_settings

client = TestClient(app)
settings = get_settings()


def _login(email: str, password: str = None) -> str:
    resp = client.post("/api/auth/login", json={"email": email, "password": password or settings.DEMO_PASSWORD})
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


def _get_first_course(headers: dict) -> dict:
    resp = client.get("/api/courses", headers=headers)
    assert resp.status_code == 200
    courses = resp.json()
    assert len(courses) >= 12
    return next((c for c in courses if c["code"] == "CS501"), courses[0])


def test_health_and_unauthenticated_protection():
    h = client.get("/api/health")
    assert h.status_code == 200
    data = h.json()
    assert data["database"] == "connected"
    assert data["r_engine"]["status"] == "healthy"
    assert data["storage"]["provider"] in ("local", "supabase")

    # Protected route blocks unauthenticated requests
    unauth = client.get("/api/students")
    assert unauth.status_code == 401


def test_role_based_access_control():
    fac_token = _login("faculty.ml@outcomeiq.edu")
    hod_token = _login("hod.cse@outcomeiq.edu")
    admin_token = _login("admin@outcomeiq.edu")

    # Faculty cannot create users or access audit logs
    res_user = client.post(
        "/api/users",
        headers={"Authorization": f"Bearer {fac_token}"},
        json={"email": "unauth_test@edu.in", "password": "Password@123", "role": "faculty", "full_name": "Blocked"},
    )
    assert res_user.status_code == 403

    res_audit_fac = client.get("/api/audit-logs", headers={"Authorization": f"Bearer {fac_token}"})
    assert res_audit_fac.status_code == 403

    # HOD can read audit logs
    res_audit_hod = client.get("/api/audit-logs", headers={"Authorization": f"Bearer {hod_token}"})
    assert res_audit_hod.status_code == 200

    res_dash = client.get("/api/dashboard", headers={"Authorization": f"Bearer {admin_token}"})
    assert res_dash.status_code == 200
    kpis = res_dash.json()["kpis"]
    assert kpis["total_departments"] >= 3
    assert kpis["total_courses"] >= 12
    assert kpis["total_students"] >= 240


def test_r_attainment_and_ml_integration():
    fac_token = _login("faculty.ml@outcomeiq.edu")
    headers = {"Authorization": f"Bearer {fac_token}"}
    course = _get_first_course(headers)
    cid = course["id"]

    # Verify CO identification via R Plumber
    co_id = client.post(
        "/api/mapping/identify-co",
        headers=headers,
        json={"course_id": cid, "question_text": "Explain supervised learning algorithms and classification paradigms."},
    )
    assert co_id.status_code == 200, co_id.text
    assert co_id.json()["recommended_co_code"] in ("CO1", "CO2", "CO3", "CO4", "CO5", "CO6")

    # Verify R CO & PO attainment calculation endpoint
    att_res = client.post(
        "/api/attainment/calculate",
        headers=headers,
        json={"course_id": cid},
    )
    assert att_res.status_code == 200, att_res.text
    body = att_res.json()
    assert body["formula_version"] == "R-OBE-1.0"
    assert len(body["co_attainments"]) == 6

    # Verify ML metrics and live prediction using trained R model
    metrics = client.get("/api/ml/metrics", headers=headers)
    assert metrics.status_code == 200
    assert metrics.json()["trained"] is True

    pred = client.post(
        "/api/ml/predict",
        headers=headers,
        json={
            "prev_unit_test_pct": 78,
            "assignment_avg_pct": 82,
            "quiz_avg_pct": 75,
            "practical_pct": 84,
            "prev_semester_gpa_pct": 80,
            "historical_co_avg_pct": 79,
            "assessment_completion_rate": 92,
        },
    )
    assert pred.status_code == 200, pred.text
    assert pred.json()["predicted_level"] in (0, 1, 2, 3)


def test_mapping_submit_and_hod_approval_workflow():
    fac_headers = {"Authorization": f"Bearer {_login('faculty.ml@outcomeiq.edu')}"}
    hod_headers = {"Authorization": f"Bearer {_login('hod.cse@outcomeiq.edu')}"}
    course = _get_first_course(fac_headers)
    cid = course["id"]

    # Generate new AI mapping draft in R
    gen = client.post("/api/mapping/generate", headers=fac_headers, json={"course_id": cid})
    assert gen.status_code == 200, gen.text
    mv_id = gen.json()["mapping_version_id"]

    # Submit draft
    sub = client.post(f"/api/mapping/{mv_id}/submit", headers=fac_headers)
    assert sub.status_code == 200
    assert sub.json()["status"] == "submitted"

    # Faculty cannot approve own mapping (403)
    blocked = client.post(f"/api/mapping/{mv_id}/approve", headers=fac_headers, json={"decision": "approved"})
    assert blocked.status_code == 403

    # HOD approves mapping
    app_res = client.post(
        f"/api/mapping/{mv_id}/approve",
        headers=hod_headers,
        json={"decision": "approved", "comments": "Pytest verified HOD approval"},
    )
    assert app_res.status_code == 200
    assert app_res.json()["is_active_approved"] is True


def test_ocr_extraction_on_sample_result_image():
    fac_token = _login("faculty.ml@outcomeiq.edu")
    headers = {"Authorization": f"Bearer {fac_token}"}
    course = _get_first_course(headers)

    sample_img = ROOT_DIR / "sample-results" / "sample_result_sheet_cs501.png"
    assert sample_img.exists(), "Sample OCR result image must exist"

    assess_res = client.get(f"/api/assessments?course_id={course['id']}", headers=headers)
    assert assess_res.status_code == 200
    assess_id = assess_res.json()[0]["id"]

    with sample_img.open("rb") as fh:
        ocr_res = client.post(
            "/api/ocr/upload",
            headers=headers,
            data={"course_id": str(course["id"]), "assessment_id": str(assess_id)},
            files={"file": ("sample_result_sheet_cs501.png", fh, "image/png")},
        )
    assert ocr_res.status_code == 200, ocr_res.text
    data = ocr_res.json()
    assert len(data["extracted_rows"]) >= 5
    assert data["average_confidence"] > 50


def test_report_generation_and_download():
    hod_token = _login("hod.cse@outcomeiq.edu")
    headers = {"Authorization": f"Bearer {hod_token}"}
    course = _get_first_course(headers)

    gen = client.post(
        "/api/reports/generate",
        headers=headers,
        json={"report_type": "Course Outcome Attainment Report", "course_id": course["id"]},
    )
    assert gen.status_code == 201, gen.text
    rpt_id = gen.json()["id"]

    pdf_dl = client.get(f"/api/reports/{rpt_id}/download?format=pdf", headers=headers)
    assert pdf_dl.status_code == 200
    assert pdf_dl.content[:4] == b"%PDF"

    xlsx_dl = client.get(f"/api/reports/{rpt_id}/download?format=excel", headers=headers)
    assert xlsx_dl.status_code == 200
    assert xlsx_dl.content[:2] == b"PK"
