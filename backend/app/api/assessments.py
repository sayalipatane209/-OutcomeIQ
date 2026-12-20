import io
from typing import Dict, List, Optional
import pandas as pd
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session, joinedload
from app.core.database import get_db
from app.core.security import get_current_user, require_roles
from app.models.models import (
    Assessment,
    AssessmentQuestion,
    Course,
    CourseOutcome,
    Enrollment,
    QuestionCoMapping,
    Student,
    StudentMark,
    Survey,
    SurveyResponse,
    User,
)
from app.schemas.schemas import AssessmentCreate, MarksBulkUpsert, SurveyResponseInput
from app.services.audit_service import record_audit

router = APIRouter(tags=["Assessments, Marks & Surveys"])


@router.get("/assessments")
def list_assessments(
    course_id: Optional[int] = None,
    academic_year_id: Optional[int] = None,
    assessment_type: Optional[str] = None,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Assessment).options(
        joinedload(Assessment.questions).joinedload(AssessmentQuestion.co_mappings)
    )
    if course_id:
        q = q.filter(Assessment.course_id == course_id)
    if academic_year_id:
        q = q.filter(Assessment.academic_year_id == academic_year_id)
    if assessment_type:
        q = q.filter(Assessment.assessment_type == assessment_type)

    rows = q.order_by(Assessment.id.desc()).all()
    co_lookup = {co.id: co.co_code for co in db.query(CourseOutcome).all()}

    out = []
    for a in rows:
        q_list = []
        for aq in sorted(a.questions, key=lambda x: x.id):
            q_list.append({
                "id": aq.id,
                "question_no": aq.question_no,
                "question_text": aq.question_text,
                "max_marks": float(aq.max_marks),
                "suggested_blooms": aq.suggested_blooms,
                "co_mappings": [
                    {
                        "course_outcome_id": m.course_outcome_id,
                        "co_code": co_lookup.get(m.course_outcome_id, ""),
                        "allocation_weight": float(m.allocation_weight),
                        "is_ai_suggested": m.is_ai_suggested,
                    }
                    for m in aq.co_mappings
                ],
            })
        out.append({
            "id": a.id,
            "course_id": a.course_id,
            "academic_year_id": a.academic_year_id,
            "semester_id": a.semester_id,
            "title": a.title,
            "assessment_type": a.assessment_type,
            "max_marks": float(a.max_marks),
            "weight_percentage": float(a.weight_percentage),
            "assessment_date": a.assessment_date.isoformat() if a.assessment_date else None,
            "absent_policy": a.absent_policy,
            "questions": q_list,
        })
    return out


@router.post("/assessments", status_code=201)
def create_assessment(
    payload: AssessmentCreate,
    current_user: User = Depends(require_roles(["admin", "faculty"])),
    db: Session = Depends(get_db),
):
    course = db.query(Course).filter(Course.id == payload.course_id).first()
    if not course:
        raise HTTPException(status_code=404, detail="Course not found.")

    assess = Assessment(
        course_id=payload.course_id,
        academic_year_id=payload.academic_year_id,
        semester_id=payload.semester_id,
        title=payload.title.strip(),
        assessment_type=payload.assessment_type,
        max_marks=payload.max_marks,
        weight_percentage=payload.weight_percentage,
        assessment_date=payload.assessment_date,
        absent_policy=payload.absent_policy,
        created_by=current_user.id,
    )
    db.add(assess)
    db.flush()

    for q_item in payload.questions:
        if q_item.co_mappings:
            total_w = sum(m.allocation_weight for m in q_item.co_mappings)
            if abs(total_w - 1.0) > 0.02:
                raise HTTPException(
                    status_code=400,
                    detail=f"Question {q_item.question_no} multi-CO allocation weights must sum to 1.0 (got {total_w}).",
                )
        aq = AssessmentQuestion(
            assessment_id=assess.id,
            question_no=q_item.question_no,
            question_text=q_item.question_text,
            max_marks=q_item.max_marks,
        )
        db.add(aq)
        db.flush()
        for m in q_item.co_mappings:
            db.add(QuestionCoMapping(
                question_id=aq.id,
                course_outcome_id=m.course_outcome_id,
                allocation_weight=m.allocation_weight,
                is_ai_suggested=m.is_ai_suggested,
                approved_by_faculty=True,
            ))

    record_audit(db, action="ASSESSMENT_CREATED", entity_type="assessment", entity_id=str(assess.id), user=current_user, details={"title": assess.title})
    db.commit()
    db.refresh(assess)
    return {"id": assess.id, "title": assess.title}


