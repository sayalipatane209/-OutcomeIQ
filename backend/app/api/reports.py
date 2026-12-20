from datetime import datetime, timezone
import uuid
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.security import get_current_user, require_roles
from app.models.models import (
    AcademicYear,
    AttainmentPolicy,
    AttainmentRun,
    CoAttainment,
    CoPoMapping,
    CoPsoMapping,
    Course,
    CourseOutcome,
    Department,
    Enrollment,
    InstitutionSetting,
    MappingVersion,
    PoAttainment,
    ProcessingJob,
    ProgramOutcome,
    ProgramSpecificOutcome,
    PsoAttainment,
    Report,
    Student,
    User,
)
from app.schemas.schemas import ReportGenerateRequest
from app.services.audit_service import create_notification, record_audit
from app.services.report_service import generate_excel_report_bytes, generate_pdf_report_bytes
from app.services.storage_service import storage_service

router = APIRouter(tags=["Automated Report Generation"])


def _build_report_payload(req: ReportGenerateRequest, current_user: User, db: Session) -> dict:
    inst = db.query(InstitutionSetting).first()
    inst_name = inst.institution_name if inst else "Ashokrao Mane Group of Institutions (AMGOI), Kolhapur"
    course = db.query(Course).filter(Course.id == req.course_id).first() if req.course_id else None
    dept_id = req.department_id or (course.department_id if course else None)
    dept = db.query(Department).filter(Department.id == dept_id).first() if dept_id else None
    yr = (
        db.query(AcademicYear).filter(AcademicYear.id == req.academic_year_id).first()
        if req.academic_year_id
        else db.query(AcademicYear).filter(AcademicYear.is_current.is_(True)).first()
    )
    policy = db.query(AttainmentPolicy).filter(AttainmentPolicy.is_active.is_(True)).first()

    # Fetch latest attainment run for course or department
    q_run = db.query(AttainmentRun)
    if course:
        q_run = q_run.filter(AttainmentRun.course_id == course.id)
    elif dept:
        q_run = q_run.filter(AttainmentRun.department_id == dept.id)
    latest_run = q_run.order_by(AttainmentRun.executed_at.desc(), AttainmentRun.id.desc()).first()

    co_rows = []
    po_rows = []
    mapping_rows = []
    recommendations = []

    if latest_run:
        co_q = (
            db.query(CoAttainment, CourseOutcome)
            .join(CourseOutcome, CoAttainment.course_outcome_id == CourseOutcome.id)
            .filter(CoAttainment.attainment_run_id == latest_run.id)
            .order_by(CourseOutcome.co_code)
            .all()
        )
        for ca, co in co_q:
            final_val = float(ca.final_pct) if ca.final_pct is not None else None
            co_rows.append({
                "co_code": co.co_code,
                "eligible_students": ca.eligible_students,
                "students_meeting_target": ca.students_meeting_target,
                "internal_pct": float(ca.internal_pct) if ca.internal_pct is not None else None,
                "external_pct": float(ca.external_pct) if ca.external_pct is not None else None,
                "direct_pct": float(ca.direct_pct) if ca.direct_pct is not None else None,
                "indirect_pct": float(ca.indirect_pct) if ca.indirect_pct is not None else None,
                "final_pct": final_val,
                "attainment_level": ca.attainment_level,
                "target_pct": float(ca.target_pct),
                "target_met": ca.target_met,
                "data_status": ca.data_status,
            })
            if final_val is not None and final_val < float(ca.target_pct):
                recommendations.append(
                    f"{co.co_code} attained {final_val}% (below target {float(ca.target_pct)}%): conduct targeted remedial lectures and formative practice assignments."
                )

        po_q = (
            db.query(PoAttainment, ProgramOutcome)
            .join(ProgramOutcome, PoAttainment.program_outcome_id == ProgramOutcome.id)
            .filter(PoAttainment.attainment_run_id == latest_run.id)
            .order_by(ProgramOutcome.id)
            .all()
        )
        for pa, po in po_q:
            po_rows.append({
                "code": po.code,
                "title": po.title,
                "attainment_pct": float(pa.attainment_pct) if pa.attainment_pct is not None else None,
                "attainment_level": pa.attainment_level,
                "target_pct": float(pa.target_pct),
                "attainment_gap": float(pa.attainment_gap) if pa.attainment_gap is not None else None,
                "data_status": pa.data_status,
            })

        pso_q = (
            db.query(PsoAttainment, ProgramSpecificOutcome)
            .join(ProgramSpecificOutcome, PsoAttainment.pso_id == ProgramSpecificOutcome.id)
            .filter(PsoAttainment.attainment_run_id == latest_run.id)
            .order_by(ProgramSpecificOutcome.id)
            .all()
        )
        for psa, pso in pso_q:
            po_rows.append({
                "code": pso.code,
                "title": pso.title,
                "attainment_pct": float(psa.attainment_pct) if psa.attainment_pct is not None else None,
                "attainment_level": psa.attainment_level,
                "target_pct": float(psa.target_pct),
                "attainment_gap": float(psa.attainment_gap) if psa.attainment_gap is not None else None,
                "data_status": psa.data_status,
            })

    if course:
        mv = (
            db.query(MappingVersion)
            .filter(MappingVersion.course_id == course.id, MappingVersion.is_active_approved.is_(True))
            .order_by(MappingVersion.version_number.desc())
            .first()
        ) or (
            db.query(MappingVersion)
            .filter(MappingVersion.course_id == course.id)
            .order_by(MappingVersion.version_number.desc())
            .first()
        )
        if mv:
            cos = db.query(CourseOutcome).filter(CourseOutcome.course_id == course.id).order_by(CourseOutcome.co_code).all()
            pos = {p.id: p.code for p in db.query(ProgramOutcome).filter(ProgramOutcome.is_active.is_(True)).all()}
            psos = {s.id: s.code for s in db.query(ProgramSpecificOutcome).filter(ProgramSpecificOutcome.is_active.is_(True)).all()}
            po_cells = db.query(CoPoMapping).filter(CoPoMapping.mapping_version_id == mv.id).all()
            pso_cells = db.query(CoPsoMapping).filter(CoPsoMapping.mapping_version_id == mv.id).all()
            for co in cos:
                row_d = {"co_code": co.co_code}
                for cell in po_cells:
                    if cell.course_outcome_id == co.id and cell.program_outcome_id in pos:
                        row_d[pos[cell.program_outcome_id]] = cell.strength
                for cell in pso_cells:
                    if cell.course_outcome_id == co.id and cell.pso_id in psos:
                        row_d[psos[cell.pso_id]] = cell.strength
                mapping_rows.append(row_d)

    if not recommendations:
        recommendations.append("All evaluated outcomes currently meet or exceed configured institutional targets; maintain continuous formative monitoring.")

    total_students = (
        db.query(Enrollment).filter(Enrollment.course_id == course.id).count()
        if course
        else db.query(Student).filter(Student.enrollment_status == "active").count()
    )
    co_vals = [r["final_pct"] for r in co_rows if r["final_pct"] is not None]
    po_vals = [r["attainment_pct"] for r in po_rows if r["attainment_pct"] is not None]

    report_num = f"RPT-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    faculty_name = current_user.profile.full_name if current_user.profile else current_user.email

    return {
        "report_number": report_num,
        "institution_name": inst_name,
        "title": req.title or f"{req.report_type} — {course.code if course else (dept.name if dept else 'Institutional')}",
        "report_type": req.report_type,
        "department_id": dept.id if dept else None,
        "department_name": dept.name if dept else "All Departments",
        "course_id": course.id if course else None,
        "course_label": f"{course.code} — {course.title}" if course else "Department / Consolidated",
        "academic_year_id": yr.id if yr else None,
        "academic_year": yr.label if yr else "2026-27",
        "faculty_name": faculty_name,
        "approval_status": "Approved" if (latest_run and latest_run.mapping_version_id) else "Draft / Direct",
        "policy_summary": (
            f"Score Threshold {float(policy.co_score_threshold_pct)}%, "
            f"L3>={float(policy.level3_pct)}%, L2>={float(policy.level2_pct)}%, "
            f"Direct/Indirect {float(policy.direct_weight_pct)}/{float(policy.indirect_weight_pct)}"
            if policy
            else "Default Policy"
        ),
        "generated_at": now_str,
        "attainment_run_id": latest_run.id if latest_run else None,
        "student_stats": {
            "total_students": total_students,
            "avg_co_attainment": f"{round(sum(co_vals) / len(co_vals), 2)}%" if co_vals else "N/A",
            "avg_po_attainment": f"{round(sum(po_vals) / len(po_vals), 2)}%" if po_vals else "N/A",
        },
        "co_rows": co_rows,
        "po_rows": po_rows,
        "mapping_rows": mapping_rows,
        "recommendations": recommendations,
    }


