import React, { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { BookOpen, Building2, Plus, Users } from "lucide-react";
import { Badge, Button, Card, CardBody, CardHeader, Input, Modal, Select, SkeletonBlock } from "@/components/ui/Primitives";
import { useAuth } from "@/contexts/AuthContext";
import { useToast } from "@/contexts/ToastContext";
import { api, extractErrorMessage } from "@/services/api";

export const CoursesPage: React.FC = () => {
  const { user } = useAuth();
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const isAdmin = user?.role === "admin";

  const [deptFilter, setDeptFilter] = useState("");
  const [courseModal, setCourseModal] = useState(false);
  const [deptModal, setDeptModal] = useState(false);
  const [enrollModalCourse, setEnrollModalCourse] = useState<any>(null);

  const [newCourse, setNewCourse] = useState({
    department_id: 0,
    academic_year_id: 0,
    semester_id: 0,
    code: "",
    title: "",
    credits: 4,
    syllabus_text: "",
    faculty_user_id: "",
  });

  const [newDept, setNewDept] = useState({ code: "", name: "", hod_name: "", description: "" });

  const { data: courses, isLoading } = useQuery({
    queryKey: ["courses", deptFilter],
    queryFn: async () => (await api.get("/courses", { params: deptFilter ? { department_id: deptFilter } : undefined })).data,
  });

  const { data: meta } = useQuery({
    queryKey: ["courses-meta"],
    queryFn: async () => {
      const [depts, yrs] = await Promise.all([api.get("/departments"), api.get("/academic-years")]);
      let faculty = [];
      if (isAdmin || user?.role === "hod") {
        try {
          faculty = (await api.get("/users", { params: { role: "faculty" } })).data;
        } catch {
          faculty = [];
        }
      }
      return { departments: depts.data, academic_years: yrs.data.academic_years, semesters: yrs.data.semesters, faculty };
    },
  });

  React.useEffect(() => {
    if (meta && newCourse.department_id === 0) {
      const currYr = meta.academic_years?.find((y: any) => y.is_current) || meta.academic_years?.[0];
      const currSems = (meta.semesters || []).filter((s: any) => s.academic_year_id === currYr?.id);
      const sem5 = currSems.find((s: any) => s.number === 5) || currSems[0] || meta.semesters?.[0];
      setNewCourse((prev) => ({
        ...prev,
        department_id: meta.departments?.[0]?.id || 0,
        academic_year_id: currYr?.id || 0,
        semester_id: sem5?.id || 0,
      }));
    }
  }, [meta, newCourse.department_id]);

  const { data: enrollments } = useQuery({
    queryKey: ["course-enrollments", enrollModalCourse?.id],
    queryFn: async () => (await api.get(`/courses/${enrollModalCourse.id}/enrollments`)).data,
    enabled: Boolean(enrollModalCourse),
  });

  const handleCreateCourse = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.post("/courses", {
        ...newCourse,
        department_id: Number(newCourse.department_id),
        academic_year_id: Number(newCourse.academic_year_id),
        semester_id: Number(newCourse.semester_id),
        credits: Number(newCourse.credits),
        faculty_user_id: newCourse.faculty_user_id || null,
      });
      toast("Course created", `${newCourse.code} added successfully.`, "success");
      setCourseModal(false);
      queryClient.invalidateQueries({ queryKey: ["courses"] });
    } catch (err) {
      toast("Failed", extractErrorMessage(err), "error");
    }
  };

  const handleCreateDept = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.post("/departments", newDept);
      toast("Department created", `${newDept.name} added.`, "success");
      setDeptModal(false);
      queryClient.invalidateQueries({ queryKey: ["courses-meta"] });
    } catch (err) {
      toast("Failed", extractErrorMessage(err), "error");
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="font-display text-2xl font-bold">Courses, Departments & Faculty</h1>
          <p className="text-sm text-slate-500">Manage institutional departments, subjects, credits, and student cohorts.</p>
        </div>
        {isAdmin && (
          <div className="flex gap-2">
            <Button variant="outline" size="sm" onClick={() => setDeptModal(true)}>
              <Building2 className="w-4 h-4" /> Add Department
            </Button>
            <Button size="sm" onClick={() => setCourseModal(true)}>
              <Plus className="w-4 h-4" /> Add Course
            </Button>
          </div>
        )}
      </div>

      {/* Department Pills */}
      <div className="flex flex-wrap gap-2">
        <Button size="sm" variant={!deptFilter ? "primary" : "outline"} onClick={() => setDeptFilter("")}>All Departments</Button>
        {(meta?.departments || []).map((d: any) => (
          <Button
            key={d.id}
            size="sm"
            variant={deptFilter === String(d.id) ? "primary" : "outline"}
            onClick={() => setDeptFilter(String(d.id))}
          >
            {d.code} — {d.name}
          </Button>
        ))}
      </div>

      {isLoading ? (
        <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-4">
          {Array.from({ length: 6 }).map((_, i) => <SkeletonBlock key={i} className="h-44" />)}
        </div>
      ) : (
        <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-4">
          {(courses || []).map((c: any) => (
            <Card key={c.id} className="flex flex-col justify-between">
              <CardHeader>
                <div>
                  <div className="flex items-center gap-2">
                    <Badge variant="indigo">{c.code}</Badge>
                    <Badge variant="outline">{c.department_code}</Badge>
                  </div>
                  <h3 className="font-semibold text-base mt-2">{c.title}</h3>
                </div>
                <BookOpen className="w-5 h-5 text-indigo-500 shrink-0" />
              </CardHeader>
              <CardBody className="space-y-3 flex-1 flex flex-col justify-between">
                <p className="text-xs text-slate-500 line-clamp-2">{c.syllabus_text || c.description}</p>
                <div className="pt-3 border-t border-slate-100 dark:border-slate-800 flex items-center justify-between text-xs">
                  <div className="flex items-center gap-3 text-slate-600 dark:text-slate-300">
                    <span>{c.semester_name}</span>
                    <span>&bull; {c.credits} Credits</span>
                    <span>&bull; {c.co_count} COs</span>
                  </div>
                  <Button size="sm" variant="ghost" onClick={() => setEnrollModalCourse(c)}>
                    <Users className="w-3.5 h-3.5" /> {c.enrolled_count}
                  </Button>
                </div>
              </CardBody>
            </Card>
          ))}
        </div>
      )}

      {/* Enrollments Modal */}
      <Modal
        open={Boolean(enrollModalCourse)}
        onClose={() => setEnrollModalCourse(null)}
        title={`Enrolled Students — ${enrollModalCourse?.code} ${enrollModalCourse?.title}`}
        maxWidth="max-w-2xl"
      >
        <div className="max-h-96 overflow-y-auto">
          <table className="w-full text-xs">
            <thead className="bg-slate-50 dark:bg-slate-800">
              <tr>
                <th className="p-2 text-left">Roll</th>
                <th className="p-2 text-left">PRN</th>
                <th className="p-2 text-left">Name</th>
                <th className="p-2 text-center">Div</th>
              </tr>
            </thead>
            <tbody>
              {(enrollments || []).map((e: any) => (
                <tr key={e.enrollment_id} className="border-t border-slate-100 dark:border-slate-800">
                  <td className="p-2">{e.roll_no}</td>
                  <td className="p-2 font-mono">{e.prn}</td>
                  <td className="p-2 font-medium">{e.full_name}</td>
                  <td className="p-2 text-center">{e.division}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Modal>

      {/* Add Course Modal */}
      <Modal open={courseModal} onClose={() => setCourseModal(false)} title="Create Course">
        <form onSubmit={handleCreateCourse} className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="text-xs font-medium block mb-1">Course Code</label>
              <Input required value={newCourse.code} onChange={(e) => setNewCourse({ ...newCourse, code: e.target.value })} placeholder="CS701" />
            </div>
            <div>
              <label className="text-xs font-medium block mb-1">Credits</label>
              <Input type="number" min={1} max={10} value={newCourse.credits} onChange={(e) => setNewCourse({ ...newCourse, credits: Number(e.target.value) })} />
            </div>
          </div>
          <div>
            <label className="text-xs font-medium block mb-1">Course Title</label>
            <Input required value={newCourse.title} onChange={(e) => setNewCourse({ ...newCourse, title: e.target.value })} placeholder="Big Data Engineering" />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="text-xs font-medium block mb-1">Department</label>
              <Select value={newCourse.department_id} onChange={(e) => setNewCourse({ ...newCourse, department_id: Number(e.target.value) })}>
                {(meta?.departments || []).map((d: any) => <option key={d.id} value={d.id}>{d.code}</option>)}
              </Select>
            </div>
            <div>
              <label className="text-xs font-medium block mb-1">Semester</label>
              <Select value={newCourse.semester_id} onChange={(e) => setNewCourse({ ...newCourse, semester_id: Number(e.target.value) })}>
                {(meta?.semesters || []).slice(0, 8).map((s: any) => <option key={s.id} value={s.id}>{s.name}</option>)}
              </Select>
            </div>
          </div>
          <div>
            <label className="text-xs font-medium block mb-1">Assigned Faculty</label>
            <Select value={newCourse.faculty_user_id} onChange={(e) => setNewCourse({ ...newCourse, faculty_user_id: e.target.value })}>
              <option value="">Unassigned</option>
              {(meta?.faculty || []).map((f: any) => (
                <option key={f.id} value={f.id}>{f.profile.full_name} ({f.email})</option>
              ))}
            </Select>
          </div>
          <div>
            <label className="text-xs font-medium block mb-1">Syllabus Topics (used by R NLP)</label>
            <textarea
              rows={3}
              value={newCourse.syllabus_text}
              onChange={(e) => setNewCourse({ ...newCourse, syllabus_text: e.target.value })}
              className="w-full rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-950 p-2.5 text-xs"
            />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setCourseModal(false)}>Cancel</Button>
            <Button type="submit">Create Course</Button>
          </div>
        </form>
      </Modal>

      {/* Add Department Modal */}
      <Modal open={deptModal} onClose={() => setDeptModal(false)} title="Create Department">
        <form onSubmit={handleCreateDept} className="space-y-3">
          <Input required value={newDept.code} onChange={(e) => setNewDept({ ...newDept, code: e.target.value })} placeholder="Code (e.g., ENTC)" />
          <Input required value={newDept.name} onChange={(e) => setNewDept({ ...newDept, name: e.target.value })} placeholder="Department Full Name" />
          <Input value={newDept.hod_name} onChange={(e) => setNewDept({ ...newDept, hod_name: e.target.value })} placeholder="HOD Name" />
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setDeptModal(false)}>Cancel</Button>
            <Button type="submit">Create Department</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
