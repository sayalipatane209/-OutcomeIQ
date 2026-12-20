import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  PolarAngleAxis,
  PolarGrid,
  PolarRadiusAxis,
  Radar,
  RadarChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  AlertTriangle,
  BookOpen,
  Building2,
  CheckCircle2,
  Clock,
  FileSpreadsheet,
  GraduationCap,
  ScanText,
  Sparkles,
  Target,
  Users,
  Workflow,
} from "lucide-react";
import { Badge, Button, Card, CardBody, CardHeader, ErrorState, Select, SkeletonBlock, cn } from "@/components/ui/Primitives";
import { api, extractErrorMessage } from "@/services/api";

const HEATMAP_CELL_CLASS = (val: number) => {
  if (val === 3) return "bg-indigo-700 text-white font-semibold";
  if (val === 2) return "bg-indigo-500 text-white font-medium";
  if (val === 1) return "bg-sky-100 text-sky-900 dark:bg-sky-900/50 dark:text-sky-200";
  return "bg-slate-100 text-slate-400 dark:bg-slate-800 dark:text-slate-500";
};

export const DashboardPage: React.FC = () => {
  const navigate = useNavigate();
  const [filters, setFilters] = useState({
    academic_year_id: "",
    semester_id: "",
    department_id: "",
    course_id: "",
    assessment_type: "",
  });

  const { data: meta } = useQuery({
    queryKey: ["dashboard-meta"],
    queryFn: async () => {
      const [depts, years, courses] = await Promise.all([
        api.get("/departments"),
        api.get("/academic-years"),
        api.get("/courses"),
      ]);
      return {
        departments: depts.data,
        academic_years: years.data.academic_years,
        semesters: years.data.semesters,
        courses: courses.data,
      };
    },
  });

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ["dashboard", filters],
    queryFn: async () => {
      const params: Record<string, string> = {};
      Object.entries(filters).forEach(([k, v]) => {
        if (v) params[k] = v;
      });
      return (await api.get("/dashboard", { params })).data;
    },
  });

  if (error) {
    return <ErrorState message={extractErrorMessage(error)} onRetry={() => refetch()} />;
  }

  const kpis = data?.kpis || {};

  const kpiCards = [
    { label: "Total Students", value: kpis.total_students ?? 0, icon: Users, color: "text-indigo-600 bg-indigo-50 dark:bg-indigo-950/60" },
    { label: "Active Faculty", value: kpis.total_faculty ?? 0, icon: GraduationCap, color: "text-violet-600 bg-violet-50 dark:bg-violet-950/60" },
    { label: "Courses", value: kpis.total_courses ?? 0, icon: BookOpen, color: "text-sky-600 bg-sky-50 dark:bg-sky-950/60" },
    { label: "Departments", value: kpis.total_departments ?? 0, icon: Building2, color: "text-slate-600 bg-slate-100 dark:bg-slate-800" },
    { label: "Avg CO Attainment", value: kpis.avg_co_attainment != null ? `${kpis.avg_co_attainment}%` : "N/A", icon: Target, color: "text-emerald-600 bg-emerald-50 dark:bg-emerald-950/60" },
    { label: "Avg PO Attainment", value: kpis.avg_po_attainment != null ? `${kpis.avg_po_attainment}%` : "N/A", icon: CheckCircle2, color: "text-indigo-600 bg-indigo-50 dark:bg-indigo-950/60" },
    { label: "Target Achievement", value: kpis.target_achievement_pct != null ? `${kpis.target_achievement_pct}%` : "N/A", icon: Sparkles, color: "text-emerald-600 bg-emerald-50 dark:bg-emerald-950/60" },
    { label: "Reports Generated", value: kpis.total_reports ?? 0, icon: FileSpreadsheet, color: "text-violet-600 bg-violet-50 dark:bg-violet-950/60" },
    { label: "Pending Approvals", value: kpis.pending_mapping_approvals ?? 0, icon: Clock, color: "text-amber-600 bg-amber-50 dark:bg-amber-950/60" },
    { label: "Support Alerts (ML)", value: kpis.students_needing_support ?? 0, icon: AlertTriangle, color: "text-rose-600 bg-rose-50 dark:bg-rose-950/60" },
  ];

  return (
    <div className="space-y-6">
      {/* Header + Quick Actions */}
      <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4">
        <div>
          <h1 className="font-display text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
            Academic Outcomes Dashboard
          </h1>
          <p className="text-sm text-slate-500 dark:text-slate-400 mt-0.5">
            Database-driven CO, PO, and PSO intelligence computed by the R Analytics Engine.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button size="sm" variant="outline" onClick={() => navigate("/ocr")}>
            <ScanText className="w-4 h-4" /> Upload Result OCR
          </Button>
          <Button size="sm" variant="outline" onClick={() => navigate("/attainment")}>
            <Target className="w-4 h-4" /> Calculate Attainment
          </Button>
          <Button size="sm" variant="outline" onClick={() => navigate("/reports")}>
            <FileSpreadsheet className="w-4 h-4" /> Generate Report
          </Button>
          <Button size="sm" onClick={() => navigate("/workflow")}>
            <Workflow className="w-4 h-4" /> Automation Wizard
          </Button>
        </div>
      </div>

      {/* Interactive Filters */}
      <Card>
        <CardBody className="p-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
            <Select
              value={filters.academic_year_id}
              onChange={(e) => setFilters((f) => ({ ...f, academic_year_id: e.target.value }))}
              aria-label="Filter academic year"
            >
              <option value="">All Academic Years</option>
              {(meta?.academic_years || []).map((y: any) => (
                <option key={y.id} value={y.id}>{y.label}</option>
              ))}
            </Select>

            <Select
              value={filters.semester_id}
              onChange={(e) => setFilters((f) => ({ ...f, semester_id: e.target.value }))}
              aria-label="Filter semester"
            >
              <option value="">All Semesters</option>
              {(meta?.semesters || []).slice(0, 8).map((s: any) => (
                <option key={s.id} value={s.id}>{s.name}</option>
              ))}
            </Select>

            <Select
              value={filters.department_id}
              onChange={(e) => setFilters((f) => ({ ...f, department_id: e.target.value, course_id: "" }))}
              aria-label="Filter department"
            >
              <option value="">All Departments</option>
              {(meta?.departments || []).map((d: any) => (
                <option key={d.id} value={d.id}>{d.code} — {d.name}</option>
              ))}
            </Select>

            <Select
              value={filters.course_id}
              onChange={(e) => setFilters((f) => ({ ...f, course_id: e.target.value }))}
              aria-label="Filter course"
            >
              <option value="">All Courses</option>
              {(meta?.courses || [])
                .filter((c: any) => !filters.department_id || String(c.department_id) === filters.department_id)
                .map((c: any) => (
                  <option key={c.id} value={c.id}>{c.code} — {c.title}</option>
                ))}
            </Select>

            <Select
              value={filters.assessment_type}
              onChange={(e) => setFilters((f) => ({ ...f, assessment_type: e.target.value }))}
              aria-label="Filter assessment type"
            >
              <option value="">All Assessment Types</option>
              <option value="Unit Test">Unit Test</option>
              <option value="Internal Assessment">Internal Assessment</option>
              <option value="Mid-Semester Examination">Mid-Semester Examination</option>
              <option value="End-Semester Examination">End-Semester Examination</option>
              <option value="Practical Examination">Practical Examination</option>
              <option value="Assignment">Assignment</option>
            </Select>
          </div>
        </CardBody>
      </Card>

      {/* KPI Grid */}
      {isLoading ? (
        <div className="grid grid-cols-2 md:grid-cols-5 gap-4">
          {Array.from({ length: 10 }).map((_, idx) => (
            <SkeletonBlock key={idx} className="h-24" />
          ))}
        </div>
      ) : (
        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-4">
          {kpiCards.map((kpi) => {
            const Icon = kpi.icon;
            return (
              <Card key={kpi.label}>
                <CardBody className="p-4 flex items-center justify-between gap-3">
                  <div className="min-w-0">
                    <p className="text-xs text-slate-500 dark:text-slate-400 truncate">{kpi.label}</p>
                    <p className="font-display text-xl font-bold text-slate-900 dark:text-white mt-1 tabular-nums">
                      {kpi.value}
                    </p>
                  </div>
                  <div className={cn("h-9 w-9 rounded-xl flex items-center justify-center shrink-0", kpi.color)}>
                    <Icon className="w-4 h-4" />
                  </div>
                </CardBody>
              </Card>
            );
          })}
        </div>
      )}

      {/* Charts Row 1: CO Attainment Bar + PO Attainment Radar */}
      <div className="grid lg:grid-cols-12 gap-5">
        <Card className="lg:col-span-7">
          <CardHeader>
            <div>
              <h3 className="text-sm font-semibold">CO Attainment vs Configured Target</h3>
              <p className="text-xs text-slate-500">Course outcome attainment percentages calculated in R</p>
            </div>
            <Badge variant="indigo">Live R Data</Badge>
          </CardHeader>
          <CardBody className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data?.co_chart || []} margin={{ top: 8, right: 12, left: -12, bottom: 4 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="label" tick={{ fontSize: 11 }} />
                <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Bar dataKey="actual" name="Actual Attainment %" fill="#4F46E5" radius={[4, 4, 0, 0]} />
                <Bar dataKey="target" name="Target %" fill="#CBD5E1" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </CardBody>
        </Card>

        <Card className="lg:col-span-5">
          <CardHeader>
            <div>
              <h3 className="text-sm font-semibold">PO1–PO12 Attainment Profile</h3>
              <p className="text-xs text-slate-500">Weighted attainment over HOD-approved mappings</p>
            </div>
            <Badge variant="violet">Radar</Badge>
          </CardHeader>
          <CardBody className="h-72">
            {(data?.po_chart || []).length > 0 ? (
              <ResponsiveContainer width="100%" height="100%">
                <RadarChart cx="50%" cy="50%" outerRadius="72%" data={data.po_chart}>
                  <PolarGrid />
                  <PolarAngleAxis dataKey="code" tick={{ fontSize: 11 }} />
                  <PolarRadiusAxis angle={30} domain={[0, 100]} tick={{ fontSize: 10 }} />
                  <Radar name="Attainment %" dataKey="attainment" stroke="#4F46E5" fill="#7C3AED" fillOpacity={0.35} />
                  <Tooltip />
                </RadarChart>
              </ResponsiveContainer>
            ) : (
              <div className="h-full flex items-center justify-center text-xs text-slate-400">
                No PO attainment data for current filters.
              </div>
            )}
          </CardBody>
        </Card>
      </div>

      {/* Charts Row 2: Semester Trends + Student Distribution + Department Comparison */}
      <div className="grid lg:grid-cols-3 gap-5">
        <Card>
          <CardHeader>
            <div>
              <h3 className="text-sm font-semibold">Attainment Trends Across Semesters</h3>
              <p className="text-xs text-slate-500">Mean CO & PO percentages by semester</p>
            </div>
          </CardHeader>
          <CardBody className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={data?.semester_trends || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="semester" tick={{ fontSize: 11 }} />
                <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Line type="monotone" dataKey="avg_co" name="Avg CO %" stroke="#4F46E5" strokeWidth={2.2} />
                <Line type="monotone" dataKey="avg_po" name="Avg PO %" stroke="#10B981" strokeWidth={2.2} />
              </LineChart>
            </ResponsiveContainer>
          </CardBody>
        </Card>

        <Card>
          <CardHeader>
            <div>
              <h3 className="text-sm font-semibold">Student Performance Distribution</h3>
              <p className="text-xs text-slate-500">Score bands across filtered assessments</p>
            </div>
          </CardHeader>
          <CardBody className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data?.performance_distribution || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="band" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="students" name="Submissions" radius={[6, 6, 0, 0]}>
                  {(data?.performance_distribution || []).map((entry: any, i: number) => (
                    <Cell
                      key={entry.band}
                      fill={["#EF4444", "#F59E0B", "#4F46E5", "#10B981"][i % 4]}
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </CardBody>
        </Card>

        <Card>
          <CardHeader>
            <div>
              <h3 className="text-sm font-semibold">Department Performance Comparison</h3>
              <p className="text-xs text-slate-500">Average CO attainment across departments</p>
            </div>
          </CardHeader>
          <CardBody className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data?.department_comparison || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="department" tick={{ fontSize: 11 }} />
                <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="avg_attainment" name="Avg Attainment %" fill="#7C3AED" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </CardBody>
        </Card>
      </div>

      {/* Bottom Row: CO-PO Heatmap + Insights + Activity Timeline */}
      <div className="grid lg:grid-cols-12 gap-5">
        <Card className="lg:col-span-6">
          <CardHeader>
            <div>
              <h3 className="text-sm font-semibold">CO-PO Mapping Heatmap ({data?.mapping_course_code || "Course"})</h3>
              <p className="text-xs text-slate-500">0 = None, 1 = Low, 2 = Moderate, 3 = Strong</p>
            </div>
            <Button size="sm" variant="ghost" onClick={() => navigate("/mapping")}>
              Edit Matrix &rarr;
            </Button>
          </CardHeader>
          <CardBody className="overflow-x-auto">
            <table className="w-full text-xs border-collapse">
              <thead>
                <tr>
                  <th className="p-1.5 text-left font-semibold text-slate-500">CO</th>
                  {Array.from({ length: 12 }).map((_, i) => (
                    <th key={i} className="p-1.5 text-center font-semibold text-slate-500">PO{i + 1}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {(data?.mapping_heatmap || []).map((row: any) => (
                  <tr key={row.co_code} className="border-t border-slate-100 dark:border-slate-800">
                    <td className="p-1.5 font-semibold">{row.co_code}</td>
                    {Array.from({ length: 12 }).map((_, i) => {
                      const v = Number(row[`PO${i + 1}`] ?? 0);
                      return (
                        <td key={i} className="p-1">
                          <div className={cn("h-7 rounded flex items-center justify-center text-[11px]", HEATMAP_CELL_CLASS(v))}>
                            {v}
                          </div>
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </CardBody>
        </Card>

        <Card className="lg:col-span-3">
          <CardHeader>
            <h3 className="text-sm font-semibold">Academic Insights</h3>
            <Button size="sm" variant="ghost" onClick={() => navigate("/insights")}>All &rarr;</Button>
          </CardHeader>
          <CardBody className="space-y-3">
            {(data?.insights || []).map((ins: any, idx: number) => (
              <div key={idx} className="rounded-lg border border-slate-100 dark:border-slate-800 p-3 bg-slate-50/70 dark:bg-slate-800/40">
                <div className="flex items-center justify-between gap-2">
                  <Badge variant={ins.severity === "warning" ? "warning" : ins.severity === "success" ? "success" : "indigo"}>
                    {ins.category}
                  </Badge>
                </div>
                <p className="text-xs font-semibold mt-1.5 text-slate-900 dark:text-slate-100">{ins.title}</p>
                <p className="text-[11px] text-slate-500 dark:text-slate-400 mt-1">{ins.summary}</p>
              </div>
            ))}
          </CardBody>
        </Card>

        <Card className="lg:col-span-3">
          <CardHeader>
            <h3 className="text-sm font-semibold">Recent Activity</h3>
          </CardHeader>
          <CardBody className="space-y-3">
            {(data?.recent_activity || []).map((act: any) => (
              <div key={act.id} className="flex items-start gap-2.5 text-xs">
                <span className="h-2 w-2 rounded-full bg-indigo-500 mt-1.5 shrink-0" />
                <div className="min-w-0">
                  <p className="font-medium text-slate-800 dark:text-slate-200 truncate">{act.action}</p>
                  <p className="text-[11px] text-slate-500 truncate">{act.user_email || act.entity_type}</p>
                </div>
              </div>
            ))}
          </CardBody>
        </Card>
      </div>
    </div>
  );
};