@router.post("/reports/generate", status_code=201)
def generate_report(
    payload: ReportGenerateRequest,
    current_user: User = Depends(require_roles(["admin", "faculty", "hod"])),
    db: Session = Depends(get_db),
):
    job = ProcessingJob(
        job_type="report",
        status="processing",
        current_stage="Compiling academic metrics and generating PDF & Excel",
        total_stages=2,
        progress_pct=45,
        payload=payload.model_dump(),
        created_by=current_user.id,
    )
    db.add(job)
    db.flush()

    data = _build_report_payload(payload, current_user, db)
    pdf_bytes = generate_pdf_report_bytes(data)
    xlsx_bytes = generate_excel_report_bytes(data)

    pdf_cf = storage_service.save_bytes(
        db=db,
        content=pdf_bytes,
        original_filename=f"{data['report_number']}.pdf",
        mime_type="application/pdf",
        category="report",
        user=current_user,
        access_scope="department",
        metadata={"report_number": data["report_number"], "report_type": payload.report_type},
    )
    xlsx_cf = storage_service.save_bytes(
        db=db,
        content=xlsx_bytes,
        original_filename=f"{data['report_number']}.xlsx",
        mime_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        category="report",
        user=current_user,
        access_scope="department",
        metadata={"report_number": data["report_number"], "report_type": payload.report_type},
    )

    rpt = Report(
        report_number=data["report_number"],
        report_type=payload.report_type,
        title=data["title"],
        department_id=data["department_id"],
        course_id=data["course_id"],
        student_id=payload.student_id,
        academic_year_id=data["academic_year_id"],
        attainment_run_id=data["attainment_run_id"],
        pdf_storage_path=pdf_cf.storage_path,
        excel_storage_path=xlsx_cf.storage_path,
        storage_provider=pdf_cf.storage_provider,
        approval_status=data["approval_status"],
        metadata_json={
            "student_stats": data["student_stats"],
            "co_rows": data["co_rows"],
            "po_rows": data["po_rows"],
            "recommendations": data["recommendations"],
            "policy_summary": data["policy_summary"],
            "department_name": data["department_name"],
            "course_label": data["course_label"],
            "academic_year": data["academic_year"],
        },
        generated_by=current_user.id,
    )
    db.add(rpt)
    db.flush()

    job.status = "completed"
    job.current_stage = "Report generated and stored"
    job.progress_pct = 100
    job.result = {"report_id": rpt.id, "report_number": rpt.report_number}

    create_notification(
        db,
        title="Academic Report Generated",
        message=f"{rpt.report_type} ({rpt.report_number}) is ready to download in PDF and Excel formats.",
        category="report",
        severity="success",
        user_id=current_user.id,
        link_url="/reports",
    )
    record_audit(db, action="REPORT_GENERATED", entity_type="report", entity_id=str(rpt.id), user=current_user, details={"report_number": rpt.report_number})
    db.commit()
    db.refresh(rpt)

    return {
        "id": rpt.id,
        "report_number": rpt.report_number,
        "report_type": rpt.report_type,
        "title": rpt.title,
        "storage_provider": rpt.storage_provider,
        "approval_status": rpt.approval_status,
        "metadata": rpt.metadata_json,
        "created_at": rpt.created_at.isoformat() if rpt.created_at else None,
    }


