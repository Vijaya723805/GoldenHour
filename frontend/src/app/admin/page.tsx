"use client";

import React, { useState, useEffect } from "react";
import {
  BarChart3,
  ShieldAlert,
  Users,
  FolderLock,
  HeartHandshake,
  RefreshCw,
  Database,
  Search,
  CheckCircle2,
  XCircle,
  AlertTriangle,
  Sparkles,
  ChevronLeft,
  ChevronRight,
  Bell,
} from "lucide-react";
import {
  ResponsiveContainer,
  LineChart,
  Line,
  BarChart,
  Bar,
  PieChart,
  Pie,
  Cell,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
} from "recharts";
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { useAuth } from "@/context/auth-context";
import { useLanguage } from "@/context/language-context";
import {
  fetchAdminAnalytics,
  fetchR3Insights,
  seedR3SampleCases,
  triggerR3Analysis,
  toggleAwarenessAlert,
  fetchAdminCases,
  updateAdminCaseStatus,
  fetchAdminHelpers,
  updateAdminHelperStatus,
  fetchAdminAssistance,
} from "@/lib/api-client";
import {
  AdminAnalyticsResponse,
  R3InsightsResponse,
  UserProfile,
  AssistanceRequestDetail,
  HelperStatus,
} from "@/types";

const CHART_COLORS = ["#172F4D", "#477DA8", "#EF4444", "#F59E0B", "#10B981", "#6366F1"];

