import uuid
from datetime import datetime, date
from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    BigInteger,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.core.database import Base


class InstitutionSetting(Base):
    __tablename__ = "institution_settings"

    id = Column(Integer, primary_key=True, index=True)
    institution_name = Column(String(255), nullable=False)
    department_default = Column(String(255), nullable=False)
    tagline = Column(String(255), nullable=False)
    project_title = Column(Text, nullable=False)
    academic_year_default = Column(String(32), nullable=False)
    storage_mode = Column(String(32), nullable=False, default="local")
    extra_config = Column(JSONB, nullable=False, default=dict)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class Department(Base):
    __tablename__ = "departments"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(32), unique=True, nullable=False)
    name = Column(String(255), unique=True, nullable=False)
    hod_name = Column(String(255))
    description = Column(Text)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class User(Base):
    __tablename__ = "users"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email = Column(String(255), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(32), nullable=False)
    is_active = Column(Boolean, nullable=False, default=True)
    is_demo = Column(Boolean, nullable=False, default=False)
    reset_token = Column(String(255))
    reset_token_expires_at = Column(DateTime(timezone=True))
    last_login_at = Column(DateTime(timezone=True))
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    profile = relationship("Profile", back_populates="user", uselist=False, cascade="all, delete-orphan")


class Profile(Base):
    __tablename__ = "profiles"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    full_name = Column(String(255), nullable=False)
    phone = Column(String(40))
    designation = Column(String(120))
    department_id = Column(Integer, ForeignKey("departments.id", ondelete="SET NULL"))
    avatar_url = Column(Text)
    preferences = Column(JSONB, nullable=False, default=dict)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    user = relationship("User", back_populates="profile")
    department = relationship("Department")


class AcademicYear(Base):
    __tablename__ = "academic_years"

    id = Column(Integer, primary_key=True, index=True)
    label = Column(String(32), unique=True, nullable=False)
    start_date = Column(Date, nullable=False)
    end_date = Column(Date, nullable=False)
    is_current = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class Semester(Base):
    __tablename__ = "semesters"

    id = Column(Integer, primary_key=True, index=True)
    academic_year_id = Column(Integer, ForeignKey("academic_years.id", ondelete="CASCADE"), nullable=False)
    number = Column(Integer, nullable=False)
    name = Column(String(64), nullable=False)
    is_current = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class Course(Base):
    __tablename__ = "courses"

    id = Column(Integer, primary_key=True, index=True)
    department_id = Column(Integer, ForeignKey("departments.id", ondelete="RESTRICT"), nullable=False)
    academic_year_id = Column(Integer, ForeignKey("academic_years.id", ondelete="RESTRICT"), nullable=False)
    semester_id = Column(Integer, ForeignKey("semesters.id", ondelete="RESTRICT"), nullable=False)
    code = Column(String(32), nullable=False)
    title = Column(String(255), nullable=False)
    credits = Column(Integer, nullable=False, default=4)
    syllabus_text = Column(Text)
    description = Column(Text)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    department = relationship("Department")
    academic_year = relationship("AcademicYear")
    semester = relationship("Semester")


class FacultyCourse(Base):
    __tablename__ = "faculty_courses"

    id = Column(Integer, primary_key=True, index=True)
    faculty_user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    course_id = Column(Integer, ForeignKey("courses.id", ondelete="CASCADE"), nullable=False)
    academic_year_id = Column(Integer, ForeignKey("academic_years.id", ondelete="CASCADE"), nullable=False)
    is_primary = Column(Boolean, nullable=False, default=True)
    assigned_at = Column(DateTime(timezone=True), server_default=func.now())


class Student(Base):
    __tablename__ = "students"

    id = Column(Integer, primary_key=True, index=True)
    student_code = Column(String(40), unique=True, nullable=False)
    prn = Column(String(40), unique=True, nullable=False, index=True)
    roll_no = Column(String(32), nullable=False)
    full_name = Column(String(255), nullable=False)
    email = Column(String(255))
    department_id = Column(Integer, ForeignKey("departments.id", ondelete="RESTRICT"), nullable=False)
    academic_year_id = Column(Integer, ForeignKey("academic_years.id", ondelete="RESTRICT"), nullable=False)
    current_semester = Column(Integer, nullable=False)
    division = Column(String(16), nullable=False, default="A")
    enrollment_status = Column(String(32), nullable=False, default="active")
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    department = relationship("Department")
    academic_year = relationship("AcademicYear")


