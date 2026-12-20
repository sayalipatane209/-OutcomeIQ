from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.security import get_current_user, require_roles
from app.models.models import (
    Assessment,
    AssessmentQuestion,
    AttainmentPolicy,
    AttainmentRun,
    CoAttainment,
    CoPoMapping,
    CoPsoMapping,
    Course,
    CourseOutcome,
    MappingVersion,
    PoAttainment,
    ProgramOutcome,
    ProgramSpecificOutcome,
    PsoAttainment,
    QuestionCoMapping,
    StudentMark,
    Survey,
    SurveyResponse,
    User,
)
from app.schemas.schemas import AttainmentCalculateRequest, PolicyCreateOrUpdate
from app.services.audit_service import create_notification, record_audit
from app.services.r_client import r_client

router = APIRouter(tags=["Attainment Engine (R-Powered)"])


@router.get("/policies")
def list_policies(_: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return db.query(AttainmentPolicy).order_by(AttainmentPolicy.id.desc()).all()


@router.post("/policies", status_code=201)
def create_policy(
    payload: PolicyCreateOrUpdate,
    admin_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    db.query(AttainmentPolicy).update({AttainmentPolicy.is_active: False})
    latest_ver = db.query(AttainmentPolicy).count() + 1
    pol = AttainmentPolicy(**payload.model_dump(), version=latest_ver, is_active=True)
    db.add(pol)
    record_audit(db, action="POLICY_CREATED", entity_type="attainment_policy", user=admin_user, details=payload.model_dump())
    db.commit()
    db.refresh(pol)
    return pol


@router.patch("/policies/{policy_id}")
def update_policy(
    policy_id: int,
    payload: PolicyCreateOrUpdate,
    admin_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    pol = db.query(AttainmentPolicy).filter(AttainmentPolicy.id == policy_id).first()
    if not pol:
        raise HTTPException(status_code=404, detail="Attainment policy not found.")
    for k, v in payload.model_dump().items():
        setattr(pol, k, v)
    record_audit(db, action="POLICY_UPDATED", entity_type="attainment_policy", entity_id=str(policy_id), user=admin_user)
    db.commit()
    db.refresh(pol)
    return pol


def _policy_dict(pol: AttainmentPolicy) -> dict:
    return {
        "co_score_threshold_pct": float(pol.co_score_threshold_pct),
        "level3_pct": float(pol.level3_pct),
        "level2_pct": float(pol.level2_pct),
        "level1_pct": float(pol.level1_pct),
        "internal_weight_pct": float(pol.internal_weight_pct),
        "external_weight_pct": float(pol.external_weight_pct),
        "direct_weight_pct": float(pol.direct_weight_pct),
        "indirect_weight_pct": float(pol.indirect_weight_pct),
        "missing_indirect_policy": pol.missing_indirect_policy,
        "dept_aggregation_mode": pol.dept_aggregation_mode,
    }


@router.post("/attainment/calculate")
def calculate_attainment(
    payload: AttainmentCalculateRequest,
    current_user: User = Depends(require_roles(["admin", "faculty", "hod"])),
    db: Session = Depends(get_db),
):
    course = db.query(Course).filter(Course.id == payload.course_id).first()
    if not course:
        raise HTTPException(status_code=404, detail="Course not found.")

    policy = (
        db.query(AttainmentPolicy).filter(AttainmentPolicy.id == payload.policy_id).first()
        if payload.policy_id
        else db.query(AttainmentPolicy).filter(AttainmentPolicy.is_active.is_(True)).first()
    )
    if not policy:
        raise HTTPException(status_code=400, detail="No active attainment policy found.")

    academic_year_id = payload.academic_year_id or course.academic_year_id
    cos = (
        db.query(CourseOutcome)
        .filter(CourseOutcome.course_id == course.id)
        .order_by(CourseOutcome.co_code)
        .all()
    )
    if not cos:
        raise HTTPException(status_code=400, detail="No Course Outcomes defined for this course.")

    assessments = db.query(Assessment).filter(Assessment.course_id == course.id).all()
    assess_ids = [a.id for a in assessments]
    questions = db.query(AssessmentQuestion).filter(AssessmentQuestion.assessment_id.in_(assess_ids)).all() if assess_ids else []
    q_ids = [q.id for q in questions]
    q_maps = db.query(QuestionCoMapping).filter(QuestionCoMapping.question_id.in_(q_ids)).all() if q_ids else []
    marks = db.query(StudentMark).filter(StudentMark.assessment_id.in_(assess_ids)).all() if assess_ids else []

    surveys = db.query(Survey).filter(Survey.course_id == course.id).all()
    survey_ids = [s.id for s in surveys]
    survey_resps = db.query(SurveyResponse).filter(SurveyResponse.survey_id.in_(survey_ids)).all() if survey_ids else []

    q_lookup = {q.id: q for q in questions}
    r_co_payload = {
        "course_outcomes": [
            {"id": c.id, "co_code": c.co_code, "attainment_target": float(c.attainment_target)}
            for c in cos
        ],
        "assessments": [
            {
                "id": a.id,
                "title": a.title,
                "assessment_type": a.assessment_type,
                "max_marks": float(a.max_marks),
                "weight_percentage": float(a.weight_percentage),
                "absent_policy": a.absent_policy,
            }
            for a in assessments
        ],
        "question_mappings": [
            {
                "question_id": m.question_id,
                "assessment_id": q_lookup[m.question_id].assessment_id,
                "course_outcome_id": m.course_outcome_id,
                "max_marks": float(q_lookup[m.question_id].max_marks),
                "allocation_weight": float(m.allocation_weight),
            }
            for m in q_maps
            if m.question_id in q_lookup
        ],
        "student_marks": [
            {
                "student_id": sm.student_id,
                "assessment_id": sm.assessment_id,
                "question_id": sm.question_id,
                "marks_obtained": float(sm.marks_obtained) if sm.marks_obtained is not None else None,
                "is_absent": bool(sm.is_absent),
            }
            for sm in marks
        ],
        "surveys": [
            {
                "course_outcome_id": sr.course_outcome_id,
                "normalized_pct": float(sr.normalized_pct),
            }
            for sr in survey_resps
        ],
        "policy": _policy_dict(policy),
    }

    r_co_res = r_client.calculate_co_attainment(r_co_payload)

    # Only approved mappings may be used for official PO/PSO attainment calculations
    approved_mv = (
        db.query(MappingVersion)
        .filter(MappingVersion.course_id == course.id, MappingVersion.is_active_approved.is_(True))
        .order_by(MappingVersion.version_number.desc())
        .first()
    )

    warnings = list(r_co_res.get("warnings") or [])
    if not approved_mv:
        warnings.append("No HOD-approved CO-PO mapping found; PO & PSO attainment skipped until mapping is approved.")

    run = AttainmentRun(
        course_id=course.id,
        department_id=course.department_id,
        academic_year_id=academic_year_id,
        policy_id=policy.id,
        mapping_version_id=approved_mv.id if approved_mv else None,
        formula_version=r_co_res.get("formula_version", "R-OBE-1.0"),
        run_scope="course",
        status="completed",
        warnings=warnings,
        executed_by=current_user.id,
    )
    db.add(run)
    db.flush()

    saved_co_rows = []
    for item in r_co_res.get("co_attainments", []):
        row = CoAttainment(
            attainment_run_id=run.id,
            course_id=course.id,
            course_outcome_id=int(item["course_outcome_id"]),
            eligible_students=int(item["eligible_students"]),
            students_meeting_target=int(item["students_meeting_target"]),
            internal_pct=item.get("internal_pct"),
            external_pct=item.get("external_pct"),
            direct_pct=item.get("direct_pct"),
            indirect_pct=item.get("indirect_pct"),
            final_pct=item.get("final_pct"),
            attainment_level=item.get("attainment_level"),
            target_pct=item.get("target_pct", 60.0),
            target_met=item.get("target_met"),
            calculation_breakdown=item.get("calculation_breakdown", {}),
            data_status=item.get("data_status", "insufficient_data"),
        )
        db.add(row)
        saved_co_rows.append(item)
        if item.get("target_met") is False:
            create_notification(
                db,
                title=f"Low Attainment Alert: {course.code} {item['co_code']}",
                message=f"{item['co_code']} attainment ({item.get('final_pct')}%) is below target ({item.get('target_pct')}%).",
                category="attainment",
                severity="warning",
                user_id=current_user.id,
                link_url="/attainment",
            )

    po_out = None
    pso_out = None
    if approved_mv:
        co_att_df = [
            {
                "course_id": course.id,
                "course_outcome_id": int(item["course_outcome_id"]),
                "co_code": item["co_code"],
                "final_pct": item.get("final_pct"),
                "course_credits": course.credits,
            }
            for item in saved_co_rows
        ]
        pos = db.query(ProgramOutcome).filter(ProgramOutcome.is_active.is_(True)).order_by(ProgramOutcome.id).all()
        psos = db.query(ProgramSpecificOutcome).filter(ProgramSpecificOutcome.is_active.is_(True)).order_by(ProgramSpecificOutcome.id).all()
        co_po_cells = db.query(CoPoMapping).filter(CoPoMapping.mapping_version_id == approved_mv.id).all()
        co_pso_cells = db.query(CoPsoMapping).filter(CoPsoMapping.mapping_version_id == approved_mv.id).all()

        po_out = r_client.calculate_po_attainment({
            "co_attainments": co_att_df,
            "mappings": [
                {
                    "course_id": course.id,
                    "course_outcome_id": m.course_outcome_id,
                    "target_id": m.program_outcome_id,
                    "strength": m.strength,
                }
                for m in co_po_cells
            ],
            "targets": [{"id": p.id, "code": p.code, "title": p.title, "target_pct": float(policy.co_score_threshold_pct)} for p in pos],
            "policy": _policy_dict(policy),
        })
        for po_item in po_out.get("outcomes", []):
            db.add(PoAttainment(
                attainment_run_id=run.id,
                department_id=course.department_id,
                course_id=course.id,
                program_outcome_id=int(po_item["target_id"]),
                attainment_pct=po_item.get("attainment_pct"),
                attainment_level=po_item.get("attainment_level"),
                target_pct=po_item.get("target_pct", 60.0),
                attainment_gap=po_item.get("attainment_gap"),
                calculation_breakdown=po_item.get("calculation_breakdown", {}),
                data_status=po_item.get("data_status", "insufficient_data"),
            ))

        pso_out = r_client.calculate_po_attainment({
            "co_attainments": co_att_df,
            "mappings": [
                {
                    "course_id": course.id,
                    "course_outcome_id": m.course_outcome_id,
                    "target_id": m.pso_id,
                    "strength": m.strength,
                }
                for m in co_pso_cells
            ],
            "targets": [{"id": s.id, "code": s.code, "title": s.title, "target_pct": float(policy.co_score_threshold_pct)} for s in psos],
            "policy": _policy_dict(policy),
        })
        for pso_item in pso_out.get("outcomes", []):
            db.add(PsoAttainment(
                attainment_run_id=run.id,
                department_id=course.department_id,
                course_id=course.id,
                pso_id=int(pso_item["target_id"]),
                attainment_pct=pso_item.get("attainment_pct"),
                attainment_level=pso_item.get("attainment_level"),
                target_pct=pso_item.get("target_pct", 60.0),
                attainment_gap=pso_item.get("attainment_gap"),
                calculation_breakdown=pso_item.get("calculation_breakdown", {}),
                data_status=pso_item.get("data_status", "insufficient_data"),
            ))

    record_audit(
        db,
        action="ATTAINMENT_CALCULATED",
        entity_type="attainment_run",
        entity_id=str(run.id),
        user=current_user,
        details={"course_id": course.id, "formula_version": run.formula_version},
    )
    db.commit()

    return {
        "attainment_run_id": run.id,
        "course_id": course.id,
        "formula_version": run.formula_version,
        "policy_id": policy.id,
        "mapping_version_id": approved_mv.id if approved_mv else None,
        "warnings": warnings,
        "co_attainments": saved_co_rows,
        "po_attainment": po_out,
        "pso_attainment": pso_out,
    }


@router.get("/attainment/co/{course_id}")
def get_course_co_attainment(course_id: int, _: User = Depends(get_current_user), db: Session = Depends(get_db)):
    latest_run = (
        db.query(AttainmentRun)
        .filter(AttainmentRun.course_id == course_id)
        .order_by(AttainmentRun.executed_at.desc(), AttainmentRun.id.desc())
        .first()
    )
    if not latest_run:
        return {"attainment_run": None, "co_attainments": []}

    rows = (
        db.query(CoAttainment, CourseOutcome)
        .join(CourseOutcome, CoAttainment.course_outcome_id == CourseOutcome.id)
        .filter(CoAttainment.attainment_run_id == latest_run.id)
        .order_by(CourseOutcome.co_code)
        .all()
    )
    return {
        "attainment_run": {
            "id": latest_run.id,
            "formula_version": latest_run.formula_version,
            "policy_id": latest_run.policy_id,
            "mapping_version_id": latest_run.mapping_version_id,
            "warnings": latest_run.warnings,
            "executed_at": latest_run.executed_at.isoformat() if latest_run.executed_at else None,
        },
        "co_attainments": [
            {
                "course_outcome_id": ca.course_outcome_id,
                "co_code": co.co_code,
                "description": co.description,
                "blooms_level": co.blooms_level,
                "eligible_students": ca.eligible_students,
                "students_meeting_target": ca.students_meeting_target,
                "internal_pct": float(ca.internal_pct) if ca.internal_pct is not None else None,
                "external_pct": float(ca.external_pct) if ca.external_pct is not None else None,
                "direct_pct": float(ca.direct_pct) if ca.direct_pct is not None else None,
                "indirect_pct": float(ca.indirect_pct) if ca.indirect_pct is not None else None,
                "final_pct": float(ca.final_pct) if ca.final_pct is not None else None,
                "attainment_level": ca.attainment_level,
                "display_value": f"{float(ca.final_pct)}%" if ca.final_pct is not None else "N/A",
                "target_pct": float(ca.target_pct),
                "target_met": ca.target_met,
                "data_status": ca.data_status,
                "calculation_breakdown": ca.calculation_breakdown,
            }
            for ca, co in rows
        ],
    }


def _aggregate_department_outcomes(department_id: int, course_id: Optional[int], target_kind: str, db: Session):
    policy = db.query(AttainmentPolicy).filter(AttainmentPolicy.is_active.is_(True)).first()
    pol_dict = _policy_dict(policy) if policy else {"level3_pct": 70, "level2_pct": 60, "level1_pct": 50, "dept_aggregation_mode": "credit_weighted", "co_score_threshold_pct": 60}

    q_courses = db.query(Course).filter(Course.department_id == department_id)
    if course_id:
        q_courses = q_courses.filter(Course.id == course_id)
    courses = q_courses.all()

    co_att_payload = []
    mappings_payload = []

    for c in courses:
        latest_run = (
            db.query(AttainmentRun)
            .filter(AttainmentRun.course_id == c.id)
            .order_by(AttainmentRun.executed_at.desc(), AttainmentRun.id.desc())
            .first()
        )
        approved_mv = (
            db.query(MappingVersion)
            .filter(MappingVersion.course_id == c.id, MappingVersion.is_active_approved.is_(True))
            .order_by(MappingVersion.version_number.desc())
            .first()
        )
        if not latest_run or not approved_mv:
            continue

        co_rows = (
            db.query(CoAttainment, CourseOutcome)
            .join(CourseOutcome, CoAttainment.course_outcome_id == CourseOutcome.id)
            .filter(CoAttainment.attainment_run_id == latest_run.id)
            .all()
        )
        for ca, co in co_rows:
            if ca.final_pct is not None:
                co_att_payload.append({
                    "course_id": c.id,
                    "course_outcome_id": co.id,
                    "co_code": co.co_code,
                    "final_pct": float(ca.final_pct),
                    "course_credits": c.credits,
                })

        if target_kind == "PO":
            for m in db.query(CoPoMapping).filter(CoPoMapping.mapping_version_id == approved_mv.id).all():
                mappings_payload.append({
                    "course_id": c.id,
                    "course_outcome_id": m.course_outcome_id,
                    "target_id": m.program_outcome_id,
                    "strength": m.strength,
                })
        else:
            for m in db.query(CoPsoMapping).filter(CoPsoMapping.mapping_version_id == approved_mv.id).all():
                mappings_payload.append({
                    "course_id": c.id,
                    "course_outcome_id": m.course_outcome_id,
                    "target_id": m.pso_id,
                    "strength": m.strength,
                })

    if target_kind == "PO":
        targets = db.query(ProgramOutcome).filter(ProgramOutcome.is_active.is_(True)).order_by(ProgramOutcome.id).all()
    else:
        targets = db.query(ProgramSpecificOutcome).filter(ProgramSpecificOutcome.is_active.is_(True)).order_by(ProgramSpecificOutcome.id).all()

    return r_client.calculate_po_attainment({
        "co_attainments": co_att_payload,
        "mappings": mappings_payload,
        "targets": [
            {"id": t.id, "code": t.code, "title": t.title, "target_pct": float(pol_dict["co_score_threshold_pct"])}
            for t in targets
        ],
        "policy": pol_dict,
    })


@router.get("/attainment/po/{department_id}")
def get_department_po_attainment(
    department_id: int,
    course_id: Optional[int] = None,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return _aggregate_department_outcomes(department_id, course_id, "PO", db)


@router.get("/attainment/pso/{department_id}")
def get_department_pso_attainment(
    department_id: int,
    course_id: Optional[int] = None,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return _aggregate_department_outcomes(department_id, course_id, "PSO", db)
