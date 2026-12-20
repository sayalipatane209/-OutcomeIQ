-- OutcomeIQ Initial Normalized PostgreSQL Schema
-- Covers all core academic, OBE, OCR, R Analytics, ML, Cloud Storage, Notification, and Audit entities.

CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- 1. Institution & Settings
CREATE TABLE IF NOT EXISTS institution_settings (
    id SERIAL PRIMARY KEY,
    institution_name VARCHAR(255) NOT NULL DEFAULT 'Ashokrao Mane Group of Institutions (AMGOI), Kolhapur',
    department_default VARCHAR(255) NOT NULL DEFAULT 'Computer Science and Engineering',
    tagline VARCHAR(255) NOT NULL DEFAULT 'Transforming Academic Data into Intelligent Outcomes',
    project_title TEXT NOT NULL DEFAULT 'AI-Based CO-PO Mapping System Using R Language with Cloud Storage and Automation to Find Attainment Level',
    academic_year_default VARCHAR(32) NOT NULL DEFAULT '2026-27',
    storage_mode VARCHAR(32) NOT NULL DEFAULT 'local',
    extra_config JSONB NOT NULL DEFAULT '{}'::jsonb,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 2. Departments
CREATE TABLE IF NOT EXISTS departments (
    id SERIAL PRIMARY KEY,
    code VARCHAR(32) NOT NULL UNIQUE,
    name VARCHAR(255) NOT NULL UNIQUE,
    hod_name VARCHAR(255),
    description TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 3. Users & Profiles
CREATE TABLE IF NOT EXISTS users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email VARCHAR(255) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role VARCHAR(32) NOT NULL CHECK (role IN ('admin', 'faculty', 'hod')),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    is_demo BOOLEAN NOT NULL DEFAULT FALSE,
    reset_token VARCHAR(255),
    reset_token_expires_at TIMESTAMPTZ,
    last_login_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS profiles (
    id SERIAL PRIMARY KEY,
    user_id UUID NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,
    full_name VARCHAR(255) NOT NULL,
    phone VARCHAR(40),
    designation VARCHAR(120),
    department_id INTEGER REFERENCES departments(id) ON DELETE SET NULL,
    avatar_url TEXT,
    preferences JSONB NOT NULL DEFAULT '{"theme":"light","emailNotifications":true}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 4. Academic Years & Semesters
CREATE TABLE IF NOT EXISTS academic_years (
    id SERIAL PRIMARY KEY,
    label VARCHAR(32) NOT NULL UNIQUE,
    start_date DATE NOT NULL,
    end_date DATE NOT NULL,
    is_current BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS semesters (
    id SERIAL PRIMARY KEY,
    academic_year_id INTEGER NOT NULL REFERENCES academic_years(id) ON DELETE CASCADE,
    number INTEGER NOT NULL CHECK (number BETWEEN 1 AND 8),
    name VARCHAR(64) NOT NULL,
    is_current BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (academic_year_id, number)
);

-- 5. Courses & Faculty Assignments
CREATE TABLE IF NOT EXISTS courses (
    id SERIAL PRIMARY KEY,
    department_id INTEGER NOT NULL REFERENCES departments(id) ON DELETE RESTRICT,
    academic_year_id INTEGER NOT NULL REFERENCES academic_years(id) ON DELETE RESTRICT,
    semester_id INTEGER NOT NULL REFERENCES semesters(id) ON DELETE RESTRICT,
    code VARCHAR(32) NOT NULL,
    title VARCHAR(255) NOT NULL,
    credits INTEGER NOT NULL DEFAULT 4 CHECK (credits BETWEEN 1 AND 10),
    syllabus_text TEXT,
    description TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (code, academic_year_id, semester_id)
);

CREATE TABLE IF NOT EXISTS faculty_courses (
    id SERIAL PRIMARY KEY,
    faculty_user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    course_id INTEGER NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
    academic_year_id INTEGER NOT NULL REFERENCES academic_years(id) ON DELETE CASCADE,
    is_primary BOOLEAN NOT NULL DEFAULT TRUE,
    assigned_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (faculty_user_id, course_id, academic_year_id)
);

-- 6. Students & Enrollments
CREATE TABLE IF NOT EXISTS students (
    id SERIAL PRIMARY KEY,
    student_code VARCHAR(40) NOT NULL UNIQUE,
    prn VARCHAR(40) NOT NULL UNIQUE,
    roll_no VARCHAR(32) NOT NULL,
    full_name VARCHAR(255) NOT NULL,
    email VARCHAR(255),
    department_id INTEGER NOT NULL REFERENCES departments(id) ON DELETE RESTRICT,
    academic_year_id INTEGER NOT NULL REFERENCES academic_years(id) ON DELETE RESTRICT,
    current_semester INTEGER NOT NULL CHECK (current_semester BETWEEN 1 AND 8),
    division VARCHAR(16) NOT NULL DEFAULT 'A',
    enrollment_status VARCHAR(32) NOT NULL DEFAULT 'active' CHECK (enrollment_status IN ('active', 'archived', 'graduated')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS enrollments (
    id SERIAL PRIMARY KEY,
    student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
    course_id INTEGER NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
    academic_year_id INTEGER NOT NULL REFERENCES academic_years(id) ON DELETE CASCADE,
    semester_id INTEGER NOT NULL REFERENCES semesters(id) ON DELETE CASCADE,
    status VARCHAR(32) NOT NULL DEFAULT 'enrolled' CHECK (status IN ('enrolled', 'dropped', 'completed')),
    enrolled_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (student_id, course_id, academic_year_id)
);

-- 7. Course Outcomes, Program Outcomes, Program Specific Outcomes
CREATE TABLE IF NOT EXISTS course_outcomes (
    id SERIAL PRIMARY KEY,
    course_id INTEGER NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
    academic_year_id INTEGER NOT NULL REFERENCES academic_years(id) ON DELETE CASCADE,
    co_code VARCHAR(16) NOT NULL,
    description TEXT NOT NULL,
    blooms_level VARCHAR(32) NOT NULL CHECK (blooms_level IN ('Remember', 'Understand', 'Apply', 'Analyze', 'Evaluate', 'Create')),
    recommended_blooms_level VARCHAR(32),
    attainment_target NUMERIC(5,2) NOT NULL DEFAULT 60.00 CHECK (attainment_target >= 0 AND attainment_target <= 100),
    version INTEGER NOT NULL DEFAULT 1,
    approval_status VARCHAR(32) NOT NULL DEFAULT 'approved' CHECK (approval_status IN ('draft', 'submitted', 'approved', 'rejected')),
    created_by UUID REFERENCES users(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (course_id, academic_year_id, co_code, version)
);

CREATE TABLE IF NOT EXISTS program_outcomes (
    id SERIAL PRIMARY KEY,
    code VARCHAR(16) NOT NULL,
    title VARCHAR(255) NOT NULL,
    description TEXT NOT NULL,
    framework_version INTEGER NOT NULL DEFAULT 1,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (code, framework_version)
);

CREATE TABLE IF NOT EXISTS program_specific_outcomes (
    id SERIAL PRIMARY KEY,
    department_id INTEGER REFERENCES departments(id) ON DELETE CASCADE,
    code VARCHAR(16) NOT NULL,
    title VARCHAR(255) NOT NULL,
    description TEXT NOT NULL,
    framework_version INTEGER NOT NULL DEFAULT 1,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (department_id, code, framework_version)
);

-- 8. Assessments, Questions, Question-CO Mappings, Student Marks
CREATE TABLE IF NOT EXISTS assessments (
    id SERIAL PRIMARY KEY,
    course_id INTEGER NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
    academic_year_id INTEGER NOT NULL REFERENCES academic_years(id) ON DELETE CASCADE,
    semester_id INTEGER NOT NULL REFERENCES semesters(id) ON DELETE CASCADE,
    title VARCHAR(255) NOT NULL,
    assessment_type VARCHAR(64) NOT NULL CHECK (assessment_type IN (
        'Unit Test', 'Internal Assessment', 'Mid-Semester Examination',
        'End-Semester Examination', 'Practical Examination', 'Assignment',
        'Quiz', 'Project Assessment'
    )),
    max_marks NUMERIC(6,2) NOT NULL CHECK (max_marks > 0),
    weight_percentage NUMERIC(5,2) NOT NULL DEFAULT 25.00 CHECK (weight_percentage >= 0 AND weight_percentage <= 100),
    assessment_date DATE,
    absent_policy VARCHAR(32) NOT NULL DEFAULT 'exclude' CHECK (absent_policy IN ('exclude', 'zero')),
    created_by UUID REFERENCES users(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS assessment_questions (
    id SERIAL PRIMARY KEY,
    assessment_id INTEGER NOT NULL REFERENCES assessments(id) ON DELETE CASCADE,
    question_no VARCHAR(32) NOT NULL,
    question_text TEXT NOT NULL,
    max_marks NUMERIC(6,2) NOT NULL CHECK (max_marks > 0),
    suggested_co_id INTEGER REFERENCES course_outcomes(id) ON DELETE SET NULL,
    suggested_blooms VARCHAR(32),
    similarity_score NUMERIC(6,4),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (assessment_id, question_no)
);

CREATE TABLE IF NOT EXISTS question_co_mappings (
    id SERIAL PRIMARY KEY,
    question_id INTEGER NOT NULL REFERENCES assessment_questions(id) ON DELETE CASCADE,
    course_outcome_id INTEGER NOT NULL REFERENCES course_outcomes(id) ON DELETE CASCADE,
    allocation_weight NUMERIC(5,4) NOT NULL DEFAULT 1.0000 CHECK (allocation_weight > 0 AND allocation_weight <= 1),
    is_ai_suggested BOOLEAN NOT NULL DEFAULT FALSE,
    approved_by_faculty BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (question_id, course_outcome_id)
);

-- 9. OCR Uploads & Results (created before student_marks FK)
CREATE TABLE IF NOT EXISTS ocr_uploads (
    id SERIAL PRIMARY KEY,
    course_id INTEGER REFERENCES courses(id) ON DELETE SET NULL,
    assessment_id INTEGER REFERENCES assessments(id) ON DELETE SET NULL,
    filename VARCHAR(255) NOT NULL,
    original_filename VARCHAR(255) NOT NULL,
    mime_type VARCHAR(120) NOT NULL,
    file_size BIGINT NOT NULL,
    storage_path TEXT NOT NULL,
    storage_provider VARCHAR(32) NOT NULL DEFAULT 'local' CHECK (storage_provider IN ('local', 'supabase')),
    status VARCHAR(32) NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'processing', 'review_required', 'completed', 'failed')),
    uploaded_by UUID REFERENCES users(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS ocr_results (
    id SERIAL PRIMARY KEY,
    ocr_upload_id INTEGER NOT NULL UNIQUE REFERENCES ocr_uploads(id) ON DELETE CASCADE,
    raw_text TEXT NOT NULL DEFAULT '',
    extracted_rows JSONB NOT NULL DEFAULT '[]'::jsonb,
    corrected_rows JSONB,
    average_confidence NUMERIC(5,2) NOT NULL DEFAULT 0.00,
    warnings JSONB NOT NULL DEFAULT '[]'::jsonb,
    confirmed_by UUID REFERENCES users(id) ON DELETE SET NULL,
    confirmed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS student_marks (
    id SERIAL PRIMARY KEY,
    assessment_id INTEGER NOT NULL REFERENCES assessments(id) ON DELETE CASCADE,
    question_id INTEGER REFERENCES assessment_questions(id) ON DELETE CASCADE,
    student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
    marks_obtained NUMERIC(6,2) CHECK (marks_obtained IS NULL OR marks_obtained >= 0),
    is_absent BOOLEAN NOT NULL DEFAULT FALSE,
    source VARCHAR(32) NOT NULL DEFAULT 'manual' CHECK (source IN ('manual', 'csv', 'excel', 'ocr')),
    ocr_job_id INTEGER REFERENCES ocr_uploads(id) ON DELETE SET NULL,
    updated_by UUID REFERENCES users(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (assessment_id, question_id, student_id)
);

-- 10. CO-PO & CO-PSO Mappings, Versions, Approvals
CREATE TABLE IF NOT EXISTS mapping_versions (
    id SERIAL PRIMARY KEY,
    course_id INTEGER NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
    academic_year_id INTEGER NOT NULL REFERENCES academic_years(id) ON DELETE CASCADE,
    version_number INTEGER NOT NULL DEFAULT 1,
    status VARCHAR(32) NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'submitted', 'approved', 'rejected')),
    is_active_approved BOOLEAN NOT NULL DEFAULT FALSE,
    created_by UUID REFERENCES users(id) ON DELETE SET NULL,
    submitted_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (course_id, academic_year_id, version_number)
);

CREATE TABLE IF NOT EXISTS co_po_mappings (
    id SERIAL PRIMARY KEY,
    course_id INTEGER NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
    course_outcome_id INTEGER NOT NULL REFERENCES course_outcomes(id) ON DELETE CASCADE,
    program_outcome_id INTEGER NOT NULL REFERENCES program_outcomes(id) ON DELETE CASCADE,
    mapping_version_id INTEGER NOT NULL REFERENCES mapping_versions(id) ON DELETE CASCADE,
    strength INTEGER NOT NULL DEFAULT 0 CHECK (strength BETWEEN 0 AND 3),
    ai_suggested_strength INTEGER CHECK (ai_suggested_strength IS NULL OR ai_suggested_strength BETWEEN 0 AND 3),
    ai_similarity_score NUMERIC(6,4),
    ai_explanation TEXT,
    is_manual_override BOOLEAN NOT NULL DEFAULT FALSE,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (mapping_version_id, course_outcome_id, program_outcome_id)
);

CREATE TABLE IF NOT EXISTS co_pso_mappings (
    id SERIAL PRIMARY KEY,
    course_id INTEGER NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
    course_outcome_id INTEGER NOT NULL REFERENCES course_outcomes(id) ON DELETE CASCADE,
    pso_id INTEGER NOT NULL REFERENCES program_specific_outcomes(id) ON DELETE CASCADE,
    mapping_version_id INTEGER NOT NULL REFERENCES mapping_versions(id) ON DELETE CASCADE,
    strength INTEGER NOT NULL DEFAULT 0 CHECK (strength BETWEEN 0 AND 3),
    ai_suggested_strength INTEGER CHECK (ai_suggested_strength IS NULL OR ai_suggested_strength BETWEEN 0 AND 3),
    ai_similarity_score NUMERIC(6,4),
    ai_explanation TEXT,
    is_manual_override BOOLEAN NOT NULL DEFAULT FALSE,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (mapping_version_id, course_outcome_id, pso_id)
);

CREATE TABLE IF NOT EXISTS mapping_approvals (
    id SERIAL PRIMARY KEY,
    mapping_version_id INTEGER NOT NULL REFERENCES mapping_versions(id) ON DELETE CASCADE,
    reviewer_user_id UUID REFERENCES users(id) ON DELETE SET NULL,
    decision VARCHAR(32) NOT NULL CHECK (decision IN ('approved', 'rejected')),
    comments TEXT,
    reviewed_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 11. Attainment Policies, Runs, Results
CREATE TABLE IF NOT EXISTS attainment_policies (
    id SERIAL PRIMARY KEY,
    name VARCHAR(120) NOT NULL,
    department_id INTEGER REFERENCES departments(id) ON DELETE CASCADE,
    academic_year_id INTEGER REFERENCES academic_years(id) ON DELETE CASCADE,
    co_score_threshold_pct NUMERIC(5,2) NOT NULL DEFAULT 60.00,
    level3_pct NUMERIC(5,2) NOT NULL DEFAULT 70.00,
    level2_pct NUMERIC(5,2) NOT NULL DEFAULT 60.00,
    level1_pct NUMERIC(5,2) NOT NULL DEFAULT 50.00,
    internal_weight_pct NUMERIC(5,2) NOT NULL DEFAULT 30.00,
    external_weight_pct NUMERIC(5,2) NOT NULL DEFAULT 70.00,
    direct_weight_pct NUMERIC(5,2) NOT NULL DEFAULT 80.00,
    indirect_weight_pct NUMERIC(5,2) NOT NULL DEFAULT 20.00,
    missing_indirect_policy VARCHAR(32) NOT NULL DEFAULT 'direct_only' CHECK (missing_indirect_policy IN ('direct_only', 'incomplete')),
    dept_aggregation_mode VARCHAR(32) NOT NULL DEFAULT 'credit_weighted' CHECK (dept_aggregation_mode IN ('equal', 'credit_weighted')),
    mapping_threshold_1 NUMERIC(5,4) NOT NULL DEFAULT 0.1200,
    mapping_threshold_2 NUMERIC(5,4) NOT NULL DEFAULT 0.2500,
    mapping_threshold_3 NUMERIC(5,4) NOT NULL DEFAULT 0.4200,
    version INTEGER NOT NULL DEFAULT 1,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS attainment_runs (
    id SERIAL PRIMARY KEY,
    course_id INTEGER REFERENCES courses(id) ON DELETE CASCADE,
    department_id INTEGER REFERENCES departments(id) ON DELETE CASCADE,
    academic_year_id INTEGER NOT NULL REFERENCES academic_years(id) ON DELETE CASCADE,
    policy_id INTEGER NOT NULL REFERENCES attainment_policies(id) ON DELETE RESTRICT,
    mapping_version_id INTEGER REFERENCES mapping_versions(id) ON DELETE SET NULL,
    formula_version VARCHAR(32) NOT NULL DEFAULT 'R-OBE-1.0',
    run_scope VARCHAR(32) NOT NULL DEFAULT 'course' CHECK (run_scope IN ('course', 'department')),
    status VARCHAR(32) NOT NULL DEFAULT 'completed' CHECK (status IN ('pending', 'processing', 'completed', 'failed')),
    warnings JSONB NOT NULL DEFAULT '[]'::jsonb,
    executed_by UUID REFERENCES users(id) ON DELETE SET NULL,
    executed_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS co_attainment (
    id SERIAL PRIMARY KEY,
    attainment_run_id INTEGER NOT NULL REFERENCES attainment_runs(id) ON DELETE CASCADE,
    course_id INTEGER NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
    course_outcome_id INTEGER NOT NULL REFERENCES course_outcomes(id) ON DELETE CASCADE,
    eligible_students INTEGER NOT NULL DEFAULT 0,
    students_meeting_target INTEGER NOT NULL DEFAULT 0,
    internal_pct NUMERIC(6,2),
    external_pct NUMERIC(6,2),
    direct_pct NUMERIC(6,2),
    indirect_pct NUMERIC(6,2),
    final_pct NUMERIC(6,2),
    attainment_level INTEGER CHECK (attainment_level IS NULL OR attainment_level BETWEEN 0 AND 3),
    target_pct NUMERIC(6,2) NOT NULL DEFAULT 60.00,
    target_met BOOLEAN,
    calculation_breakdown JSONB NOT NULL DEFAULT '{}'::jsonb,
    data_status VARCHAR(32) NOT NULL DEFAULT 'complete' CHECK (data_status IN ('complete', 'direct_only', 'insufficient_data')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS po_attainment (
    id SERIAL PRIMARY KEY,
    attainment_run_id INTEGER NOT NULL REFERENCES attainment_runs(id) ON DELETE CASCADE,
    department_id INTEGER NOT NULL REFERENCES departments(id) ON DELETE CASCADE,
    course_id INTEGER REFERENCES courses(id) ON DELETE CASCADE,
    program_outcome_id INTEGER NOT NULL REFERENCES program_outcomes(id) ON DELETE CASCADE,
    attainment_pct NUMERIC(6,2),
    attainment_level INTEGER CHECK (attainment_level IS NULL OR attainment_level BETWEEN 0 AND 3),
    target_pct NUMERIC(6,2) NOT NULL DEFAULT 60.00,
    attainment_gap NUMERIC(6,2),
    calculation_breakdown JSONB NOT NULL DEFAULT '{}'::jsonb,
    data_status VARCHAR(32) NOT NULL DEFAULT 'complete' CHECK (data_status IN ('complete', 'insufficient_data')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS pso_attainment (
    id SERIAL PRIMARY KEY,
    attainment_run_id INTEGER NOT NULL REFERENCES attainment_runs(id) ON DELETE CASCADE,
    department_id INTEGER NOT NULL REFERENCES departments(id) ON DELETE CASCADE,
    course_id INTEGER REFERENCES courses(id) ON DELETE CASCADE,
    pso_id INTEGER NOT NULL REFERENCES program_specific_outcomes(id) ON DELETE CASCADE,
    attainment_pct NUMERIC(6,2),
    attainment_level INTEGER CHECK (attainment_level IS NULL OR attainment_level BETWEEN 0 AND 3),
    target_pct NUMERIC(6,2) NOT NULL DEFAULT 60.00,
    attainment_gap NUMERIC(6,2),
    calculation_breakdown JSONB NOT NULL DEFAULT '{}'::jsonb,
    data_status VARCHAR(32) NOT NULL DEFAULT 'complete' CHECK (data_status IN ('complete', 'insufficient_data')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 12. Surveys & Indirect Attainment Responses
CREATE TABLE IF NOT EXISTS surveys (
    id SERIAL PRIMARY KEY,
    course_id INTEGER NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
    academic_year_id INTEGER NOT NULL REFERENCES academic_years(id) ON DELETE CASCADE,
    title VARCHAR(255) NOT NULL,
    survey_type VARCHAR(32) NOT NULL DEFAULT 'course_exit' CHECK (survey_type IN ('course_exit', 'student_feedback', 'graduate')),
    max_scale INTEGER NOT NULL DEFAULT 5 CHECK (max_scale BETWEEN 3 AND 10),
    status VARCHAR(32) NOT NULL DEFAULT 'active',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS survey_responses (
    id SERIAL PRIMARY KEY,
    survey_id INTEGER NOT NULL REFERENCES surveys(id) ON DELETE CASCADE,
    course_outcome_id INTEGER NOT NULL REFERENCES course_outcomes(id) ON DELETE CASCADE,
    student_id INTEGER REFERENCES students(id) ON DELETE SET NULL,
    rating_value NUMERIC(5,2) NOT NULL,
    normalized_pct NUMERIC(6,2) NOT NULL,
    submitted_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 13. Machine Learning Models & Predictions
CREATE TABLE IF NOT EXISTS ml_models (
    id SERIAL PRIMARY KEY,
    model_name VARCHAR(120) NOT NULL,
    algorithm VARCHAR(64) NOT NULL CHECK (algorithm IN ('random_forest', 'decision_tree', 'majority_baseline')),
    model_version VARCHAR(32) NOT NULL,
    artifact_path TEXT NOT NULL,
    dataset_size INTEGER NOT NULL,
    train_size INTEGER NOT NULL,
    test_size INTEGER NOT NULL,
    accuracy NUMERIC(6,4) NOT NULL,
    macro_precision NUMERIC(6,4) NOT NULL,
    macro_recall NUMERIC(6,4) NOT NULL,
    macro_f1 NUMERIC(6,4) NOT NULL,
    confusion_matrix JSONB NOT NULL,
    feature_importance JSONB NOT NULL,
    class_distribution JSONB NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT FALSE,
    trained_by UUID REFERENCES users(id) ON DELETE SET NULL,
    trained_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS ml_predictions (
    id SERIAL PRIMARY KEY,
    student_id INTEGER REFERENCES students(id) ON DELETE SET NULL,
    course_id INTEGER REFERENCES courses(id) ON DELETE SET NULL,
    model_id INTEGER NOT NULL REFERENCES ml_models(id) ON DELETE CASCADE,
    input_features JSONB NOT NULL,
    predicted_level INTEGER NOT NULL CHECK (predicted_level BETWEEN 0 AND 3),
    probabilities JSONB NOT NULL,
    risk_level VARCHAR(32) NOT NULL CHECK (risk_level IN ('low', 'medium', 'high')),
    contributing_factors JSONB NOT NULL DEFAULT '[]'::jsonb,
    suggested_actions JSONB NOT NULL DEFAULT '[]'::jsonb,
    predicted_by UUID REFERENCES users(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 14. Reports & Cloud Storage Files
CREATE TABLE IF NOT EXISTS reports (
    id SERIAL PRIMARY KEY,
    report_number VARCHAR(64) NOT NULL UNIQUE,
    report_type VARCHAR(64) NOT NULL,
    title VARCHAR(255) NOT NULL,
    department_id INTEGER REFERENCES departments(id) ON DELETE SET NULL,
    course_id INTEGER REFERENCES courses(id) ON DELETE SET NULL,
    student_id INTEGER REFERENCES students(id) ON DELETE SET NULL,
    academic_year_id INTEGER REFERENCES academic_years(id) ON DELETE SET NULL,
    attainment_run_id INTEGER REFERENCES attainment_runs(id) ON DELETE SET NULL,
    pdf_storage_path TEXT,
    excel_storage_path TEXT,
    storage_provider VARCHAR(32) NOT NULL DEFAULT 'local' CHECK (storage_provider IN ('local', 'supabase')),
    approval_status VARCHAR(32) NOT NULL DEFAULT 'generated',
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    generated_by UUID REFERENCES users(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS cloud_files (
    id SERIAL PRIMARY KEY,
    bucket_name VARCHAR(120) NOT NULL DEFAULT 'outcomeiq-local',
    category VARCHAR(64) NOT NULL CHECK (category IN ('ocr_image', 'pdf_source', 'excel_dataset', 'report', 'mapping_export', 'ml_artifact')),
    filename VARCHAR(255) NOT NULL,
    original_filename VARCHAR(255) NOT NULL,
    mime_type VARCHAR(120) NOT NULL,
    file_size BIGINT NOT NULL,
    storage_path TEXT NOT NULL,
    storage_provider VARCHAR(32) NOT NULL DEFAULT 'local' CHECK (storage_provider IN ('local', 'supabase')),
    access_scope VARCHAR(32) NOT NULL DEFAULT 'private' CHECK (access_scope IN ('private', 'department', 'admin')),
    uploaded_by UUID REFERENCES users(id) ON DELETE SET NULL,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 15. Processing Jobs, Notifications, Continuous Improvement, Audit Logs
CREATE TABLE IF NOT EXISTS processing_jobs (
    id SERIAL PRIMARY KEY,
    job_type VARCHAR(64) NOT NULL CHECK (job_type IN ('ocr', 'ml_train', 'report', 'workflow', 'attainment')),
    status VARCHAR(32) NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'processing', 'review_required', 'completed', 'failed')),
    current_stage VARCHAR(120) NOT NULL DEFAULT 'Queued',
    total_stages INTEGER NOT NULL DEFAULT 1,
    progress_pct INTEGER NOT NULL DEFAULT 0 CHECK (progress_pct BETWEEN 0 AND 100),
    payload JSONB NOT NULL DEFAULT '{}'::jsonb,
    result JSONB,
    error_message TEXT,
    retry_count INTEGER NOT NULL DEFAULT 0,
    created_by UUID REFERENCES users(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS notifications (
    id SERIAL PRIMARY KEY,
    user_id UUID REFERENCES users(id) ON DELETE CASCADE,
    role_target VARCHAR(32),
    title VARCHAR(255) NOT NULL,
    message TEXT NOT NULL,
    category VARCHAR(64) NOT NULL DEFAULT 'system',
    severity VARCHAR(32) NOT NULL DEFAULT 'info' CHECK (severity IN ('info', 'success', 'warning', 'error')),
    link_url VARCHAR(255),
    is_read BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS improvement_actions (
    id SERIAL PRIMARY KEY,
    department_id INTEGER REFERENCES departments(id) ON DELETE SET NULL,
    course_id INTEGER REFERENCES courses(id) ON DELETE CASCADE,
    outcome_code VARCHAR(32) NOT NULL,
    gap_description TEXT NOT NULL,
    action_plan TEXT NOT NULL,
    responsible_faculty_id UUID REFERENCES users(id) ON DELETE SET NULL,
    target_date DATE,
    status VARCHAR(32) NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'in_progress', 'completed', 'verified')),
    follow_up_notes TEXT,
    created_by UUID REFERENCES users(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS audit_logs (
    id SERIAL PRIMARY KEY,
    user_id UUID REFERENCES users(id) ON DELETE SET NULL,
    user_email VARCHAR(255),
    action VARCHAR(120) NOT NULL,
    entity_type VARCHAR(64) NOT NULL,
    entity_id VARCHAR(64),
    details JSONB NOT NULL DEFAULT '{}'::jsonb,
    ip_address VARCHAR(64),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Indexes for performance & isolation
CREATE INDEX IF NOT EXISTS idx_students_dept_year ON students(department_id, academic_year_id);
CREATE INDEX IF NOT EXISTS idx_students_prn ON students(prn);
CREATE INDEX IF NOT EXISTS idx_enrollments_course ON enrollments(course_id, academic_year_id);
CREATE INDEX IF NOT EXISTS idx_co_course_year ON course_outcomes(course_id, academic_year_id);
CREATE INDEX IF NOT EXISTS idx_marks_assessment_student ON student_marks(assessment_id, student_id);
CREATE INDEX IF NOT EXISTS idx_co_po_version ON co_po_mappings(mapping_version_id, course_id);
CREATE INDEX IF NOT EXISTS idx_co_pso_version ON co_pso_mappings(mapping_version_id, course_id);
CREATE INDEX IF NOT EXISTS idx_co_att_run ON co_attainment(attainment_run_id, course_id);
CREATE INDEX IF NOT EXISTS idx_po_att_run ON po_attainment(attainment_run_id, department_id);
CREATE INDEX IF NOT EXISTS idx_pso_att_run ON pso_attainment(attainment_run_id, department_id);
CREATE INDEX IF NOT EXISTS idx_notifications_user_read ON notifications(user_id, is_read);
CREATE INDEX IF NOT EXISTS idx_audit_logs_created ON audit_logs(created_at DESC);
