import React, { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Download, Eye, FileSpreadsheet, FileText, Printer, RefreshCw } from "lucide-react";
import { Badge, Button, Card, CardBody, CardHeader, Modal, Select } from "@/components/ui/Primitives";
import { useToast } from "@/contexts/ToastContext";
import { api, extractErrorMessage } from "@/services/api";

const REPORT_TYPES = [
  "Course Outcome Attainment Report",
  "Program Outcome Attainment Report",
  "Program Specific Outcome Report",
  "CO-PO Mapping Matrix Report",
  "Department Attainment Report",
  "Semester Performance Report",
  "Individual Student Performance Report",
  "Machine Learning Evaluation Report",
  "Attainment Gap Analysis Report",
  "Consolidated Academic Report",
];

export const ReportsPage: React.FC = () => {
  const { toast } = useToast();
  const queryClient = useQueryClient();

  const [reportType, setReportType] = useState(REPORT_TYPES[0]);
  const [courseId, setCourseId] = useState("");
  const [departmentId, setDepartmentId] = useState("");
  const [generating, setGenerating] = useState(false);
  const [previewReport, setPreviewReport] = useState<any>(null);

  const { data: courses } = useQuery({ queryKey: ["courses"], queryFn: async () => (await api.get("/courses")).data });
  const { data: depts } = useQuery({ queryKey: ["departments"], queryFn: async () => (await api.get("/departments")).data });
  const { data: reports } = useQuery({ queryKey: ["reports"], queryFn: async () => (await api.get("/reports")).data });

  const handleGenerate = async () => {
    setGenerating(true);
    try {
      const { data } = await api.post("/reports/generate", {
        report_type: reportType,
        course_id: courseId ? Number(courseId) : courses?.[0]?.id || null,
        department_id: departmentId ? Number(departmentId) : null,
      });
      toast("Report Generated", `${data.report_number} stored (${data.storage_provider}).`, "success");
      setPreviewReport(data);
      queryClient.invalidateQueries({ queryKey: ["reports"] });
    } catch (err) {
      toast("Generation Failed", extractErrorMessage(err), "error");
    } finally {
      setGenerating(false);
    }
  };

  const handleDownload = async (id: number, reportNumber: string, format: "pdf" | "excel") => {
    try {
      const resp = await api.get(`/reports/${id}/download?format=${format}`, { responseType: "blob" });
      const url = window.URL.createObjectURL(new Blob([resp.data]));
      const a = document.createElement("a");
      a.href = url;
      a.download = `${reportNumber}.${format === "pdf" ? "pdf" : "xlsx"}`;
      a.click();
    } catch (err) {
      toast("Download Failed", extractErrorMessage(err), "error");
    }
  };

  return (
    <div className="space-y-5">
      <div>
        <h1 className="font-display text-2xl font-bold">Automated Report Generation</h1>
        <p className="text-sm text-slate-500">Generate, preview, print, and download formatted PDF and Excel academic attainment reports.</p>
      </div>

      {/* Generator Bar */}
      <Card>
        <CardBody className="p-4 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 items-end">
          <div>
            <label className="text-xs font-medium block mb-1">Report Type</label>
            <Select value={reportType} onChange={(e) => setReportType(e.target.value)}>
              {REPORT_TYPES.map((t) => <option key={t} value={t}>{t}</option>)}
            </Select>
          </div>
          <div>
            <label className="text-xs font-medium block mb-1">Department</label>
            <Select value={departmentId} onChange={(e) => setDepartmentId(e.target.value)}>
              <option value="">Auto / All Departments</option>
              {(depts || []).map((d: any) => <option key={d.id} value={d.id}>{d.code} — {d.name}</option>)}
            </Select>
          </div>
          <div>
            <label className="text-xs font-medium block mb-1">Course</label>
            <Select value={courseId} onChange={(e) => setCourseId(e.target.value)}>
              <option value="">Default Course</option>
              {(courses || []).map((c: any) => <option key={c.id} value={c.id}>{c.code} — {c.title}</option>)}
            </Select>
          </div>
          <Button onClick={handleGenerate} loading={generating}>
            <RefreshCw className="w-4 h-4" /> Generate PDF & Excel
          </Button>
        </CardBody>
      </Card>

      {/* Report History */}
      <Card>
        <CardHeader><h3 className="text-sm font-semibold">Report Repository ({(reports || []).length})</h3></CardHeader>
        <CardBody className="p-0 overflow-x-auto">
          <table className="w-full text-xs">
            <thead className="bg-slate-50 dark:bg-slate-800">
              <tr>
                <th className="p-3 text-left">Report ID</th>
                <th className="p-3 text-left">Title</th>
                <th className="p-3 text-center">Type</th>
                <th className="p-3 text-center">Storage</th>
                <th className="p-3 text-center">Status</th>
                <th className="p-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {(reports || []).map((r: any) => (
                <tr key={r.id}>
                  <td className="p-3 font-mono font-medium">{r.report_number}</td>
                  <td className="p-3">{r.title}</td>
                  <td className="p-3 text-center">{r.report_type}</td>
                  <td className="p-3 text-center uppercase"><Badge variant="outline">{r.storage_provider}</Badge></td>
                  <td className="p-3 text-center"><Badge variant="success">{r.approval_status}</Badge></td>
                  <td className="p-3 text-right">
                    <div className="inline-flex gap-1.5">
                      <Button size="sm" variant="ghost" onClick={() => setPreviewReport(r)} title="Preview">
                        <Eye className="w-3.5 h-3.5" />
                      </Button>
                      <Button size="sm" variant="outline" onClick={() => handleDownload(r.id, r.report_number, "pdf")}>
                        <FileText className="w-3.5 h-3.5" /> PDF
                      </Button>
                      <Button size="sm" variant="outline" onClick={() => handleDownload(r.id, r.report_number, "excel")}>
                        <FileSpreadsheet className="w-3.5 h-3.5" /> Excel
                      </Button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </CardBody>
      </Card>

      {/* Live Report Preview Modal */}
      <Modal
        open={Boolean(previewReport)}
        onClose={() => setPreviewReport(null)}
        title={`Report Preview — ${previewReport?.report_number}`}
        maxWidth="max-w-3xl"
      >
        {previewReport && (
          <div className="space-y-4 text-xs">
            <div className="flex items-center justify-between border-b pb-3 border-slate-100 dark:border-slate-800">
              <div>
                <h4 className="font-display text-base font-bold text-indigo-600">Ashokrao Mane Group of Institutions (AMGOI), Kolhapur</h4>
                <p className="text-slate-500">{previewReport.title}</p>
              </div>
              <div className="flex gap-2">
                <Button size="sm" variant="outline" onClick={() => window.print()}><Printer className="w-3.5 h-3.5" /> Print</Button>
                <Button size="sm" onClick={() => handleDownload(previewReport.id, previewReport.report_number, "pdf")}>
                  <Download className="w-3.5 h-3.5" /> PDF
                </Button>
              </div>
            </div>

            <div className="grid sm:grid-cols-3 gap-3 bg-slate-50 dark:bg-slate-800/50 p-3 rounded-lg">
              <div><span className="text-slate-500">Course:</span> <strong>{previewReport.metadata?.course_label}</strong></div>
              <div><span className="text-slate-500">Avg CO:</span> <strong>{previewReport.metadata?.student_stats?.avg_co_attainment}</strong></div>
              <div><span className="text-slate-500">Avg PO:</span> <strong>{previewReport.metadata?.student_stats?.avg_po_attainment}</strong></div>
            </div>

            {previewReport.metadata?.co_rows?.length > 0 && (
              <table className="w-full border">
                <thead className="bg-slate-100 dark:bg-slate-800">
                  <tr>
                    <th className="p-2 text-left">CO</th>
                    <th className="p-2 text-center">Eligible</th>
                    <th className="p-2 text-center">Met</th>
                    <th className="p-2 text-center">Final %</th>
                    <th className="p-2 text-center">Level</th>
                  </tr>
                </thead>
                <tbody>
                  {previewReport.metadata.co_rows.map((row: any) => (
                    <tr key={row.co_code} className="border-t border-slate-100 dark:border-slate-800">
                      <td className="p-2 font-semibold">{row.co_code}</td>
                      <td className="p-2 text-center">{row.eligible_students}</td>
                      <td className="p-2 text-center">{row.students_meeting_target}</td>
                      <td className="p-2 text-center font-bold">{row.final_pct != null ? `${row.final_pct}%` : "N/A"}</td>
                      <td className="p-2 text-center">{row.attainment_level != null ? `Level ${row.attainment_level}` : "N/A"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        )}
      </Modal>
    </div>
  );
};
