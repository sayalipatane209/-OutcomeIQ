import React, { useEffect, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, CheckCircle2, FileImage, ScanText, UploadCloud } from "lucide-react";
import { Badge, Button, Card, CardBody, CardHeader, Select, cn } from "@/components/ui/Primitives";
import { useToast } from "@/contexts/ToastContext";
import { api, extractErrorMessage } from "@/services/api";

export const OcrPage: React.FC = () => {
  const { toast } = useToast();
  const queryClient = useQueryClient();

  const [courseId, setCourseId] = useState("");
  const [assessmentId, setAssessmentId] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [processing, setProcessing] = useState(false);
  const [saving, setSaving] = useState(false);
  const [ocrResult, setOcrResult] = useState<any>(null);
  const [editableRows, setEditableRows] = useState<any[]>([]);
  const [dragOver, setDragOver] = useState(false);

  const { data: courses } = useQuery({
    queryKey: ["courses"],
    queryFn: async () => (await api.get("/courses")).data,
  });

  useEffect(() => {
    if (!courseId && courses?.length > 0) setCourseId(String(courses[0].id));
  }, [courses, courseId]);

  const { data: assessments } = useQuery({
    queryKey: ["assessments", courseId],
    queryFn: async () => (await api.get("/assessments", { params: { course_id: courseId } })).data,
    enabled: Boolean(courseId),
  });

  useEffect(() => {
    if (assessments?.length > 0 && !assessments.some((a: any) => String(a.id) === assessmentId)) {
      setAssessmentId(String(assessments[0].id));
    }
  }, [assessments, assessmentId]);

  const { data: historyJobs } = useQuery({
    queryKey: ["ocr-jobs"],
    queryFn: async () => (await api.get("/ocr/jobs")).data,
  });

  const handleSelectFile = (selected: File | null) => {
    setFile(selected);
    setOcrResult(null);
    if (selected && selected.type.startsWith("image/")) {
      setPreviewUrl(URL.createObjectURL(selected));
    } else {
      setPreviewUrl(null);
    }
  };

  const handleRunOcr = async () => {
    if (!file) return;
    setProcessing(true);
    try {
      const fd = new FormData();
      fd.append("file", file);
      if (courseId) fd.append("course_id", courseId);
      if (assessmentId) fd.append("assessment_id", assessmentId);

      const { data } = await api.post("/ocr/upload", fd);
      setOcrResult(data);
      setEditableRows(data.extracted_rows || []);
      toast("OCR Complete", `Extracted ${data.extracted_rows?.length || 0} student rows (avg confidence ${data.average_confidence}%).`, "success");
      queryClient.invalidateQueries({ queryKey: ["ocr-jobs"] });
    } catch (err) {
      toast("OCR Failed", extractErrorMessage(err), "error");
    } finally {
      setProcessing(false);
    }
  };

  const handleConfirmSave = async () => {
    if (!ocrResult?.ocr_upload_id || !assessmentId) return;
    setSaving(true);
    try {
      const { data } = await api.post(`/ocr/jobs/${ocrResult.ocr_upload_id}/confirm`, {
        assessment_id: Number(assessmentId),
        rows: editableRows.map((r) => ({
          prn: r.prn || "",
          roll_no: r.roll_no || "",
          student_name: r.student_name || "",
          is_absent: Boolean(r.is_absent),
          marks: Object.fromEntries(
            Object.entries(r.marks || {}).map(([k, v]) => [k, v === "" || v == null ? null : Number(v)])
          ),
        })),
      });
      toast("Marks Committed", `Saved ${data.mark_cells_saved} mark cells across ${data.students_saved} students.`, "success");
      queryClient.invalidateQueries({ queryKey: ["ocr-jobs"] });
    } catch (err) {
      toast("Confirm Failed", extractErrorMessage(err), "error");
    } finally {
      setSaving(false);
    }
  };

  const selectedAssess = (assessments || []).find((a: any) => String(a.id) === assessmentId);
  const qCols: string[] = selectedAssess?.questions?.map((q: any) => q.question_no) || ["Q1", "Q2", "Q3", "Q4", "Q5", "Q6"];

  return (
    <div className="space-y-5">
      <div>
        <h1 className="font-display text-2xl font-bold">OCR Result Extraction</h1>
        <p className="text-sm text-slate-500">
          Upload PNG, JPG, JPEG, or PDF result sheets. OpenCV deskews & enhances images before Tesseract extracts marks for faculty confirmation.
        </p>
      </div>

      {/* Upload & Config */}
      <div className="grid lg:grid-cols-12 gap-5">
        <Card className="lg:col-span-5">
          <CardHeader>
            <h3 className="text-sm font-semibold">1. Select Target Assessment & Result File</h3>
          </CardHeader>
          <CardBody className="space-y-4">
            <div className="space-y-2.5">
              <label className="text-xs font-medium block">Course</label>
              <Select value={courseId} onChange={(e) => setCourseId(e.target.value)}>
                {(courses || []).map((c: any) => <option key={c.id} value={c.id}>{c.code} — {c.title}</option>)}
              </Select>
              <label className="text-xs font-medium block">Target Assessment</label>
              <Select value={assessmentId} onChange={(e) => setAssessmentId(e.target.value)}>
                {(assessments || []).map((a: any) => <option key={a.id} value={a.id}>{a.title}</option>)}
              </Select>
            </div>

            <div
              onDragOver={(e) => { e.preventDefault(); setDragOver(true); }}
              onDragLeave={() => setDragOver(false)}
              onDrop={(e) => {
                e.preventDefault();
                setDragOver(false);
                handleSelectFile(e.dataTransfer.files?.[0] || null);
              }}
              className={cn(
                "border-2 border-dashed rounded-xl p-6 text-center transition-colors",
                dragOver ? "border-indigo-500 bg-indigo-50/40 dark:bg-indigo-950/30" : "border-slate-200 dark:border-slate-700"
              )}
            >
              <UploadCloud className="w-8 h-8 mx-auto text-indigo-500 mb-2" />
              <p className="text-xs font-medium text-slate-700 dark:text-slate-300">
                Drag and drop PNG, JPG, JPEG, or PDF result document
              </p>
              <input
                type="file"
                accept=".png,.jpg,.jpeg,.pdf"
                onChange={(e) => handleSelectFile(e.target.files?.[0] || null)}
                className="mt-3 text-xs file:mr-3 file:py-1.5 file:px-3 file:rounded-lg file:border-0 file:bg-indigo-50 file:text-indigo-700"
              />
              {file && (
                <div className="mt-3 inline-flex items-center gap-2 rounded-lg bg-slate-100 dark:bg-slate-800 px-3 py-1 text-xs">
                  <FileImage className="w-3.5 h-3.5 text-indigo-500" />
                  <span>{file.name} ({Math.round(file.size / 1024)} KB)</span>
                </div>
              )}
            </div>

            <Button className="w-full" disabled={!file} loading={processing} onClick={handleRunOcr}>
              <ScanText className="w-4 h-4" /> Extract Marks with OpenCV + Tesseract
            </Button>

            {previewUrl && (
              <div className="rounded-lg border border-slate-200 dark:border-slate-800 overflow-hidden">
                <img src={previewUrl} alt="Result preview" className="w-full max-h-56 object-contain bg-white" />
              </div>
            )}
          </CardBody>
        </Card>

        {/* Extracted Text + Editable Verification Table */}
        <Card className="lg:col-span-7">
          <CardHeader>
            <div>
              <h3 className="text-sm font-semibold">2. Review & Confirm Extracted Marks</h3>
              {ocrResult && (
                <p className="text-xs text-slate-500">
                  Average Confidence: <strong>{ocrResult.average_confidence}%</strong> &bull; Storage: {ocrResult.storage_provider}
                </p>
              )}
            </div>
            {ocrResult && (
              <Button size="sm" onClick={handleConfirmSave} loading={saving} disabled={editableRows.length === 0}>
                <CheckCircle2 className="w-4 h-4" /> Confirm & Save Marks
              </Button>
            )}
          </CardHeader>
          <CardBody className="space-y-4">
            {!ocrResult ? (
              <div className="py-16 text-center text-xs text-slate-400">
                Upload a sample result image (see <code>sample-results/sample_result_sheet_cs501.png</code>) and click Extract Marks to review OCR results here.
              </div>
            ) : (
              <>
                {ocrResult.warnings?.length > 0 && (
                  <div className="rounded-lg border border-amber-200 bg-amber-50 dark:bg-amber-950/30 p-3 text-xs text-amber-800 dark:text-amber-300 flex items-start gap-2">
                    <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
                    <div>{ocrResult.warnings.join(" ")}</div>
                  </div>
                )}

                <div className="overflow-x-auto border border-slate-200 dark:border-slate-800 rounded-xl">
                  <table className="w-full text-xs">
                    <thead className="bg-slate-50 dark:bg-slate-800">
                      <tr>
                        <th className="p-2 text-left">PRN</th>
                        <th className="p-2 text-left">Roll</th>
                        <th className="p-2 text-left">Name</th>
                        <th className="p-2 text-center">Conf</th>
                        <th className="p-2 text-center">AB</th>
                        {qCols.map((q) => <th key={q} className="p-2 text-center">{q}</th>)}
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                      {editableRows.map((row, rIdx) => (
                        <tr key={rIdx} className={cn(row.needs_review && "bg-amber-50/50 dark:bg-amber-950/20")}>
                          <td className="p-1.5">
                            <input
                              value={row.prn || ""}
                              onChange={(e) => {
                                const next = [...editableRows];
                                next[rIdx].prn = e.target.value;
                                setEditableRows(next);
                              }}
                              className="w-32 h-7 px-2 rounded border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-950 font-mono text-[11px]"
                            />
                          </td>
                          <td className="p-1.5">
                            <input
                              value={row.roll_no || ""}
                              onChange={(e) => {
                                const next = [...editableRows];
                                next[rIdx].roll_no = e.target.value;
                                setEditableRows(next);
                              }}
                              className="w-12 h-7 px-1.5 rounded border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-950 text-center"
                            />
                          </td>
                          <td className="p-1.5 text-[11px] font-medium max-w-[140px] truncate">{row.student_name}</td>
                          <td className="p-1.5 text-center">
                            <Badge variant={row.confidence >= 80 ? "success" : row.confidence >= 65 ? "warning" : "danger"}>
                              {row.confidence}%
                            </Badge>
                          </td>
                          <td className="p-1.5 text-center">
                            <input
                              type="checkbox"
                              checked={Boolean(row.is_absent)}
                              onChange={(e) => {
                                const next = [...editableRows];
                                next[rIdx].is_absent = e.target.checked;
                                setEditableRows(next);
                              }}
                            />
                          </td>
                          {qCols.map((q) => (
                            <td key={q} className="p-1">
                              <input
                                type="number"
                                step="0.5"
                                disabled={row.is_absent}
                                value={row.is_absent ? "" : (row.marks?.[q] ?? "")}
                                onChange={(e) => {
                                  const next = [...editableRows];
                                  next[rIdx].marks = { ...next[rIdx].marks, [q]: e.target.value };
                                  setEditableRows(next);
                                }}
                                className={cn(
                                  "w-12 h-7 rounded border text-center bg-white dark:bg-slate-950",
                                  row.marks?.[q] == null && !row.is_absent ? "border-amber-400" : "border-slate-200 dark:border-slate-700"
                                )}
                              />
                            </td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>

                <div>
                  <p className="text-xs font-semibold mb-1">Raw Extracted Tesseract Output</p>
                  <pre className="rounded-lg bg-slate-950 text-slate-200 p-3 text-[11px] max-h-40 overflow-y-auto whitespace-pre-wrap">
                    {ocrResult.raw_text || "(empty)"}
                  </pre>
                </div>
              </>
            )}
          </CardBody>
        </Card>
      </div>

      {/* OCR Job History */}
      <Card>
        <CardHeader><h3 className="text-sm font-semibold">Recent OCR Jobs</h3></CardHeader>
        <CardBody className="p-0 overflow-x-auto">
          <table className="w-full text-xs">
            <thead className="bg-slate-50 dark:bg-slate-800">
              <tr>
                <th className="p-3 text-left">File</th>
                <th className="p-3 text-center">Rows</th>
                <th className="p-3 text-center">Confidence</th>
                <th className="p-3 text-center">Storage</th>
                <th className="p-3 text-center">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {(historyJobs || []).map((j: any) => (
                <tr key={j.id}>
                  <td className="p-3 font-medium">{j.original_filename}</td>
                  <td className="p-3 text-center">{j.row_count}</td>
                  <td className="p-3 text-center">{j.average_confidence}%</td>
                  <td className="p-3 text-center uppercase">{j.storage_provider}</td>
                  <td className="p-3 text-center">
                    <Badge variant={j.status === "completed" ? "success" : j.status === "failed" ? "danger" : "warning"}>
                      {j.status}
                    </Badge>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </CardBody>
      </Card>
    </div>
  );
};
