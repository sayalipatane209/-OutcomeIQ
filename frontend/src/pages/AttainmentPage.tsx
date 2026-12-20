import React, { useEffect, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Calculator, Info } from "lucide-react";
import { Badge, Button, Card, CardBody, CardHeader, Modal, Select } from "@/components/ui/Primitives";
import { useAuth } from "@/contexts/AuthContext";
import { useToast } from "@/contexts/ToastContext";
import { api, extractErrorMessage } from "@/services/api";

export const AttainmentPage: React.FC = () => {
  const { user } = useAuth();
  const { toast } = useToast();
  const queryClient = useQueryClient();

  const [tab, setTab] = useState<"co" | "po" | "pso">("co");
  const [courseId, setCourseId] = useState("");
  const [departmentId, setDepartmentId] = useState("");
  const [calculating, setCalculating] = useState(false);
  const [breakdownModal, setBreakdownModal] = useState<any>(null);
  const [lastWarnings, setLastWarnings] = useState<string[]>([]);

  const { data: meta } = useQuery({
    queryKey: ["attainment-meta"],
    queryFn: async () => {
      const [courses, depts, policies] = await Promise.all([
        api.get("/courses"),
        api.get("/departments"),
        api.get("/policies"),
      ]);
      return { courses: courses.data, departments: depts.data, policies: policies.data };
    },
  });

  useEffect(() => {
    if (!courseId && meta?.courses && meta.courses.length > 0) {
      const preferred = meta.courses.find((c: any) => c.code === "CS501") || meta.courses[0];
      setCourseId(String(preferred.id));
    }
    if (!departmentId && meta?.departments && meta.departments.length > 0) setDepartmentId(String(meta.departments[0].id));
  }, [meta, courseId, departmentId]);

  const { data: coData } = useQuery({
    queryKey: ["co-attainment", courseId],
    queryFn: async () => (await api.get(`/attainment/co/${courseId}`)).data,
    enabled: Boolean(courseId),
  });

  const { data: poData } = useQuery({
    queryKey: ["po-attainment", departmentId],
    queryFn: async () => (await api.get(`/attainment/po/${departmentId}`)).data,
    enabled: Boolean(departmentId),
  });

  const { data: psoData } = useQuery({
    queryKey: ["pso-attainment", departmentId],
    queryFn: async () => (await api.get(`/attainment/pso/${departmentId}`)).data,
    enabled: Boolean(departmentId),
  });

  const handleCalculate = async () => {
    if (!courseId) return;
    setCalculating(true);
    try {
      const { data } = await api.post("/attainment/calculate", { course_id: Number(courseId) });
      setLastWarnings(data.warnings || []);
      toast("R Attainment Computed", `Calculated using formula ${data.formula_version}.`, "success");
      queryClient.invalidateQueries({ queryKey: ["co-attainment", courseId] });
      queryClient.invalidateQueries({ queryKey: ["po-attainment", departmentId] });
      queryClient.invalidateQueries({ queryKey: ["pso-attainment", departmentId] });
    } catch (err) {
      toast("Calculation Failed", extractErrorMessage(err), "error");
    } finally {
      setCalculating(false);
    }
  };

  const coRows = coData?.co_attainments || [];
  const warnings = lastWarnings.length > 0 ? lastWarnings : (coData?.attainment_run?.warnings || []);
  const activePolicy = (meta?.policies || []).find((p: any) => p.is_active) || meta?.policies?.[0];

  return (
    <div className="space-y-5">
      <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-3">
        <div>
          <h1 className="font-display text-2xl font-bold">CO, PO & PSO Attainment Engine</h1>
          <p className="text-sm text-slate-500">
            Authoritative statistical attainment computations executed by R Plumber with full formula & policy versioning.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button size="sm" variant={tab === "co" ? "primary" : "outline"} onClick={() => setTab("co")}>Course Outcomes (CO)</Button>
          <Button size="sm" variant={tab === "po" ? "primary" : "outline"} onClick={() => setTab("po")}>Department POs</Button>
          <Button size="sm" variant={tab === "pso" ? "primary" : "outline"} onClick={() => setTab("pso")}>Department PSOs</Button>
        </div>
      </div>

      {/* Policy Banner */}
      {activePolicy && (
        <Card className="bg-indigo-50/40 dark:bg-indigo-950/20 border-indigo-200/70 dark:border-indigo-900">
          <CardBody className="p-3.5 flex flex-wrap items-center justify-between gap-3 text-xs">
            <div>
              <span className="font-semibold text-indigo-900 dark:text-indigo-200">Active Policy ({activePolicy.name}): </span>
              <span className="text-slate-600 dark:text-slate-300">
                Score Threshold {activePolicy.co_score_threshold_pct}% &bull; L3 &ge; {activePolicy.level3_pct}%, L2 &ge; {activePolicy.level2_pct}%, L1 &ge; {activePolicy.level1_pct}% &bull;
                Internal/External {activePolicy.internal_weight_pct}/{activePolicy.external_weight_pct} &bull; Direct/Indirect {activePolicy.direct_weight_pct}/{activePolicy.indirect_weight_pct}
              </span>
            </div>
            <Badge variant="indigo">{coData?.attainment_run?.formula_version || "R-OBE-1.0"}</Badge>
          </CardBody>
        </Card>
      )}

      {tab === "co" && (
        <>
          <Card>
            <CardBody className="p-4 flex flex-wrap items-center justify-between gap-3">
              <Select value={courseId} onChange={(e) => setCourseId(e.target.value)} className="w-80">
                {(meta?.courses || []).map((c: any) => <option key={c.id} value={c.id}>{c.code} — {c.title}</option>)}
              </Select>
              {user && (
                <Button size="sm" onClick={handleCalculate} loading={calculating}>
                  <Calculator className="w-4 h-4" /> Recalculate Attainment in R
                </Button>
              )}
            </CardBody>
          </Card>

          {warnings.length > 0 && (
            <div className="rounded-xl border border-amber-200 bg-amber-50 dark:bg-amber-950/30 p-3 text-xs text-amber-800 dark:text-amber-300 space-y-1">
              {warnings.map((w: string, i: number) => <p key={i}>&bull; {w}</p>)}
            </div>
          )}

          <div className="grid lg:grid-cols-12 gap-5">
            <Card className="lg:col-span-7">
              <CardHeader><h3 className="text-sm font-semibold">CO Attainment Breakdown</h3></CardHeader>
              <CardBody className="p-0 overflow-x-auto">
                <table className="w-full text-xs">
                  <thead className="bg-slate-50 dark:bg-slate-800">
                    <tr>
                      <th className="p-3 text-left">CO</th>
                      <th className="p-3 text-center">Eligible</th>
                      <th className="p-3 text-center">Met</th>
                      <th className="p-3 text-center">Direct %</th>
                      <th className="p-3 text-center">Indirect %</th>
                      <th className="p-3 text-center">Final %</th>
                      <th className="p-3 text-center">Level</th>
                      <th className="p-3 text-center">Details</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                    {coRows.map((r: any) => (
                      <tr key={r.course_outcome_id}>
                        <td className="p-3 font-semibold text-indigo-600">{r.co_code}</td>
                        <td className="p-3 text-center tabular-nums">{r.eligible_students}</td>
                        <td className="p-3 text-center tabular-nums">{r.students_meeting_target}</td>
                        <td className="p-3 text-center tabular-nums">{r.direct_pct != null ? `${r.direct_pct}%` : "N/A"}</td>
                        <td className="p-3 text-center tabular-nums">{r.indirect_pct != null ? `${r.indirect_pct}%` : "N/A"}</td>
                        <td className="p-3 text-center font-bold tabular-nums">{r.display_value}</td>
                        <td className="p-3 text-center">
                          <Badge variant={r.attainment_level === 3 ? "success" : r.attainment_level === 2 ? "indigo" : r.attainment_level === 1 ? "warning" : "danger"}>
                            {r.attainment_level != null ? `Level ${r.attainment_level}` : "N/A"}
                          </Badge>
                        </td>
                        <td className="p-3 text-center">
                          <Button size="sm" variant="ghost" onClick={() => setBreakdownModal(r)}>
                            <Info className="w-3.5 h-3.5" />
                          </Button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </CardBody>
            </Card>

            <Card className="lg:col-span-5">
              <CardHeader><h3 className="text-sm font-semibold">CO Target vs Actual Chart</h3></CardHeader>
              <CardBody className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={coRows}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                    <XAxis dataKey="co_code" tick={{ fontSize: 11 }} />
                    <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Legend wrapperStyle={{ fontSize: 11 }} />
                    <Bar dataKey="final_pct" name="Final %" fill="#4F46E5" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="target_pct" name="Target %" fill="#CBD5E1" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </CardBody>
            </Card>
          </div>
        </>
      )}

      {(tab === "po" || tab === "pso") && (
        <div className="space-y-4">
          <Card>
            <CardBody className="p-4 flex flex-wrap items-center justify-between gap-3">
              <Select value={departmentId} onChange={(e) => setDepartmentId(e.target.value)} className="w-72">
                {(meta?.departments || []).map((d: any) => <option key={d.id} value={d.id}>{d.code} — {d.name}</option>)}
              </Select>
              <div className="flex gap-2 text-xs">
                <Badge variant="success">
                  Strongest: {(tab === "po" ? poData?.strongest_outcome : psoData?.strongest_outcome) || "N/A"}
                </Badge>
                <Badge variant="warning">
                  Weakest: {(tab === "po" ? poData?.weakest_outcome : psoData?.weakest_outcome) || "N/A"}
                </Badge>
                <Badge variant="outline">
                  Mode: {(tab === "po" ? poData?.aggregation_mode : psoData?.aggregation_mode) || "credit_weighted"}
                </Badge>
              </div>
            </CardBody>
          </Card>

          <Card>
            <CardBody className="p-0 overflow-x-auto">
              <table className="w-full text-xs">
                <thead className="bg-slate-50 dark:bg-slate-800">
                  <tr>
                    <th className="p-3 text-left">Outcome</th>
                    <th className="p-3 text-left">Title</th>
                    <th className="p-3 text-center">Attainment %</th>
                    <th className="p-3 text-center">Target %</th>
                    <th className="p-3 text-center">Gap</th>
                    <th className="p-3 text-center">Level</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                  {((tab === "po" ? poData?.outcomes : psoData?.outcomes) || []).map((o: any) => (
                    <tr key={o.target_id}>
                      <td className="p-3 font-semibold text-indigo-600">{o.target_code}</td>
                      <td className="p-3">{o.title}</td>
                      <td className="p-3 text-center font-bold tabular-nums">{o.display_value}</td>
                      <td className="p-3 text-center tabular-nums">{o.target_pct}%</td>
                      <td className="p-3 text-center tabular-nums">
                        {o.attainment_gap != null ? (
                          <span className={o.attainment_gap >= 0 ? "text-emerald-600 font-semibold" : "text-rose-600 font-semibold"}>
                            {o.attainment_gap >= 0 ? `+${o.attainment_gap}%` : `${o.attainment_gap}%`}
                          </span>
                        ) : "N/A"}
                      </td>
                      <td className="p-3 text-center">
                        <Badge variant={o.attainment_level === 3 ? "success" : o.attainment_level === 2 ? "indigo" : o.attainment_level === 1 ? "warning" : "default"}>
                          {o.attainment_level != null ? `Level ${o.attainment_level}` : "N/A"}
                        </Badge>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </CardBody>
          </Card>
        </div>
      )}

      <Modal open={Boolean(breakdownModal)} onClose={() => setBreakdownModal(null)} title={`Step-by-Step Calculation — ${breakdownModal?.co_code}`}>
        {breakdownModal && (
          <div className="space-y-2 text-xs">
            <p className="text-slate-600 dark:text-slate-300">{breakdownModal.description}</p>
            <div className="rounded-lg bg-slate-50 dark:bg-slate-800 p-3 space-y-1.5 font-mono">
              <p>Score Threshold: {breakdownModal.calculation_breakdown?.score_threshold_pct}%</p>
              <p>Internal: {breakdownModal.calculation_breakdown?.internal_met}/{breakdownModal.calculation_breakdown?.internal_eligible} ({breakdownModal.internal_pct ?? "N/A"}%)</p>
              <p>External: {breakdownModal.calculation_breakdown?.external_met}/{breakdownModal.calculation_breakdown?.external_eligible} ({breakdownModal.external_pct ?? "N/A"}%)</p>
              <p>Direct Weighting ({breakdownModal.calculation_breakdown?.internal_weight_pct}/{breakdownModal.calculation_breakdown?.external_weight_pct}): {breakdownModal.direct_pct ?? "N/A"}%</p>
              <p>Indirect Survey: {breakdownModal.indirect_pct ?? "N/A"}%</p>
              <p>Final CO Attainment ({breakdownModal.calculation_breakdown?.direct_weight_pct}/{breakdownModal.calculation_breakdown?.indirect_weight_pct}): {breakdownModal.display_value}</p>
              <p>Data Status: {breakdownModal.data_status}</p>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
};
