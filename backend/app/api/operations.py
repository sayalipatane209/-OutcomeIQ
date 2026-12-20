import os
from typing import Optional
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import Response
from sqlalchemy import func
from sqlalchemy.orm import Session
from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import get_current_user, require_roles
from app.models.models import (
    AcademicYear,
    Assessment,
    AttainmentRun,
    AuditLog,
    CloudFile,
    CoAttainment,
    CoPoMapping,
    Course,
    CourseOutcome,
    Department,
    ImprovementAction,
    InstitutionSetting,
    MappingVersion,
    MlPrediction,
    Notification,
    PoAttainment,
    ProcessingJob,
    ProgramOutcome,
    Report,
    Semester,
    Student,
    StudentMark,
    User,
)
from app.schemas.schemas import ImprovementActionCreate, ImprovementActionUpdate, SettingsUpdateRequest
from app.services.audit_service import record_audit
from app.services.r_client import r_client
from app.services.storage_service import storage_service

router = APIRouter(tags=["Dashboard, Insights, Storage, Jobs & Operations"])
settings = get_settings()


@router.get("/health")
def health_check(db: Session = Depends(get_db)):
    db_ok = True
    try:
        db.execute(func.now())
    except Exception:
        db_ok = False

    r_status = {"status": "unreachable"}
    try:
        r_status = r_client.health()
    except Exception as exc:
        r_status = {"status": "unreachable", "error": str(exc)}

    storage_status = storage_service.get_status()
    return {
        "status": "healthy" if (db_ok and r_status.get("status") == "healthy") else "degraded",
        "backend": "ok",
        "database": "connected" if db_ok else "error",
        "r_engine": r_status,
        "storage": storage_status,
    }


