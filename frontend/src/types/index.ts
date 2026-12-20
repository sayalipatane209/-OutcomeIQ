export type UserRole = "admin" | "faculty" | "hod";

export interface UserProfile {
  full_name: string;
  phone?: string | null;
  designation?: string | null;
  department_id?: number | null;
  department_name?: string | null;
  preferences?: Record<string, any>;
}

export interface AuthUser {
  id: string;
  email: string;
  role: UserRole;
  is_active: boolean;
  is_demo: boolean;
  last_login_at?: string | null;
  profile: UserProfile;
}

export interface Department {
  id: number;
  code: string;
  name: string;
  hod_name?: string | null;
  description?: string | null;
}

export interface AcademicYear {
  id: number;
  label: string;
  start_date: string;
  end_date: string;
  is_current: boolean;
}

export interface Semester {
  id: number;
  academic_year_id: number;
  number: number;
  name: string;
  is_current: boolean;
}

export interface Course {
  id: number;
  code: string;
  title: string;
  credits: number;
  department_id: number;
  department_name?: string | null;
  department_code?: string | null;
  academic_year_id: number;
  academic_year_label?: string | null;
  semester_id: number;
  semester_name?: string | null;
  syllabus_text?: string | null;
  description?: string | null;
  co_count?: number;
  enrolled_count?: number;
}

export interface Student {
  id: number;
  student_code: string;
  prn: string;
  roll_no: string;
  full_name: string;
  email?: string | null;
  department_id: number;
  department_name?: string | null;
  department_code?: string | null;
  academic_year_id: number;
  academic_year_label?: string | null;
  current_semester: number;
  division: string;
  enrollment_status: "active" | "archived" | "graduated";
}

export interface CourseOutcome {
  id: number;
  course_id: number;
  academic_year_id: number;
  co_code: string;
  description: string;
  blooms_level: "Remember" | "Understand" | "Apply" | "Analyze" | "Evaluate" | "Create";
  recommended_blooms_level?: string | null;
  attainment_target: number;
  version: number;
  approval_status: string;
}
