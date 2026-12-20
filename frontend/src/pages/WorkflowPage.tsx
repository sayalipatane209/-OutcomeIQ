import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { ArrowRight, CheckCircle2, Circle, Play } from "lucide-react";
import { Badge, Button, Card, CardBody, CardHeader, Select, cn } from "@/components/ui/Primitives";
import { useToast } from "@/contexts/ToastContext";
import { api, extractErrorMessage } from "@/services/api";

const WIZARD_STEPS = [
  { num: 1, title: "Select Academic Year & Course", route: "/courses", desc: "Choose active cohort and target course." },
  { num: 2, title: "Configure Assessment & Questions", route: "/assessments", desc: "Define Unit Test / End-Sem weights & question marks." },
  { num: 3, title: "Upload Student Marks or Result Image", route: "/assessments", desc: "Manual grid, CSV/Excel upload, or OCR scan." },
  { num: 4, title: "Perform OpenCV + Tesseract OCR", route: "/ocr", desc: "Extract marks from PNG/JPG/PDF result sheets." },
  { num: 5, title: "Validate & Confirm Extracted Data", route: "/ocr", desc: "Review OCR confidence and commit verified marks." },
  { num: 6, title: "Identify Course Outcomes (R NLP)", route: "/assessments", desc: "Match assessment questions to CO1–CO6 via TF-IDF." },
  { num: 7, title: "Generate & Review CO-PO Mappings", route: "/mapping", desc: "Compute R similarity matrix and edit strengths (0–3)." },
  { num: 8, title: "Obtain HOD Mapping Approval", route: "/mapping", desc: "Submit draft and record HOD sign-off." },
  { num: 9, title: "Calculate CO Attainment in R", route: "/attainment", desc: "Compute direct, indirect & final CO levels." },
  { num: 10, title: "Calculate PO & PSO Attainment", route: "/attainment", desc: "Weighted aggregation over approved mappings." },
  { num: 11, title: "Run ML Predictions (Random Forest)", route: "/ml", desc: "Forecast student risk & attainment levels." },
  { num: 12, title: "Generate & Store Academic Reports", route: "/reports", desc: "Export PDF/Excel reports into private storage." },
];

export const WorkflowPage: React.FC = () => {
  const navigate = useNavigate();
  const { toast } = useToast();
  const [courseId, setCourseId] = useState("");
  const [runningPipeline, setRunningPipeline] = useState(false);

  const { data: courses } = useQuery({ queryKey: ["courses"], queryFn: async () => (await api.get("/courses")).data });
  const { data: jobs, refetch: refetchJobs } = useQuery({ queryKey: ["jobs"], queryFn: async () => (await api.get("/jobs")).data });

  useEffect(() => {
    if (!courseId && courses?.length > 0) setCourseId(String(courses[0].id));
  }, [courses, courseId]);

  const handleRunAutomatedEndToEnd = async () => {
    if (!courseId) return;
    setRunningPipeline(true);
    try {
      await api.post("/attainment/calculate", { course_id: Number(courseId) });
      await api.post("/reports/generate", {
        report_type: "Consolidated Academic Report",
        course_id: Number(courseId),
      });
      toast("Pipeline Completed", "R CO/PO attainment recalculated and Consolidated Report generated.", "success");
      refetchJobs();
    } catch (err) {
      toast("Pipeline Error", extractErrorMessage(err), "error");
    } finally {
      setRunningPipeline(false);
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="font-display text-2xl font-bold">12-Step OBE Automation Wizard</h1>
          <p className="text-sm text-slate-500">Guided end-to-end Outcome-Based Education pipeline with persistent background job logs.</p>
        </div>
        <div className="flex items-center gap-2">
          <Select value={courseId} onChange={(e) => setCourseId(e.target.value)} className="w-64">
            {(courses || []).map((c: any) => <option key={c.id} value={c.id}>{c.code} — {c.title}</option>)}
          </Select>
          <Button size="sm" onClick={handleRunAutomatedEndToEnd} loading={runningPipeline}>
            <Play className="w-4 h-4" /> Run Automated R + Report Pipeline
          </Button>
        </div>
      </div>

      <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
        {WIZARD_STEPS.map((st) => (
          <Card key={st.num} className="hover:border-indigo-300 dark:hover:border-indigo-700 transition-colors">
            <CardBody className="p-4 flex flex-col justify-between h-full space-y-3">
              <div>
                <div className="flex items-center justify-between">
                  <Badge variant="indigo">Step {st.num}</Badge>
                  <CheckCircle2 className="w-4 h-4 text-emerald-500" />
                </div>
                <h3 className="font-semibold text-sm mt-2">{st.title}</h3>
                <p className="text-xs text-slate-500 mt-1">{st.desc}</p>
              </div>
              <Button size="sm" variant="outline" className="w-full justify-between" onClick={() => navigate(st.route)}>
                Open Module <ArrowRight className="w-3.5 h-3.5" />
              </Button>
            </CardBody>
          </Card>
        ))}
      </div>

      <Card>
        <CardHeader><h3 className="text-sm font-semibold">Persistent Processing Jobs</h3></CardHeader>
        <CardBody className="p-0 overflow-x-auto">
          <table className="w-full text-xs">
            <thead className="bg-slate-50 dark:bg-slate-800">
              <tr>
                <th className="p-3 text-left">Job ID</th>
                <th className="p-3 text-left">Type</th>
                <th className="p-3 text-left">Current Stage</th>
                <th className="p-3 text-center">Progress</th>
                <th className="p-3 text-center">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {(jobs || []).map((j: any) => (
                <tr key={j.id}>
                  <td className="p-3 font-mono">#{j.id}</td>
                  <td className="p-3 uppercase font-medium">{j.job_type}</td>
                  <td className="p-3">{j.current_stage}</td>
                  <td className="p-3 text-center tabular-nums">{j.progress_pct}%</td>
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