class Enrollment(Base):
    __tablename__ = "enrollments"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id", ondelete="CASCADE"), nullable=False)
    course_id = Column(Integer, ForeignKey("courses.id", ondelete="CASCADE"), nullable=False)
    academic_year_id = Column(Integer, ForeignKey("academic_years.id", ondelete="CASCADE"), nullable=False)
    semester_id = Column(Integer, ForeignKey("semesters.id", ondelete="CASCADE"), nullable=False)
    status = Column(String(32), nullable=False, default="enrolled")
    enrolled_at = Column(DateTime(timezone=True), server_default=func.now())


class CourseOutcome(Base):
    __tablename__ = "course_outcomes"

    id = Column(Integer, primary_key=True, index=True)
    course_id = Column(Integer, ForeignKey("courses.id", ondelete="CASCADE"), nullable=False)
    academic_year_id = Column(Integer, ForeignKey("academic_years.id", ondelete="CASCADE"), nullable=False)
    co_code = Column(String(16), nullable=False)
    description = Column(Text, nullable=False)
    blooms_level = Column(String(32), nullable=False)
    recommended_blooms_level = Column(String(32))
    attainment_target = Column(Numeric(5, 2), nullable=False, default=60.0)
    version = Column(Integer, nullable=False, default=1)
    approval_status = Column(String(32), nullable=False, default="approved")
    created_by = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class ProgramOutcome(Base):
    __tablename__ = "program_outcomes"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(16), nullable=False)
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=False)
    framework_version = Column(Integer, nullable=False, default=1)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class ProgramSpecificOutcome(Base):
    __tablename__ = "program_specific_outcomes"

    id = Column(Integer, primary_key=True, index=True)
    department_id = Column(Integer, ForeignKey("departments.id", ondelete="CASCADE"))
    code = Column(String(16), nullable=False)
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=False)
    framework_version = Column(Integer, nullable=False, default=1)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class Assessment(Base):
    __tablename__ = "assessments"

    id = Column(Integer, primary_key=True, index=True)
    course_id = Column(Integer, ForeignKey("courses.id", ondelete="CASCADE"), nullable=False)
    academic_year_id = Column(Integer, ForeignKey("academic_years.id", ondelete="CASCADE"), nullable=False)
    semester_id = Column(Integer, ForeignKey("semesters.id", ondelete="CASCADE"), nullable=False)
    title = Column(String(255), nullable=False)
    assessment_type = Column(String(64), nullable=False)
    max_marks = Column(Numeric(6, 2), nullable=False)
    weight_percentage = Column(Numeric(5, 2), nullable=False, default=25.0)
    assessment_date = Column(Date)
    absent_policy = Column(String(32), nullable=False, default="exclude")
    created_by = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    questions = relationship("AssessmentQuestion", back_populates="assessment", cascade="all, delete-orphan")


class AssessmentQuestion(Base):
    __tablename__ = "assessment_questions"

    id = Column(Integer, primary_key=True, index=True)
    assessment_id = Column(Integer, ForeignKey("assessments.id", ondelete="CASCADE"), nullable=False)
    question_no = Column(String(32), nullable=False)
    question_text = Column(Text, nullable=False)
    max_marks = Column(Numeric(6, 2), nullable=False)
    suggested_co_id = Column(Integer, ForeignKey("course_outcomes.id", ondelete="SET NULL"))
    suggested_blooms = Column(String(32))
    similarity_score = Column(Numeric(6, 4))
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    assessment = relationship("Assessment", back_populates="questions")
    co_mappings = relationship("QuestionCoMapping", back_populates="question", cascade="all, delete-orphan")


class QuestionCoMapping(Base):
    __tablename__ = "question_co_mappings"

    id = Column(Integer, primary_key=True, index=True)
    question_id = Column(Integer, ForeignKey("assessment_questions.id", ondelete="CASCADE"), nullable=False)
    course_outcome_id = Column(Integer, ForeignKey("course_outcomes.id", ondelete="CASCADE"), nullable=False)
    allocation_weight = Column(Numeric(5, 4), nullable=False, default=1.0)
    is_ai_suggested = Column(Boolean, nullable=False, default=False)
    approved_by_faculty = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    question = relationship("AssessmentQuestion", back_populates="co_mappings")


