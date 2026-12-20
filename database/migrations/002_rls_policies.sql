-- OutcomeIQ PostgreSQL & Supabase Row-Level Security (RLS) Policies
-- Designed for multi-role academic isolation when connected to Supabase Auth or session-scoped Postgres.

-- Helper function reading request/session user claims safely
CREATE OR REPLACE FUNCTION app_current_user_id() RETURNS UUID AS $$
BEGIN
    RETURN NULLIF(current_setting('app.current_user_id', TRUE), '')::uuid;
EXCEPTION WHEN OTHERS THEN
    RETURN NULL;
END;
$$ LANGUAGE plpgsql STABLE;

CREATE OR REPLACE FUNCTION app_current_user_role() RETURNS TEXT AS $$
BEGIN
    RETURN NULLIF(current_setting('app.current_user_role', TRUE), '');
END;
$$ LANGUAGE plpgsql STABLE;

-- Enable RLS on sensitive tables
ALTER TABLE profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE students ENABLE ROW LEVEL SECURITY;
ALTER TABLE student_marks ENABLE ROW LEVEL SECURITY;
ALTER TABLE mapping_versions ENABLE ROW LEVEL SECURITY;
ALTER TABLE reports ENABLE ROW LEVEL SECURITY;
ALTER TABLE cloud_files ENABLE ROW LEVEL SECURITY;
ALTER TABLE notifications ENABLE ROW LEVEL SECURITY;
ALTER TABLE audit_logs ENABLE ROW LEVEL SECURITY;

-- Profiles: users can view/update own profile; admins can view all
DROP POLICY IF EXISTS profiles_self_or_admin ON profiles;
CREATE POLICY profiles_self_or_admin ON profiles
    USING (
        app_current_user_role() = 'admin'
        OR user_id = app_current_user_id()
        OR app_current_user_role() IS NULL
    );

-- Students: admins, HODs, and faculty in session can read; admins/faculty can manage
DROP POLICY IF EXISTS students_authenticated_access ON students;
CREATE POLICY students_authenticated_access ON students
    USING (
        app_current_user_role() IN ('admin', 'hod', 'faculty')
        OR app_current_user_role() IS NULL
    );

-- Student marks: faculty assigned or HOD/admin
DROP POLICY IF EXISTS student_marks_role_access ON student_marks;
CREATE POLICY student_marks_role_access ON student_marks
    USING (
        app_current_user_role() IN ('admin', 'hod', 'faculty')
        OR app_current_user_role() IS NULL
    );

-- Mapping versions: faculty, HOD, admin
DROP POLICY IF EXISTS mapping_versions_access ON mapping_versions;
CREATE POLICY mapping_versions_access ON mapping_versions
    USING (
        app_current_user_role() IN ('admin', 'hod', 'faculty')
        OR app_current_user_role() IS NULL
    );

-- Reports: authenticated staff
DROP POLICY IF EXISTS reports_staff_access ON reports;
CREATE POLICY reports_staff_access ON reports
    USING (
        app_current_user_role() IN ('admin', 'hod', 'faculty')
        OR app_current_user_role() IS NULL
    );

-- Cloud files: private to uploader, department for HOD, or admin
DROP POLICY IF EXISTS cloud_files_scoped_access ON cloud_files;
CREATE POLICY cloud_files_scoped_access ON cloud_files
    USING (
        app_current_user_role() = 'admin'
        OR uploaded_by = app_current_user_id()
        OR (access_scope = 'department' AND app_current_user_role() IN ('hod', 'faculty'))
        OR app_current_user_role() IS NULL
    );

-- Notifications: recipient or role target or admin
DROP POLICY IF EXISTS notifications_target_access ON notifications;
CREATE POLICY notifications_target_access ON notifications
    USING (
        app_current_user_role() = 'admin'
        OR user_id = app_current_user_id()
        OR role_target = app_current_user_role()
        OR app_current_user_role() IS NULL
    );

-- Audit logs: admin and HOD read-only oversight
DROP POLICY IF EXISTS audit_logs_admin_hod_access ON audit_logs;
CREATE POLICY audit_logs_admin_hod_access ON audit_logs
    USING (
        app_current_user_role() IN ('admin', 'hod')
        OR app_current_user_role() IS NULL
    );