@router.get("/assessments/{assessment_id}/marks")
def get_assessment_marks(assessment_id: int, _: User = Depends(get_current_user), db: Session = Depends(get_db)):
    assess = (
        db.query(Assessment)
        .options(joinedload(Assessment.questions))
        .filter(Assessment.id == assessment_id)
        .first()
    )
    if not assess:
        raise HTTPException(status_code=404, detail="Assessment not found.")

    enrolled = (
        db.query(Student)
        .join(Enrollment, Enrollment.student_id == Student.id)
        .filter(Enrollment.course_id == assess.course_id)
        .order_by(Student.roll_no)
        .all()
    )
    marks = db.query(StudentMark).filter(StudentMark.assessment_id == assessment_id).all()
    marks_map = {(m.student_id, m.question_id): m for m in marks}

    questions = sorted(assess.questions, key=lambda x: x.id)
    rows = []
    for stu in enrolled:
        q_vals = {}
        total_obt = 0.0
        any_absent = False
        for q in questions:
            m = marks_map.get((stu.id, q.id))
            if m:
                if m.is_absent:
                    any_absent = True
                    q_vals[q.question_no] = None
                else:
                    val = float(m.marks_obtained) if m.marks_obtained is not None else None
                    q_vals[q.question_no] = val
                    if val is not None:
                        total_obt += val
            else:
                q_vals[q.question_no] = None
        rows.append({
            "student_id": stu.id,
            "student_code": stu.student_code,
            "prn": stu.prn,
            "roll_no": stu.roll_no,
            "full_name": stu.full_name,
            "is_absent": any_absent,
            "marks": q_vals,
            "total": round(total_obt, 2),
        })

    return {
        "assessment": {
            "id": assess.id,
            "title": assess.title,
            "max_marks": float(assess.max_marks),
            "absent_policy": assess.absent_policy,
            "questions": [{"id": q.id, "question_no": q.question_no, "max_marks": float(q.max_marks)} for q in questions],
        },
        "rows": rows,
    }


@router.post("/assessments/{assessment_id}/marks")
def upsert_assessment_marks(
    assessment_id: int,
    payload: MarksBulkUpsert,
    current_user: User = Depends(require_roles(["admin", "faculty"])),
    db: Session = Depends(get_db),
):
    assess = db.query(Assessment).filter(Assessment.id == assessment_id).first()
    if not assess:
        raise HTTPException(status_code=404, detail="Assessment not found.")

    questions_map = {
        q.id: float(q.max_marks)
        for q in db.query(AssessmentQuestion).filter(AssessmentQuestion.assessment_id == assessment_id).all()
    }
    enrolled_ids = {
        r[0]
        for r in db.query(Enrollment.student_id).filter(Enrollment.course_id == assess.course_id).all()
    }

    updated = 0
    for item in payload.entries:
        if item.student_id not in enrolled_ids:
            raise HTTPException(status_code=400, detail=f"Student ID {item.student_id} is not enrolled in this course.")
        max_allowed = questions_map.get(item.question_id, float(assess.max_marks))
        if item.marks_obtained is not None:
            if item.marks_obtained < 0 or item.marks_obtained > max_allowed:
                raise HTTPException(
                    status_code=400,
                    detail=f"Marks {item.marks_obtained} out of range (0..{max_allowed}) for student {item.student_id}.",
                )

        existing = (
            db.query(StudentMark)
            .filter(
                StudentMark.assessment_id == assessment_id,
                StudentMark.question_id == item.question_id,
                StudentMark.student_id == item.student_id,
            )
            .first()
        )
        if existing:
            existing.marks_obtained = None if item.is_absent else item.marks_obtained
            existing.is_absent = item.is_absent
            existing.source = "manual"
            existing.updated_by = current_user.id
        else:
            db.add(StudentMark(
                assessment_id=assessment_id,
                question_id=item.question_id,
                student_id=item.student_id,
                marks_obtained=None if item.is_absent else item.marks_obtained,
                is_absent=item.is_absent,
                source="manual",
                updated_by=current_user.id,
            ))
        updated += 1

    record_audit(db, action="MARKS_UPSERTED", entity_type="assessment", entity_id=str(assessment_id), user=current_user, details={"entries": updated})
    db.commit()
    return {"message": "Marks saved successfully.", "updated_count": updated}