class OcrUpload(Base):
    __tablename__ = "ocr_uploads"

    id = Column(Integer, primary_key=True, index=True)
    course_id = Column(Integer, ForeignKey("courses.id", ondelete="SET NULL"))
    assessment_id = Column(Integer, ForeignKey("assessments.id", ondelete="SET NULL"))
    filename = Column(String(255), nullable=False)
    original_filename = Column(String(255), nullable=False)
    mime_type = Column(String(120), nullable=False)
    file_size = Column(BigInteger, nullable=False)
    storage_path = Column(Text, nullable=False)
    storage_provider = Column(String(32), nullable=False, default="local")
    status = Column(String(32), nullable=False, default="pending")
    uploaded_by = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    result = relationship("OcrResult", back_populates="upload", uselist=False, cascade="all, delete-orphan")


class OcrResult(Base):
    __tablename__ = "ocr_results"

    id = Column(Integer, primary_key=True, index=True)
    ocr_upload_id = Column(Integer, ForeignKey("ocr_uploads.id", ondelete="CASCADE"), unique=True, nullable=False)
    raw_text = Column(Text, nullable=False, default="")
    extracted_rows = Column(JSONB, nullable=False, default=list)
    corrected_rows = Column(JSONB)
    average_confidence = Column(Numeric(5, 2), nullable=False, default=0.0)
    warnings = Column(JSONB, nullable=False, default=list)
    confirmed_by = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    confirmed_at = Column(DateTime(timezone=True))
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    upload = relationship("OcrUpload", back_populates="result")


