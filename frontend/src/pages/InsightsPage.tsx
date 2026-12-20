import React, { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus, Sparkles } from "lucide-react";
import { Badge, Button, Card, CardBody, CardHeader, Input, Modal, Select } from "@/components/ui/Primitives";
import { useToast } from "@/contexts/ToastContext";
import { api, extractErrorMessage } from "@/services/api";

export const InsightsPage: React.FC = () => {
  const [deptId, setDeptId] = useState("");
  const { data: depts } = useQuery({ queryKey: ["departments"], queryFn: async () => (await api.get("/departments")).data });
  const { data } = useQuery({
    queryKey: ["insights", deptId],
    queryFn: async () => (await api.get("/insights", { params: deptId ? { department_id: deptId } : undefined })).data,
  });

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="font-display text-2xl font-bold">Intelligent Academic Insights</h1>
          <p className="text-sm text-slate-500">Data-driven diagnostic alerts and pedagogical recommendations backed by R attainment and ML metrics.</p>
        </div>
        <Select value={deptId} onChange={(e) => setDeptId(e.target.value)} className="w-64">
          <option value="">All Departments</option>
          {(depts || []).map((d: any) => <option key={d.id} value={d.id}>{d.code} — {d.name}</option>)}
        </Select>
      </div>

      <div className="grid md:grid-cols-2 gap-4">
        {(data?.insights || []).map((ins: any, idx: number) => (
          <Card key={idx}>
            <CardBody className="p-5 space-y-2.5">
              <div className="flex items-center justify-between">
                <Badge variant={ins.severity === "warning" ? "warning" : ins.severity === "success" ? "success" : "indigo"}>
                  {ins.category}
                </Badge>
                <Sparkles className="w-4 h-4 text-indigo-500" />
              </div>
              <h3 className="font-semibold text-base">{ins.title}</h3>
              <p className="text-xs text-slate-600 dark:text-slate-300 leading-relaxed">{ins.summary}</p>
              <div className="rounded-lg bg-slate-50 dark:bg-slate-800/60 p-3 text-xs">
                <p className="font-semibold text-indigo-700 dark:text-indigo-300">Recommended Action:</p>
                <p className="text-slate-600 dark:text-slate-300 mt-0.5">{ins.recommendation}</p>
              </div>
            </CardBody>
          </Card>
        ))}
      </div>
    </div>
  );
};

export const ImprovementsPage: React.FC = () => {
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const [modalOpen, setModalOpen] = useState(false);
  const [form, setForm] = useState({ course_id: 0, outcome_code: "CO3", gap_description: "", action_plan: "", target_date: "" });

  const { data: courses } = useQuery({ queryKey: ["courses"], queryFn: async () => (await api.get("/courses")).data });
  const { data: actions } = useQuery({ queryKey: ["improvements"], queryFn: async () => (await api.get("/improvements")).data });

  React.useEffect(() => {
    if (form.course_id === 0 && courses?.length > 0) {
      setForm((prev) => ({ ...prev, course_id: courses[0].id }));
    }
  }, [courses, form.course_id]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.post("/improvements", {
        ...form,
        course_id: Number(form.course_id),
        target_date: form.target_date || null,
      });
      toast("Action recorded", "Continuous improvement action added.", "success");
      setModalOpen(false);
      queryClient.invalidateQueries({ queryKey: ["improvements"] });
    } catch (err) {
      toast("Failed", extractErrorMessage(err), "error");
    }
  };

  const handleStatusChange = async (id: number, status: string) => {
    await api.patch(`/improvements/${id}`, { status });
    toast("Status updated", `Action marked ${status}.`, "success");
    queryClient.invalidateQueries({ queryKey: ["improvements"] });
  };

  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="font-display text-2xl font-bold">Continuous Improvement Tracker</h1>
          <p className="text-sm text-slate-500">Document identified attainment gaps, remediation plans, and follow-up closures.</p>
        </div>
        <Button size="sm" onClick={() => setModalOpen(true)}><Plus className="w-4 h-4" /> Log Improvement Action</Button>
      </div>

      <div className="space-y-3">
        {(actions || []).map((a: any) => (
          <Card key={a.id}>
            <CardBody className="p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
              <div className="space-y-1">
                <div className="flex items-center gap-2">
                  <Badge variant="indigo">{a.outcome_code}</Badge>
                  <Badge variant={a.status === "verified" || a.status === "completed" ? "success" : "warning"}>{a.status}</Badge>
                  {a.target_date && <span className="text-xs text-slate-400">Due: {a.target_date}</span>}
                </div>
                <p className="text-sm font-semibold">{a.gap_description}</p>
                <p className="text-xs text-slate-600 dark:text-slate-400">Plan: {a.action_plan}</p>
              </div>
              <Select value={a.status} onChange={(e) => handleStatusChange(a.id, e.target.value)} className="w-40">
                <option value="open">Open</option>
                <option value="in_progress">In Progress</option>
                <option value="completed">Completed</option>
                <option value="verified">Verified</option>
              </Select>
            </CardBody>
          </Card>
        ))}
      </div>

      <Modal open={modalOpen} onClose={() => setModalOpen(false)} title="Record Continuous Improvement Action">
        <form onSubmit={handleCreate} className="space-y-3">
          <Select value={form.course_id} onChange={(e) => setForm({ ...form, course_id: Number(e.target.value) })}>
            {(courses || []).map((c: any) => <option key={c.id} value={c.id}>{c.code} — {c.title}</option>)}
          </Select>
          <Input required value={form.outcome_code} onChange={(e) => setForm({ ...form, outcome_code: e.target.value })} placeholder="Outcome Code (e.g., CO3, PO5)" />
          <Input required value={form.gap_description} onChange={(e) => setForm({ ...form, gap_description: e.target.value })} placeholder="Identified attainment gap..." />
          <textarea required rows={3} value={form.action_plan} onChange={(e) => setForm({ ...form, action_plan: e.target.value })} placeholder="Remedial action plan..." className="w-full rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-950 p-2.5 text-xs" />
          <Input type="date" value={form.target_date} onChange={(e) => setForm({ ...form, target_date: e.target.value })} />
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setModalOpen(false)}>Cancel</Button>
            <Button type="submit">Save Action</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
