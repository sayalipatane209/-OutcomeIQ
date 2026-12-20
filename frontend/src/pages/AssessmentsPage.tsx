import React, { useEffect, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Download, Plus, Save, Sparkles, Upload } from "lucide-react";
import { Badge, Button, Card, CardBody, CardHeader, Input, Modal, Select } from "@/components/ui/Primitives";
import { useAuth } from "@/contexts/AuthContext";
import { useToast } from "@/contexts/ToastContext";
import { api, extractErrorMessage } from "@/services/api";

const ASSESSMENT_TYPES = [
  "Unit Test",
  "Internal Assessment",
  "Mid-Semester Examination",
  "End-Semester Examination",
  "Practical Examination",
  "Assignment",
  "Quiz",
  "Project Assessment",
];

export const AssessmentsPage: React.FC = () => {
  const { user } = useAuth();
  const { toast } = useToast();
  const queryClient = useQueryClient();

  const [courseId, setCourseId] = useState("");
  const [selectedAssessmentId, setSelectedAssessmentId] = useState("");
  const [createOpen, setCreateOpen] = useState(false);
  const [importFile, setImportFile] = useState<File | null>(null);
  const [importPreview, setImportPreview] = useState<any>(null);
  const [localMarks, setLocalMarks] = useState<Record<string, any>>({});
  const [savingMarks, setSavingMarks] = useState(false);

  const [newAssess, setNewAssess] = useState({
    title: "Unit Test 2",
    assessment_type: "Unit Test",
    max_marks: 20,
    weight_percentage: 25,
    absent_policy: "exclude",
    questions: [
      { question_no: "Q1", question_text: "Explain supervised learning and classification models.", max_marks: 10, co_id: "" },
      { question_no: "Q2", question_text: "Evaluate confusion matrix metrics on a test dataset.", max_marks: 10, co_id: "" },
    ],
  });
  const [coSuggestions, setCoSuggestions] = useState<Record<number, any>>({});

  const canEdit = user?.role === "admin" || user?.role === "faculty";

  const { data: courses } = useQuery({
    queryKey: ["courses"],
    queryFn: async () => (await api.get("/courses")).data,
  });

  useEffect(() => {
    if (!courseId && courses?.length > 0) {
      const preferred = courses.find((c: any) => c.code === "CS501") || courses[0];
      setCourseId(String(preferred.id));
    }
  }, [courses, courseId]);

  const { data: cos } = useQuery({
    queryKey: ["course-outcomes", courseId],
    queryFn: async () => (await api.get(`/courses/${courseId}/outcomes`)).data,
    enabled: Boolean(courseId),
  });

  const { data: assessments } = useQuery({
    queryKey: ["assessments", courseId],
    queryFn: async () => (await api.get("/assessments", { params: { course_id: courseId } })).data,
    enabled: Boolean(courseId),
  });

  useEffect(() => {
    if (assessments?.length > 0 && !assessments.some((a: any) => String(a.id) === selectedAssessmentId)) {
      setSelectedAssessmentId(String(assessments[0].id));
    }
  }, [assessments, selectedAssessmentId]);

  const { data: marksData } = useQuery({
    queryKey: ["assessment-marks", selectedAssessmentId],
    queryFn: async () => (await api.get(`/assessments/${selectedAssessmentId}/marks`)).data,
    enabled: Boolean(selectedAssessmentId),
  });

  useEffect(() => {
    if (marksData?.rows) {
      const map: Record<string, any> = {};
      marksData.rows.forEach((r: any) => {
        map[String(r.student_id)] = { is_absent: r.is_absent, marks: { ...r.marks } };
      });
      setLocalMarks(map);
    }
  }, [marksData]);

  const handleIdentifyQuestionCo = async (qIdx: number) => {
    if (!courseId) return;
    const qItem = newAssess.questions[qIdx];
    try {
      const { data } = await api.post("/mapping/identify-co", {
        course_id: Number(courseId),
        question_text: qItem.question_text,
        assessment_title: newAssess.title,
      });
      setCoSuggestions((prev) => ({ ...prev, [qIdx]: data }));
      const nextQs = [...newAssess.questions];
      nextQs[qIdx].co_id = String(data.recommended_co_id);
      setNewAssess((prev) => ({ ...prev, questions: nextQs }));
    } catch (err) {
      toast("CO Identification failed", extractErrorMessage(err), "error");
    }
  };

  const handleCreateAssessment = async (e: React.FormEvent) => {
    e.preventDefault();
    const courseObj = (courses || []).find((c: any) => String(c.id) === courseId);
    if (!courseObj) return;
    try {
      await api.post("/assessments", {
        course_id: courseObj.id,
        academic_year_id: courseObj.academic_year_id,
        semester_id: courseObj.semester_id,
        title: newAssess.title,
        assessment_type: newAssess.assessment_type,
        max_marks: Number(newAssess.max_marks),
        weight_percentage: Number(newAssess.weight_percentage),
        absent_policy: newAssess.absent_policy,
        questions: newAssess.questions.map((q) => ({
          question_no: q.question_no,
          question_text: q.question_text,
          max_marks: Number(q.max_marks),
          co_mappings: q.co_id
            ? [{ course_outcome_id: Number(q.co_id), allocation_weight: 1.0, is_ai_suggested: true }]
            : cos?.[0]
            ? [{ course_outcome_id: cos[0].id, allocation_weight: 1.0, is_ai_suggested: false }]
            : [],
        })),
      });
      toast("Assessment created", `${newAssess.title} saved with question-CO mappings.`, "success");
      setCreateOpen(false);
      queryClient.invalidateQueries({ queryKey: ["assessments", courseId] });
    } catch (err) {
      toast("Create failed", extractErrorMessage(err), "error");
    }
  };

  const handleSaveManualMarks = async () => {
    if (!marksData?.assessment) return;
    setSavingMarks(true);
    try {
      const entries: any[] = [];
      const questions = marksData.assessment.questions || [];
      Object.entries(localMarks).forEach(([stuIdStr, state]) => {
        questions.forEach((q: any) => {
          const val = state.marks?.[q.question_no];
          entries.push({
            student_id: Number(stuIdStr),
            question_id: q.id,
            marks_obtained: state.is_absent || val === "" || val == null ? null : Number(val),
            is_absent: Boolean(state.is_absent),
          });
        });
      });
      const { data } = await api.post(`/assessments/${selectedAssessmentId}/marks`, { entries });
      toast("Marks saved", `Updated ${data.updated_count} entries.`, "success");
      queryClient.invalidateQueries({ queryKey: ["assessment-marks", selectedAssessmentId] });
    } catch (err) {
      toast("Validation error", extractErrorMessage(err), "error");
    } finally {
      setSavingMarks(false);
    }
  };

  const handleDownloadTemplate = async (format: "csv" | "xlsx") => {
    if (!selectedAssessmentId) return;
    const resp = await api.get(`/assessments/${selectedAssessmentId}/template?format=${format}`, { responseType: "blob" });
    const url = window.URL.createObjectURL(new Blob([resp.data]));
    const a = document.createElement("a");
    a.href = url;
    a.download = `marks_template_${selectedAssessmentId}.${format}`;
    a.click();
  };

  const handleMarksFileImport = async (commit: boolean) => {
    if (!importFile || !selectedAssessmentId) return;
    try {
      const fd = new FormData();
      fd.append("assessment_id", selectedAssessmentId);
      fd.append("commit", String(commit));
      fd.append("file", importFile);
      const { data } = await api.post("/marks/import", fd);
      setImportPreview(data);
      if (commit && data.committed) {
        toast("Marks imported", `Updated ${data.students_updated} students.`, "success");
        setImportFile(null);
        setImportPreview(null);
        queryClient.invalidateQueries({ queryKey: ["assessment-marks", selectedAssessmentId] });
      }
    } catch (err) {
      toast("Import error", extractErrorMessage(err), "error");
    }
  };

  const questions = marksData?.assessment?.questions || [];

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="font-display text-2xl font-bold">Assessments & Marks Entry</h1>
          <p className="text-sm text-slate-500">Design assessments with R CO identification, enter marks manually, or import validated CSV/Excel files.</p>
        </div>
        <div className="flex flex-wrap gap-2">
          {selectedAssessmentId && (
            <>
              <Button size="sm" variant="outline" onClick={() => handleDownloadTemplate("csv")}>
                <Download className="w-4 h-4" /> CSV Template
              </Button>
              <Button size="sm" variant="outline" onClick={() => handleDownloadTemplate("xlsx")}>
                <Download className="w-4 h-4" /> Excel Template
              </Button>
            </>
          )}
          {canEdit && (
            <Button size="sm" onClick={() => setCreateOpen(true)}>
              <Plus className="w-4 h-4" /> New Assessment
            </Button>
          )}
        </div>
      </div>

      <Card>
        <CardBody className="p-4 grid sm:grid-cols-2 gap-3">
          <Select value={courseId} onChange={(e) => setCourseId(e.target.value)}>
            {(courses || []).map((c: any) => <option key={c.id} value={c.id}>{c.code} — {c.title}</option>)}
          </Select>
          <Select value={selectedAssessmentId} onChange={(e) => setSelectedAssessmentId(e.target.value)}>
            {(assessments || []).map((a: any) => <option key={a.id} value={a.id}>{a.title} ({a.assessment_type})</option>)}
          </Select>
        </CardBody>
      </Card>

      {/* CSV/Excel Bulk Marks Import Card */}
      {canEdit && selectedAssessmentId && (
        <Card>
          <CardHeader>
            <div>
              <h3 className="text-sm font-semibold">CSV / Excel Marks Upload (With Pre-Commit Validation)</h3>
              <p className="text-xs text-slate-500">Format: Student_ID, PRN, Roll_No, Q1, Q2, ... (Blank = missing, AB = absent, 0 = zero)</p>
            </div>
          </CardHeader>
          <CardBody className="space-y-3">
            <div className="flex flex-wrap items-center gap-3">
              <input
                type="file"
                accept=".csv,.xlsx,.xls"
                onChange={(e) => { setImportFile(e.target.files?.[0] || null); setImportPreview(null); }}
                className="text-xs file:mr-3 file:py-1.5 file:px-3 file:rounded-lg file:border-0 file:bg-indigo-50 file:text-indigo-700"
              />
              <Button size="sm" variant="outline" disabled={!importFile} onClick={() => handleMarksFileImport(false)}>
                <Upload className="w-4 h-4" /> Preview & Validate
              </Button>
              {importPreview && importPreview.error_count === 0 && (
                <Button size="sm" onClick={() => handleMarksFileImport(true)}>
                  Commit {importPreview.valid_count} Rows
                </Button>
              )}
            </div>
            {importPreview && (
              <div className="text-xs space-y-2">
                <div className="flex gap-2">
                  <Badge variant="success">Valid: {importPreview.valid_count}</Badge>
                  <Badge variant={importPreview.error_count > 0 ? "danger" : "default"}>Errors: {importPreview.error_count}</Badge>
                </div>
                {importPreview.errors?.length > 0 && (
                  <div className="rounded-lg bg-rose-50 dark:bg-rose-950/30 p-3 text-rose-700 dark:text-rose-300 max-h-32 overflow-y-auto">
                    {importPreview.errors.map((e: any, i: number) => (
                      <p key={i}>Row {e.row} ({e.identifier}): {e.errors.join("; ")}</p>
                    ))}
                  </div>
                )}
              </div>
            )}
          </CardBody>
        </Card>
      )}

      {/* Manual Marks Entry Table */}
      <Card>
        <CardHeader>
          <div>
            <h3 className="text-sm font-semibold">Student Marks Ledger ({marksData?.rows?.length || 0} Enrolled)</h3>
            <p className="text-xs text-slate-500">Absent Policy: {marksData?.assessment?.absent_policy || "exclude"}</p>
          </div>
          {canEdit && (
            <Button size="sm" onClick={handleSaveManualMarks} loading={savingMarks}>
              <Save className="w-4 h-4" /> Save Marks
            </Button>
          )}
        </CardHeader>
        <CardBody className="p-0 overflow-x-auto max-h-[520px]">
          <table className="w-full text-xs">
            <thead className="bg-slate-50 dark:bg-slate-800 sticky top-0">
              <tr>
                <th className="p-3 text-left">Roll</th>
                <th className="p-3 text-left">PRN</th>
                <th className="p-3 text-left">Student Name</th>
                <th className="p-3 text-center">Absent</th>
                {questions.map((q: any) => (
                  <th key={q.id} className="p-3 text-center">{q.question_no} (/{q.max_marks})</th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {(marksData?.rows || []).slice(0, 60).map((row: any) => {
                const state = localMarks[String(row.student_id)] || { is_absent: row.is_absent, marks: row.marks };
                return (
                  <tr key={row.student_id} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/40">
                    <td className="p-2.5">{row.roll_no}</td>
                    <td className="p-2.5 font-mono">{row.prn}</td>
                    <td className="p-2.5 font-medium">{row.full_name}</td>
                    <td className="p-2.5 text-center">
                      <input
                        type="checkbox"
                        disabled={!canEdit}
                        checked={Boolean(state.is_absent)}
                        onChange={(e) =>
                          setLocalMarks((prev) => ({
                            ...prev,
                            [String(row.student_id)]: { ...state, is_absent: e.target.checked },
                          }))
                        }
                      />
                    </td>
                    {questions.map((q: any) => (
                      <td key={q.id} className="p-1.5 text-center">
                        <input
                          type="number"
                          step="0.5"
                          min={0}
                          max={q.max_marks}
                          disabled={!canEdit || state.is_absent}
                          value={state.is_absent ? "" : (state.marks?.[q.question_no] ?? "")}
                          onChange={(e) =>
                            setLocalMarks((prev) => ({
                              ...prev,
                              [String(row.student_id)]: {
                                ...state,
                                marks: { ...state.marks, [q.question_no]: e.target.value },
                              },
                            }))
                          }
                          className="w-16 h-7 rounded border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-950 text-center text-xs disabled:opacity-40"
                        />
                      </td>
                    ))}
                  </tr>
                );
              })}
            </tbody>
          </table>
        </CardBody>
      </Card>

      {/* Create Assessment Modal with R CO Identification */}
      <Modal open={createOpen} onClose={() => setCreateOpen(false)} title="Configure Assessment & AI CO Mapping" maxWidth="max-w-2xl">
        <form onSubmit={handleCreateAssessment} className="space-y-4">
          <div className="grid sm:grid-cols-2 gap-3">
            <div>
              <label className="text-xs font-medium block mb-1">Assessment Title</label>
              <Input required value={newAssess.title} onChange={(e) => setNewAssess({ ...newAssess, title: e.target.value })} />
            </div>
            <div>
              <label className="text-xs font-medium block mb-1">Type</label>
              <Select value={newAssess.assessment_type} onChange={(e) => setNewAssess({ ...newAssess, assessment_type: e.target.value })}>
                {ASSESSMENT_TYPES.map((t) => <option key={t} value={t}>{t}</option>)}
              </Select>
            </div>
          </div>
          <div className="grid grid-cols-3 gap-3">
            <div>
              <label className="text-xs font-medium block mb-1">Max Marks</label>
              <Input type="number" min={1} value={newAssess.max_marks} onChange={(e) => setNewAssess({ ...newAssess, max_marks: Number(e.target.value) })} />
            </div>
            <div>
              <label className="text-xs font-medium block mb-1">Weight %</label>
              <Input type="number" min={0} max={100} value={newAssess.weight_percentage} onChange={(e) => setNewAssess({ ...newAssess, weight_percentage: Number(e.target.value) })} />
            </div>
            <div>
              <label className="text-xs font-medium block mb-1">Absent Policy</label>
              <Select value={newAssess.absent_policy} onChange={(e) => setNewAssess({ ...newAssess, absent_policy: e.target.value })}>
                <option value="exclude">Exclude from denominator</option>
                <option value="zero">Count as Zero</option>
              </Select>
            </div>
          </div>

          <div className="space-y-3">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold">Questions & R-Assisted CO Identification</span>
              <Button
                type="button"
                size="sm"
                variant="outline"
                onClick={() =>
                  setNewAssess((prev) => ({
                    ...prev,
                    questions: [...prev.questions, { question_no: `Q${prev.questions.length + 1}`, question_text: "", max_marks: 5, co_id: "" }],
                  }))
                }
              >
                + Add Question
              </Button>
            </div>
            {newAssess.questions.map((q, idx) => (
              <div key={idx} className="rounded-lg border border-slate-200 dark:border-slate-800 p-3 space-y-2">
                <div className="grid grid-cols-12 gap-2">
                  <Input
                    className="col-span-2"
                    value={q.question_no}
                    onChange={(e) => {
                      const next = [...newAssess.questions];
                      next[idx].question_no = e.target.value;
                      setNewAssess({ ...newAssess, questions: next });
                    }}
                  />
                  <Input
                    className="col-span-8"
                    placeholder="Question text for R NLP CO identification..."
                    value={q.question_text}
                    onChange={(e) => {
                      const next = [...newAssess.questions];
                      next[idx].question_text = e.target.value;
                      setNewAssess({ ...newAssess, questions: next });
                    }}
                  />
                  <Input
                    type="number"
                    className="col-span-2"
                    value={q.max_marks}
                    onChange={(e) => {
                      const next = [...newAssess.questions];
                      next[idx].max_marks = Number(e.target.value);
                      setNewAssess({ ...newAssess, questions: next });
                    }}
                  />
                </div>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <Select
                      className="w-40 h-8 text-xs"
                      value={q.co_id}
                      onChange={(e) => {
                        const next = [...newAssess.questions];
                        next[idx].co_id = e.target.value;
                        setNewAssess({ ...newAssess, questions: next });
                      }}
                    >
                      <option value="">Select CO...</option>
                      {(cos || []).map((co: any) => <option key={co.id} value={co.id}>{co.co_code} ({co.blooms_level})</option>)}
                    </Select>
                    <Button type="button" size="sm" variant="ghost" onClick={() => handleIdentifyQuestionCo(idx)}>
                      <Sparkles className="w-3.5 h-3.5 text-indigo-600" /> Identify CO (R)
                    </Button>
                  </div>
                  {coSuggestions[idx] && (
                    <span className="text-[11px] text-indigo-600 dark:text-indigo-400">
                      Suggested: <strong>{coSuggestions[idx].recommended_co_code}</strong> &bull; Bloom's: {coSuggestions[idx].recommended_blooms_level} &bull; Sim: {coSuggestions[idx].similarity_score}
                    </span>
                  )}
                </div>
              </div>
            ))}
          </div>

          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setCreateOpen(false)}>Cancel</Button>
            <Button type="submit">Create Assessment</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