class StudentMark(Base):
    __tablename__ = "student_marks"

    id = Column(Integer, primary_key=True, index=True)
    assessment_id = Column(Integer, ForeignKey("assessments.id", ondelete="CASCADE"), nullable=False)
    question_id = Column(Integer, ForeignKey("assessment_questions.id", ondelete="CASCADE"))
    student_id = Column(Integer, ForeignKey("students.id", ondelete="CASCADE"), nullable=False)
    marks_obtained = Column(Numeric(6, 2))
    is_absent = Column(Boolean, nullable=False, default=False)
    source = Column(String(32), nullable=False, default="manual")
    ocr_job_id = Column(Integer, ForeignKey("ocr_uploads.id", ondelete="SET NULL"))
    updated_by = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class MappingVersion(Base):
    __tablename__ = "mapping_versions"

    id = Column(Integer, primary_key=True, index=True)
    course_id = Column(Integer, ForeignKey("courses.id", ondelete="CASCADE"), nullable=False)
    academic_year_id = Column(Integer, ForeignKey("academic_years.id", ondelete="CASCADE"), nullable=False)
    version_number = Column(Integer, nullable=False, default=1)
    status = Column(String(32), nullable=False, default="draft")
    is_active_approved = Column(Boolean, nullable=False, default=False)
    created_by = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    submitted_at = Column(DateTime(timezone=True))
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class CoPoMapping(Base):
    __tablename__ = "co_po_mappings"

    id = Column(Integer, primary_key=True, index=True)
    course_id = Column(Integer, ForeignKey("courses.id", ondelete="CASCADE"), nullable=False)
    course_outcome_id = Column(Integer, ForeignKey("course_outcomes.id", ondelete="CASCADE"), nullable=False)
    program_outcome_id = Column(Integer, ForeignKey("program_outcomes.id", ondelete="CASCADE"), nullable=False)
    mapping_version_id = Column(Integer, ForeignKey("mapping_versions.id", ondelete="CASCADE"), nullable=False)
    strength = Column(Integer, nullable=False, default=0)
    ai_suggested_strength = Column(Integer)
    ai_similarity_score = Column(Numeric(6, 4))
    ai_explanation = Column(Text)
    is_manual_override = Column(Boolean, nullable=False, default=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class CoPsoMapping(Base):
    __tablename__ = "co_pso_mappings"

    id = Column(Integer, primary_key=True, index=True)
    course_id = Column(Integer, ForeignKey("courses.id", ondelete="CASCADE"), nullable=False)
    course_outcome_id = Column(Integer, ForeignKey("course_outcomes.id", ondelete="CASCADE"), nullable=False)
    pso_id = Column(Integer, ForeignKey("program_specific_outcomes.id", ondelete="CASCADE"), nullable=False)
    mapping_version_id = Column(Integer, ForeignKey("mapping_versions.id", ondelete="CASCADE"), nullable=False)
    strength = Column(Integer, nullable=False, default=0)
    ai_suggested_strength = Column(Integer)
    ai_similarity_score = Column(Numeric(6, 4))
    ai_explanation = Column(Text)
    is_manual_override = Column(Boolean, nullable=False, default=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class MappingApproval(Base):
    __tablename__ = "mapping_approvals"

    id = Column(Integer, primary_key=True, index=True)
    mapping_version_id = Column(Integer, ForeignKey("mapping_versions.id", ondelete="CASCADE"), nullable=False)
    reviewer_user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    decision = Column(String(32), nullable=False)
    comments = Column(Text)
    reviewed_at = Column(DateTime(timezone=True), server_default=func.now())


class AttainmentPolicy(Base):
    __tablename__ = "attainment_policies"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(120), nullable=False)
    department_id = Column(Integer, ForeignKey("departments.id", ondelete="CASCADE"))
    academic_year_id = Column(Integer, ForeignKey("academic_years.id", ondelete="CASCADE"))
    co_score_threshold_pct = Column(Numeric(5, 2), nullable=False, default=60.0)
    level3_pct = Column(Numeric(5, 2), nullable=False, default=70.0)
    level2_pct = Column(Numeric(5, 2), nullable=False, default=60.0)
    level1_pct = Column(Numeric(5, 2), nullable=False, default=50.0)
    internal_weight_pct = Column(Numeric(5, 2), nullable=False, default=30.0)
    external_weight_pct = Column(Numeric(5, 2), nullable=False, default=70.0)
    direct_weight_pct = Column(Numeric(5, 2), nullable=False, default=80.0)
    indirect_weight_pct = Column(Numeric(5, 2), nullable=False, default=20.0)
    missing_indirect_policy = Column(String(32), nullable=False, default="direct_only")
    dept_aggregation_mode = Column(String(32), nullable=False, default="credit_weighted")
    mapping_threshold_1 = Column(Numeric(5, 4), nullable=False, default=0.12)
    mapping_threshold_2 = Column(Numeric(5, 4), nullable=False, default=0.25)
    mapping_threshold_3 = Column(Numeric(5, 4), nullable=False, default=0.42)
    version = Column(Integer, nullable=False, default=1)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class AttainmentRun(Base):
    __tablename__ = "attainment_runs"

    id = Column(Integer, primary_key=True, index=True)
    course_id = Column(Integer, ForeignKey("courses.id", ondelete="CASCADE"))
    department_id = Column(Integer, ForeignKey("departments.id", ondelete="CASCADE"))
    academic_year_id = Column(Integer, ForeignKey("academic_years.id", ondelete="CASCADE"), nullable=False)
    policy_id = Column(Integer, ForeignKey("attainment_policies.id", ondelete="RESTRICT"), nullable=False)
    mapping_version_id = Column(Integer, ForeignKey("mapping_versions.id", ondelete="SET NULL"))
    formula_version = Column(String(32), nullable=False, default="R-OBE-1.0")
    run_scope = Column(String(32), nullable=False, default="course")
    status = Column(String(32), nullable=False, default="completed")
    warnings = Column(JSONB, nullable=False, default=list)
    executed_by = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    executed_at = Column(DateTime(timezone=True), server_default=func.now())


class CoAttainment(Base):
    __tablename__ = "co_attainment"

    id = Column(Integer, primary_key=True, index=True)
    attainment_run_id = Column(Integer, ForeignKey("attainment_runs.id", ondelete="CASCADE"), nullable=False)
    course_id = Column(Integer, ForeignKey("courses.id", ondelete="CASCADE"), nullable=False)
    course_outcome_id = Column(Integer, ForeignKey("course_outcomes.id", ondelete="CASCADE"), nullable=False)
    eligible_students = Column(Integer, nullable=False, default=0)
    students_meeting_target = Column(Integer, nullable=False, default=0)
    internal_pct = Column(Numeric(6, 2))
    external_pct = Column(Numeric(6, 2))
    direct_pct = Column(Numeric(6, 2))
    indirect_pct = Column(Numeric(6, 2))
    final_pct = Column(Numeric(6, 2))
    attainment_level = Column(Integer)
    target_pct = Column(Numeric(6, 2), nullable=False, default=60.0)
    target_met = Column(Boolean)
    calculation_breakdown = Column(JSONB, nullable=False, default=dict)
    data_status = Column(String(32), nullable=False, default="complete")
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class PoAttainment(Base):
    __tablename__ = "po_attainment"

    id = Column(Integer, primary_key=True, index=True)
    attainment_run_id = Column(Integer, ForeignKey("attainment_runs.id", ondelete="CASCADE"), nullable=False)
    department_id = Column(Integer, ForeignKey("departments.id", ondelete="CASCADE"), nullable=False)
    course_id = Column(Integer, ForeignKey("courses.id", ondelete="CASCADE"))
    program_outcome_id = Column(Integer, ForeignKey("program_outcomes.id", ondelete="CASCADE"), nullable=False)
    attainment_pct = Column(Numeric(6, 2))
    attainment_level = Column(Integer)
    target_pct = Column(Numeric(6, 2), nullable=False, default=60.0)
    attainment_gap = Column(Numeric(6, 2))
    calculation_breakdown = Column(JSONB, nullable=False, default=dict)
    data_status = Column(String(32), nullable=False, default="complete")
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class PsoAttainment(Base):
    __tablename__ = "pso_attainment"

    id = Column(Integer, primary_key=True, index=True)
    attainment_run_id = Column(Integer, ForeignKey("attainment_runs.id", ondelete="CASCADE"), nullable=False)
    department_id = Column(Integer, ForeignKey("departments.id", ondelete="CASCADE"), nullable=False)
    course_id = Column(Integer, ForeignKey("courses.id", ondelete="CASCADE"))
    pso_id = Column(Integer, ForeignKey("program_specific_outcomes.id", ondelete="CASCADE"), nullable=False)
    attainment_pct = Column(Numeric(6, 2))
    attainment_level = Column(Integer)
    target_pct = Column(Numeric(6, 2), nullable=False, default=60.0)
    attainment_gap = Column(Numeric(6, 2))
    calculation_breakdown = Column(JSONB, nullable=False, default=dict)
    data_status = Column(String(32), nullable=False, default="complete")
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class Survey(Base):
    __tablename__ = "surveys"

    id = Column(Integer, primary_key=True, index=True)
    course_id = Column(Integer, ForeignKey("courses.id", ondelete="CASCADE"), nullable=False)
    academic_year_id = Column(Integer, ForeignKey("academic_years.id", ondelete="CASCADE"), nullable=False)
    title = Column(String(255), nullable=False)
    survey_type = Column(String(32), nullable=False, default="course_exit")
    max_scale = Column(Integer, nullable=False, default=5)
    status = Column(String(32), nullable=False, default="active")
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class SurveyResponse(Base):
    __tablename__ = "survey_responses"

    id = Column(Integer, primary_key=True, index=True)
    survey_id = Column(Integer, ForeignKey("surveys.id", ondelete="CASCADE"), nullable=False)
    course_outcome_id = Column(Integer, ForeignKey("course_outcomes.id", ondelete="CASCADE"), nullable=False)
    student_id = Column(Integer, ForeignKey("students.id", ondelete="SET NULL"))
    rating_value = Column(Numeric(5, 2), nullable=False)
    normalized_pct = Column(Numeric(6, 2), nullable=False)
    submitted_at = Column(DateTime(timezone=True), server_default=func.now())


class MlModel(Base):
    __tablename__ = "ml_models"

    id = Column(Integer, primary_key=True, index=True)
    model_name = Column(String(120), nullable=False)
    algorithm = Column(String(64), nullable=False)
    model_version = Column(String(32), nullable=False)
    artifact_path = Column(Text, nullable=False)
    dataset_size = Column(Integer, nullable=False)
    train_size = Column(Integer, nullable=False)
    test_size = Column(Integer, nullable=False)
    accuracy = Column(Numeric(6, 4), nullable=False)
    macro_precision = Column(Numeric(6, 4), nullable=False)
    macro_recall = Column(Numeric(6, 4), nullable=False)
    macro_f1 = Column(Numeric(6, 4), nullable=False)
    confusion_matrix = Column(JSONB, nullable=False)
    feature_importance = Column(JSONB, nullable=False)
    class_distribution = Column(JSONB, nullable=False)
    is_active = Column(Boolean, nullable=False, default=False)
    trained_by = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    trained_at = Column(DateTime(timezone=True), server_default=func.now())


class MlPrediction(Base):
    __tablename__ = "ml_predictions"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id", ondelete="SET NULL"))
    course_id = Column(Integer, ForeignKey("courses.id", ondelete="SET NULL"))
    model_id = Column(Integer, ForeignKey("ml_models.id", ondelete="CASCADE"), nullable=False)
    input_features = Column(JSONB, nullable=False)
    predicted_level = Column(Integer, nullable=False)
    probabilities = Column(JSONB, nullable=False)
    risk_level = Column(String(32), nullable=False)
    contributing_factors = Column(JSONB, nullable=False, default=list)
    suggested_actions = Column(JSONB, nullable=False, default=list)
    predicted_by = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class Report(Base):
    __tablename__ = "reports"

    id = Column(Integer, primary_key=True, index=True)
    report_number = Column(String(64), unique=True, nullable=False)
    report_type = Column(String(64), nullable=False)
    title = Column(String(255), nullable=False)
    department_id = Column(Integer, ForeignKey("departments.id", ondelete="SET NULL"))
    course_id = Column(Integer, ForeignKey("courses.id", ondelete="SET NULL"))
    student_id = Column(Integer, ForeignKey("students.id", ondelete="SET NULL"))
    academic_year_id = Column(Integer, ForeignKey("academic_years.id", ondelete="SET NULL"))
    attainment_run_id = Column(Integer, ForeignKey("attainment_runs.id", ondelete="SET NULL"))
    pdf_storage_path = Column(Text)
    excel_storage_path = Column(Text)
    storage_provider = Column(String(32), nullable=False, default="local")
    approval_status = Column(String(32), nullable=False, default="generated")
    metadata_json = Column("metadata", JSONB, nullable=False, default=dict)
    generated_by = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class CloudFile(Base):
    __tablename__ = "cloud_files"

    id = Column(Integer, primary_key=True, index=True)
    bucket_name = Column(String(120), nullable=False, default="outcomeiq-local")
    category = Column(String(64), nullable=False)
    filename = Column(String(255), nullable=False)
    original_filename = Column(String(255), nullable=False)
    mime_type = Column(String(120), nullable=False)
    file_size = Column(BigInteger, nullable=False)
    storage_path = Column(Text, nullable=False)
    storage_provider = Column(String(32), nullable=False, default="local")
    access_scope = Column(String(32), nullable=False, default="private")
    uploaded_by = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    metadata_json = Column("metadata", JSONB, nullable=False, default=dict)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class ProcessingJob(Base):
    __tablename__ = "processing_jobs"

    id = Column(Integer, primary_key=True, index=True)
    job_type = Column(String(64), nullable=False)
    status = Column(String(32), nullable=False, default="pending")
    current_stage = Column(String(120), nullable=False, default="Queued")
    total_stages = Column(Integer, nullable=False, default=1)
    progress_pct = Column(Integer, nullable=False, default=0)
    payload = Column(JSONB, nullable=False, default=dict)
    result = Column(JSONB)
    error_message = Column(Text)
    retry_count = Column(Integer, nullable=False, default=0)
    created_by = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class Notification(Base):
    __tablename__ = "notifications"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"))
    role_target = Column(String(32))
    title = Column(String(255), nullable=False)
    message = Column(Text, nullable=False)
    category = Column(String(64), nullable=False, default="system")
    severity = Column(String(32), nullable=False, default="info")
    link_url = Column(String(255))
    is_read = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class ImprovementAction(Base):
    __tablename__ = "improvement_actions"

    id = Column(Integer, primary_key=True, index=True)
    department_id = Column(Integer, ForeignKey("departments.id", ondelete="SET NULL"))
    course_id = Column(Integer, ForeignKey("courses.id", ondelete="CASCADE"))
    outcome_code = Column(String(32), nullable=False)
    gap_description = Column(Text, nullable=False)
    action_plan = Column(Text, nullable=False)
    responsible_faculty_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    target_date = Column(Date)
    status = Column(String(32), nullable=False, default="open")
    follow_up_notes = Column(Text)
    created_by = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    user_email = Column(String(255))
    action = Column(String(120), nullable=False)
    entity_type = Column(String(64), nullable=False)
    entity_id = Column(String(64))
    details = Column(JSONB, nullable=False, default=dict)
    ip_address = Column(String(64))
    created_at = Column(DateTime(timezone=True), server_default=func.now())