@router.post("/marks/import")
async def import_marks_file(
    assessment_id: int = Form(...),
    commit: bool = Form(default=False),
    file: UploadFile = File(...),
    current_user: User = Depends(require_roles(["admin", "faculty"])),
    db: Session = Depends(get_db),
):
    assess = (
        db.query(Assessment)
        .options(joinedload(Assessment.questions))
        .filter(Assessment.id == assessment_id)
        .first()
    )
    if not assess:
        raise HTTPException(status_code=404, detail="Assessment not found.")

    raw_bytes = await file.read()
    fname = (file.filename or "").lower()
    try:
        if fname.endswith(".csv"):
            df = pd.read_csv(io.BytesIO(raw_bytes))
        elif fname.endswith((".xlsx", ".xls")):
            df = pd.read_excel(io.BytesIO(raw_bytes))
        else:
            raise HTTPException(status_code=400, detail="Unsupported format. Please upload CSV or Excel (.xlsx).")
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Could not parse file: {exc}") from exc

    df.columns = [str(c).strip() for c in df.columns]
    questions = sorted(assess.questions, key=lambda x: x.id)
    q_by_no = {q.question_no: q for q in questions}

    enrolled_students = (
        db.query(Student)
        .join(Enrollment, Enrollment.student_id == Student.id)
        .filter(Enrollment.course_id == assess.course_id)
        .all()
    )
    by_prn = {s.prn: s for s in enrolled_students}
    by_code = {s.student_code: s for s in enrolled_students}
    by_roll = {str(s.roll_no): s for s in enrolled_students}

    errors = []
    seen_students = set()
    parsed_records = []

    for idx, row in df.iterrows():
        row_num = int(idx) + 2
        prn = str(row.get("PRN", "")).strip()
        stu_code = str(row.get("Student_ID", "")).strip()
        roll_no = str(row.get("Roll_No", "")).strip()

        student = by_prn.get(prn) or by_code.get(stu_code) or by_roll.get(roll_no)
        if not student:
            errors.append({"row": row_num, "identifier": prn or stu_code or roll_no, "errors": ["Student not enrolled in this course"]})
            continue
        if student.id in seen_students:
            errors.append({"row": row_num, "identifier": student.prn, "errors": ["Duplicate student row in upload"]})
            continue
        seen_students.add(student.id)

        row_marks: Dict[str, Optional[float]] = {}
        row_errs = []
        is_absent_flag = False

        for q_no, q_obj in q_by_no.items():
            if q_no not in df.columns:
                continue
            raw_val = row.get(q_no)
            if pd.isna(raw_val) or str(raw_val).strip() == "":
                row_marks[q_no] = None
                continue
            s_val = str(raw_val).strip().upper()
            if s_val in ("AB", "ABS", "ABSENT"):
                is_absent_flag = True
                row_marks[q_no] = None
                continue
            try:
                num_val = float(raw_val)
            except Exception:
                row_errs.append(f"{q_no} must be numeric or AB/blank (got '{raw_val}')")
                continue
            if num_val < 0 or num_val > float(q_obj.max_marks):
                row_errs.append(f"{q_no}={num_val} outside 0..{float(q_obj.max_marks)}")
                continue
            row_marks[q_no] = num_val

        if row_errs:
            errors.append({"row": row_num, "identifier": student.prn, "errors": row_errs})
        else:
            parsed_records.append({
                "student_id": student.id,
                "prn": student.prn,
                "roll_no": student.roll_no,
                "full_name": student.full_name,
                "is_absent": is_absent_flag,
                "marks": row_marks,
            })

    if commit and not errors:
        source_type = "csv" if fname.endswith(".csv") else "excel"
        saved_count = 0
        for rec in parsed_records:
            for q_no, val in rec["marks"].items():
                q_obj = q_by_no[q_no]
                existing = (
                    db.query(StudentMark)
                    .filter(
                        StudentMark.assessment_id == assessment_id,
                        StudentMark.question_id == q_obj.id,
                        StudentMark.student_id == rec["student_id"],
                    )
                    .first()
                )
                if existing:
                    existing.marks_obtained = None if rec["is_absent"] else val
                    existing.is_absent = rec["is_absent"]
                    existing.source = source_type
                    existing.updated_by = current_user.id
                else:
                    db.add(StudentMark(
                        assessment_id=assessment_id,
                        question_id=q_obj.id,
                        student_id=rec["student_id"],
                        marks_obtained=None if rec["is_absent"] else val,
                        is_absent=rec["is_absent"],
                        source=source_type,
                        updated_by=current_user.id,
                    ))
                saved_count += 1
        record_audit(db, action="MARKS_IMPORTED", entity_type="assessment", entity_id=str(assessment_id), user=current_user, details={"rows": len(parsed_records), "source": source_type})
        db.commit()
        return {"committed": True, "students_updated": len(parsed_records), "mark_cells_saved": saved_count, "errors": []}

    return {
        "committed": False,
        "valid_count": len(parsed_records),
        "error_count": len(errors),
        "errors": errors,
        "preview": parsed_records[:25],
    }


