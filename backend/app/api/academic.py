import io
from typing import List, Optional
import pandas as pd
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.responses import StreamingResponse
from sqlalchemy import func, or_
from sqlalchemy.orm import Session, joinedload
from app.core.database import get_db
from app.core.security import get_current_user, require_roles
from app.models.models import (
    AcademicYear,
    Assessment,
    Course,
    CourseOutcome,
    Department,
    Enrollment,
    FacultyCourse,
    ProgramOutcome,
    ProgramSpecificOutcome,
    Semester,
    Student,
    StudentMark,
    User,
)
from app.schemas.schemas import (
    AcademicYearCreate,
    BloomsRecommendRequest,
    CourseCreate,
    CourseOutcomeCreate,
    CourseOutcomeUpdate,
    DepartmentCreate,
    PoUpdateRequest,
    StudentCreate,
    StudentUpdate,
)
from app.services.audit_service import record_audit
from app.services.r_client import r_client

router = APIRouter(tags=["Academics, Students & Outcomes"])


@router.get("/departments")
def list_departments(_: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return db.query(Department).order_by(Department.id).all()


@router.post("/departments", status_code=201)
def create_department(
    payload: DepartmentCreate,
    admin_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    if db.query(Department).filter(or_(Department.code == payload.code, Department.name == payload.name)).first():
        raise HTTPException(status_code=400, detail="Department code or name already exists.")
    dept = Department(**payload.model_dump())
    db.add(dept)
    record_audit(db, action="DEPARTMENT_CREATED", entity_type="department", user=admin_user, details=payload.model_dump())
    db.commit()
    db.refresh(dept)
    return dept


@router.get("/academic-years")
def list_academic_years(_: User = Depends(get_current_user), db: Session = Depends(get_db)):
    years = db.query(AcademicYear).order_by(AcademicYear.start_date.desc()).all()
    sems = db.query(Semester).order_by(Semester.number).all()
    return {
        "academic_years": years,
        "semesters": sems,
    }


@router.post("/academic-years", status_code=201)
def create_academic_year(
    payload: AcademicYearCreate,
    admin_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    if db.query(AcademicYear).filter(AcademicYear.label == payload.label).first():
        raise HTTPException(status_code=400, detail="Academic year already exists.")
    if payload.is_current:
        db.query(AcademicYear).update({AcademicYear.is_current: False})
    yr = AcademicYear(**payload.model_dump())
    db.add(yr)
    db.flush()
    for num in range(1, 9):
        db.add(Semester(academic_year_id=yr.id, number=num, name=f"Semester {num}", is_current=(num == 5 and payload.is_current)))
    record_audit(db, action="ACADEMIC_YEAR_CREATED", entity_type="academic_year", entity_id=str(yr.id), user=admin_user)
    db.commit()
    db.refresh(yr)
    return yr


@router.get("/courses")
def list_courses(
    department_id: Optional[int] = None,
    academic_year_id: Optional[int] = None,
    semester_id: Optional[int] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Course).options(
        joinedload(Course.department),
        joinedload(Course.academic_year),
        joinedload(Course.semester),
    )
    if department_id:
        q = q.filter(Course.department_id == department_id)
    if academic_year_id:
        q = q.filter(Course.academic_year_id == academic_year_id)
    if semester_id:
        q = q.filter(Course.semester_id == semester_id)

    courses = q.order_by(Course.code).all()

    # Fetch counts and faculty assignments cleanly
    co_counts = dict(db.query(CourseOutcome.course_id, func.count(CourseOutcome.id)).group_by(CourseOutcome.course_id).all())
    enr_counts = dict(db.query(Enrollment.course_id, func.count(Enrollment.id)).group_by(Enrollment.course_id).all())
    fac_links = db.query(FacultyCourse).all()
    fac_by_course = {fl.course_id: str(fl.faculty_user_id) for fl in fac_links}

    out = []
    for c in courses:
        out.append({
            "id": c.id,
            "code": c.code,
            "title": c.title,
            "credits": c.credits,
            "department_id": c.department_id,
            "department_name": c.department.name if c.department else None,
            "department_code": c.department.code if c.department else None,
            "academic_year_id": c.academic_year_id,
            "academic_year_label": c.academic_year.label if c.academic_year else None,
            "semester_id": c.semester_id,
            "semester_name": c.semester.name if c.semester else None,
            "syllabus_text": c.syllabus_text,
            "description": c.description,
            "co_count": co_counts.get(c.id, 0),
            "enrolled_count": enr_counts.get(c.id, 0),
            "assigned_faculty_id": fac_by_course.get(c.id),
        })
    return out


@router.post("/courses", status_code=201)
def create_course(
    payload: CourseCreate,
    admin_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    exists = (
        db.query(Course)
        .filter(
            Course.code == payload.code,
            Course.academic_year_id == payload.academic_year_id,
            Course.semester_id == payload.semester_id,
        )
        .first()
    )
    if exists:
        raise HTTPException(status_code=400, detail="Course with this code already exists in the selected academic year and semester.")

    data = payload.model_dump(exclude={"faculty_user_id"})
    course = Course(**data)
    db.add(course)
    db.flush()

    if payload.faculty_user_id:
        db.add(FacultyCourse(
            faculty_user_id=payload.faculty_user_id,
            course_id=course.id,
            academic_year_id=payload.academic_year_id,
            is_primary=True,
        ))

    record_audit(db, action="COURSE_CREATED", entity_type="course", entity_id=str(course.id), user=admin_user, details={"code": course.code})
    db.commit()
    db.refresh(course)
    return course


@router.get("/courses/{course_id}/enrollments")
def get_course_enrollments(course_id: int, _: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = (
        db.query(Enrollment, Student)
        .join(Student, Enrollment.student_id == Student.id)
        .filter(Enrollment.course_id == course_id)
        .order_by(Student.roll_no)
        .all()
    )
    return [
        {
            "enrollment_id": enr.id,
            "student_id": stu.id,
            "student_code": stu.student_code,
            "prn": stu.prn,
            "roll_no": stu.roll_no,
            "full_name": stu.full_name,
            "division": stu.division,
            "status": enr.status,
        }
        for enr, stu in rows
    ]


@router.get("/students")
def list_students(
    search: Optional[str] = None,
    department_id: Optional[int] = None,
    academic_year_id: Optional[int] = None,
    semester: Optional[int] = None,
    status_filter: Optional[str] = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Student).options(joinedload(Student.department), joinedload(Student.academic_year))
    if search:
        like_pat = f"%{search.strip()}%"
        q = q.filter(
            or_(
                Student.full_name.ilike(like_pat),
                Student.prn.ilike(like_pat),
                Student.roll_no.ilike(like_pat),
                Student.student_code.ilike(like_pat),
            )
        )
    if department_id:
        q = q.filter(Student.department_id == department_id)
    if academic_year_id:
        q = q.filter(Student.academic_year_id == academic_year_id)
    if semester:
        q = q.filter(Student.current_semester == semester)
    if status_filter:
        q = q.filter(Student.enrollment_status == status_filter)

    total = q.count()
    items = q.order_by(Student.id).offset((page - 1) * page_size).limit(page_size).all()
    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [
            {
                "id": s.id,
                "student_code": s.student_code,
                "prn": s.prn,
                "roll_no": s.roll_no,
                "full_name": s.full_name,
                "email": s.email,
                "department_id": s.department_id,
                "department_name": s.department.name if s.department else None,
                "department_code": s.department.code if s.department else None,
                "academic_year_id": s.academic_year_id,
                "academic_year_label": s.academic_year.label if s.academic_year else None,
                "current_semester": s.current_semester,
                "division": s.division,
                "enrollment_status": s.enrollment_status,
            }
            for s in items
        ],
    }


@router.post("/students", status_code=201)
def create_student(
    payload: StudentCreate,
    current_user: User = Depends(require_roles(["admin", "faculty"])),
    db: Session = Depends(get_db),
):
    if db.query(Student).filter(Student.prn == payload.prn.strip()).first():
        raise HTTPException(status_code=400, detail=f"Duplicate PRN: {payload.prn} already exists.")

    stu_code = payload.student_code or f"STU-{payload.prn[-6:]}"
    if db.query(Student).filter(Student.student_code == stu_code).first():
        stu_code = f"STU-{payload.prn}"

    student = Student(
        student_code=stu_code,
        prn=payload.prn.strip(),
        roll_no=payload.roll_no.strip(),
        full_name=payload.full_name.strip(),
        email=payload.email,
        department_id=payload.department_id,
        academic_year_id=payload.academic_year_id,
        current_semester=payload.current_semester,
        division=payload.division,
        enrollment_status=payload.enrollment_status,
    )
    db.add(student)
    db.flush()

    # Auto-enroll in department courses matching academic year & semester number
    sem_row = db.query(Semester).filter(
        Semester.academic_year_id == payload.academic_year_id,
        Semester.number == payload.current_semester,
    ).first()
    if sem_row:
        dept_courses = db.query(Course).filter(
            Course.department_id == payload.department_id,
            Course.academic_year_id == payload.academic_year_id,
            Course.semester_id == sem_row.id,
        ).all()
        for c in dept_courses:
            db.add(Enrollment(
                student_id=student.id,
                course_id=c.id,
                academic_year_id=payload.academic_year_id,
                semester_id=sem_row.id,
                status="enrolled",
            ))

    record_audit(db, action="STUDENT_CREATED", entity_type="student", entity_id=str(student.id), user=current_user, details={"prn": student.prn})
    db.commit()
    db.refresh(student)
    return student


@router.patch("/students/{student_id}")
def update_student(
    student_id: int,
    payload: StudentUpdate,
    current_user: User = Depends(require_roles(["admin", "faculty"])),
    db: Session = Depends(get_db),
):
    student = db.query(Student).filter(Student.id == student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found.")

    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(student, field, value)

    record_audit(db, action="STUDENT_UPDATED", entity_type="student", entity_id=str(student_id), user=current_user)
    db.commit()
    db.refresh(student)
    return student


@router.delete("/students/{student_id}")
def archive_or_delete_student(
    student_id: int,
    hard_delete: bool = False,
    admin_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    student = db.query(Student).filter(Student.id == student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found.")
    if hard_delete:
        db.delete(student)
        action = "STUDENT_DELETED"
    else:
        student.enrollment_status = "archived"
        action = "STUDENT_ARCHIVED"
    record_audit(db, action=action, entity_type="student", entity_id=str(student_id), user=admin_user)
    db.commit()
    return {"message": f"Student {action.lower()}.", "student_id": student_id}


@router.get("/students/{student_id}/profile")
def get_student_performance_profile(student_id: int, _: User = Depends(get_current_user), db: Session = Depends(get_db)):
    student = (
        db.query(Student)
        .options(joinedload(Student.department), joinedload(Student.academic_year))
        .filter(Student.id == student_id)
        .first()
    )
    if not student:
        raise HTTPException(status_code=404, detail="Student not found.")

    marks_rows = (
        db.query(StudentMark, Assessment, Course)
        .join(Assessment, StudentMark.assessment_id == Assessment.id)
        .join(Course, Assessment.course_id == Course.id)
        .filter(StudentMark.student_id == student_id)
        .order_by(Assessment.id, StudentMark.question_id)
        .all()
    )

    by_assessment = {}
    for sm, assess, course in marks_rows:
        key = assess.id
        if key not in by_assessment:
            by_assessment[key] = {
                "assessment_id": assess.id,
                "assessment_title": assess.title,
                "assessment_type": assess.assessment_type,
                "course_code": course.code,
                "course_title": course.title,
                "max_marks": float(assess.max_marks),
                "obtained_marks": 0.0,
                "is_absent": sm.is_absent,
                "source": sm.source,
            }
        if sm.marks_obtained is not None and not sm.is_absent:
            by_assessment[key]["obtained_marks"] += float(sm.marks_obtained)

    assessments_summary = list(by_assessment.values())
    for item in assessments_summary:
        item["percentage"] = round((item["obtained_marks"] / item["max_marks"]) * 100, 2) if item["max_marks"] > 0 else 0.0

    return {
        "student": {
            "id": student.id,
            "student_code": student.student_code,
            "prn": student.prn,
            "roll_no": student.roll_no,
            "full_name": student.full_name,
            "email": student.email,
            "department_name": student.department.name if student.department else None,
            "academic_year": student.academic_year.label if student.academic_year else None,
            "current_semester": student.current_semester,
            "division": student.division,
            "enrollment_status": student.enrollment_status,
        },
        "assessments": assessments_summary,
    }


@router.post("/students/import")
async def import_students(
    file: UploadFile = File(...),
    commit: bool = Query(default=False),
    current_user: User = Depends(require_roles(["admin", "faculty"])),
    db: Session = Depends(get_db),
):
    content = await file.read()
    filename = (file.filename or "").lower()
    try:
        if filename.endswith(".csv"):
            df = pd.read_csv(io.BytesIO(content))
        elif filename.endswith((".xlsx", ".xls")):
            df = pd.read_excel(io.BytesIO(content))
        else:
            raise HTTPException(status_code=400, detail="Unsupported file format. Upload .csv or .xlsx.")
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Failed to parse uploaded file: {exc}") from exc

    df.columns = [str(c).strip() for c in df.columns]
    required_cols = {"PRN", "Roll_No", "Full_Name", "Department_Code"}
    if not required_cols.issubset(set(df.columns)):
        raise HTTPException(status_code=400, detail=f"Missing required columns: {sorted(required_cols - set(df.columns))}")

    existing_prns = {r[0] for r in db.query(Student.prn).all()}
    depts = {d.code.upper(): d.id for d in db.query(Department).all()}
    current_yr = db.query(AcademicYear).filter(AcademicYear.is_current.is_(True)).first() or db.query(AcademicYear).first()
    if not current_yr:
        raise HTTPException(status_code=400, detail="No academic year configured.")

    seen_in_file = set()
    validation_errors = []
    valid_rows = []

    for idx, row in df.iterrows():
        row_num = int(idx) + 2
        prn = str(row.get("PRN", "")).strip()
        roll_no = str(row.get("Roll_No", "")).strip()
        full_name = str(row.get("Full_Name", "")).strip()
        dept_code = str(row.get("Department_Code", "")).strip().upper()
        sem_val = row.get("Semester", 5)
        division = str(row.get("Division", "A")).strip() or "A"

        row_errs = []
        if not prn or prn.lower() == "nan":
            row_errs.append("Missing PRN")
        elif prn in existing_prns:
            row_errs.append(f"Duplicate PRN already in database ({prn})")
        elif prn in seen_in_file:
            row_errs.append(f"Duplicate PRN inside uploaded file ({prn})")
        else:
            seen_in_file.add(prn)

        if not roll_no or roll_no.lower() == "nan":
            row_errs.append("Missing Roll_No")
        if not full_name or full_name.lower() == "nan":
            row_errs.append("Missing Full_Name")
        if dept_code not in depts:
            row_errs.append(f"Unknown Department_Code ({dept_code})")
        try:
            sem_int = int(sem_val)
            if sem_int < 1 or sem_int > 8:
                row_errs.append("Semester must be between 1 and 8")
        except Exception:
            sem_int = 5
            row_errs.append("Invalid Semester")

        if row_errs:
            validation_errors.append({"row": row_num, "prn": prn, "errors": row_errs})
        else:
            valid_rows.append({
                "student_code": str(row.get("Student_ID") or f"STU-{prn[-6:]}").strip(),
                "prn": prn,
                "roll_no": roll_no,
                "full_name": full_name,
                "email": str(row.get("Email")).strip() if pd.notna(row.get("Email")) else None,
                "department_id": depts[dept_code],
                "academic_year_id": current_yr.id,
                "current_semester": sem_int,
                "division": division,
            })

    if commit and not validation_errors:
        created_count = 0
        for item in valid_rows:
            s = Student(**item, enrollment_status="active")
            db.add(s)
            created_count += 1
        record_audit(db, action="STUDENTS_BULK_IMPORTED", entity_type="student", user=current_user, details={"count": created_count})
        db.commit()
        return {"committed": True, "imported_count": created_count, "errors": []}

    return {
        "committed": False,
        "valid_count": len(valid_rows),
        "error_count": len(validation_errors),
        "errors": validation_errors,
        "preview": valid_rows[:20],
    }


@router.get("/students/export")
def export_students(
    department_id: Optional[int] = None,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Student).options(joinedload(Student.department), joinedload(Student.academic_year))
    if department_id:
        q = q.filter(Student.department_id == department_id)
    rows = q.order_by(Student.id).all()
    data = [
        {
            "Student_ID": s.student_code,
            "PRN": s.prn,
            "Roll_No": s.roll_no,
            "Full_Name": s.full_name,
            "Email": s.email or "",
            "Department_Code": s.department.code if s.department else "",
            "Academic_Year": s.academic_year.label if s.academic_year else "",
            "Semester": s.current_semester,
            "Division": s.division,
            "Status": s.enrollment_status,
        }
        for s in rows
    ]
    df = pd.DataFrame(data)
    buf = io.StringIO()
    df.to_csv(buf, index=False)
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=outcomeiq_students.csv"},
    )


# --- Course Outcomes, Program Outcomes, Program Specific Outcomes ---

@router.get("/courses/{course_id}/outcomes")
def get_course_outcomes(course_id: int, _: User = Depends(get_current_user), db: Session = Depends(get_db)):
    cos = (
        db.query(CourseOutcome)
        .filter(CourseOutcome.course_id == course_id)
        .order_by(CourseOutcome.co_code, CourseOutcome.version.desc())
        .all()
    )
    return cos


@router.post("/outcomes/recommend-blooms")
def recommend_blooms(payload: BloomsRecommendRequest, _: User = Depends(get_current_user)):
    return r_client.recommend_blooms(payload.text)


@router.post("/outcomes/co", status_code=201)
def create_course_outcome(
    payload: CourseOutcomeCreate,
    current_user: User = Depends(require_roles(["admin", "faculty"])),
    db: Session = Depends(get_db),
):
    course = db.query(Course).filter(Course.id == payload.course_id).first()
    if not course:
        raise HTTPException(status_code=404, detail="Course not found.")

    blooms_rec = r_client.recommend_blooms(payload.description)
    existing_ver = (
        db.query(func.max(CourseOutcome.version))
        .filter(
            CourseOutcome.course_id == payload.course_id,
            CourseOutcome.academic_year_id == payload.academic_year_id,
            CourseOutcome.co_code == payload.co_code.upper().strip(),
        )
        .scalar()
        or 0
    )

    co = CourseOutcome(
        course_id=payload.course_id,
        academic_year_id=payload.academic_year_id,
        co_code=payload.co_code.upper().strip(),
        description=payload.description.strip(),
        blooms_level=payload.blooms_level,
        recommended_blooms_level=blooms_rec.get("recommended_level"),
        attainment_target=payload.attainment_target,
        version=existing_ver + 1,
        approval_status="approved",
        created_by=current_user.id,
    )
    db.add(co)
    record_audit(db, action="CO_CREATED", entity_type="course_outcome", user=current_user, details={"co_code": co.co_code, "course_id": co.course_id})
    db.commit()
    db.refresh(co)
    return co


@router.patch("/outcomes/co/{co_id}")
def update_course_outcome(
    co_id: int,
    payload: CourseOutcomeUpdate,
    current_user: User = Depends(require_roles(["admin", "faculty"])),
    db: Session = Depends(get_db),
):
    co = db.query(CourseOutcome).filter(CourseOutcome.id == co_id).first()
    if not co:
        raise HTTPException(status_code=404, detail="Course Outcome not found.")
    for field, val in payload.model_dump(exclude_unset=True).items():
        setattr(co, field, val)
    record_audit(db, action="CO_UPDATED", entity_type="course_outcome", entity_id=str(co_id), user=current_user)
    db.commit()
    db.refresh(co)
    return co


@router.get("/outcomes/po")
def list_program_outcomes(_: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return (
        db.query(ProgramOutcome)
        .filter(ProgramOutcome.is_active.is_(True))
        .order_by(ProgramOutcome.id)
        .all()
    )


@router.patch("/outcomes/po/{po_id}")
def update_program_outcome(
    po_id: int,
    payload: PoUpdateRequest,
    admin_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    po = db.query(ProgramOutcome).filter(ProgramOutcome.id == po_id).first()
    if not po:
        raise HTTPException(status_code=404, detail="Program Outcome not found.")
    # Preserve historical version when modifying description
    if payload.description and payload.description != po.description:
        po.is_active = False
        new_po = ProgramOutcome(
            code=po.code,
            title=payload.title or po.title,
            description=payload.description,
            framework_version=po.framework_version + 1,
            is_active=True,
        )
        db.add(new_po)
        db.flush()
        record_audit(db, action="PO_VERSIONED", entity_type="program_outcome", entity_id=str(new_po.id), user=admin_user)
        db.commit()
        db.refresh(new_po)
        return new_po

    for field, val in payload.model_dump(exclude_unset=True).items():
        setattr(po, field, val)
    record_audit(db, action="PO_UPDATED", entity_type="program_outcome", entity_id=str(po_id), user=admin_user)
    db.commit()
    db.refresh(po)
    return po


@router.get("/outcomes/pso")
def list_program_specific_outcomes(
    department_id: Optional[int] = None,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(ProgramSpecificOutcome).filter(ProgramSpecificOutcome.is_active.is_(True))
    if department_id:
        q = q.filter(or_(ProgramSpecificOutcome.department_id == department_id, ProgramSpecificOutcome.department_id.is_(None)))
    return q.order_by(ProgramSpecificOutcome.id).all()


@router.patch("/outcomes/pso/{pso_id}")
def update_pso(
    pso_id: int,
    payload: PoUpdateRequest,
    admin_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    pso = db.query(ProgramSpecificOutcome).filter(ProgramSpecificOutcome.id == pso_id).first()
    if not pso:
        raise HTTPException(status_code=404, detail="PSO not found.")
    if payload.description and payload.description != pso.description:
        pso.is_active = False
        new_pso = ProgramSpecificOutcome(
            department_id=pso.department_id,
            code=pso.code,
            title=payload.title or pso.title,
            description=payload.description,
            framework_version=pso.framework_version + 1,
            is_active=True,
        )
        db.add(new_pso)
        db.flush()
        record_audit(db, action="PSO_VERSIONED", entity_type="program_specific_outcome", entity_id=str(new_pso.id), user=admin_user)
        db.commit()
        db.refresh(new_pso)
        return new_pso

    for field, val in payload.model_dump(exclude_unset=True).items():
        setattr(pso, field, val)
    db.commit()
    db.refresh(pso)
    return pso
