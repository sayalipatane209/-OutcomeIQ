import React, { useEffect, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, Download, Info, Save, Send, Sparkles, XCircle } from "lucide-react";
import { Badge, Button, Card, CardBody, CardHeader, Modal, Select, cn } from "@/components/ui/Primitives";
import { useAuth } from "@/contexts/AuthContext";
import { useToast } from "@/contexts/ToastContext";
import { api, extractErrorMessage } from "@/services/api";

const CELL_STYLE = (val: number) => {
  if (val === 3) return "bg-indigo-700 text-white border-indigo-800 font-bold";
  if (val === 2) return "bg-indigo-500 text-white border-indigo-600 font-semibold";
  if (val === 1) return "bg-sky-100 text-sky-900 border-sky-200 dark:bg-sky-900/50 dark:text-sky-200 dark:border-sky-800 font-medium";
  return "bg-slate-100 text-slate-400 border-slate-200 dark:bg-slate-800 dark:text-slate-500 dark:border-slate-700";
};

export const MappingPage: React.FC = () => {
  const { user } = useAuth();
  const { toast } = useToast();
  const queryClient = useQueryClient();

  const [courseId, setCourseId] = useState("");
  const [versionId, setVersionId] = useState<string>("");
  const [editedPo, setEditedPo] = useState<Record<string, number>>({});
  const [editedPso, setEditedPso] = useState<Record<string, number>>({});
  const [inspectedCell, setInspectedCell] = useState<any>(null);
  const [generating, setGenerating] = useState(false);
  const [saving, setSaving] = useState(false);
  const [reviewModal, setReviewModal] = useState<"approved" | "rejected" | null>(null);
  const [reviewComments, setReviewComments] = useState("");

  const canEdit = user?.role === "admin" || user?.role === "faculty";
  const canApprove = user?.role === "hod" || user?.role === "admin";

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

  const { data: mappingData } = useQuery({
    queryKey: ["course-mapping", courseId, versionId],
    queryFn: async () => (await api.get(`/mapping/${courseId}`, { params: versionId ? { version_id: versionId } : undefined })).data,
    enabled: Boolean(courseId),
  });

  useEffect(() => {
    if (mappingData) {
      const poMap: Record<string, number> = {};
      (mappingData.po_cells || []).forEach((c: any) => {
        poMap[`${c.course_outcome_id}_${c.program_outcome_id}`] = c.strength;
      });
      const psoMap: Record<string, number> = {};
      (mappingData.pso_cells || []).forEach((c: any) => {
        psoMap[`${c.course_outcome_id}_${c.pso_id}`] = c.strength;
      });
      setEditedPo(poMap);
      setEditedPso(psoMap);
    }
  }, [mappingData]);

  const handleGenerateAiMapping = async () => {
    if (!courseId) return;
    setGenerating(true);
    try {
      const { data } = await api.post("/mapping/generate", { course_id: Number(courseId) });
      toast("AI Mapping Generated (R TF-IDF)", `Created draft v${data.version_number}. Review similarity scores before submitting.`, "success");
      setVersionId("");
      queryClient.invalidateQueries({ queryKey: ["course-mapping", courseId] });
    } catch (err) {
      toast("Generation failed", extractErrorMessage(err), "error");
    } finally {
      setGenerating(false);
    }
  };

  const handleSaveDraft = async () => {
    if (!mappingData) return;
    setSaving(true);
    try {
      const cells: any[] = [];
      (mappingData.course_outcomes || []).forEach((co: any) => {
        (mappingData.program_outcomes || []).forEach((po: any) => {
          cells.push({
            course_outcome_id: co.id,
            target_id: po.id,
            target_type: "PO",
            strength: editedPo[`${co.id}_${po.id}`] ?? 0,
          });
        });
        (mappingData.program_specific_outcomes || []).forEach((pso: any) => {
          cells.push({
            course_outcome_id: co.id,
            target_id: pso.id,
            target_type: "PSO",
            strength: editedPso[`${co.id}_${pso.id}`] ?? 0,
          });
        });
      });
      const { data } = await api.put(`/mapping/${courseId}`, { cells }, { params: versionId ? { version_id: versionId } : undefined });
      toast("Draft saved", `Saved mapping version v${data.version_number}.`, "success");
      setVersionId(String(data.mapping_version_id));
      queryClient.invalidateQueries({ queryKey: ["course-mapping", courseId] });
    } catch (err) {
      toast("Save failed", extractErrorMessage(err), "error");
    } finally {
      setSaving(false);
    }
  };

  const handleSubmitForApproval = async () => {
    if (!mappingData?.selected_version) return;
    try {
      await api.post(`/mapping/${mappingData.selected_version.id}/submit`);
      toast("Submitted to HOD", "Mapping matrix submitted for HOD approval.", "success");
      queryClient.invalidateQueries({ queryKey: ["course-mapping", courseId] });
    } catch (err) {
      toast("Submit failed", extractErrorMessage(err), "error");
    }
  };

  const handleHodDecision = async () => {
    if (!mappingData?.selected_version || !reviewModal) return;
    try {
      await api.post(`/mapping/${mappingData.selected_version.id}/approve`, {
        decision: reviewModal,
        comments: reviewComments,
      });
      toast(`Mapping ${reviewModal}`, `HOD decision recorded.`, reviewModal === "approved" ? "success" : "warning");
      setReviewModal(null);
      setReviewComments("");
      queryClient.invalidateQueries({ queryKey: ["course-mapping", courseId] });
    } catch (err) {
      toast("Decision failed", extractErrorMessage(err), "error");
    }
  };

  const handleExportExcel = async () => {
    const resp = await api.get(`/mapping/${courseId}/export`, { responseType: "blob" });
    const url = window.URL.createObjectURL(new Blob([resp.data]));
    const a = document.createElement("a");
    a.href = url;
    a.download = `${mappingData?.course?.code || "course"}_CO_PO_Matrix.xlsx`;
    a.click();
  };

  const cycleCell = (key: string, kind: "PO" | "PSO", metaCell: any) => {
    if (metaCell) setInspectedCell(metaCell);
    if (!canEdit) return;
    if (kind === "PO") {
      setEditedPo((prev) => ({ ...prev, [key]: ((prev[key] ?? 0) + 1) % 4 }));
    } else {
      setEditedPso((prev) => ({ ...prev, [key]: ((prev[key] ?? 0) + 1) % 4 }));
    }
  };

  const selVer = mappingData?.selected_version;

  return (
    <div className="space-y-5">
      <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-3">
        <div>
          <h1 className="font-display text-2xl font-bold">AI-Assisted CO-PO & CO-PSO Mapping</h1>
          <p className="text-sm text-slate-500">
            Generate R TF-IDF + cosine similarity recommendations, edit correlations (0–3), submit, and obtain HOD approval.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button size="sm" variant="outline" onClick={handleExportExcel}>
            <Download className="w-4 h-4" /> Export Excel
          </Button>
          {canEdit && (
            <>
              <Button size="sm" variant="secondary" loading={generating} onClick={handleGenerateAiMapping}>
                <Sparkles className="w-4 h-4" /> Generate AI Mapping (R)
              </Button>
              <Button size="sm" variant="outline" loading={saving} onClick={handleSaveDraft}>
                <Save className="w-4 h-4" /> Save Draft
              </Button>
              {selVer && selVer.status !== "approved" && (
                <Button size="sm" onClick={handleSubmitForApproval}>
                  <Send className="w-4 h-4" /> Submit for Approval
                </Button>
              )}
            </>
          )}
          {canApprove && selVer && selVer.status === "submitted" && (
            <>
              <Button size="sm" onClick={() => setReviewModal("approved")}>
                <CheckCircle2 className="w-4 h-4" /> Approve
              </Button>
              <Button size="sm" variant="danger" onClick={() => setReviewModal("rejected")}>
                <XCircle className="w-4 h-4" /> Reject
              </Button>
            </>
          )}
        </div>
      </div>

      {/* Controls & Status Bar */}
      <Card>
        <CardBody className="p-4 flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-3">
            <Select value={courseId} onChange={(e) => { setCourseId(e.target.value); setVersionId(""); }} className="w-72">
              {(courses || []).map((c: any) => <option key={c.id} value={c.id}>{c.code} — {c.title}</option>)}
            </Select>
            <Select value={versionId} onChange={(e) => setVersionId(e.target.value)} className="w-48">
              {(mappingData?.versions || []).map((v: any) => (
                <option key={v.id} value={v.id}>v{v.version_number} ({v.status})</option>
              ))}
            </Select>
          </div>
          {selVer && (
            <div className="flex items-center gap-2 text-xs">
              <span>Status:</span>
              <Badge variant={selVer.status === "approved" ? "success" : selVer.status === "rejected" ? "danger" : selVer.status === "submitted" ? "warning" : "default"}>
                {selVer.status}
              </Badge>
              {selVer.is_active_approved && <Badge variant="indigo">Official Attainment Version</Badge>}
            </div>
          )}
        </CardBody>
      </Card>

      {/* Legend */}
      <div className="flex flex-wrap items-center gap-3 text-xs text-slate-600 dark:text-slate-300">
        <span className="font-medium">Correlation Strength (click any cell to cycle 0 &rarr; 1 &rarr; 2 &rarr; 3):</span>
        <span className="px-2 py-0.5 rounded bg-slate-200 dark:bg-slate-800">0 = None</span>
        <span className="px-2 py-0.5 rounded bg-sky-100 text-sky-900">1 = Low</span>
        <span className="px-2 py-0.5 rounded bg-indigo-500 text-white">2 = Moderate</span>
        <span className="px-2 py-0.5 rounded bg-indigo-700 text-white">3 = Strong</span>
      </div>

      {/* Matrix Editor */}
      <Card>
        <CardBody className="p-0 overflow-x-auto">
          <table className="w-full text-xs border-collapse">
            <thead className="bg-slate-50 dark:bg-slate-800/70">
              <tr>
                <th className="p-3 text-left sticky left-0 bg-slate-50 dark:bg-slate-800 z-10 min-w-[160px]">Course Outcome</th>
                {(mappingData?.program_outcomes || []).map((po: any) => (
                  <th key={po.id} className="p-2 text-center font-semibold" title={po.title}>{po.code}</th>
                ))}
                {(mappingData?.program_specific_outcomes || []).map((pso: any) => (
                  <th key={pso.id} className="p-2 text-center font-semibold text-violet-600 dark:text-violet-400" title={pso.title}>{pso.code}</th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {(mappingData?.course_outcomes || []).map((co: any) => (
                <tr key={co.id}>
                  <td className="p-3 sticky left-0 bg-white dark:bg-slate-900 z-10 border-r border-slate-100 dark:border-slate-800">
                    <div className="font-semibold text-indigo-600">{co.co_code}</div>
                    <div className="text-[11px] text-slate-500 line-clamp-1">{co.blooms_level}</div>
                  </td>
                  {(mappingData?.program_outcomes || []).map((po: any) => {
                    const key = `${co.id}_${po.id}`;
                    const val = editedPo[key] ?? 0;
                    const metaCell = (mappingData?.po_cells || []).find(
                      (c: any) => c.course_outcome_id === co.id && c.program_outcome_id === po.id
                    );
                    return (
                      <td key={po.id} className="p-1.5 text-center">
                        <button
                          type="button"
                          onClick={() => cycleCell(key, "PO", { ...metaCell, label: `${co.co_code} → ${po.code}` })}
                          className={cn("w-9 h-9 rounded-lg border text-xs transition-transform active:scale-95", CELL_STYLE(val))}
                        >
                          {val}
                        </button>
                      </td>
                    );
                  })}
                  {(mappingData?.program_specific_outcomes || []).map((pso: any) => {
                    const key = `${co.id}_${pso.id}`;
                    const val = editedPso[key] ?? 0;
                    const metaCell = (mappingData?.pso_cells || []).find(
                      (c: any) => c.course_outcome_id === co.id && c.pso_id === pso.id
                    );
                    return (
                      <td key={pso.id} className="p-1.5 text-center">
                        <button
                          type="button"
                          onClick={() => cycleCell(key, "PSO", { ...metaCell, label: `${co.co_code} → ${pso.code}` })}
                          className={cn("w-9 h-9 rounded-lg border text-xs transition-transform active:scale-95", CELL_STYLE(val))}
                        >
                          {val}
                        </button>
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </CardBody>
      </Card>

      {/* AI Similarity Explanation Inspector */}
      {inspectedCell && (
        <Card className="border-indigo-200 dark:border-indigo-900">
          <CardBody className="p-4 flex items-start gap-3 text-xs">
            <Info className="w-4 h-4 text-indigo-600 shrink-0 mt-0.5" />
            <div>
              <p className="font-semibold text-slate-900 dark:text-white">
                {inspectedCell.label} &bull; AI Suggested: {inspectedCell.ai_suggested_strength ?? "N/A"} &bull; Similarity Score: {inspectedCell.ai_similarity_score ?? "N/A"}
              </p>
              <p className="text-slate-600 dark:text-slate-300 mt-1">{inspectedCell.ai_explanation || "Manual cell edit."}</p>
            </div>
          </CardBody>
        </Card>
      )}

      {/* HOD Review Decision Modal */}
      <Modal
        open={Boolean(reviewModal)}
        onClose={() => setReviewModal(null)}
        title={`HOD Mapping Review — ${reviewModal?.toUpperCase()}`}
      >
        <div className="space-y-3">
          <textarea
            rows={3}
            value={reviewComments}
            onChange={(e) => setReviewComments(e.target.value)}
            placeholder="Optional approval or revision comments..."
            className="w-full rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-950 p-2.5 text-xs"
          />
          <div className="flex justify-end gap-2">
            <Button variant="outline" onClick={() => setReviewModal(null)}>Cancel</Button>
            <Button variant={reviewModal === "rejected" ? "danger" : "primary"} onClick={handleHodDecision}>
              Confirm {reviewModal}
            </Button>
          </div>
        </div>
      </Modal>
    </div>
  );
};