@router.get("/reports")
def list_reports(
    report_type: Optional[str] = None,
    department_id: Optional[int] = None,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Report)
    if report_type:
        q = q.filter(Report.report_type == report_type)
    if department_id:
        q = q.filter(Report.department_id == department_id)
    rows = q.order_by(Report.created_at.desc()).limit(100).all()
    return [
        {
            "id": r.id,
            "report_number": r.report_number,
            "report_type": r.report_type,
            "title": r.title,
            "department_id": r.department_id,
            "course_id": r.course_id,
            "storage_provider": r.storage_provider,
            "approval_status": r.approval_status,
            "metadata": r.metadata_json,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in rows
    ]


@router.get("/reports/{report_id}/download")
def download_report(
    report_id: int,
    format: str = Query(default="pdf", pattern="^(pdf|excel)$"),
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rpt = db.query(Report).filter(Report.id == report_id).first()
    if not rpt:
        raise HTTPException(status_code=404, detail="Report not found.")

    if format == "excel":
        if not rpt.excel_storage_path:
            raise HTTPException(status_code=404, detail="Excel artifact missing for this report.")
        data = storage_service.read_bytes(rpt.excel_storage_path, rpt.storage_provider)
        return Response(
            content=data,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f"attachment; filename={rpt.report_number}.xlsx"},
        )

    if not rpt.pdf_storage_path:
        raise HTTPException(status_code=404, detail="PDF artifact missing for this report.")
    data = storage_service.read_bytes(rpt.pdf_storage_path, rpt.storage_provider)
    return Response(
        content=data,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename={rpt.report_number}.pdf"},
    )
