from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session, joinedload
from app.core.database import get_db
from app.core.security import get_current_user, require_roles
from app.models.models import (
    Assessment,
    AssessmentQuestion,
    Enrollment,
    OcrResult,
    OcrUpload,
    ProcessingJob,
    Student,
    StudentMark,
    User,
)
from app.schemas.schemas import OcrConfirmRequest
from app.services.audit_service import create_notification, record_audit
from app.services.ocr_service import process_ocr_document
from app.services.storage_service import storage_service

router = APIRouter(tags=["OCR Result Extraction"])

ALLOWED_MIME_TYPES = {
    "image/png",
    "image/jpeg",
    "image/jpg",
    "application/pdf",
}
ALLOWED_EXTS = (".png", ".jpg", ".jpeg", ".pdf")
MAX_UPLOAD_BYTES = 15 * 1024 * 1024


@router.post("/ocr/upload")
async def upload_and_process_ocr(
    file: UploadFile = File(...),
    course_id: Optional[int] = Form(default=None),
    assessment_id: Optional[int] = Form(default=None),
    current_user: User = Depends(require_roles(["admin", "faculty"])),
    db: Session = Depends(get_db),
):
    fname = (file.filename or "result.png").lower()
    mime = (file.content_type or "").lower()
    if not fname.endswith(ALLOWED_EXTS) and mime not in ALLOWED_MIME_TYPES:
        raise HTTPException(status_code=400, detail="Unsupported file type. Allowed: PNG, JPG, JPEG, PDF.")

    file_bytes = await file.read()
    if not file_bytes:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    if len(file_bytes) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=400, detail="File exceeds maximum allowed size of 15MB.")

    category = "pdf_source" if fname.endswith(".pdf") or "pdf" in mime else "ocr_image"
    cloud_file = storage_service.save_bytes(
        db=db,
        content=file_bytes,
        original_filename=file.filename or "result.png",
        mime_type=mime or ("application/pdf" if category == "pdf_source" else "image/png"),
        category=category,
        user=current_user,
        access_scope="private",
        metadata={"course_id": course_id, "assessment_id": assessment_id},
    )

    upload = OcrUpload(
        course_id=course_id,
        assessment_id=assessment_id,
        filename=cloud_file.filename,
        original_filename=cloud_file.original_filename,
        mime_type=cloud_file.mime_type,
        file_size=cloud_file.file_size,
        storage_path=cloud_file.storage_path,
        storage_provider=cloud_file.storage_provider,
        status="processing",
        uploaded_by=current_user.id,
    )
    db.add(upload)
    db.flush()

    job = ProcessingJob(
        job_type="ocr",
        status="processing",
        current_stage="Running OpenCV preprocessing & Tesseract OCR",
        total_stages=3,
        progress_pct=35,
        payload={"ocr_upload_id": upload.id, "assessment_id": assessment_id, "course_id": course_id},
        created_by=current_user.id,
    )
    db.add(job)
    db.flush()

    q_numbers = []
    q_max_map = {}
    if assessment_id:
        questions = (
            db.query(AssessmentQuestion)
            .filter(AssessmentQuestion.assessment_id == assessment_id)
            .order_by(AssessmentQuestion.id)
            .all()
        )
        q_numbers = [q.question_no for q in questions]
        q_max_map = {q.question_no: float(q.max_marks) for q in questions}

    try:
        ocr_out = process_ocr_document(
            file_bytes=file_bytes,
            mime_type=upload.mime_type,
            question_numbers=q_numbers,
            question_max_marks=q_max_map,
        )
        ocr_res = OcrResult(
            ocr_upload_id=upload.id,
            raw_text=ocr_out["raw_text"],
            extracted_rows=ocr_out["extracted_rows"],
            average_confidence=ocr_out["average_confidence"],
            warnings=ocr_out["warnings"],
        )
        db.add(ocr_res)

        upload.status = "review_required"
        job.status = "review_required"
        job.current_stage = "Awaiting faculty review and confirmation"
        job.progress_pct = 80
        job.result = {
            "ocr_upload_id": upload.id,
            "row_count": len(ocr_out["extracted_rows"]),
            "average_confidence": ocr_out["average_confidence"],
            "table_detected": ocr_out["table_detected"],
        }

        create_notification(
            db,
            title="OCR Extraction Ready for Review",
            message=f"Extracted {len(ocr_out['extracted_rows'])} rows from {upload.original_filename} (avg confidence {ocr_out['average_confidence']}%).",
            category="ocr",
            severity="info",
            user_id=current_user.id,
            link_url="/ocr",
        )
        record_audit(
            db,
            action="OCR_PROCESSED",
            entity_type="ocr_upload",
            entity_id=str(upload.id),
            user=current_user,
            details={"rows": len(ocr_out["extracted_rows"]), "confidence": ocr_out["average_confidence"]},
        )
        db.commit()
    except Exception as exc:
        upload.status = "failed"
        job.status = "failed"
        job.current_stage = "OCR extraction failed"
        job.error_message = str(exc)
        create_notification(
            db,
            title="OCR Processing Failed",
            message=f"OCR failed for {upload.original_filename}: {exc}",
            category="ocr",
            severity="error",
            user_id=current_user.id,
            link_url="/ocr",
        )
        db.commit()
        raise HTTPException(status_code=500, detail=f"OCR processing failed: {exc}") from exc

    return {
        "ocr_upload_id": upload.id,
        "job_id": job.id,
        "status": upload.status,
        "storage_provider": upload.storage_provider,
        "raw_text": ocr_out["raw_text"],
        "extracted_rows": ocr_out["extracted_rows"],
        "average_confidence": ocr_out["average_confidence"],
        "warnings": ocr_out["warnings"],
        "table_detected": ocr_out["table_detected"],
        "preprocessing": ocr_out["preprocessing"],
    }


