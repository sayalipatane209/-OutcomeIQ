from datetime import datetime, timezone
import io
from typing import Optional
import openpyxl
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import func
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.security import get_current_user, require_roles
from app.models.models import (
    AttainmentPolicy,
    CoPoMapping,
    CoPsoMapping,
    Course,
    CourseOutcome,
    MappingApproval,
    MappingVersion,
    ProgramOutcome,
    ProgramSpecificOutcome,
    User,
)
from app.schemas.schemas import (
    IdentifyCoRequest,
    MappingApprovalRequest,
    MappingGenerateRequest,
    MappingUpdateRequest,
)
from app.services.audit_service import create_notification, record_audit
from app.services.r_client import r_client

router = APIRouter(tags=["AI CO Identification & CO-PO Mapping"])


@router.post("/mapping/identify-co")
def identify_co(
    payload: IdentifyCoRequest,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    course = db.query(Course).filter(Course.id == payload.course_id).first()
    if not course:
        raise HTTPException(status_code=404, detail="Course not found.")

    outcomes = (
        db.query(CourseOutcome)
        .filter(CourseOutcome.course_id == payload.course_id)
        .order_by(CourseOutcome.co_code)
        .all()
    )
    if not outcomes:
        raise HTTPException(status_code=400, detail="Course has no Course Outcomes configured yet.")

    r_payload = {
        "question_text": payload.question_text,
        "syllabus_text": course.syllabus_text or "",
        "assessment_title": payload.assessment_title or "",
        "course_outcomes": [
            {
                "id": co.id,
                "co_code": co.co_code,
                "description": co.description,
                "blooms_level": co.blooms_level,
            }
            for co in outcomes
        ],
    }
    return r_client.identify_co(r_payload)


@router.post("/mapping/generate")
def generate_ai_mapping(
    payload: MappingGenerateRequest,
    current_user: User = Depends(require_roles(["admin", "faculty"])),
    db: Session = Depends(get_db),
):
    course = db.query(Course).filter(Course.id == payload.course_id).first()
    if not course:
        raise HTTPException(status_code=404, detail="Course not found.")

    outcomes = (
        db.query(CourseOutcome)
        .filter(CourseOutcome.course_id == payload.course_id)
        .order_by(CourseOutcome.co_code)
        .all()
    )
    if not outcomes:
        raise HTTPException(status_code=400, detail="Course has no Course Outcomes to map.")

    pos = db.query(ProgramOutcome).filter(ProgramOutcome.is_active.is_(True)).order_by(ProgramOutcome.id).all()
    psos = db.query(ProgramSpecificOutcome).filter(ProgramSpecificOutcome.is_active.is_(True)).order_by(ProgramSpecificOutcome.id).all()

    policy = db.query(AttainmentPolicy).filter(AttainmentPolicy.is_active.is_(True)).first()
    t1 = payload.threshold_1 if payload.threshold_1 is not None else (float(policy.mapping_threshold_1) if policy else 0.12)
    t2 = payload.threshold_2 if payload.threshold_2 is not None else (float(policy.mapping_threshold_2) if policy else 0.25)
    t3 = payload.threshold_3 if payload.threshold_3 is not None else (float(policy.mapping_threshold_3) if policy else 0.42)

    r_res = r_client.recommend_mapping({
        "course_outcomes": [
            {"id": co.id, "co_code": co.co_code, "description": co.description, "blooms_level": co.blooms_level}
            for co in outcomes
        ],
        "program_outcomes": [
            {"id": p.id, "code": p.code, "title": p.title, "description": p.description}
            for p in pos
        ],
        "program_specific_outcomes": [
            {"id": s.id, "code": s.code, "title": s.title, "description": s.description}
            for s in psos
        ],
        "thresholds": {"t1": t1, "t2": t2, "t3": t3},
    })

    academic_year_id = payload.academic_year_id or course.academic_year_id
    latest_ver_num = (
        db.query(func.max(MappingVersion.version_number))
        .filter(MappingVersion.course_id == course.id, MappingVersion.academic_year_id == academic_year_id)
        .scalar()
        or 0
    )

    mv = MappingVersion(
        course_id=course.id,
        academic_year_id=academic_year_id,
        version_number=latest_ver_num + 1,
        status="draft",
        is_active_approved=False,
        created_by=current_user.id,
    )
    db.add(mv)
    db.flush()

    for cell in r_res.get("po_mappings", []):
        db.add(CoPoMapping(
            course_id=course.id,
            course_outcome_id=int(cell["course_outcome_id"]),
            program_outcome_id=int(cell["target_id"]),
            mapping_version_id=mv.id,
            strength=int(cell["strength"]),
            ai_suggested_strength=int(cell["strength"]),
            ai_similarity_score=float(cell["similarity_score"]),
            ai_explanation=cell["explanation"],
            is_manual_override=False,
        ))

    for cell in r_res.get("pso_mappings", []):
        db.add(CoPsoMapping(
            course_id=course.id,
            course_outcome_id=int(cell["course_outcome_id"]),
            pso_id=int(cell["target_id"]),
            mapping_version_id=mv.id,
            strength=int(cell["strength"]),
            ai_suggested_strength=int(cell["strength"]),
            ai_similarity_score=float(cell["similarity_score"]),
            ai_explanation=cell["explanation"],
            is_manual_override=False,
        ))

    record_audit(
        db,
        action="AI_MAPPING_GENERATED",
        entity_type="mapping_version",
        entity_id=str(mv.id),
        user=current_user,
        details={"course_id": course.id, "version": mv.version_number},
    )
    db.commit()

    return {
        "mapping_version_id": mv.id,
        "version_number": mv.version_number,
        "status": mv.status,
        "disclaimer": r_res.get("disclaimer"),
        "thresholds": r_res.get("thresholds"),
    }


@router.get("/mapping/{course_id}")
def get_course_mapping(
    course_id: int,
    version_id: Optional[int] = None,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    course = db.query(Course).filter(Course.id == course_id).first()
    if not course:
        raise HTTPException(status_code=404, detail="Course not found.")

    versions = (
        db.query(MappingVersion)
        .filter(MappingVersion.course_id == course_id)
        .order_by(MappingVersion.version_number.desc())
        .all()
    )
    selected_ver = None
    if version_id:
        selected_ver = next((v for v in versions if v.id == version_id), None)
    elif versions:
        selected_ver = versions[0]

    cos = db.query(CourseOutcome).filter(CourseOutcome.course_id == course_id).order_by(CourseOutcome.co_code).all()
    pos = db.query(ProgramOutcome).filter(ProgramOutcome.is_active.is_(True)).order_by(ProgramOutcome.id).all()
    psos = db.query(ProgramSpecificOutcome).filter(ProgramSpecificOutcome.is_active.is_(True)).order_by(ProgramSpecificOutcome.id).all()

    po_cells = []
    pso_cells = []
    approvals = []
    if selected_ver:
        po_cells = db.query(CoPoMapping).filter(CoPoMapping.mapping_version_id == selected_ver.id).all()
        pso_cells = db.query(CoPsoMapping).filter(CoPsoMapping.mapping_version_id == selected_ver.id).all()
        approvals = (
            db.query(MappingApproval)
            .filter(MappingApproval.mapping_version_id == selected_ver.id)
            .order_by(MappingApproval.reviewed_at.desc())
            .all()
        )

    return {
        "course": {"id": course.id, "code": course.code, "title": course.title},
        "versions": [
            {
                "id": v.id,
                "version_number": v.version_number,
                "status": v.status,
                "is_active_approved": v.is_active_approved,
                "submitted_at": v.submitted_at.isoformat() if v.submitted_at else None,
                "created_at": v.created_at.isoformat() if v.created_at else None,
            }
            for v in versions
        ],
        "selected_version": {
            "id": selected_ver.id,
            "version_number": selected_ver.version_number,
            "status": selected_ver.status,
            "is_active_approved": selected_ver.is_active_approved,
        } if selected_ver else None,
        "course_outcomes": [
            {"id": c.id, "co_code": c.co_code, "description": c.description, "blooms_level": c.blooms_level}
            for c in cos
        ],
        "program_outcomes": [{"id": p.id, "code": p.code, "title": p.title} for p in pos],
        "program_specific_outcomes": [{"id": s.id, "code": s.code, "title": s.title} for s in psos],
        "po_cells": [
            {
                "course_outcome_id": m.course_outcome_id,
                "program_outcome_id": m.program_outcome_id,
                "strength": m.strength,
                "ai_suggested_strength": m.ai_suggested_strength,
                "ai_similarity_score": float(m.ai_similarity_score) if m.ai_similarity_score is not None else None,
                "ai_explanation": m.ai_explanation,
                "is_manual_override": m.is_manual_override,
            }
            for m in po_cells
        ],
        "pso_cells": [
            {
                "course_outcome_id": m.course_outcome_id,
                "pso_id": m.pso_id,
                "strength": m.strength,
                "ai_suggested_strength": m.ai_suggested_strength,
                "ai_similarity_score": float(m.ai_similarity_score) if m.ai_similarity_score is not None else None,
                "ai_explanation": m.ai_explanation,
                "is_manual_override": m.is_manual_override,
            }
            for m in pso_cells
        ],
        "approvals": [
            {
                "id": a.id,
                "decision": a.decision,
                "comments": a.comments,
                "reviewed_at": a.reviewed_at.isoformat() if a.reviewed_at else None,
            }
            for a in approvals
        ],
    }


@router.put("/mapping/{course_id}")
def update_course_mapping(
    course_id: int,
    payload: MappingUpdateRequest,
    version_id: Optional[int] = None,
    current_user: User = Depends(require_roles(["admin", "faculty"])),
    db: Session = Depends(get_db),
):
    course = db.query(Course).filter(Course.id == course_id).first()
    if not course:
        raise HTTPException(status_code=404, detail="Course not found.")

    mv = None
    if version_id:
        mv = db.query(MappingVersion).filter(MappingVersion.id == version_id, MappingVersion.course_id == course_id).first()
    else:
        mv = (
            db.query(MappingVersion)
            .filter(MappingVersion.course_id == course_id)
            .order_by(MappingVersion.version_number.desc())
            .first()
        )

    # If latest version is already approved or missing, create a new draft version so approved history stays intact
    if not mv or mv.status == "approved":
        next_ver = ((mv.version_number if mv else 0) + 1)
        new_mv = MappingVersion(
            course_id=course_id,
            academic_year_id=course.academic_year_id,
            version_number=next_ver,
            status="draft",
            is_active_approved=False,
            created_by=current_user.id,
        )
        db.add(new_mv)
        db.flush()
        if mv:
            for m in db.query(CoPoMapping).filter(CoPoMapping.mapping_version_id == mv.id).all():
                db.add(CoPoMapping(
                    course_id=course_id,
                    course_outcome_id=m.course_outcome_id,
                    program_outcome_id=m.program_outcome_id,
                    mapping_version_id=new_mv.id,
                    strength=m.strength,
                    ai_suggested_strength=m.ai_suggested_strength,
                    ai_similarity_score=m.ai_similarity_score,
                    ai_explanation=m.ai_explanation,
                    is_manual_override=m.is_manual_override,
                ))
            for m in db.query(CoPsoMapping).filter(CoPsoMapping.mapping_version_id == mv.id).all():
                db.add(CoPsoMapping(
                    course_id=course_id,
                    course_outcome_id=m.course_outcome_id,
                    pso_id=m.pso_id,
                    mapping_version_id=new_mv.id,
                    strength=m.strength,
                    ai_suggested_strength=m.ai_suggested_strength,
                    ai_similarity_score=m.ai_similarity_score,
                    ai_explanation=m.ai_explanation,
                    is_manual_override=m.is_manual_override,
                ))
            db.flush()
        mv = new_mv

    for cell in payload.cells:
        if cell.target_type == "PO":
            existing = (
                db.query(CoPoMapping)
                .filter(
                    CoPoMapping.mapping_version_id == mv.id,
                    CoPoMapping.course_outcome_id == cell.course_outcome_id,
                    CoPoMapping.program_outcome_id == cell.target_id,
                )
                .first()
            )
            if existing:
                existing.strength = cell.strength
                existing.is_manual_override = (existing.ai_suggested_strength != cell.strength)
            else:
                db.add(CoPoMapping(
                    course_id=course_id,
                    course_outcome_id=cell.course_outcome_id,
                    program_outcome_id=cell.target_id,
                    mapping_version_id=mv.id,
                    strength=cell.strength,
                    is_manual_override=True,
                ))
        else:
            existing = (
                db.query(CoPsoMapping)
                .filter(
                    CoPsoMapping.mapping_version_id == mv.id,
                    CoPsoMapping.course_outcome_id == cell.course_outcome_id,
                    CoPsoMapping.pso_id == cell.target_id,
                )
                .first()
            )
            if existing:
                existing.strength = cell.strength
                existing.is_manual_override = (existing.ai_suggested_strength != cell.strength)
            else:
                db.add(CoPsoMapping(
                    course_id=course_id,
                    course_outcome_id=cell.course_outcome_id,
                    pso_id=cell.target_id,
                    mapping_version_id=mv.id,
                    strength=cell.strength,
                    is_manual_override=True,
                ))

    if mv.status == "rejected":
        mv.status = "draft"

    record_audit(db, action="MAPPING_DRAFT_SAVED", entity_type="mapping_version", entity_id=str(mv.id), user=current_user, details={"cells_updated": len(payload.cells)})
    db.commit()
    return {"mapping_version_id": mv.id, "version_number": mv.version_number, "status": mv.status}


@router.post("/mapping/{version_id}/submit")
def submit_mapping_for_approval(
    version_id: int,
    current_user: User = Depends(require_roles(["admin", "faculty"])),
    db: Session = Depends(get_db),
):
    mv = db.query(MappingVersion).filter(MappingVersion.id == version_id).first()
    if not mv:
        raise HTTPException(status_code=404, detail="Mapping version not found.")
    course = db.query(Course).filter(Course.id == mv.course_id).first()

    mv.status = "submitted"
    mv.submitted_at = datetime.now(timezone.utc)

    create_notification(
        db,
        title="Mapping Approval Requested",
        message=f"Faculty submitted CO-PO mapping v{mv.version_number} for {course.code if course else ''} ({course.title if course else ''}).",
        category="approval",
        severity="info",
        role_target="hod",
        link_url="/mapping",
    )
    record_audit(db, action="MAPPING_SUBMITTED", entity_type="mapping_version", entity_id=str(mv.id), user=current_user)
    db.commit()
    return {"id": mv.id, "status": mv.status}


@router.post("/mapping/{version_id}/approve")
def review_mapping_submission(
    version_id: int,
    payload: MappingApprovalRequest,
    reviewer: User = Depends(require_roles(["hod", "admin"])),
    db: Session = Depends(get_db),
):
    mv = db.query(MappingVersion).filter(MappingVersion.id == version_id).first()
    if not mv:
        raise HTTPException(status_code=404, detail="Mapping version not found.")
    course = db.query(Course).filter(Course.id == mv.course_id).first()

    if payload.decision == "approved":
        db.query(MappingVersion).filter(
            MappingVersion.course_id == mv.course_id,
            MappingVersion.academic_year_id == mv.academic_year_id,
        ).update({MappingVersion.is_active_approved: False})
        mv.status = "approved"
        mv.is_active_approved = True
    else:
        mv.status = "rejected"
        mv.is_active_approved = False

    db.add(MappingApproval(
        mapping_version_id=mv.id,
        reviewer_user_id=reviewer.id,
        decision=payload.decision,
        comments=payload.comments,
    ))
    create_notification(
        db,
        title=f"Mapping {payload.decision.title()}",
        message=f"CO-PO mapping v{mv.version_number} for {course.code if course else ''} was {payload.decision} by HOD.",
        category="approval",
        severity="success" if payload.decision == "approved" else "warning",
        user_id=mv.created_by,
        link_url="/mapping",
    )
    record_audit(
        db,
        action=f"MAPPING_{payload.decision.upper()}",
        entity_type="mapping_version",
        entity_id=str(mv.id),
        user=reviewer,
        details={"comments": payload.comments},
    )
    db.commit()
    return {"id": mv.id, "status": mv.status, "is_active_approved": mv.is_active_approved}


@router.get("/mapping/{course_id}/export")
def export_mapping_excel(course_id: int, _: User = Depends(get_current_user), db: Session = Depends(get_db)):
    data = get_course_mapping(course_id=course_id, db=db)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "CO-PO-PSO Matrix"

    pos = data["program_outcomes"]
    psos = data["program_specific_outcomes"]
    headers = ["CO", "Bloom's Level"] + [p["code"] for p in pos] + [s["code"] for s in psos]
    ws.append(headers)

    po_lookup = {(c["course_outcome_id"], c["program_outcome_id"]): c["strength"] for c in data["po_cells"]}
    pso_lookup = {(c["course_outcome_id"], c["pso_id"]): c["strength"] for c in data["pso_cells"]}

    for co in data["course_outcomes"]:
        row = [co["co_code"], co["blooms_level"]]
        row.extend(po_lookup.get((co["id"], p["id"]), 0) for p in pos)
        row.extend(pso_lookup.get((co["id"], s["id"]), 0) for s in psos)
        ws.append(row)

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    code = data["course"]["code"]
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename={code}_CO_PO_Matrix.xlsx"},
    )