@router.get("/dashboard")
def get_dashboard(
    academic_year_id: Optional[int] = None,
    semester_id: Optional[int] = None,
    department_id: Optional[int] = None,
    course_id: Optional[int] = None,
    assessment_type: Optional[str] = None,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q_students = db.query(Student).filter(Student.enrollment_status == "active")
    if department_id:
        q_students = q_students.filter(Student.department_id == department_id)
    if academic_year_id:
        q_students = q_students.filter(Student.academic_year_id == academic_year_id)
    total_students = q_students.count()

    total_faculty = db.query(User).filter(User.role == "faculty", User.is_active.is_(True)).count()
    total_departments = db.query(Department).count()

    q_courses = db.query(Course)
    if department_id:
        q_courses = q_courses.filter(Course.department_id == department_id)
    if academic_year_id:
        q_courses = q_courses.filter(Course.academic_year_id == academic_year_id)
    if semester_id:
        q_courses = q_courses.filter(Course.semester_id == semester_id)
    if course_id:
        q_courses = q_courses.filter(Course.id == course_id)
    filtered_courses = q_courses.all()
    filtered_course_ids = [c.id for c in filtered_courses]
    total_courses = len(filtered_courses)

    # Latest CO attainment across filtered courses
    co_chart = []
    co_finals = []
    co_met_count = 0
    co_total_count = 0
    for c in filtered_courses:
        run = (
            db.query(AttainmentRun)
            .filter(AttainmentRun.course_id == c.id)
            .order_by(AttainmentRun.executed_at.desc(), AttainmentRun.id.desc())
            .first()
        )
        if not run:
            continue
        rows = (
            db.query(CoAttainment, CourseOutcome)
            .join(CourseOutcome, CoAttainment.course_outcome_id == CourseOutcome.id)
            .filter(CoAttainment.attainment_run_id == run.id)
            .order_by(CourseOutcome.co_code)
            .all()
        )
        for ca, co in rows:
            val = float(ca.final_pct) if ca.final_pct is not None else None
            if val is not None:
                co_finals.append(val)
                co_total_count += 1
                if ca.target_met:
                    co_met_count += 1
                co_chart.append({
                    "label": f"{c.code} {co.co_code}" if len(filtered_courses) > 1 else co.co_code,
                    "co_code": co.co_code,
                    "course_code": c.code,
                    "actual": val,
                    "target": float(ca.target_pct),
                    "level": ca.attainment_level,
                })

    avg_co_attainment = round(sum(co_finals) / len(co_finals), 2) if co_finals else None
    target_achievement_pct = round((co_met_count / co_total_count) * 100, 1) if co_total_count > 0 else None

    # Aggregate PO attainment from latest runs of filtered courses
    po_map = {}
    for c in filtered_courses:
        run = (
            db.query(AttainmentRun)
            .filter(AttainmentRun.course_id == c.id)
            .order_by(AttainmentRun.executed_at.desc(), AttainmentRun.id.desc())
            .first()
        )
        if not run:
            continue
        p_rows = (
            db.query(PoAttainment, ProgramOutcome)
            .join(ProgramOutcome, PoAttainment.program_outcome_id == ProgramOutcome.id)
            .filter(PoAttainment.attainment_run_id == run.id)
            .order_by(ProgramOutcome.id)
            .all()
        )
        for pa, po in p_rows:
            if pa.attainment_pct is not None:
                po_map.setdefault(po.code, {"code": po.code, "title": po.title, "vals": [], "target": float(pa.target_pct)})
                po_map[po.code]["vals"].append(float(pa.attainment_pct))

    po_chart = []
    for i in range(1, 13):
        code = f"PO{i}"
        entry = po_map.get(code)
        avg_v = round(sum(entry["vals"]) / len(entry["vals"]), 2) if entry and entry["vals"] else 0.0
        po_chart.append({
            "code": code,
            "title": entry["title"] if entry else code,
            "attainment": avg_v,
            "target": entry["target"] if entry else 60.0,
        })
    nonzero_po = [p["attainment"] for p in po_chart if p["attainment"] > 0]
    avg_po_attainment = round(sum(nonzero_po) / len(nonzero_po), 2) if nonzero_po else None

    # Semester trends from actual courses grouped by semester number
    sem_buckets = {}
    for c in db.query(Course).all():
        if department_id and c.department_id != department_id:
            continue
        run = (
            db.query(AttainmentRun)
            .filter(AttainmentRun.course_id == c.id)
            .order_by(AttainmentRun.executed_at.desc(), AttainmentRun.id.desc())
            .first()
        )
        if not run:
            continue
        sem = db.query(Semester).filter(Semester.id == c.semester_id).first()
        sem_lbl = sem.name if sem else f"Sem {c.semester_id}"
        co_vals = [float(x.final_pct) for x in db.query(CoAttainment).filter(CoAttainment.attainment_run_id == run.id).all() if x.final_pct is not None]
        po_vals = [float(x.attainment_pct) for x in db.query(PoAttainment).filter(PoAttainment.attainment_run_id == run.id).all() if x.attainment_pct is not None]
        sem_buckets.setdefault(sem_lbl, {"co": [], "po": []})
        sem_buckets[sem_lbl]["co"].extend(co_vals)
        sem_buckets[sem_lbl]["po"].extend(po_vals)

    semester_trends = [
        {
            "semester": k,
            "avg_co": round(sum(v["co"]) / len(v["co"]), 2) if v["co"] else 0.0,
            "avg_po": round(sum(v["po"]) / len(v["po"]), 2) if v["po"] else 0.0,
        }
        for k, v in sorted(sem_buckets.items())
    ]

    # Student performance distribution across filtered courses & assessment_type
    q_assess = db.query(Assessment)
    if filtered_course_ids:
        q_assess = q_assess.filter(Assessment.course_id.in_(filtered_course_ids))
    if assessment_type:
        q_assess = q_assess.filter(Assessment.assessment_type == assessment_type)
    assess_list = q_assess.all()
    assess_ids = [a.id for a in assess_list]

    dist_buckets = {"0-40%": 0, "40-60%": 0, "60-75%": 0, "75-100%": 0}
    if assess_ids:
        marks_q = db.query(StudentMark.student_id, func.sum(StudentMark.marks_obtained), Assessment.max_marks).join(
            Assessment, StudentMark.assessment_id == Assessment.id
        ).filter(
            StudentMark.assessment_id.in_(assess_ids),
            StudentMark.is_absent.is_(False),
            StudentMark.marks_obtained.isnot(None),
        ).group_by(StudentMark.student_id, Assessment.id, Assessment.max_marks).all()

        for _, tot_obt, max_m in marks_q:
            if max_m and float(max_m) > 0:
                pct = (float(tot_obt) / float(max_m)) * 100.0
                if pct < 40:
                    dist_buckets["0-40%"] += 1
                elif pct < 60:
                    dist_buckets["40-60%"] += 1
                elif pct < 75:
                    dist_buckets["60-75%"] += 1
                else:
                    dist_buckets["75-100%"] += 1

    performance_distribution = [{"band": k, "students": v} for k, v in dist_buckets.items()]

    # Mapping heatmap for primary filtered course (or first course with mapping)
    heatmap_rows = []
    target_course = filtered_courses[0] if filtered_courses else None
    if target_course:
        mv = (
            db.query(MappingVersion)
            .filter(MappingVersion.course_id == target_course.id)
            .order_by(MappingVersion.is_active_approved.desc(), MappingVersion.version_number.desc())
            .first()
        )
        if mv:
            cos = db.query(CourseOutcome).filter(CourseOutcome.course_id == target_course.id).order_by(CourseOutcome.co_code).all()
            pos_all = {p.id: p.code for p in db.query(ProgramOutcome).filter(ProgramOutcome.is_active.is_(True)).all()}
            cells = db.query(CoPoMapping).filter(CoPoMapping.mapping_version_id == mv.id).all()
            cell_lookup = {(c.course_outcome_id, pos_all.get(c.program_outcome_id)): c.strength for c in cells}
            for co in cos:
                r = {"co_code": co.co_code}
                for i in range(1, 13):
                    r[f"PO{i}"] = cell_lookup.get((co.id, f"PO{i}"), 0)
                heatmap_rows.append(r)

    # Department performance comparison
    dept_comp = []
    for dept in db.query(Department).order_by(Department.id).all():
        d_courses = [c.id for c in db.query(Course).filter(Course.department_id == dept.id).all()]
        d_vals = []
        for cid in d_courses:
            run = db.query(AttainmentRun).filter(AttainmentRun.course_id == cid).order_by(AttainmentRun.executed_at.desc()).first()
            if run:
                for ca in db.query(CoAttainment).filter(CoAttainment.attainment_run_id == run.id).all():
                    if ca.final_pct is not None:
                        d_vals.append(float(ca.final_pct))
        dept_comp.append({
            "department": dept.code,
            "name": dept.name,
            "avg_attainment": round(sum(d_vals) / len(d_vals), 2) if d_vals else 0.0,
            "course_count": len(d_courses),
        })

    total_reports = db.query(Report).count()
    pending_approvals = db.query(MappingVersion).filter(MappingVersion.status == "submitted").count()
    support_students = db.query(MlPrediction).filter(MlPrediction.risk_level == "high").count()

    recent_audit = db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(8).all()
    recent_activity = [
        {
            "id": a.id,
            "action": a.action,
            "entity_type": a.entity_type,
            "user_email": a.user_email,
            "created_at": a.created_at.isoformat() if a.created_at else None,
        }
        for a in recent_audit
    ]

    insights = _compute_insights(db, department_id=department_id, course_id=course_id)[:4]

    return {
        "kpis": {
            "total_students": total_students,
            "total_faculty": total_faculty,
            "total_courses": total_courses,
            "total_departments": total_departments,
            "avg_co_attainment": avg_co_attainment,
            "avg_po_attainment": avg_po_attainment,
            "target_achievement_pct": target_achievement_pct,
            "total_reports": total_reports,
            "pending_mapping_approvals": pending_approvals,
            "students_needing_support": support_students,
        },
        "co_chart": co_chart[:18],
        "po_chart": po_chart,
        "semester_trends": semester_trends,
        "performance_distribution": performance_distribution,
        "mapping_heatmap": heatmap_rows,
        "mapping_course_code": target_course.code if target_course else None,
        "department_comparison": dept_comp,
        "recent_activity": recent_activity,
        "insights": insights,
    }


def _compute_insights(db: Session, department_id: Optional[int] = None, course_id: Optional[int] = None):
    insights = []
    q_courses = db.query(Course)
    if department_id:
        q_courses = q_courses.filter(Course.department_id == department_id)
    if course_id:
        q_courses = q_courses.filter(Course.id == course_id)

    for c in q_courses.all():
        run = db.query(AttainmentRun).filter(AttainmentRun.course_id == c.id).order_by(AttainmentRun.executed_at.desc()).first()
        if not run:
            continue
        rows = (
            db.query(CoAttainment, CourseOutcome)
            .join(CourseOutcome, CoAttainment.course_outcome_id == CourseOutcome.id)
            .filter(CoAttainment.attainment_run_id == run.id)
            .order_by(CourseOutcome.co_code)
            .all()
        )
        for ca, co in rows:
            if ca.final_pct is not None and float(ca.final_pct) < float(ca.target_pct):
                insights.append({
                    "severity": "warning",
                    "category": "Below Target CO",
                    "title": f"{c.code} {co.co_code} is below attainment target",
                    "summary": f"{co.co_code} achieved {float(ca.final_pct)}% against target {float(ca.target_pct)}% ({ca.students_meeting_target}/{ca.eligible_students} eligible students met threshold).",
                    "supporting_data": {"course": c.code, "co_code": co.co_code, "final_pct": float(ca.final_pct), "target_pct": float(ca.target_pct)},
                    "recommendation": "Conduct remedial tutorial lectures and add targeted practice assignments for this outcome.",
                })

        # Practical vs theory comparison
        prac_vals = [float(ca.final_pct) for ca, co in rows if ca.final_pct is not None and co.blooms_level in ("Apply", "Create")]
        theory_vals = [float(ca.final_pct) for ca, co in rows if ca.final_pct is not None and co.blooms_level in ("Remember", "Understand")]
        if prac_vals and theory_vals:
            p_avg = round(sum(prac_vals) / len(prac_vals), 2)
            t_avg = round(sum(theory_vals) / len(theory_vals), 2)
            if p_avg - t_avg >= 6:
                insights.append({
                    "severity": "info",
                    "category": "Pedagogical Pattern",
                    "title": f"{c.code}: Applied outcomes outperform conceptual outcomes",
                    "summary": f"Apply/Create COs average {p_avg}% vs Remember/Understand COs at {t_avg}%.",
                    "supporting_data": {"course": c.code, "applied_avg_pct": p_avg, "conceptual_avg_pct": t_avg},
                    "recommendation": "Reinforce foundational concept checks through short formative quizzes.",
                })

    high_risk_cnt = db.query(MlPrediction).filter(MlPrediction.risk_level == "high").count()
    if high_risk_cnt > 0:
        insights.append({
            "severity": "warning",
            "category": "ML Risk Alert",
            "title": f"{high_risk_cnt} predictive assessments indicate High Academic Support Risk",
            "summary": "Trained R ML classifier flagged student profiles projected below Level 2 attainment based on prior tests and assignment completion.",
            "supporting_data": {"high_risk_predictions": high_risk_cnt},
            "recommendation": "Assign faculty mentoring and early intervention worksheets prior to end-semester examinations.",
        })

    if not insights:
        insights.append({
            "severity": "success",
            "category": "Outcome Health",
            "title": "Evaluated Course Outcomes currently meet configured targets",
            "summary": "Calculated CO attainment records across selected filters satisfy target thresholds.",
            "supporting_data": {},
            "recommendation": "Continue regular formative assessment tracking.",
        })

    return insights


@router.get("/insights")
def get_academic_insights(
    department_id: Optional[int] = None,
    course_id: Optional[int] = None,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return {"insights": _compute_insights(db, department_id=department_id, course_id=course_id)}


# --- Cloud Storage & Local Fallback ---

@router.get("/storage/status")
def get_storage_status(_: User = Depends(get_current_user)):
    return storage_service.get_status()


@router.get("/storage/files")
def list_storage_files(
    category: Optional[str] = None,
    search: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(CloudFile)
    if current_user.role == "faculty":
        q = q.filter((CloudFile.uploaded_by == current_user.id) | (CloudFile.access_scope == "department"))
    if category:
        q = q.filter(CloudFile.category == category)
    if search:
        q = q.filter(CloudFile.original_filename.ilike(f"%{search.strip()}%"))
    files = q.order_by(CloudFile.created_at.desc()).limit(100).all()
    return [
        {
            "id": f.id,
            "bucket_name": f.bucket_name,
            "category": f.category,
            "filename": f.filename,
            "original_filename": f.original_filename,
            "mime_type": f.mime_type,
            "file_size": f.file_size,
            "storage_provider": f.storage_provider,
            "access_scope": f.access_scope,
            "signed_url": storage_service.get_signed_url(f),
            "created_at": f.created_at.isoformat() if f.created_at else None,
        }
        for f in files
    ]


@router.post("/storage/upload", status_code=201)
async def upload_storage_file(
    category: str = Form(default="excel_dataset"),
    access_scope: str = Form(default="private"),
    file: UploadFile = File(...),
    current_user: User = Depends(require_roles(["admin", "faculty", "hod"])),
    db: Session = Depends(get_db),
):
    content = await file.read()
    if len(content) > 20 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="File exceeds 20MB limit.")
    cf = storage_service.save_bytes(
        db=db,
        content=content,
        original_filename=file.filename or "file.bin",
        mime_type=file.content_type or "application/octet-stream",
        category=category,
        user=current_user,
        access_scope=access_scope,
    )
    record_audit(db, action="STORAGE_FILE_UPLOADED", entity_type="cloud_file", entity_id=str(cf.id), user=current_user, details={"filename": cf.original_filename})
    db.commit()
    return {
        "id": cf.id,
        "original_filename": cf.original_filename,
        "storage_provider": cf.storage_provider,
        "file_size": cf.file_size,
        "signed_url": storage_service.get_signed_url(cf),
    }


@router.get("/storage/files/{file_id}/download")
def download_storage_file(
    file_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cf = db.query(CloudFile).filter(CloudFile.id == file_id).first()
    if not cf:
        raise HTTPException(status_code=404, detail="File not found.")
    if current_user.role == "faculty" and cf.access_scope == "private" and cf.uploaded_by != current_user.id:
        raise HTTPException(status_code=403, detail="Unauthorized to access private file.")
    data = storage_service.read_bytes(cf.storage_path, cf.storage_provider)
    return Response(
        content=data,
        media_type=cf.mime_type,
        headers={"Content-Disposition": f"attachment; filename={cf.original_filename}"},
    )


@router.delete("/storage/files/{file_id}")
def delete_storage_file(
    file_id: int,
    current_user: User = Depends(require_roles(["admin", "faculty"])),
    db: Session = Depends(get_db),
):
    cf = db.query(CloudFile).filter(CloudFile.id == file_id).first()
    if not cf:
        raise HTTPException(status_code=404, detail="File not found.")
    if current_user.role != "admin" and cf.uploaded_by != current_user.id:
        raise HTTPException(status_code=403, detail="Only admins or file owners can delete files.")
    storage_service.delete_file(db, cf)
    record_audit(db, action="STORAGE_FILE_DELETED", entity_type="cloud_file", entity_id=str(file_id), user=current_user)
    db.commit()
    return {"message": "File deleted."}


# --- Processing Jobs, Notifications, Continuous Improvement, Audit, Settings ---

@router.get("/jobs")
def list_jobs(_: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return db.query(ProcessingJob).order_by(ProcessingJob.created_at.desc()).limit(30).all()


@router.get("/jobs/{job_id}")
def get_job(job_id: int, _: User = Depends(get_current_user), db: Session = Depends(get_db)):
    job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")
    return job


@router.get("/notifications")
def list_notifications(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = (
        db.query(Notification)
        .filter((Notification.user_id == current_user.id) | (Notification.role_target == current_user.role) | ((Notification.user_id.is_(None)) & (Notification.role_target.is_(None))))
        .order_by(Notification.created_at.desc())
        .limit(30)
        .all()
    )
    unread = sum(1 for r in rows if not r.is_read)
    return {"unread_count": unread, "items": rows}


@router.patch("/notifications/{notif_id}/read")
def mark_notification_read(notif_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    n = db.query(Notification).filter(Notification.id == notif_id).first()
    if not n:
        raise HTTPException(status_code=404, detail="Notification not found.")
    n.is_read = True
    db.commit()
    return {"id": n.id, "is_read": True}


@router.post("/notifications/read-all")
def mark_all_notifications_read(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    db.query(Notification).filter(
        (Notification.user_id == current_user.id) | (Notification.role_target == current_user.role)
    ).update({Notification.is_read: True})
    db.commit()
    return {"message": "All notifications marked as read."}


@router.get("/improvements")
def list_improvement_actions(course_id: Optional[int] = None, _: User = Depends(get_current_user), db: Session = Depends(get_db)):
    q = db.query(ImprovementAction)
    if course_id:
        q = q.filter(ImprovementAction.course_id == course_id)
    return q.order_by(ImprovementAction.created_at.desc()).all()


@router.post("/improvements", status_code=201)
def create_improvement_action(
    payload: ImprovementActionCreate,
    current_user: User = Depends(require_roles(["admin", "faculty", "hod"])),
    db: Session = Depends(get_db),
):
    act = ImprovementAction(
        **payload.model_dump(),
        responsible_faculty_id=current_user.id,
        created_by=current_user.id,
    )
    db.add(act)
    record_audit(db, action="IMPROVEMENT_ACTION_CREATED", entity_type="improvement_action", user=current_user, details={"outcome_code": payload.outcome_code})
    db.commit()
    db.refresh(act)
    return act


@router.patch("/improvements/{action_id}")
def update_improvement_action(
    action_id: int,
    payload: ImprovementActionUpdate,
    current_user: User = Depends(require_roles(["admin", "faculty", "hod"])),
    db: Session = Depends(get_db),
):
    act = db.query(ImprovementAction).filter(ImprovementAction.id == action_id).first()
    if not act:
        raise HTTPException(status_code=404, detail="Improvement action not found.")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(act, k, v)
    record_audit(db, action="IMPROVEMENT_ACTION_UPDATED", entity_type="improvement_action", entity_id=str(action_id), user=current_user)
    db.commit()
    db.refresh(act)
    return act


@router.get("/audit-logs")
def list_audit_logs(
    limit: int = 50,
    _: User = Depends(require_roles(["admin", "hod"])),
    db: Session = Depends(get_db),
):
    return db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit).all()


@router.get("/settings")
def get_settings_endpoint(_: User = Depends(get_current_user), db: Session = Depends(get_db)):
    inst = db.query(InstitutionSetting).first()
    return {
        "institution": inst,
        "storage": storage_service.get_status(),
        "environment": settings.APP_ENV,
        "demo_accounts_enabled": settings.demo_accounts_allowed,
    }


@router.patch("/settings")
def update_settings_endpoint(
    payload: SettingsUpdateRequest,
    admin_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    inst = db.query(InstitutionSetting).first()
    if not inst:
        inst = InstitutionSetting()
        db.add(inst)
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(inst, k, v)
    record_audit(db, action="SETTINGS_UPDATED", entity_type="institution_settings", user=admin_user)
    db.commit()
    db.refresh(inst)
    return inst