export default function AdminDashboardPage() {
  const { token } = useAuth();
  const { formatCurrency, formatDateTime } = useLanguage();

  const [activeTab, setActiveTab] = useState<"analytics" | "r3" | "cases" | "helpers" | "assistance">("analytics");
  const [analytics, setAnalytics] = useState<AdminAnalyticsResponse | null>(null);
  const [insights, setInsights] = useState<R3InsightsResponse | null>(null);
  const [helpers, setHelpers] = useState<UserProfile[]>([]);
  const [assistanceList, setAssistanceList] = useState<AssistanceRequestDetail[]>([]);

  // Case management table state
  const [casesData, setCasesData] = useState<{ items: any[]; total: number; page: number; total_pages: number }>({
    items: [],
    total: 0,
    page: 1,
    total_pages: 1,
  });
  const [caseSearch, setCaseSearch] = useState("");
  const [caseCategory, setCaseCategory] = useState("ALL");
  const [caseStatusFilter, setCaseStatusFilter] = useState("ALL");
  const [caseSortBy, setCaseSortBy] = useState("created_at");
  const [caseSortDir, setCaseSortDir] = useState("desc");
  const [casePage, setCasePage] = useState(1);

  const [trendMode, setTrendMode] = useState<"daily" | "weekly">("daily");
  const [isLoading, setIsLoading] = useState(true);
  const [isBusy, setIsBusy] = useState(false);
  const [feedback, setFeedback] = useState<{ type: "success" | "error"; text: string } | null>(null);

  const notify = (type: "success" | "error", text: string) => {
    setFeedback({ type, text });
    setTimeout(() => setFeedback(null), 5000);
  };

  const loadAll = async () => {
    setIsLoading(true);
    try {
      const [anRes, insRes, hRes, asstRes] = await Promise.all([
        fetchAdminAnalytics(token),
        fetchR3Insights(token),
        fetchAdminHelpers(token),
        fetchAdminAssistance(token),
      ]);
      if (anRes.success && anRes.data) setAnalytics(anRes.data);
      if (insRes.success && insRes.data) setInsights(insRes.data);
      if (hRes.success && hRes.data) setHelpers(hRes.data);
      if (asstRes.success && asstRes.data) setAssistanceList(asstRes.data);
    } finally {
      setIsLoading(false);
    }
  };

  const loadCases = async () => {
    const res = await fetchAdminCases(
      {
        search: caseSearch,
        category: caseCategory,
        status_filter: caseStatusFilter,
        sort_by: caseSortBy,
        sort_dir: caseSortDir,
        page: casePage,
        page_size: 10,
      },
      token
    );
    if (res.success && res.data) {
      setCasesData(res.data);
    }
  };

  useEffect(() => {
    loadAll();
  }, [token]);

  useEffect(() => {
    loadCases();
  }, [token, caseSearch, caseCategory, caseStatusFilter, caseSortBy, caseSortDir, casePage]);

  const handleSeed30Cases = async () => {
    setIsBusy(true);
    try {
      const res = await seedR3SampleCases(token);
      if (res.success) {
        notify("success", res.message || "30 sample fraud cases seeded and R3 clusters updated.");
        await Promise.all([loadAll(), loadCases()]);
      } else {
        notify("error", res.error?.message || "Failed to seed sample cases.");
      }
    } finally {
      setIsBusy(false);
    }
  };

  const handleRunR3Analysis = async () => {
    setIsBusy(true);
    try {
      const res = await triggerR3Analysis(token);
      if (res.success) {
        notify("success", res.message || "R3 pattern analysis completed.");
        await loadAll();
      } else {
        notify("error", res.error?.message || "Analysis failed.");
      }
    } finally {
      setIsBusy(false);
    }
  };

  const handleHelperStatus = async (helperId: string, newStatus: HelperStatus) => {
    setIsBusy(true);
    try {
      const res = await updateAdminHelperStatus(helperId, newStatus, token);
      if (res.success) {
        notify("success", `Helper account updated to ${newStatus}.`);
        await loadAll();
      } else {
        notify("error", res.error?.message || "Failed to update helper status.");
      }
    } finally {
      setIsBusy(false);
    }
  };

  const handleToggleAlert = async (alertId: string, isActive: boolean) => {
    const res = await toggleAwarenessAlert(alertId, isActive, token);
    if (res.success) {
      notify("success", `Awareness alert ${isActive ? "activated" : "archived"}.`);
      await loadAll();
    }
  };

  const handleCaseStatusChange = async (caseId: string, newStatus: string) => {
    const res = await updateAdminCaseStatus(caseId, newStatus, token);
    if (res.success) {
      notify("success", `Case updated to ${newStatus}.`);
      await Promise.all([loadCases(), loadAll()]);
    } else {
      notify("error", res.error?.message || "Failed to update case status.");
    }
  };

  const assistanceChartData = analytics
    ? [
        { name: "Pending", count: analytics.assistance_stats.pending_requests },
        { name: "Active", count: analytics.assistance_stats.accepted_or_in_progress },
        { name: "Completed", count: analytics.assistance_stats.completed_requests },
        { name: "Rejected", count: analytics.assistance_stats.rejected_requests },
      ]
    : [];

  return (
    <div className="space-y-6 animate-fadeIn pb-12">
      {/* Header & R3 Controls */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-extrabold text-[#172F4D] tracking-tight">
            Admin Command &amp; R3 Fraud Intelligence
          </h1>
          <p className="text-xs text-[#71849A] mt-1">
            Live database analytics, UPI fraud pattern clustering, awareness alerts, helper approvals, and case oversight.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <Button
            variant="outline"
            size="sm"
            onClick={loadAll}
            isLoading={isLoading}
            className="text-xs border-[#DCE7F0] bg-white text-[#172F4D]"
          >
            <RefreshCw className="w-3.5 h-3.5 mr-1.5" />
            Refresh
          </Button>
          <Button
            variant="outline"
            size="sm"
            onClick={handleRunR3Analysis}
            isLoading={isBusy}
            className="text-xs border-[#DCE7F0] bg-white text-[#172F4D]"
          >
            <Sparkles className="w-3.5 h-3.5 mr-1.5 text-[#477DA8]" />
            Run R3 Clustering
          </Button>
          <Button
            variant="primary"
            size="sm"
            onClick={handleSeed30Cases}
            isLoading={isBusy}
            className="text-xs font-bold bg-[#172F4D] hover:bg-[#1D3B60] text-white"
          >
            <Database className="w-3.5 h-3.5 mr-1.5" />
            Seed 30 R3 Sample Cases
          </Button>
        </div>
      </div>

      {/* Explicit Sample / Demo Data Indicator */}
      {analytics?.has_sample_data && (
        <div className="p-3.5 rounded-xl bg-amber-50 border border-amber-200 text-amber-900 text-xs flex items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <AlertTriangle className="w-4 h-4 text-amber-600 shrink-0" />
            <span>
              <strong>Sample / Demo Dataset Active:</strong> {analytics.sample_case_count} of{" "}
              {analytics.total_cases} database cases are tagged sample fraud cases (GH-R3-001 to GH-R3-030) for R3 demonstration.
            </span>
          </div>
          <Badge variant="gold" className="text-[10px] shrink-0">
            SAMPLE DATA INCLUDED
          </Badge>
        </div>
      )}

      {feedback && (
        <div
          className={`p-3.5 rounded-xl border text-xs font-medium flex items-center gap-2 ${
            feedback.type === "success"
              ? "bg-emerald-50 border-emerald-200 text-emerald-900"
              : "bg-red-50 border-red-200 text-red-900"
          }`}
        >
          <CheckCircle2 className="w-4 h-4 shrink-0" />
          <span>{feedback.text}</span>
        </div>
      )}

      {/* Top KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
        <Card className="border-[#DCE7F0] bg-white shadow-card">
          <CardContent className="p-4">
            <p className="text-[11px] font-semibold text-[#71849A]">Total Fraud Cases</p>
            <p className="text-2xl font-extrabold text-[#172F4D] mt-1">{analytics?.total_cases ?? 0}</p>
            <p className="text-[10px] text-[#477DA8] mt-1">New today: {analytics?.new_cases_today ?? 0}</p>
          </CardContent>
        </Card>
        <Card className="border-[#DCE7F0] bg-white shadow-card">
          <CardContent className="p-4">
            <p className="text-[11px] font-semibold text-[#71849A]">Total Fraud Amount</p>
            <p className="text-2xl font-extrabold text-red-600 mt-1">
              {formatCurrency(analytics?.total_amount ?? 0)}
            </p>
            <p className="text-[10px] text-[#71849A] mt-1">
              Today: {formatCurrency(analytics?.fraud_amount_today ?? 0)}
            </p>
          </CardContent>
        </Card>
        <Card className="border-[#DCE7F0] bg-white shadow-card">
          <CardContent className="p-4">
            <p className="text-[11px] font-semibold text-[#71849A]">R3 Pattern Clusters</p>
            <p className="text-2xl font-extrabold text-[#172F4D] mt-1">
              {analytics?.clusters.length ?? 0}
            </p>
            <p className="text-[10px] text-[#71849A] mt-1">
              Unclustered: {analytics?.unclustered_count ?? 0} cases
            </p>
          </CardContent>
        </Card>
        <Card className="border-[#DCE7F0] bg-white shadow-card">
          <CardContent className="p-4">
            <p className="text-[11px] font-semibold text-[#71849A]">Awareness Alerts</p>
            <p className="text-2xl font-extrabold text-amber-600 mt-1">
              {analytics?.alerts_active ?? 0}
              <span className="text-xs font-normal text-[#71849A]"> / {analytics?.alerts_total ?? 0}</span>
            </p>
            <p className="text-[10px] text-[#71849A] mt-1">Active / Total history</p>
          </CardContent>
        </Card>
        <Card className="border-[#DCE7F0] bg-white shadow-card">
          <CardContent className="p-4">
            <p className="text-[11px] font-semibold text-[#71849A]">Helper Network</p>
            <p className="text-2xl font-extrabold text-emerald-700 mt-1">
              {analytics?.assistance_stats.approved_helpers ?? 0}
              <span className="text-xs font-normal text-[#71849A]">
                {" "}
                ({analytics?.assistance_stats.pending_helpers ?? 0} pending)
              </span>
            </p>
            <p className="text-[10px] text-[#71849A] mt-1">
              Requests: {analytics?.assistance_stats.total_requests ?? 0}
            </p>
          </CardContent>
        </Card>
      </div>

      {/* Navigation Tabs */}
      <div className="flex border-b border-[#DCE7F0] overflow-x-auto gap-1 text-xs sm:text-sm">
        {[
          { id: "analytics", label: "Analytics & Charts", icon: BarChart3 },
          { id: "r3", label: `R3 Clusters & Alerts (${insights?.clusters.length ?? 0})`, icon: ShieldAlert },
          { id: "cases", label: `Case Management (${casesData.total})`, icon: FolderLock },
          { id: "helpers", label: `Helper Approvals (${helpers.length})`, icon: Users },
          { id: "assistance", label: `Assistance Monitor (${assistanceList.length})`, icon: HeartHandshake },
        ].map((tab) => {
          const Icon = tab.icon;
          const active = activeTab === tab.id;
          return (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id as any)}
              className={`flex items-center gap-1.5 py-2.5 px-4 font-semibold border-b-2 transition-all whitespace-nowrap ${
                active
                  ? "border-[#172F4D] text-[#172F4D] font-bold"
                  : "border-transparent text-[#71849A] hover:text-[#172F4D]"
              }`}
            >
              <Icon className="w-4 h-4" />
              <span>{tab.label}</span>
            </button>
          );
        })}
      </div>

      {/* TAB 1: ANALYTICS & INTERACTIVE CHARTS */}
      {activeTab === "analytics" && analytics && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {/* Daily / Weekly Case Trends (Line Chart) */}
            <Card className="border-[#DCE7F0] bg-white shadow-card">
              <CardHeader className="pb-2 flex flex-row items-center justify-between">
                <div>
                  <CardTitle className="text-sm font-bold text-[#172F4D]">
                    {trendMode === "daily" ? "New Fraud Cases Per Day" : "Weekly Case Trends"}
                  </CardTitle>
                  <CardDescription className="text-[11px] text-[#71849A]">
                    Computed directly from database incident timestamps
                  </CardDescription>
                </div>
                <div className="flex gap-1">
                  <button
                    onClick={() => setTrendMode("daily")}
                    className={`px-2.5 py-1 rounded-lg text-[11px] font-bold ${
                      trendMode === "daily" ? "bg-[#172F4D] text-white" : "bg-[#F1F6FB] text-[#71849A]"
                    }`}
                  >
                    Daily
                  </button>
                  <button
                    onClick={() => setTrendMode("weekly")}
                    className={`px-2.5 py-1 rounded-lg text-[11px] font-bold ${
                      trendMode === "weekly" ? "bg-[#172F4D] text-white" : "bg-[#F1F6FB] text-[#71849A]"
                    }`}
                  >
                    Weekly
                  </button>
                </div>
              </CardHeader>
              <CardContent className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart
                    data={
                      trendMode === "daily"
                        ? analytics.daily_trends.map((d) => ({ label: d.date, cases: d.cases, amount: d.amount }))
                        : analytics.weekly_trends.map((w) => ({ label: w.week, cases: w.cases, amount: w.amount }))
                    }
                  >
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                    <XAxis dataKey="label" tick={{ fontSize: 10 }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 10 }} />
                    <Tooltip />
                    <Legend />
                    <Line type="monotone" dataKey="cases" name="Fraud Cases" stroke="#172F4D" strokeWidth={2.5} dot={{ r: 3 }} />
                  </LineChart>
                </ResponsiveContainer>
              </CardContent>
            </Card>

            {/* Daily Fraud Amount (Bar Chart) */}
            <Card className="border-[#DCE7F0] bg-white shadow-card">
              <CardHeader className="pb-2">
                <CardTitle className="text-sm font-bold text-[#172F4D]">Fraud Amount Per Day (₹)</CardTitle>
                <CardDescription className="text-[11px] text-[#71849A]">
                  Total reported financial loss per day across all cases
                </CardDescription>
              </CardHeader>
              <CardContent className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={analytics.daily_trends}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                    <XAxis dataKey="date" tick={{ fontSize: 10 }} />
                    <YAxis tick={{ fontSize: 10 }} />
                    <Tooltip formatter={(v: any) => formatCurrency(Number(v))} />
                    <Bar dataKey="amount" name="Amount (₹)" fill="#EF4444" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </CardContent>
            </Card>

            {/* Top Repeatedly Reported Payee UPI IDs */}
            <Card className="border-[#DCE7F0] bg-white shadow-card">
              <CardHeader className="pb-2">
                <CardTitle className="text-sm font-bold text-[#172F4D]">
                  Top Repeatedly Reported Payee UPI IDs
                </CardTitle>
                <CardDescription className="text-[11px] text-[#71849A]">
                  Payee VPAs ranked by report frequency
                </CardDescription>
              </CardHeader>
              <CardContent className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={analytics.top_reported_upis.slice(0, 7)} layout="vertical" margin={{ left: 30 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                    <XAxis type="number" allowDecimals={false} tick={{ fontSize: 10 }} />
                    <YAxis dataKey="upi_id" type="category" width={135} tick={{ fontSize: 10 }} />
                    <Tooltip />
                    <Bar dataKey="report_count" name="Reports" fill="#477DA8" radius={[0, 6, 6, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </CardContent>
            </Card>

            {/* Pattern Clusters & Helper Activity (Pie/Donut + Bar) */}
            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
              <Card className="border-[#DCE7F0] bg-white shadow-card">
                <CardHeader className="pb-2">
                  <CardTitle className="text-sm font-bold text-[#172F4D]">R3 Cluster Sizes</CardTitle>
                  <CardDescription className="text-[11px] text-[#71849A]">
                    Cases grouped by shared fraud pattern
                  </CardDescription>
                </CardHeader>
                <CardContent className="h-64">
                  <ResponsiveContainer width="100%" height="100%">
                    <PieChart>
                      <Pie
                        data={analytics.clusters}
                        dataKey="cluster_size"
                        nameKey="pattern_type"
                        cx="50%"
                        cy="50%"
                        innerRadius={42}
                        outerRadius={72}
                        paddingAngle={3}
                      >
                        {analytics.clusters.map((_, idx) => (
                          <Cell key={idx} fill={CHART_COLORS[idx % CHART_COLORS.length]} />
                        ))}
                      </Pie>
                      <Tooltip />
                      <Legend wrapperStyle={{ fontSize: 10 }} />
                    </PieChart>
                  </ResponsiveContainer>
                </CardContent>
              </Card>

              <Card className="border-[#DCE7F0] bg-white shadow-card">
                <CardHeader className="pb-2">
                  <CardTitle className="text-sm font-bold text-[#172F4D]">Assistance &amp; Helper Stats</CardTitle>
                  <CardDescription className="text-[11px] text-[#71849A]">
                    Request lifecycle distribution
                  </CardDescription>
                </CardHeader>
                <CardContent className="h-64">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={assistanceChartData}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                      <XAxis dataKey="name" tick={{ fontSize: 10 }} />
                      <YAxis allowDecimals={false} tick={{ fontSize: 10 }} />
                      <Tooltip />
                      <Bar dataKey="count" name="Requests" fill="#10B981" radius={[6, 6, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </CardContent>
              </Card>
            </div>
          </div>
        </div>
      )}

      {/* TAB 2: R3 CLUSTERS, UNCLUSTERED CASES & AWARENESS ALERTS */}
      {activeTab === "r3" && insights && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {/* Clusters */}
            <Card className="border-[#DCE7F0] bg-white shadow-card">
              <CardHeader>
                <CardTitle className="text-base font-bold text-[#172F4D]">
                  Detected Fraud Pattern Clusters ({insights.clusters.length})
                </CardTitle>
                <CardDescription className="text-xs text-[#71849A]">
                  Payees grouped strictly by shared characteristics; unrelated cases are excluded.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-3">
                {insights.clusters.map((cl) => (
                  <div key={cl.id} className="p-4 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] space-y-2">
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-sm font-bold text-[#172F4D]">{cl.cluster_name}</span>
                      <div className="flex items-center gap-1.5">
                        {cl.is_new_pattern && <Badge variant="crimson" className="text-[10px]">NEW</Badge>}
                        <Badge variant="default" className="text-[10px] bg-[#172F4D] text-white">
                          {cl.cluster_size} cases • {formatCurrency(cl.total_amount)}
                        </Badge>
                      </div>
                    </div>
                    <ul className="list-disc pl-4 text-[11px] text-[#172F4D] space-y-0.5">
                      {cl.shared_characteristics.map((ch, i) => (
                        <li key={i}>{ch}</li>
                      ))}
                    </ul>
                    <p className="text-[10px] font-mono text-[#477DA8]">
                      UPI IDs: {cl.upi_ids.join(", ")}
                    </p>
                    <p className="text-[10px] font-mono text-[#71849A]">
                      Cases: {cl.case_numbers.join(", ")}
                    </p>
                  </div>
                ))}
              </CardContent>
            </Card>

            {/* Awareness Alerts History */}
            <Card className="border-[#DCE7F0] bg-white shadow-card">
              <CardHeader>
                <CardTitle className="text-base font-bold text-[#172F4D] flex items-center gap-1.5">
                  <Bell className="w-4 h-4 text-amber-600" />
                  R3 Awareness Alerts History ({insights.alerts.length})
                </CardTitle>
                <CardDescription className="text-xs text-[#71849A]">
                  Deduplicated by pattern signature; active alerts are shown on Victim Dashboards.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-3 max-h-[540px] overflow-y-auto">
                {insights.alerts.map((al) => (
                  <div key={al.id} className="p-3.5 rounded-xl bg-white border border-[#DCE7F0] space-y-1.5">
                    <div className="flex items-center justify-between gap-2">
                      <Badge variant={al.severity === "CRITICAL" ? "crimson" : "gold"} className="text-[10px]">
                        {al.severity}
                      </Badge>
                      <Button
                        variant="outline"
                        size="sm"
                        onClick={() => handleToggleAlert(al.id, !al.is_active)}
                        className="h-7 text-[10px] border-[#DCE7F0]"
                      >
                        {al.is_active ? "Archive Alert" : "Reactivate"}
                      </Button>
                    </div>
                    <p className="text-xs font-bold text-[#172F4D]">{al.title}</p>
                    <p className="text-[11px] text-[#71849A]">{al.summary}</p>
                    <p className="text-[10px] font-mono text-[#71849A]">
                      Status: {al.is_active ? "ACTIVE" : "ARCHIVED"} • Cases: {al.related_case_count}
                    </p>
                  </div>
                ))}
              </CardContent>
            </Card>
          </div>

          {/* Unclustered Cases (Proof unrelated cases are NOT forced into clusters) */}
          <Card className="border-[#DCE7F0] bg-white shadow-card">
            <CardHeader>
              <CardTitle className="text-sm font-bold text-[#172F4D]">
                Unclustered / Isolated Cases ({insights.unclustered_count})
              </CardTitle>
              <CardDescription className="text-xs text-[#71849A]">
                These cases did not share enough characteristics with other reports and were intentionally left unclustered.
              </CardDescription>
            </CardHeader>
            <CardContent className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
              {insights.unclustered_cases.map((uc) => (
                <div key={uc.case_id} className="p-3 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] text-xs space-y-1">
                  <div className="flex justify-between font-mono text-[10px] text-[#477DA8]">
                    <span>{uc.case_number}</span>
                    <span>{formatCurrency(uc.amount_lost)}</span>
                  </div>
                  <p className="font-bold text-[#172F4D]">{uc.title}</p>
                  <p className="text-[10px] text-[#71849A]">{uc.reason}</p>
                </div>
              ))}
            </CardContent>
          </Card>
        </div>
      )}

      {/* TAB 3: CASE MANAGEMENT TABLE */}
      {activeTab === "cases" && (
        <Card className="border-[#DCE7F0] bg-white shadow-card">
          <CardHeader className="border-b border-[#DCE7F0] space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <CardTitle className="text-base font-bold text-[#172F4D]">
                Fraud Case Management ({casesData.total})
              </CardTitle>
              <div className="flex flex-wrap gap-2">
                <div className="relative">
                  <Search className="w-3.5 h-3.5 absolute left-2.5 top-2.5 text-[#71849A]" />
                  <input
                    type="text"
                    value={caseSearch}
                    onChange={(e) => {
                      setCaseSearch(e.target.value);
                      setCasePage(1);
                    }}
                    placeholder="Search case, UPI, UTR..."
                    className="pl-8 pr-3 py-1.5 rounded-lg bg-[#F1F6FB] border border-[#DCE7F0] text-xs text-[#172F4D]"
                  />
                </div>
                <select
                  value={caseStatusFilter}
                  onChange={(e) => {
                    setCaseStatusFilter(e.target.value);
                    setCasePage(1);
                  }}
                  className="px-2.5 py-1.5 rounded-lg bg-[#F1F6FB] border border-[#DCE7F0] text-xs text-[#172F4D]"
                >
                  <option value="ALL">All Statuses</option>
                  <option value="REVIEW_PENDING">REVIEW_PENDING</option>
                  <option value="APPROVED">APPROVED</option>
                  <option value="LIEN_REQUESTED">LIEN_REQUESTED</option>
                  <option value="SUBMITTED_TO_CYBER_CELL">SUBMITTED_TO_CYBER_CELL</option>
                  <option value="RECOVERED">RECOVERED</option>
                  <option value="CLOSED">CLOSED</option>
                </select>
                <select
                  value={`${caseSortBy}:${caseSortDir}`}
                  onChange={(e) => {
                    const [sb, sd] = e.target.value.split(":");
                    setCaseSortBy(sb);
                    setCaseSortDir(sd);
                  }}
                  className="px-2.5 py-1.5 rounded-lg bg-[#F1F6FB] border border-[#DCE7F0] text-xs text-[#172F4D]"
                >
                  <option value="created_at:desc">Newest First</option>
                  <option value="created_at:asc">Oldest First</option>
                  <option value="amount_lost:desc">Highest Amount</option>
                  <option value="amount_lost:asc">Lowest Amount</option>
                  <option value="case_number:asc">Case Number (A-Z)</option>
                </select>
              </div>
            </div>
          </CardHeader>
          <CardContent className="p-0 overflow-x-auto">
            <table className="w-full text-left border-collapse text-xs">
              <thead>
                <tr className="bg-[#F1F6FB] border-b border-[#DCE7F0] text-[11px] text-[#71849A] uppercase">
                  <th className="p-3">Case #</th>
                  <th className="p-3">Title &amp; Category</th>
                  <th className="p-3">Payee UPI</th>
                  <th className="p-3">Amount</th>
                  <th className="p-3">Status</th>
                  <th className="p-3">Update</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#DCE7F0]">
                {casesData.items.map((c) => (
                  <tr key={c.id} className="hover:bg-[#F1F6FB]/50">
                    <td className="p-3 font-mono font-bold text-[#477DA8]">
                      {c.case_number}
                      {c.is_sample_data && (
                        <span className="block text-[9px] text-amber-700 font-sans">SAMPLE</span>
                      )}
                    </td>
                    <td className="p-3">
                      <p className="font-bold text-[#172F4D]">{c.title}</p>
                      <p className="text-[10px] text-[#71849A]">{c.fraud_category}</p>
                    </td>
                    <td className="p-3 font-mono text-[#172F4D]">{c.beneficiary_upi_id || "—"}</td>
                    <td className="p-3 font-mono font-bold text-[#172F4D]">{formatCurrency(c.amount_lost)}</td>
                    <td className="p-3">
                      <Badge variant="outline" className="text-[10px]">{c.status}</Badge>
                    </td>
                    <td className="p-3">
                      <select
                        value={c.status}
                        onChange={(e) => handleCaseStatusChange(c.id, e.target.value)}
                        className="px-2 py-1 rounded-lg bg-[#F1F6FB] border border-[#DCE7F0] text-[11px]"
                      >
                        <option value="REVIEW_PENDING">REVIEW_PENDING</option>
                        <option value="APPROVED">APPROVED</option>
                        <option value="LIEN_REQUESTED">LIEN_REQUESTED</option>
                        <option value="SUBMITTED_TO_CYBER_CELL">SUBMITTED_TO_CYBER_CELL</option>
                        <option value="RECOVERED">RECOVERED</option>
                        <option value="CLOSED">CLOSED</option>
                      </select>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            <div className="p-3 border-t border-[#DCE7F0] flex items-center justify-between text-xs text-[#71849A]">
              <span>
                Page {casesData.page} of {casesData.total_pages} ({casesData.total} cases)
              </span>
              <div className="flex gap-2">
                <Button
                  variant="outline"
                  size="sm"
                  disabled={casePage <= 1}
                  onClick={() => setCasePage((p) => Math.max(1, p - 1))}
                  className="h-7 text-xs"
                >
                  <ChevronLeft className="w-3.5 h-3.5" />
                </Button>
                <Button
                  variant="outline"
                  size="sm"
                  disabled={casePage >= casesData.total_pages}
                  onClick={() => setCasePage((p) => p + 1)}
                  className="h-7 text-xs"
                >
                  <ChevronRight className="w-3.5 h-3.5" />
                </Button>
              </div>
            </div>
          </CardContent>
        </Card>
      )}

      {/* TAB 4: HELPER ACCOUNT APPROVALS */}
      {activeTab === "helpers" && (
        <Card className="border-[#DCE7F0] bg-white shadow-card">
          <CardHeader>
            <CardTitle className="text-base font-bold text-[#172F4D]">
              Helper Account Governance ({helpers.length})
            </CardTitle>
            <CardDescription className="text-xs text-[#71849A]">
              Approve, reject, or deactivate Helper accounts. Only approved Helpers can access the Helper Dashboard.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {helpers.length === 0 ? (
              <p className="text-xs text-[#71849A] py-6 text-center">No helper accounts registered yet.</p>
            ) : (
              helpers.map((h) => (
                <div
                  key={h.id}
                  className="p-4 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] flex flex-col sm:flex-row sm:items-center justify-between gap-4"
                >
                  <div className="space-y-1">
                    <div className="flex items-center gap-2">
                      <span className="text-sm font-bold text-[#172F4D]">{h.full_name}</span>
                      <Badge
                        variant={
                          h.helper_status === "APPROVED"
                            ? "success"
                            : h.helper_status === "PENDING"
                            ? "gold"
                            : "crimson"
                        }
                        className="text-[10px]"
                      >
                        {h.helper_status}
                      </Badge>
                    </div>
                    <p className="text-xs text-[#71849A]">
                      {h.email} • {h.helper_organization || "Independent"} •{" "}
                      {h.helper_specialization || "Cyber Fraud Support"}
                    </p>
                    {h.helper_bio && <p className="text-[11px] text-[#172F4D]">{h.helper_bio}</p>}
                  </div>

                  <div className="flex flex-wrap gap-2 shrink-0">
                    {h.helper_status !== "APPROVED" && (
                      <Button
                        variant="primary"
                        size="sm"
                        isLoading={isBusy}
                        onClick={() => handleHelperStatus(h.id, "APPROVED")}
                        className="bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-bold"
                      >
                        <CheckCircle2 className="w-3.5 h-3.5 mr-1" />
                        Approve
                      </Button>
                    )}
                    {h.helper_status === "PENDING" && (
                      <Button
                        variant="outline"
                        size="sm"
                        isLoading={isBusy}
                        onClick={() => handleHelperStatus(h.id, "REJECTED")}
                        className="border-red-200 text-red-700 hover:bg-red-50 text-xs font-bold"
                      >
                        <XCircle className="w-3.5 h-3.5 mr-1" />
                        Reject
                      </Button>
                    )}
                    {h.helper_status === "APPROVED" && (
                      <Button
                        variant="outline"
                        size="sm"
                        isLoading={isBusy}
                        onClick={() => handleHelperStatus(h.id, "DEACTIVATED")}
                        className="border-red-200 text-red-700 hover:bg-red-50 text-xs font-bold"
                      >
                        Deactivate
                      </Button>
                    )}
                  </div>
                </div>
              ))
            )}
          </CardContent>
        </Card>
      )}

      {/* TAB 5: ASSISTANCE MONITOR */}
      {activeTab === "assistance" && (
        <Card className="border-[#DCE7F0] bg-white shadow-card">
          <CardHeader>
            <CardTitle className="text-base font-bold text-[#172F4D]">
              Assistance Requests &amp; Helper Proposals ({assistanceList.length})
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            {assistanceList.length === 0 ? (
              <p className="text-xs text-[#71849A] py-6 text-center">No victim assistance requests submitted yet.</p>
            ) : (
              assistanceList.map((req) => (
                <div key={req.id} className="p-4 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] space-y-2">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <span className="text-xs font-mono font-bold text-[#477DA8] mr-2">
                        {req.case_number}
                      </span>
                      <span className="text-sm font-bold text-[#172F4D]">{req.case_title}</span>
                    </div>
                    <Badge variant={req.status === "COMPLETED" ? "success" : "default"} className="text-[10px]">
                      {req.status}
                    </Badge>
                  </div>
                  <p className="text-xs text-[#71849A]">
                    Victim: <strong>{req.victim_name}</strong> • Assigned Helper:{" "}
                    <strong>{req.assigned_helper ? req.assigned_helper.full_name : "Unassigned"}</strong> •
                    Proposals: <strong>{req.proposals.length}</strong> • Updated: {formatDateTime(req.updated_at)}
                  </p>
                  {req.progress_summary && (
                    <p className="text-xs text-[#172F4D] bg-white p-2.5 rounded-lg border border-[#DCE7F0]">
                      {req.progress_summary}
                    </p>
                  )}
                </div>
              ))
            )}
          </CardContent>
        </Card>
      )}
    </div>
  );
}
