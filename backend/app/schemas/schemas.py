from datetime import date, datetime
from typing import Any, Dict, List, Optional
from uuid import UUID
from pydantic import BaseModel, EmailStr, Field


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=4)


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str = Field(min_length=8)


class UserCreateRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)
    role: str = Field(pattern="^(admin|faculty|hod)$")
    full_name: str = Field(min_length=2)
    designation: Optional[str] = None
    department_id: Optional[int] = None
    phone: Optional[str] = None


class ProfileUpdateRequest(BaseModel):
    full_name: Optional[str] = None
    phone: Optional[str] = None
    designation: Optional[str] = None
    department_id: Optional[int] = None
    preferences: Optional[Dict[str, Any]] = None


class DepartmentCreate(BaseModel):
    code: str = Field(min_length=2, max_length=32)
    name: str = Field(min_length=2, max_length=255)
    hod_name: Optional[str] = None
    description: Optional[str] = None


class AcademicYearCreate(BaseModel):
    label: str = Field(min_length=4, max_length=32)
    start_date: date
    end_date: date
    is_current: bool = False


class CourseCreate(BaseModel):
    department_id: int
    academic_year_id: int
    semester_id: int
    code: str = Field(min_length=2, max_length=32)
    title: str = Field(min_length=2, max_length=255)
    credits: int = Field(default=4, ge=1, le=10)
    syllabus_text: Optional[str] = None
    description: Optional[str] = None
    faculty_user_id: Optional[UUID] = None


class StudentCreate(BaseModel):
    student_code: Optional[str] = None
    prn: str = Field(min_length=4, max_length=40)
    roll_no: str = Field(min_length=1, max_length=32)
    full_name: str = Field(min_length=2, max_length=255)
    email: Optional[EmailStr] = None
    department_id: int
    academic_year_id: int
    current_semester: int = Field(ge=1, le=8)
    division: str = Field(default="A", max_length=16)
    enrollment_status: str = Field(default="active", pattern="^(active|archived|graduated)$")


class StudentUpdate(BaseModel):
    roll_no: Optional[str] = None
    full_name: Optional[str] = None
    email: Optional[EmailStr] = None
    department_id: Optional[int] = None
    academic_year_id: Optional[int] = None
    current_semester: Optional[int] = Field(default=None, ge=1, le=8)
    division: Optional[str] = None
    enrollment_status: Optional[str] = Field(default=None, pattern="^(active|archived|graduated)$")


class CourseOutcomeCreate(BaseModel):
    course_id: int
    academic_year_id: int
    co_code: str = Field(min_length=2, max_length=16)
    description: str = Field(min_length=5)
    blooms_level: str = Field(pattern="^(Remember|Understand|Apply|Analyze|Evaluate|Create)$")
    attainment_target: float = Field(default=60.0, ge=0, le=100)


class CourseOutcomeUpdate(BaseModel):
    description: Optional[str] = None
    blooms_level: Optional[str] = Field(default=None, pattern="^(Remember|Understand|Apply|Analyze|Evaluate|Create)$")
    attainment_target: Optional[float] = Field(default=None, ge=0, le=100)
    approval_status: Optional[str] = None


class BloomsRecommendRequest(BaseModel):
    text: str = Field(min_length=3)