@router.get("/assessments/{assessment_id}/template")
def download_marks_template(
    assessment_id: int,
    format: str = Query(default="csv", pattern="^(csv|xlsx)$"),
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assess = (
        db.query(Assessment)
        .options(joinedload(Assessment.questions))
        .filter(Assessment.id == assessment_id)
        .first()
    )
    if not assess:
        raise HTTPException(status_code=404, detail="Assessment not found.")

    enrolled = (
        db.query(Student)
        .join(Enrollment, Enrollment.student_id == Student.id)
        .filter(Enrollment.course_id == assess.course_id)
        .order_by(Student.roll_no)
        .all()
    )
    q_cols = [q.question_no for q in sorted(assess.questions, key=lambda x: x.id)] or ["Q1", "Q2", "Q3", "Q4", "Q5", "Q6"]
    rows = []
    for stu in enrolled:
        row = {"Student_ID": stu.student_code, "PRN": stu.prn, "Roll_No": stu.roll_no}
        for q_col in q_cols:
            row[q_col] = ""
        rows.append(row)

    df = pd.DataFrame(rows)
    if format == "xlsx":
        buf = io.BytesIO()
        df.to_excel(buf, index=False)
        buf.seek(0)
        return StreamingResponse(
            buf,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f"attachment; filename=marks_template_assessment_{assessment_id}.xlsx"},
        )

    csv_buf = io.StringIO()
    df.to_csv(csv_buf, index=False)
    csv_buf.seek(0)
    return StreamingResponse(
        iter([csv_buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=marks_template_assessment_{assessment_id}.csv"},
    )


@router.get("/surveys")
def list_surveys(course_id: Optional[int] = None, _: User = Depends(get_current_user), db: Session = Depends(get_db)):
    q = db.query(Survey)
    if course_id:
        q = q.filter(Survey.course_id == course_id)
    surveys = q.all()
    out = []
    for s in surveys:
        resps = db.query(SurveyResponse).filter(SurveyResponse.survey_id == s.id).all()
        avg_pct = round(sum(float(r.normalized_pct) for r in resps) / len(resps), 2) if resps else None
        out.append({
            "id": s.id,
            "course_id": s.course_id,
            "title": s.title,
            "survey_type": s.survey_type,
            "max_scale": s.max_scale,
            "response_count": len(resps),
            "avg_normalized_pct": avg_pct,
        })
    return out


@router.post("/surveys/{survey_id}/responses")
def add_survey_response(
    survey_id: int,
    payload: SurveyResponseInput,
    current_user: User = Depends(require_roles(["admin", "faculty"])),
    db: Session = Depends(get_db),
):
    survey = db.query(Survey).filter(Survey.id == survey_id).first()
    if not survey:
        raise HTTPException(status_code=404, detail="Survey not found.")
    norm_pct = round((payload.rating_value / survey.max_scale) * 100.0, 2)
    sr = SurveyResponse(
        survey_id=survey_id,
        course_outcome_id=payload.course_outcome_id,
        student_id=payload.student_id,
        rating_value=payload.rating_value,
        normalized_pct=norm_pct,
    )
    db.add(sr)
    db.commit()
    return {"id": sr.id, "normalized_pct": norm_pct}
