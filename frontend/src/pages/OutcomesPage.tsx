import React, { useEffect, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Edit2, Plus, Sparkles } from "lucide-react";
import { Badge, Button, Card, CardBody, CardHeader, Input, Modal, Select } from "@/components/ui/Primitives";
import { useAuth } from "@/contexts/AuthContext";
import { useToast } from "@/contexts/ToastContext";
import { api, extractErrorMessage } from "@/services/api";

const BLOOMS_LEVELS = ["Remember", "Understand", "Apply", "Analyze", "Evaluate", "Create"];

export const OutcomesPage: React.FC = () => {
  const { user } = useAuth();
  const { toast } = useToast();
  const queryClient = useQueryClient();

  const [tab, setTab] = useState<"co" | "po" | "pso">("co");
  const [courseId, setCourseId] = useState<string>("");
  const [coModalOpen, setCoModalOpen] = useState(false);
  const [bloomRec, setBloomRec] = useState<any>(null);
  const [newCo, setNewCo] = useState({
    co_code: "CO7",
    description: "",
    blooms_level: "Apply",
    attainment_target: 60,
  });

  const [editPoModal, setEditPoModal] = useState<any>(null);
  const [editPoDesc, setEditPoDesc] = useState("");

  const canEditCo = user?.role === "admin" || user?.role === "faculty";
  const isAdmin = user?.role === "admin";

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

  const selectedCourse = (courses || []).find((c: any) => String(c.id) === courseId);

  const { data: cos } = useQuery({
    queryKey: ["course-outcomes", courseId],
    queryFn: async () => (await api.get(`/courses/${courseId}/outcomes`)).data,
    enabled: Boolean(courseId),
  });

  const { data: pos } = useQuery({
    queryKey: ["program-outcomes"],
    queryFn: async () => (await api.get("/outcomes/po")).data,
  });

  const { data: psos } = useQuery({
    queryKey: ["program-specific-outcomes"],
    queryFn: async () => (await api.get("/outcomes/pso")).data,
  });

  const handleRecommendBlooms = async () => {
    if (!newCo.description.trim()) return;
    try {
      const { data } = await api.post("/outcomes/recommend-blooms", { text: newCo.description });
      setBloomRec(data);
      if (data.recommended_level) {
        setNewCo((prev) => ({ ...prev, blooms_level: data.recommended_level }));
      }
    } catch (err) {
      toast("Bloom's check failed", extractErrorMessage(err), "error");
    }
  };

  const handleCreateCo = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedCourse) return;
    try {
      await api.post("/outcomes/co", {
        course_id: selectedCourse.id,
        academic_year_id: selectedCourse.academic_year_id,
        co_code: newCo.co_code,
        description: newCo.description,
        blooms_level: newCo.blooms_level,
        attainment_target: Number(newCo.attainment_target),
      });
      toast("Course Outcome added", `${newCo.co_code} saved for ${selectedCourse.code}.`, "success");
      setCoModalOpen(false);
      setBloomRec(null);
      queryClient.invalidateQueries({ queryKey: ["course-outcomes", courseId] });
    } catch (err) {
      toast("Save failed", extractErrorMessage(err), "error");
    }
  };

  const handleUpdatePoOrPso = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editPoModal) return;
    try {
      const endpoint = editPoModal.kind === "po" ? `/outcomes/po/${editPoModal.id}` : `/outcomes/pso/${editPoModal.id}`;
      await api.patch(endpoint, { description: editPoDesc });
      toast("Outcome updated (New Version Created)", "Previous approved reports retain historical versions.", "success");
      setEditPoModal(null);
      queryClient.invalidateQueries({ queryKey: ["program-outcomes"] });
      queryClient.invalidateQueries({ queryKey: ["program-specific-outcomes"] });
    } catch (err) {
      toast("Update failed", extractErrorMessage(err), "error");
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="font-display text-2xl font-bold">Outcome Management (CO / PO / PSO)</h1>
          <p className="text-sm text-slate-500">Define Course Outcomes with R Bloom's Taxonomy suggestions and manage NBA PO/PSO frameworks.</p>
        </div>
        <div className="flex gap-2">
          <Button size="sm" variant={tab === "co" ? "primary" : "outline"} onClick={() => setTab("co")}>Course Outcomes</Button>
          <Button size="sm" variant={tab === "po" ? "primary" : "outline"} onClick={() => setTab("po")}>PO1–PO12</Button>
          <Button size="sm" variant={tab === "pso" ? "primary" : "outline"} onClick={() => setTab("pso")}>PSO1–PSO3</Button>
        </div>
      </div>

      {tab === "co" && (
        <Card>
          <CardHeader>
            <div className="flex flex-wrap items-center gap-3">
              <Select value={courseId} onChange={(e) => setCourseId(e.target.value)} className="w-72">
                {(courses || []).map((c: any) => (
                  <option key={c.id} value={c.id}>{c.code} — {c.title}</option>
                ))}
              </Select>
            </div>
            {canEditCo && (
              <Button size="sm" onClick={() => { setBloomRec(null); setCoModalOpen(true); }}>
                <Plus className="w-4 h-4" /> Add Course Outcome
              </Button>
            )}
          </CardHeader>
          <CardBody className="p-0 overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="bg-slate-50 dark:bg-slate-800/60 text-xs uppercase text-slate-500">
                <tr>
                  <th className="px-4 py-3 text-left">CO</th>
                  <th className="px-4 py-3 text-left">Statement</th>
                  <th className="px-4 py-3 text-center">Bloom's Level</th>
                  <th className="px-4 py-3 text-center">Target %</th>
                  <th className="px-4 py-3 text-center">Version</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {(cos || []).map((co: any) => (
                  <tr key={co.id}>
                    <td className="px-4 py-3 font-semibold text-indigo-600">{co.co_code}</td>
                    <td className="px-4 py-3 text-xs sm:text-sm">{co.description}</td>
                    <td className="px-4 py-3 text-center"><Badge variant="violet">{co.blooms_level}</Badge></td>
                    <td className="px-4 py-3 text-center tabular-nums">{co.attainment_target}%</td>
                    <td className="px-4 py-3 text-center text-xs">v{co.version}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </CardBody>
        </Card>
      )}

      {tab === "po" && (
        <div className="grid md:grid-cols-2 gap-4">
          {(pos || []).map((po: any) => (
            <Card key={po.id}>
              <CardBody className="p-4">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="flex items-center gap-2">
                      <Badge variant="indigo">{po.code}</Badge>
                      <span className="text-sm font-semibold">{po.title}</span>
                    </div>
                    <p className="text-xs text-slate-600 dark:text-slate-400 mt-2 leading-relaxed">{po.description}</p>
                  </div>
                  {isAdmin && (
                    <Button size="sm" variant="ghost" onClick={() => { setEditPoModal({ ...po, kind: "po" }); setEditPoDesc(po.description); }}>
                      <Edit2 className="w-3.5 h-3.5" />
                    </Button>
                  )}
                </div>
                <p className="text-[11px] text-slate-400 mt-2">Framework Version v{po.framework_version}</p>
              </CardBody>
            </Card>
          ))}
        </div>
      )}

      {tab === "pso" && (
        <div className="grid md:grid-cols-3 gap-4">
          {(psos || []).map((pso: any) => (
            <Card key={pso.id}>
              <CardBody className="p-4">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <Badge variant="violet">{pso.code}</Badge>
                    <h4 className="font-semibold text-sm mt-2">{pso.title}</h4>
                    <p className="text-xs text-slate-600 dark:text-slate-400 mt-1.5 leading-relaxed">{pso.description}</p>
                  </div>
                  {isAdmin && (
                    <Button size="sm" variant="ghost" onClick={() => { setEditPoModal({ ...pso, kind: "pso" }); setEditPoDesc(pso.description); }}>
                      <Edit2 className="w-3.5 h-3.5" />
                    </Button>
                  )}
                </div>
                <p className="text-[11px] text-slate-400 mt-3">Framework Version v{pso.framework_version}</p>
              </CardBody>
            </Card>
          ))}
        </div>
      )}

      {/* Add CO Modal */}
      <Modal open={coModalOpen} onClose={() => setCoModalOpen(false)} title="Add Course Outcome">
        <form onSubmit={handleCreateCo} className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="text-xs font-medium block mb-1">CO Code</label>
              <Input required value={newCo.co_code} onChange={(e) => setNewCo({ ...newCo, co_code: e.target.value })} />
            </div>
            <div>
              <label className="text-xs font-medium block mb-1">Attainment Target (%)</label>
              <Input type="number" min={0} max={100} value={newCo.attainment_target} onChange={(e) => setNewCo({ ...newCo, attainment_target: Number(e.target.value) })} />
            </div>
          </div>
          <div>
            <div className="flex items-center justify-between mb-1">
              <label className="text-xs font-medium">Outcome Description</label>
              <button type="button" onClick={handleRecommendBlooms} className="text-xs font-medium text-indigo-600 flex items-center gap-1 hover:underline">
                <Sparkles className="w-3 h-3" /> Detect Bloom's Level (R)
              </button>
            </div>
            <textarea
              required
              rows={3}
              value={newCo.description}
              onChange={(e) => setNewCo({ ...newCo, description: e.target.value })}
              placeholder="e.g., Design and implement supervised learning models for classification..."
              className="w-full rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-950 p-2.5 text-xs"
            />
          </div>
          {bloomRec && (
            <div className="rounded-lg bg-indigo-50 dark:bg-indigo-950/40 p-2.5 text-xs">
              <span className="font-semibold text-indigo-700 dark:text-indigo-300">R Suggestion: {bloomRec.recommended_level}</span>
              <span className="text-slate-500 ml-2">
                Matched verbs: {(bloomRec.matched_verbs || []).join(", ") || "semantic heuristic"}
              </span>
            </div>
          )}
          <div>
            <label className="text-xs font-medium block mb-1">Bloom's Taxonomy Level (Editable Override)</label>
            <Select value={newCo.blooms_level} onChange={(e) => setNewCo({ ...newCo, blooms_level: e.target.value })}>
              {BLOOMS_LEVELS.map((lvl) => <option key={lvl} value={lvl}>{lvl}</option>)}
            </Select>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setCoModalOpen(false)}>Cancel</Button>
            <Button type="submit">Save Outcome</Button>
          </div>
        </form>
      </Modal>

      {/* Edit PO/PSO Modal */}
      <Modal open={Boolean(editPoModal)} onClose={() => setEditPoModal(null)} title={`Edit ${editPoModal?.code} (Creates New Version)`}>
        <form onSubmit={handleUpdatePoOrPso} className="space-y-3">
          <textarea
            rows={4}
            required
            value={editPoDesc}
            onChange={(e) => setEditPoDesc(e.target.value)}
            className="w-full rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-950 p-2.5 text-xs"
          />
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setEditPoModal(null)}>Cancel</Button>
            <Button type="submit">Save New Version</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