@router.get("/ocr/jobs")
def list_ocr_jobs(_: User = Depends(get_current_user), db: Session = Depends(get_db)):
    uploads = (
        db.query(OcrUpload)
        .options(joinedload(OcrUpload.result))
        .order_by(OcrUpload.created_at.desc())
        .limit(50)
        .all()
    )
    return [
        {
            "id": u.id,
            "course_id": u.course_id,
            "assessment_id": u.assessment_id,
            "original_filename": u.original_filename,
            "mime_type": u.mime_type,
            "file_size": u.file_size,
            "storage_provider": u.storage_provider,
            "status": u.status,
            "average_confidence": float(u.result.average_confidence) if u.result else 0.0,
            "row_count": len(u.result.extracted_rows) if u.result else 0,
            "created_at": u.created_at.isoformat() if u.created_at else None,
        }
        for u in uploads
    ]


@router.get("/ocr/jobs/{ocr_id}")
def get_ocr_job(ocr_id: int, _: User = Depends(get_current_user), db: Session = Depends(get_db)):
    upload = (
        db.query(OcrUpload)
        .options(joinedload(OcrUpload.result))
        .filter(OcrUpload.id == ocr_id)
        .first()
    )
    if not upload:
        raise HTTPException(status_code=404, detail="OCR upload job not found.")

    res = upload.result
    return {
        "id": upload.id,
        "course_id": upload.course_id,
        "assessment_id": upload.assessment_id,
        "original_filename": upload.original_filename,
        "mime_type": upload.mime_type,
        "storage_provider": upload.storage_provider,
        "status": upload.status,
        "raw_text": res.raw_text if res else "",
        "extracted_rows": res.extracted_rows if res else [],
        "corrected_rows": res.corrected_rows if res else None,
        "average_confidence": float(res.average_confidence) if res else 0.0,
        "warnings": res.warnings if res else [],
        "confirmed_at": res.confirmed_at.isoformat() if res and res.confirmed_at else None,
        "created_at": upload.created_at.isoformat() if upload.created_at else None,
    }


