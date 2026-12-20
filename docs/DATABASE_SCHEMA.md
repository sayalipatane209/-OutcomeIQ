# OutcomeIQ Database Schema

OutcomeIQ uses a normalized **PostgreSQL 17** database defined in [001_initial_schema.sql](file:///c:/Users/adity/OneDrive/Desktop/Nexa/OutcomeIQ/database/migrations/001_initial_schema.sql) with Row-Level Security policies in [002_rls_policies.sql](file:///c:/Users/adity/OneDrive/Desktop/Nexa/OutcomeIQ/database/migrations/002_rls_policies.sql).

## Entity Relationship Diagram

```mermaid
erDiagram
    DEPARTMENTS ||--o{ COURSES : offers
    DEPARTMENTS ||--o{ STUDENTS : belongs_to
    ACADEMIC_YEARS ||--o{ SEMESTERS : contains
    ACADEMIC_YEARS ||--o{ COURSES : schedules
    USERS ||--|| PROFILES : has
    USERS ||--o{ FACULTY_COURSES : teaches
    COURSES ||--o{ FACULTY_COURSES : assigned_to
    STUDENTS ||--o{ ENROLLMENTS : registers
    COURSES ||--o{ ENROLLMENTS : has
    COURSES ||--o{ COURSE_OUTCOMES : defines
    COURSES ||--o{ ASSESSMENTS : conducts
    ASSESSMENTS ||--o{ ASSESSMENT_QUESTIONS : contains
    ASSESSMENT_QUESTIONS ||--o{ QUESTION_CO_MAPPINGS : maps_to
    COURSE_OUTCOMES ||--o{ QUESTION_CO_MAPPINGS : assessed_by
    ASSESSMENTS ||--o{ STUDENT_MARKS : records
    STUDENTS ||--o{ STUDENT_MARKS : earns
    COURSES ||--o{ MAPPING_VERSIONS : versions
    MAPPING_VERSIONS ||--o{ CO_PO_MAPPINGS : holds
    MAPPING_VERSIONS ||--o{ CO_PSO_MAPPINGS : holds
    MAPPING_VERSIONS ||--o{ MAPPING_APPROVALS : audited_by
    ATTAINMENT_POLICIES ||--o{ ATTAINMENT_RUNS : governs
    ATTAINMENT_RUNS ||--o{ CO_ATTAINMENT : produces
    ATTAINMENT_RUNS ||--o{ PO_ATTAINMENT : produces
    ATTAINMENT_RUNS ||--o{ PSO_ATTAINMENT : produces
    ML_MODELS ||--o{ ML_PREDICTIONS : infers
```

## Core Table Groups (38 Tables)

- **Identity & Access:** `users`, `profiles`, `institution_settings`, `audit_logs`, `notifications`
- **Academic Structure:** `departments`, `academic_years`, `semesters`, `courses`, `faculty_courses`, `students`, `enrollments`
- **Outcomes & Mappings:** `course_outcomes`, `program_outcomes`, `program_specific_outcomes`, `mapping_versions`, `co_po_mappings`, `co_pso_mappings`, `mapping_approvals`
- **Assessments & OCR:** `assessments`, `assessment_questions`, `question_co_mappings`, `student_marks`, `ocr_uploads`, `ocr_results`, `surveys`, `survey_responses`
- **Attainment & ML:** `attainment_policies`, `attainment_runs`, `co_attainment`, `po_attainment`, `pso_attainment`, `ml_models`, `ml_predictions`
- **Operations & Storage:** `reports`, `cloud_files`, `processing_jobs`, `improvement_actions`

## Row-Level Security (RLS)

The backend injects `app.current_user_id` and `app.current_user_role` per request session via `apply_rls_context()` in [database.py](file:///c:/Users/adity/OneDrive/Desktop/Nexa/OutcomeIQ/backend/app/core/database.py). RLS enforces:
- `profiles`: self or `admin`
- `cloud_files`: `admin`, file owner (`uploaded_by`), or department-scoped staff
- `notifications`: recipient (`user_id`), role target (`role_target`), or `admin`
- `audit_logs`: `admin` and `hod` read oversight only
