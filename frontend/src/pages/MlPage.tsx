import React, { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { BrainCircuit, Play, Sparkles } from "lucide-react";
import { Badge, Button, Card, CardBody, CardHeader, Input } from "@/components/ui/Primitives";
import { useToast } from "@/contexts/ToastContext";
import { api, extractErrorMessage } from "@/services/api";

export const MlPage: React.FC = () => {
  const { toast } = useToast();
  const queryClient = useQueryClient();

  const [training, setTraining] = useState(false);
  const [predicting, setPredicting] = useState(false);
  const [prediction, setPrediction] = useState<any>(null);

  const [features, setFeatures] = useState({
    prev_unit_test_pct: 68,
    assignment_avg_pct: 74,
    quiz_avg_pct: 65,
    practical_pct: 78,
    prev_semester_gpa_pct: 70,
    historical_co_avg_pct: 71,
    assessment_completion_rate: 88,
  });

  const { data: metricsData } = useQuery({
    queryKey: ["ml-metrics"],
    queryFn: async () => (await api.get("/ml/metrics")).data,
  });

  const handleTrain = async () => {
    setTraining(true);
    try {
      const { data } = await api.post("/ml/train", { seed: 2026 });
      toast("R ML Models Trained", `Version ${data.model_version} active (${data.active_algorithm}).`, "success");
      queryClient.invalidateQueries({ queryKey: ["ml-metrics"] });
    } catch (err) {
      toast("Training Failed", extractErrorMessage(err), "error");
    } finally {
      setTraining(false);
    }
  };

  const handlePredict = async (e: React.FormEvent) => {
    e.preventDefault();
    setPredicting(true);
    try {
      const { data } = await api.post("/ml/predict", features);
      setPrediction(data);
      toast("Prediction Ready", `Predicted ${data.predicted_label} (${data.risk_level} risk).`, "success");
    } catch (err) {
      toast("Prediction Failed", extractErrorMessage(err), "error");
    } finally {
      setPredicting(false);
    }
  };

  const models = metricsData?.models || [];
  const activeModel = models.find((m: any) => m.is_active) || models[0];

  const featImpData = activeModel?.feature_importance
    ? Object.entries(activeModel.feature_importance).map(([name, val]) => ({
        feature: name.replace(/_pct/g, "").replace(/_/g, " "),
        importance: Number(val),
      })).sort((a, b) => b.importance - a.importance)
    : [];

  const probData = prediction?.probabilities
    ? Object.entries(prediction.probabilities).map(([lvl, p]) => ({
        level: lvl.replace("_", " "),
        probability: Number(p) * 100,
      }))
    : [];

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="font-display text-2xl font-bold">R Machine Learning & Attainment Prediction</h1>
          <p className="text-sm text-slate-500">
            Student-grouped Decision Tree (rpart), Random Forest, and Majority Baseline trained on 1,200 labeled synthetic academic records without target leakage.
          </p>
        </div>
        <Button size="sm" onClick={handleTrain} loading={training}>
          <Play className="w-4 h-4" /> {metricsData?.trained ? "Retrain R Models" : "Train R ML Models"}
        </Button>
      </div>

      {!metricsData?.trained ? (
        <Card>
          <CardBody className="p-8 text-center space-y-3">
            <BrainCircuit className="w-10 h-10 mx-auto text-indigo-500" />
            <h3 className="font-semibold text-base">Model Training Required</h3>
            <p className="text-xs text-slate-500 max-w-md mx-auto">
              No trained R model artifact is currently registered. Click "Train R ML Models" to run the real Random Forest and Decision Tree evaluation pipeline.
            </p>
          </CardBody>
        </Card>
      ) : (
        <>
          {/* Model Evaluation Metrics Comparison */}
          <Card>
            <CardHeader>
              <div>
                <h3 className="text-sm font-semibold">Held-Out Test Evaluation Metrics (Student-Grouped 80/20 Split)</h3>
                <p className="text-xs text-slate-500">
                  Dataset: {activeModel?.dataset_size} synthetic records &bull; Version: {activeModel?.model_version}
                </p>
              </div>
              <Badge variant="indigo">Synthetic Dataset</Badge>
            </CardHeader>
            <CardBody className="p-0 overflow-x-auto">
              <table className="w-full text-xs">
                <thead className="bg-slate-50 dark:bg-slate-800">
                  <tr>
                    <th className="p-3 text-left">Model</th>
                    <th className="p-3 text-center">Accuracy</th>
                    <th className="p-3 text-center">Macro Precision</th>
                    <th className="p-3 text-center">Macro Recall</th>
                    <th className="p-3 text-center">Macro F1</th>
                    <th className="p-3 text-center">Train / Test</th>
                    <th className="p-3 text-center">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                  {models.map((m: any) => (
                    <tr key={m.id}>
                      <td className="p-3 font-semibold">{m.model_name}</td>
                      <td className="p-3 text-center tabular-nums">{(m.accuracy * 100).toFixed(2)}%</td>
                      <td className="p-3 text-center tabular-nums">{(m.macro_precision * 100).toFixed(2)}%</td>
                      <td className="p-3 text-center tabular-nums">{(m.macro_recall * 100).toFixed(2)}%</td>
                      <td className="p-3 text-center tabular-nums font-bold">{(m.macro_f1 * 100).toFixed(2)}%</td>
                      <td className="p-3 text-center tabular-nums">{m.train_size} / {m.test_size}</td>
                      <td className="p-3 text-center">
                        <Badge variant={m.is_active ? "success" : "default"}>{m.is_active ? "Active" : "Evaluated"}</Badge>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </CardBody>
          </Card>

          <div className="grid lg:grid-cols-12 gap-5">
            {/* Feature Importance */}
            <Card className="lg:col-span-6">
              <CardHeader><h3 className="text-sm font-semibold">Feature Importance ({activeModel?.model_name})</h3></CardHeader>
              <CardBody className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={featImpData} layout="vertical" margin={{ left: 30 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                    <XAxis type="number" tick={{ fontSize: 11 }} />
                    <YAxis dataKey="feature" type="category" tick={{ fontSize: 11 }} width={120} />
                    <Tooltip />
                    <Bar dataKey="importance" fill="#4F46E5" radius={[0, 4, 4, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </CardBody>
            </Card>

            {/* Confusion Matrix */}
            <Card className="lg:col-span-6">
              <CardHeader><h3 className="text-sm font-semibold">Test Set Confusion Matrix</h3></CardHeader>
              <CardBody className="overflow-x-auto">
                <table className="w-full text-xs border">
                  <thead className="bg-slate-50 dark:bg-slate-800">
                    <tr>
                      <th className="p-2 text-left">Actual \ Pred</th>
                      <th className="p-2 text-center">Level 0</th>
                      <th className="p-2 text-center">Level 1</th>
                      <th className="p-2 text-center">Level 2</th>
                      <th className="p-2 text-center">Level 3</th>
                    </tr>
                  </thead>
                  <tbody>
                    {(activeModel?.confusion_matrix || []).map((row: any) => (
                      <tr key={row.actual} className="border-t border-slate-100 dark:border-slate-800">
                        <td className="p-2 font-semibold">{row.actual.replace("_", " ")}</td>
                        {["Level_0", "Level_1", "Level_2", "Level_3"].map((col) => (
                          <td key={col} className="p-2 text-center tabular-nums font-medium">
                            {row.predicted?.[col] ?? 0}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </CardBody>
            </Card>
          </div>

          {/* Interactive Prediction Simulator */}
          <div className="grid lg:grid-cols-12 gap-5">
            <Card className="lg:col-span-5">
              <CardHeader>
                <div>
                  <h3 className="text-sm font-semibold">Predict Future CO Attainment</h3>
                  <p className="text-xs text-slate-500">Enter prior assessment performance metrics</p>
                </div>
              </CardHeader>
              <CardBody>
                <form onSubmit={handlePredict} className="space-y-3">
                  <div className="grid grid-cols-2 gap-3 text-xs">
                    {Object.entries(features).map(([k, val]) => (
                      <div key={k}>
                        <label className="block font-medium mb-1 capitalize">{k.replace(/_pct/g, " %").replace(/_/g, " ")}</label>
                        <Input
                          type="number"
                          min={0}
                          max={100}
                          value={val}
                          onChange={(e) => setFeatures((prev) => ({ ...prev, [k]: Number(e.target.value) }))}
                        />
                      </div>
                    ))}
                  </div>
                  <Button type="submit" className="w-full" loading={predicting}>
                    <Sparkles className="w-4 h-4" /> Predict Attainment in R
                  </Button>
                </form>
              </CardBody>
            </Card>

            <Card className="lg:col-span-7">
              <CardHeader>
                <div>
                  <h3 className="text-sm font-semibold">Prediction Output (Distinct from Official Attainment)</h3>
                  <p className="text-xs text-slate-500">Real-time inference from saved R model artifact</p>
                </div>
                {prediction && (
                  <Badge variant={prediction.risk_level === "high" ? "danger" : prediction.risk_level === "medium" ? "warning" : "success"}>
                    {prediction.risk_level.toUpperCase()} RISK
                  </Badge>
                )}
              </CardHeader>
              <CardBody>
                {!prediction ? (
                  <p className="text-xs text-slate-400 py-12 text-center">
                    Submit prior assessment features on the left to inspect class probabilities, risk flags, and improvement actions.
                  </p>
                ) : (
                  <div className="space-y-4">
                    <div className="flex items-center justify-between rounded-xl bg-indigo-50/50 dark:bg-indigo-950/30 p-4">
                      <div>
                        <p className="text-xs text-slate-500">Predicted Attainment Level</p>
                        <p className="font-display text-2xl font-bold text-indigo-600">{prediction.predicted_label.replace("_", " ")}</p>
                        <p className="text-[11px] text-slate-500 mt-0.5">{prediction.disclaimer}</p>
                      </div>
                      <Badge variant="violet">{prediction.model_algorithm}</Badge>
                    </div>

                    <div className="h-44">
                      <ResponsiveContainer width="100%" height="100%">
                        <BarChart data={probData}>
                          <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                          <XAxis dataKey="level" tick={{ fontSize: 11 }} />
                          <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                          <Tooltip />
                          <Bar dataKey="probability" name="Probability %" fill="#7C3AED" radius={[4, 4, 0, 0]} />
                        </BarChart>
                      </ResponsiveContainer>
                    </div>

                    <div className="grid sm:grid-cols-2 gap-3 text-xs">
                      <div className="rounded-lg border border-slate-100 dark:border-slate-800 p-3">
                        <p className="font-semibold mb-1.5">Contributing Factors</p>
                        <ul className="list-disc pl-4 space-y-1 text-slate-600 dark:text-slate-400">
                          {(prediction.contributing_factors || []).map((f: string, i: number) => <li key={i}>{f}</li>)}
                        </ul>
                      </div>
                      <div className="rounded-lg border border-slate-100 dark:border-slate-800 p-3">
                        <p className="font-semibold mb-1.5">Suggested Actions</p>
                        <ul className="list-disc pl-4 space-y-1 text-slate-600 dark:text-slate-400">
                          {(prediction.suggested_actions || []).map((a: string, i: number) => <li key={i}>{a}</li>)}
                        </ul>
                      </div>
                    </div>
                  </div>
                )}
              </CardBody>
            </Card>
          </div>
        </>
      )}
    </div>
  );
};