@router.post("/ocr/jobs/{ocr_id}/confirm")
def confirm_ocr_marks(
    ocr_id: int,
    payload: OcrConfirmRequest,
    current_user: User = Depends(require_roles(["admin", "faculty"])),
    db: Session = Depends(get_db),
):
    upload = (
        db.query(OcrUpload)
        .options(joinedload(OcrUpload.result))
        .filter(OcrUpload.id == ocr_id)
        .first()
    )
    if not upload or not upload.result:
        raise HTTPException(status_code=404, detail="OCR job not found.")

    assess = (
        db.query(Assessment)
        .options(joinedload(Assessment.questions))
        .filter(Assessment.id == payload.assessment_id)
        .first()
    )
    if not assess:
        raise HTTPException(status_code=404, detail="Assessment not found.")

    q_by_no = {q.question_no: q for q in assess.questions}
    enrolled = (
        db.query(Student)
        .join(Enrollment, Enrollment.student_id == Student.id)
        .filter(Enrollment.course_id == assess.course_id)
        .all()
    )
    by_prn = {s.prn: s for s in enrolled}
    by_roll = {str(s.roll_no): s for s in enrolled}

    saved_students = 0
    saved_cells = 0
    unmatched = []

    for row in payload.rows:
        prn = (row.prn or "").strip()
        roll_no = (row.roll_no or "").strip()
        stu = by_prn.get(prn) or by_roll.get(roll_no)
        if not stu:
            unmatched.append(prn or roll_no or row.student_name)
            continue

        saved_students += 1
        for q_no, val in row.marks.items():
            q_obj = q_by_no.get(q_no)
            if not q_obj:
                continue
            if val is not None and (val < 0 or val > float(q_obj.max_marks)):
                raise HTTPException(
                    status_code=400,
                    detail=f"Invalid mark {val} for student {stu.prn} question {q_no} (max {float(q_obj.max_marks)}).",
                )
            existing = (
                db.query(StudentMark)
                .filter(
                    StudentMark.assessment_id == assess.id,
                    StudentMark.question_id == q_obj.id,
                    StudentMark.student_id == stu.id,
                )
                .first()
            )
            if existing:
                existing.marks_obtained = None if row.is_absent else val
                existing.is_absent = row.is_absent
                existing.source = "ocr"
                existing.ocr_job_id = upload.id
                existing.updated_by = current_user.id
            else:
                db.add(StudentMark(
                    assessment_id=assess.id,
                    question_id=q_obj.id,
                    student_id=stu.id,
                    marks_obtained=None if row.is_absent else val,
                    is_absent=row.is_absent,
                    source="ocr",
                    ocr_job_id=upload.id,
                    updated_by=current_user.id,
                ))
            saved_cells += 1

    upload.assessment_id = assess.id
    upload.status = "completed"
    upload.result.corrected_rows = [r.model_dump() for r in payload.rows]
    upload.result.confirmed_by = current_user.id
    upload.result.confirmed_at = datetime.now(timezone.utc)

    # Update matching ProcessingJob if present
    jobs = db.query(ProcessingJob).filter(ProcessingJob.job_type == "ocr").order_by(ProcessingJob.id.desc()).limit(10).all()
    for jb in jobs:
        if (jb.payload or {}).get("ocr_upload_id") == upload.id:
            jb.status = "completed"
            jb.current_stage = "Marks confirmed and saved"
            jb.progress_pct = 100
            break

    record_audit(
        db,
        action="OCR_MARKS_CONFIRMED",
        entity_type="ocr_upload",
        entity_id=str(upload.id),
        user=current_user,
        details={"students_saved": saved_students, "cells_saved": saved_cells, "unmatched": unmatched},
    )
    db.commit()

    return {
        "message": "OCR extracted marks confirmed and committed to database.",
        "students_saved": saved_students,
        "mark_cells_saved": saved_cells,
        "unmatched_identifiers": unmatched,
    }
