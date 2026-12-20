import React, { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { Archive, Download, Edit2, Eye, Plus, Search, Upload } from "lucide-react";
import {
  Badge,
  Button,
  Card,
  CardBody,
  ConfirmDialog,
  EmptyState,
  Input,
  Modal,
  Select,
  SkeletonBlock,
} from "@/components/ui/Primitives";
import { useAuth } from "@/contexts/AuthContext";
import { useToast } from "@/contexts/ToastContext";
import { api, extractErrorMessage } from "@/services/api";
import { Student } from "@/types";

const studentSchema = z.object({
  prn: z.string().min(4, "PRN is required"),
  roll_no: z.string().min(1, "Roll number is required"),
  full_name: z.string().min(2, "Full name is required"),
  email: z.string().email("Invalid email").optional().or(z.literal("")),
  department_id: z.coerce.number().min(1),
  academic_year_id: z.coerce.number().min(1),
  current_semester: z.coerce.number().min(1).max(8),
  division: z.string().min(1),
});

type StudentForm = z.infer<typeof studentSchema>;

export const StudentsPage: React.FC = () => {
  const { user } = useAuth();
  const { toast } = useToast();
  const queryClient = useQueryClient();

  const [search, setSearch] = useState("");
  const [deptId, setDeptId] = useState("");
  const [sem, setSem] = useState("");
  const [statusFilter, setStatusFilter] = useState("active");
  const [page, setPage] = useState(1);

  const [modalOpen, setModalOpen] = useState(false);
  const [editingStudent, setEditingStudent] = useState<Student | null>(null);
  const [archiveTarget, setArchiveTarget] = useState<Student | null>(null);
  const [profileStudentId, setProfileStudentId] = useState<number | null>(null);
  const [importOpen, setImportOpen] = useState(false);
  const [importFile, setImportFile] = useState<File | null>(null);
  const [importPreview, setImportPreview] = useState<any>(null);
  const [importing, setImporting] = useState(false);

  const canWrite = user?.role === "admin" || user?.role === "faculty";

  const { data: meta } = useQuery({
    queryKey: ["students-meta"],
    queryFn: async () => {
      const [depts, yrs] = await Promise.all([api.get("/departments"), api.get("/academic-years")]);
      return { departments: depts.data, academic_years: yrs.data.academic_years };
    },
  });

  const { data, isLoading } = useQuery({
    queryKey: ["students", search, deptId, sem, statusFilter, page],
    queryFn: async () => {
      const params: Record<string, any> = { page, page_size: 15 };
      if (search) params.search = search;
      if (deptId) params.department_id = deptId;
      if (sem) params.semester = sem;
      if (statusFilter) params.status = statusFilter;
      return (await api.get("/students", { params })).data;
    },
  });

  const { data: profileData, isLoading: profileLoading } = useQuery({
    queryKey: ["student-profile", profileStudentId],
    queryFn: async () => (await api.get(`/students/${profileStudentId}/profile`)).data,
    enabled: Boolean(profileStudentId),
  });

  const { register, handleSubmit, reset, formState: { errors, isSubmitting } } = useForm<StudentForm>({
    resolver: zodResolver(studentSchema),
    defaultValues: { department_id: 1, academic_year_id: 2, current_semester: 5, division: "A" },
  });

  const openAdd = () => {
    setEditingStudent(null);
    reset({
      prn: "",
      roll_no: "",
      full_name: "",
      email: "",
      department_id: meta?.departments?.[0]?.id || 1,
      academic_year_id: meta?.academic_years?.[0]?.id || 1,
      current_semester: 5,
      division: "A",
    });
    setModalOpen(true);
  };

  const openEdit = (stu: Student) => {
    setEditingStudent(stu);
    reset({
      prn: stu.prn,
      roll_no: stu.roll_no,
      full_name: stu.full_name,
      email: stu.email || "",
      department_id: stu.department_id,
      academic_year_id: stu.academic_year_id,
      current_semester: stu.current_semester,
      division: stu.division,
    });
    setModalOpen(true);
  };

  const onSaveStudent = async (vals: StudentForm) => {
    try {
      const payload = { ...vals, email: vals.email || null };
      if (editingStudent) {
        await api.patch(`/students/${editingStudent.id}`, payload);
        toast("Student updated", `${vals.full_name} has been updated.`, "success");
      } else {
        await api.post("/students", payload);
        toast("Student added", `${vals.full_name} enrolled successfully.`, "success");
      }
      setModalOpen(false);
      queryClient.invalidateQueries({ queryKey: ["students"] });
    } catch (err) {
      toast("Save failed", extractErrorMessage(err), "error");
    }
  };

  const handleArchive = async () => {
    if (!archiveTarget) return;
    try {
      await api.delete(`/students/${archiveTarget.id}`);
      toast("Student archived", `${archiveTarget.full_name} marked archived.`, "success");
      setArchiveTarget(null);
      queryClient.invalidateQueries({ queryKey: ["students"] });
    } catch (err) {
      toast("Archive failed", extractErrorMessage(err), "error");
    }
  };

  const handleValidateOrCommitImport = async (commit: boolean) => {
    if (!importFile) return;
    setImporting(true);
    try {
      const fd = new FormData();
      fd.append("file", importFile);
      const { data: res } = await api.post(`/students/import?commit=${commit}`, fd);
      setImportPreview(res);
      if (commit && res.committed) {
        toast("Import complete", `Imported ${res.imported_count} students.`, "success");
        setImportOpen(false);
        setImportPreview(null);
        setImportFile(null);
        queryClient.invalidateQueries({ queryKey: ["students"] });
      }
    } catch (err) {
      toast("Import error", extractErrorMessage(err), "error");
    } finally {
      setImporting(false);
    }
  };

  const handleExportCsv = async () => {
    try {
      const resp = await api.get("/students/export", {
        params: deptId ? { department_id: deptId } : undefined,
        responseType: "blob",
      });
      const url = window.URL.createObjectURL(new Blob([resp.data]));
      const a = document.createElement("a");
      a.href = url;
      a.download = "outcomeiq_students.csv";
      a.click();
    } catch (err) {
      toast("Export failed", extractErrorMessage(err), "error");
    }
  };

  const students: Student[] = data?.items || [];
  const totalPages = Math.max(1, Math.ceil((data?.total || 0) / 15));

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="font-display text-2xl font-bold">Student Management</h1>
          <p className="text-sm text-slate-500">Manage enrollments, PRNs, bulk CSV/Excel imports, and performance profiles.</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button variant="outline" size="sm" onClick={handleExportCsv}>
            <Download className="w-4 h-4" /> Export CSV
          </Button>
          {canWrite && (
            <>
              <Button variant="outline" size="sm" onClick={() => { setImportPreview(null); setImportOpen(true); }}>
                <Upload className="w-4 h-4" /> Bulk Import
              </Button>
              <Button size="sm" onClick={openAdd}>
                <Plus className="w-4 h-4" /> Add Student
              </Button>
            </>
          )}
        </div>
      </div>

      {/* Filters */}
      <Card>
        <CardBody className="p-4 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
          <div className="relative">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
            <Input
              value={search}
              onChange={(e) => { setSearch(e.target.value); setPage(1); }}
              placeholder="Search name, PRN, roll no..."
              className="pl-9"
            />
          </div>
          <Select value={deptId} onChange={(e) => { setDeptId(e.target.value); setPage(1); }}>
            <option value="">All Departments</option>
            {(meta?.departments || []).map((d: any) => (
              <option key={d.id} value={d.id}>{d.code} — {d.name}</option>
            ))}
          </Select>
          <Select value={sem} onChange={(e) => { setSem(e.target.value); setPage(1); }}>
            <option value="">All Semesters</option>
            {[1, 2, 3, 4, 5, 6, 7, 8].map((n) => (
              <option key={n} value={n}>Semester {n}</option>
            ))}
          </Select>
          <Select value={statusFilter} onChange={(e) => { setStatusFilter(e.target.value); setPage(1); }}>
            <option value="active">Active Students</option>
            <option value="archived">Archived Students</option>
            <option value="">All Statuses</option>
          </Select>
        </CardBody>
      </Card>

      {/* Table */}
      <Card>
        <CardBody className="p-0 overflow-x-auto">
          {isLoading ? (
            <div className="p-6 space-y-3">
              {Array.from({ length: 6 }).map((_, i) => <SkeletonBlock key={i} className="h-10" />)}
            </div>
          ) : students.length === 0 ? (
            <EmptyState title="No students found" description="Try adjusting your search or department filters." />
          ) : (
            <table className="w-full text-sm">
              <thead className="bg-slate-50 dark:bg-slate-800/60 text-xs uppercase text-slate-500">
                <tr>
                  <th className="px-4 py-3 text-left">PRN</th>
                  <th className="px-4 py-3 text-left">Roll</th>
                  <th className="px-4 py-3 text-left">Student Name</th>
                  <th className="px-4 py-3 text-left">Department</th>
                  <th className="px-4 py-3 text-center">Sem / Div</th>
                  <th className="px-4 py-3 text-center">Status</th>
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {students.map((s) => (
                  <tr key={s.id} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/40">
                    <td className="px-4 py-3 font-mono text-xs">{s.prn}</td>
                    <td className="px-4 py-3 tabular-nums">{s.roll_no}</td>
                    <td className="px-4 py-3 font-medium text-slate-900 dark:text-white">{s.full_name}</td>
                    <td className="px-4 py-3 text-xs">{s.department_code}</td>
                    <td className="px-4 py-3 text-center text-xs">Sem {s.current_semester} &bull; {s.division}</td>
                    <td className="px-4 py-3 text-center">
                      <Badge variant={s.enrollment_status === "active" ? "success" : "default"}>
                        {s.enrollment_status}
                      </Badge>
                    </td>
                    <td className="px-4 py-3 text-right">
                      <div className="inline-flex items-center gap-1">
                        <Button size="sm" variant="ghost" onClick={() => setProfileStudentId(s.id)} title="View Performance">
                          <Eye className="w-3.5 h-3.5" />
                        </Button>
                        {canWrite && (
                          <Button size="sm" variant="ghost" onClick={() => openEdit(s)} title="Edit">
                            <Edit2 className="w-3.5 h-3.5" />
                          </Button>
                        )}
                        {user?.role === "admin" && s.enrollment_status === "active" && (
                          <Button size="sm" variant="ghost" onClick={() => setArchiveTarget(s)} title="Archive">
                            <Archive className="w-3.5 h-3.5 text-amber-600" />
                          </Button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </CardBody>
        <div className="px-4 py-3 border-t border-slate-100 dark:border-slate-800 flex items-center justify-between text-xs text-slate-500">
          <span>Showing page {page} of {totalPages} ({data?.total ?? 0} total students)</span>
          <div className="flex gap-2">
            <Button size="sm" variant="outline" disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>Previous</Button>
            <Button size="sm" variant="outline" disabled={page >= totalPages} onClick={() => setPage((p) => p + 1)}>Next</Button>
          </div>
        </div>
      </Card>

      {/* Add / Edit Modal */}
      <Modal open={modalOpen} onClose={() => setModalOpen(false)} title={editingStudent ? "Edit Student" : "Add New Student"}>
        <form onSubmit={handleSubmit(onSaveStudent)} className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="text-xs font-medium block mb-1">PRN Number</label>
              <Input {...register("prn")} disabled={Boolean(editingStudent)} placeholder="23062171240999" />
              {errors.prn && <p className="text-xs text-rose-500 mt-1">{errors.prn.message}</p>}
            </div>
            <div>
              <label className="text-xs font-medium block mb-1">Roll Number</label>
              <Input {...register("roll_no")} placeholder="61" />
              {errors.roll_no && <p className="text-xs text-rose-500 mt-1">{errors.roll_no.message}</p>}
            </div>
          </div>
          <div>
            <label className="text-xs font-medium block mb-1">Full Name</label>
            <Input {...register("full_name")} placeholder="Fictional Student Name" />
            {errors.full_name && <p className="text-xs text-rose-500 mt-1">{errors.full_name.message}</p>}
          </div>
          <div>
            <label className="text-xs font-medium block mb-1">Email (optional)</label>
            <Input {...register("email")} type="email" placeholder="student@demo.outcomeiq.edu" />
          </div>
          <div className="grid grid-cols-3 gap-3">
            <div>
              <label className="text-xs font-medium block mb-1">Department</label>
              <Select {...register("department_id")}>
                {(meta?.departments || []).map((d: any) => <option key={d.id} value={d.id}>{d.code}</option>)}
              </Select>
            </div>
            <div>
              <label className="text-xs font-medium block mb-1">Semester</label>
              <Input {...register("current_semester")} type="number" min={1} max={8} />
            </div>
            <div>
              <label className="text-xs font-medium block mb-1">Division</label>
              <Input {...register("division")} />
            </div>
          </div>
          <div className="pt-3 flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setModalOpen(false)}>Cancel</Button>
            <Button type="submit" loading={isSubmitting}>Save Student</Button>
          </div>
        </form>
      </Modal>

      {/* Bulk Import Modal */}
      <Modal
        open={importOpen}
        onClose={() => setImportOpen(false)}
        title="Bulk Student CSV / Excel Import"
        subtitle="Required columns: PRN, Roll_No, Full_Name, Department_Code (optional: Semester, Division)"
        maxWidth="max-w-2xl"
      >
        <div className="space-y-4">
          <input
            type="file"
            accept=".csv,.xlsx,.xls"
            onChange={(e) => { setImportFile(e.target.files?.[0] || null); setImportPreview(null); }}
            className="block w-full text-xs file:mr-4 file:py-2 file:px-4 file:rounded-lg file:border-0 file:bg-indigo-50 file:text-indigo-700 hover:file:bg-indigo-100"
          />
          <div className="flex gap-2">
            <Button size="sm" variant="outline" disabled={!importFile} loading={importing} onClick={() => handleValidateOrCommitImport(false)}>
              Validate File
            </Button>
            {importPreview && importPreview.error_count === 0 && (
              <Button size="sm" loading={importing} onClick={() => handleValidateOrCommitImport(true)}>
                Commit {importPreview.valid_count} Students
              </Button>
            )}
          </div>
          {importPreview && (
            <div className="space-y-3 text-xs">
              <div className="flex gap-3">
                <Badge variant="success">Valid: {importPreview.valid_count}</Badge>
                <Badge variant={importPreview.error_count > 0 ? "danger" : "default"}>Errors: {importPreview.error_count}</Badge>
              </div>
              {importPreview.errors?.length > 0 && (
                <div className="rounded-lg border border-rose-200 bg-rose-50 dark:bg-rose-950/40 p-3 max-h-40 overflow-y-auto">
                  {importPreview.errors.map((e: any, i: number) => (
                    <p key={i} className="text-rose-700 dark:text-rose-300">Row {e.row} ({e.prn}): {e.errors.join(", ")}</p>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>
      </Modal>

      {/* Student Performance Profile Modal */}
      <Modal
        open={Boolean(profileStudentId)}
        onClose={() => setProfileStudentId(null)}
        title="Student Performance Profile"
        maxWidth="max-w-2xl"
      >
        {profileLoading ? (
          <SkeletonBlock className="h-40" />
        ) : profileData ? (
          <div className="space-y-4">
            <div className="rounded-xl bg-slate-50 dark:bg-slate-800/50 p-4 grid grid-cols-2 gap-2 text-xs">
              <div><span className="text-slate-500">Name:</span> <strong>{profileData.student.full_name}</strong></div>
              <div><span className="text-slate-500">PRN:</span> <strong>{profileData.student.prn}</strong></div>
              <div><span className="text-slate-500">Department:</span> <strong>{profileData.student.department_name}</strong></div>
              <div><span className="text-slate-500">Sem / Div:</span> <strong>Sem {profileData.student.current_semester} ({profileData.student.division})</strong></div>
            </div>
            <table className="w-full text-xs border">
              <thead className="bg-slate-100 dark:bg-slate-800">
                <tr>
                  <th className="p-2 text-left">Course</th>
                  <th className="p-2 text-left">Assessment</th>
                  <th className="p-2 text-center">Marks</th>
                  <th className="p-2 text-center">%</th>
                </tr>
              </thead>
              <tbody>
                {(profileData.assessments || []).map((a: any) => (
                  <tr key={a.assessment_id} className="border-t border-slate-100 dark:border-slate-800">
                    <td className="p-2 font-medium">{a.course_code}</td>
                    <td className="p-2">{a.assessment_title}</td>
                    <td className="p-2 text-center">{a.is_absent ? "AB" : `${a.obtained_marks} / ${a.max_marks}`}</td>
                    <td className="p-2 text-center font-semibold">{a.is_absent ? "AB" : `${a.percentage}%`}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : null}
      </Modal>

      <ConfirmDialog
        open={Boolean(archiveTarget)}
        title="Archive Student Record"
        description={`Are you sure you want to archive ${archiveTarget?.full_name} (${archiveTarget?.prn})? Historical marks remain preserved.`}
        confirmLabel="Archive"
        variant="danger"
        onConfirm={handleArchive}
        onCancel={() => setArchiveTarget(null)}
      />
    </div>
  );
};