class PoUpdateRequest(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    is_active: Optional[bool] = None


class QuestionCoMapItem(BaseModel):
    course_outcome_id: int
    allocation_weight: float = Field(default=1.0, gt=0, le=1.0)
    is_ai_suggested: bool = False


class QuestionCreateItem(BaseModel):
    question_no: str
    question_text: str
    max_marks: float = Field(gt=0)
    co_mappings: List[QuestionCoMapItem] = Field(default_factory=list)


class AssessmentCreate(BaseModel):
    course_id: int
    academic_year_id: int
    semester_id: int
    title: str = Field(min_length=2)
    assessment_type: str
    max_marks: float = Field(gt=0)
    weight_percentage: float = Field(default=25.0, ge=0, le=100)
    assessment_date: Optional[date] = None
    absent_policy: str = Field(default="exclude", pattern="^(exclude|zero)$")
    questions: List[QuestionCreateItem] = Field(default_factory=list)


class MarkEntryItem(BaseModel):
    student_id: int
    question_id: Optional[int] = None
    marks_obtained: Optional[float] = Field(default=None, ge=0)
    is_absent: bool = False


class MarksBulkUpsert(BaseModel):
    entries: List[MarkEntryItem]


class IdentifyCoRequest(BaseModel):
    course_id: int
    question_text: str = Field(min_length=3)
    assessment_title: Optional[str] = ""


class MappingGenerateRequest(BaseModel):
    course_id: int
    academic_year_id: Optional[int] = None
    threshold_1: Optional[float] = None
    threshold_2: Optional[float] = None
    threshold_3: Optional[float] = None


class MappingCellUpdate(BaseModel):
    course_outcome_id: int
    target_id: int
    target_type: str = Field(pattern="^(PO|PSO)$")
    strength: int = Field(ge=0, le=3)


class MappingUpdateRequest(BaseModel):
    cells: List[MappingCellUpdate]


class MappingApprovalRequest(BaseModel):
    decision: str = Field(pattern="^(approved|rejected)$")
    comments: Optional[str] = None


class AttainmentCalculateRequest(BaseModel):
    course_id: int
    academic_year_id: Optional[int] = None
    policy_id: Optional[int] = None
    include_department_po: bool = True


class PolicyCreateOrUpdate(BaseModel):
    name: str
    co_score_threshold_pct: float = Field(default=60.0, ge=0, le=100)
    level3_pct: float = Field(default=70.0, ge=0, le=100)
    level2_pct: float = Field(default=60.0, ge=0, le=100)
    level1_pct: float = Field(default=50.0, ge=0, le=100)
    internal_weight_pct: float = Field(default=30.0, ge=0, le=100)
    external_weight_pct: float = Field(default=70.0, ge=0, le=100)
    direct_weight_pct: float = Field(default=80.0, ge=0, le=100)
    indirect_weight_pct: float = Field(default=20.0, ge=0, le=100)
    missing_indirect_policy: str = Field(default="direct_only", pattern="^(direct_only|incomplete)$")
    dept_aggregation_mode: str = Field(default="credit_weighted", pattern="^(equal|credit_weighted)$")
    mapping_threshold_1: float = Field(default=0.12, ge=0, le=1)
    mapping_threshold_2: float = Field(default=0.25, ge=0, le=1)
    mapping_threshold_3: float = Field(default=0.42, ge=0, le=1)


class MlTrainRequest(BaseModel):
    dataset_path: Optional[str] = None
    seed: int = 2026


class MlPredictRequest(BaseModel):
    student_id: Optional[int] = None
    course_id: Optional[int] = None
    algorithm: Optional[str] = None
    prev_unit_test_pct: float = Field(ge=0, le=100)
    assignment_avg_pct: float = Field(ge=0, le=100)
    quiz_avg_pct: Optional[float] = Field(default=None, ge=0, le=100)
    practical_pct: float = Field(ge=0, le=100)
    prev_semester_gpa_pct: float = Field(ge=0, le=100)
    historical_co_avg_pct: float = Field(ge=0, le=100)
    assessment_completion_rate: float = Field(ge=0, le=100)


class ReportGenerateRequest(BaseModel):
    report_type: str
    title: Optional[str] = None
    department_id: Optional[int] = None
    course_id: Optional[int] = None
    student_id: Optional[int] = None
    academic_year_id: Optional[int] = None


class OcrConfirmRow(BaseModel):
    prn: Optional[str] = ""
    roll_no: Optional[str] = ""
    student_name: Optional[str] = ""
    is_absent: bool = False
    marks: Dict[str, Optional[float]] = Field(default_factory=dict)


class OcrConfirmRequest(BaseModel):
    assessment_id: int
    rows: List[OcrConfirmRow]


class ImprovementActionCreate(BaseModel):
    department_id: Optional[int] = None
    course_id: int
    outcome_code: str
    gap_description: str
    action_plan: str
    target_date: Optional[date] = None


class ImprovementActionUpdate(BaseModel):
    status: Optional[str] = Field(default=None, pattern="^(open|in_progress|completed|verified)$")
    follow_up_notes: Optional[str] = None
    action_plan: Optional[str] = None


class SurveyResponseInput(BaseModel):
    course_outcome_id: int
    student_id: Optional[int] = None
    rating_value: float = Field(ge=1, le=10)


class SettingsUpdateRequest(BaseModel):
    institution_name: Optional[str] = None
    department_default: Optional[str] = None
    tagline: Optional[str] = None
    academic_year_default: Optional[str] = None
    extra_config: Optional[Dict[str, Any]] = None
