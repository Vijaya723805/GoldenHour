"use client";

import React, { useState, useEffect, useCallback } from "react";
import { useRouter } from "next/navigation";
import {
  LayoutDashboard,
  BarChart3,
  ShieldAlert,
  Users,
  FolderLock,
  HeartHandshake,
  RefreshCw,
  Database,
  CheckCircle2,
  AlertTriangle,
  Sparkles,
  AlertCircle,
  TrendingUp,
  IndianRupee,
  Bell,
  Clock,
  FileWarning,
  Settings,
  ShieldCheck,
  LogOut,
  PanelLeftClose,
  PanelLeftOpen,
  Menu,
  X,
} from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { LanguageSelector } from "@/components/ui/language-selector";
import { useAuth } from "@/context/auth-context";
import { useLanguage } from "@/context/language-context";
import {
  fetchHealth,
  fetchAdminAnalytics,
  fetchR3Insights,
  seedR3SampleCases,
  triggerR3Analysis,
  toggleAwarenessAlert,
  fetchAdminCases,
  fetchAdminCaseDetail,
  updateAdminCaseStatus,
  fetchAdminHelpers,
  fetchAdminHelpersActivity,
  updateAdminHelperStatus,
  fetchAdminAssistance,
} from "@/lib/api-client";
import {
  AdminAnalyticsResponse,
  AdminCaseDetail,
  AdminHelperActivityResponse,
  R3InsightsResponse,
  SystemHealth,
  UserProfile,
  AssistanceRequestDetail,
  HelperStatus,
} from "@/types";
import { AdminOverviewSection, AdminSection } from "@/components/admin/AdminOverviewSection";
import { AdminAnalyticsTab } from "@/components/admin/AdminAnalyticsTab";
import { AdminR3Tab } from "@/components/admin/AdminR3Tab";
import { AdminCasesTab } from "@/components/admin/AdminCasesTab";
import { AdminHelpersTab } from "@/components/admin/AdminHelpersTab";
import { AdminAssistanceTab } from "@/components/admin/AdminAssistanceTab";
import { AdminAuditTab } from "@/components/admin/AdminAuditTab";
import { AdminSettingsTab } from "@/components/admin/AdminSettingsTab";

export default function AdminDashboardPage() {
  const { user, token, logout } = useAuth();
  const { t, formatCurrency, formatDateTime } = useLanguage();
  const router = useRouter();

  const [activeSection, setActiveSection] = useState<AdminSection>("dashboard");
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  const [health, setHealth] = useState<SystemHealth | null>(null);
  const [analytics, setAnalytics] = useState<AdminAnalyticsResponse | null>(null);
  const [insights, setInsights] = useState<R3InsightsResponse | null>(null);
  const [helpers, setHelpers] = useState<UserProfile[]>([]);
  const [helperActivity, setHelperActivity] = useState<AdminHelperActivityResponse | null>(null);
  const [assistanceList, setAssistanceList] = useState<AssistanceRequestDetail[]>([]);

  // Analytics filters
  const [trendMode, setTrendMode] = useState<"daily" | "weekly" | "monthly">("daily");
  const [rangePreset, setRangePreset] = useState<"all" | "7" | "14" | "30" | "custom">("all");
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [datasetFilter, setDatasetFilter] = useState<"all" | "real" | "sample">("all");

  // Case management table & detail state
  const [casesData, setCasesData] = useState<{
    items: any[];
    total: number;
    page: number;
    total_pages: number;
    categories?: string[];
  }>({
    items: [],
    total: 0,
    page: 1,
    total_pages: 1,
    categories: [],
  });
  const [caseSearch, setCaseSearch] = useState("");
  const [caseCategory, setCaseCategory] = useState("ALL");
  const [caseStatusFilter, setCaseStatusFilter] = useState("ALL");
  const [caseDatasetFilter, setCaseDatasetFilter] = useState<"all" | "real" | "sample">("all");
  const [caseSortBy, setCaseSortBy] = useState("created_at");
  const [caseSortDir, setCaseSortDir] = useState("desc");
  const [casePage, setCasePage] = useState(1);
  const [selectedCaseDetail, setSelectedCaseDetail] = useState<AdminCaseDetail | null>(null);
  const [isLoadingDetail, setIsLoadingDetail] = useState(false);

  const [isLoading, setIsLoading] = useState(true);
  const [isLoadingCases, setIsLoadingCases] = useState(false);
  const [isBusy, setIsBusy] = useState(false);
  const [busyHelperId, setBusyHelperId] = useState<string | null>(null);
  const [loadErrors, setLoadErrors] = useState<string[]>([]);
  const [feedback, setFeedback] = useState<{ type: "success" | "error"; text: string } | null>(null);

  const notify = (type: "success" | "error", text: string) => {
    setFeedback({ type, text });
    setTimeout(() => setFeedback(null), 6000);
  };

  const buildAnalyticsParams = useCallback(() => {
    const params: { range_days?: number; start_date?: string; end_date?: string; dataset?: string } = {
      dataset: datasetFilter,
    };
    if (rangePreset === "7" || rangePreset === "14" || rangePreset === "30") {
      params.range_days = Number(rangePreset);
    } else if (rangePreset === "custom") {
      if (startDate) params.start_date = startDate;
      if (endDate) params.end_date = endDate;
    }
    return params;
  }, [datasetFilter, rangePreset, startDate, endDate]);

  const loadAnalyticsOnly = useCallback(async () => {
    const anRes = await fetchAdminAnalytics(buildAnalyticsParams(), token);
    if (anRes.success && anRes.data) {
      setAnalytics(anRes.data);
    } else if (!anRes.success) {
      setLoadErrors((prev) => Array.from(new Set([...prev, anRes.error?.message || "Failed to load analytics."])));
    }
  }, [buildAnalyticsParams, token]);

  const loadCases = useCallback(async () => {
    setIsLoadingCases(true);
    try {
      const res = await fetchAdminCases(
        {
          search: caseSearch,
          category: caseCategory,
          status_filter: caseStatusFilter,
          dataset: caseDatasetFilter,
          sort_by: caseSortBy,
          sort_dir: caseSortDir,
          page: casePage,
          page_size: 10,
        },
        token
      );
      if (res.success && res.data) {
        setCasesData(res.data);
      } else if (!res.success) {
        setLoadErrors((prev) => Array.from(new Set([...prev, res.error?.message || "Failed to load cases."])));
      }
    } finally {
      setIsLoadingCases(false);
    }
  }, [token, caseSearch, caseCategory, caseStatusFilter, caseDatasetFilter, caseSortBy, caseSortDir, casePage]);

  const loadAll = useCallback(async () => {
    setIsLoading(true);
    setLoadErrors([]);
    try {
      const [hlRes, anRes, insRes, hRes, hActRes, asstRes] = await Promise.all([
        fetchHealth(),
        fetchAdminAnalytics(buildAnalyticsParams(), token),
        fetchR3Insights(token),
        fetchAdminHelpers(token),
        fetchAdminHelpersActivity(token),
        fetchAdminAssistance(token),
      ]);

      const errs: string[] = [];
      if (hlRes.success && hlRes.data) setHealth(hlRes.data);

      if (anRes.success && anRes.data) setAnalytics(anRes.data);
      else errs.push(`Analytics: ${anRes.error?.message || "Unavailable"}`);

      if (insRes.success && insRes.data) setInsights(insRes.data);
      else errs.push(`R3 Insights: ${insRes.error?.message || "Unavailable"}`);

      if (hRes.success && hRes.data) setHelpers(hRes.data);
      else errs.push(`Helpers: ${hRes.error?.message || "Unavailable"}`);

      if (hActRes.success && hActRes.data) setHelperActivity(hActRes.data);

      if (asstRes.success && asstRes.data) setAssistanceList(asstRes.data);
      else errs.push(`Assistance: ${asstRes.error?.message || "Unavailable"}`);

      setLoadErrors(errs);
    } finally {
      setIsLoading(false);
    }
  }, [buildAnalyticsParams, token]);

  useEffect(() => {
    loadAll();
  }, [token]);

  useEffect(() => {
    if (!isLoading) {
      loadAnalyticsOnly();
    }
  }, [rangePreset, startDate, endDate, datasetFilter]);

  useEffect(() => {
    loadCases();
  }, [loadCases]);

  const handleRefreshAll = async () => {
    await Promise.all([loadAll(), loadCases()]);
    notify("success", "Dashboard data refreshed from database.");
  };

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
        notify("success", res.message || "R3 pattern clustering completed.");
        await Promise.all([loadAll(), loadCases()]);
      } else {
        notify("error", res.error?.message || "R3 clustering failed.");
      }
    } finally {
      setIsBusy(false);
    }
  };

  const handleHelperStatus = async (helperId: string, newStatus: HelperStatus) => {
    if (busyHelperId) return;
    setBusyHelperId(helperId);
    try {
      const res = await updateAdminHelperStatus(helperId, newStatus, token);
      if (res.success && res.data) {
        // Immediately reflect updated helper profile in UI state, then re-sync full stats
        setHelpers((prev) => prev.map((h) => (h.id === helperId ? res.data! : h)));
        notify("success", res.message || `Helper account updated to ${newStatus}.`);
        await loadAll();
      } else {
        notify("error", res.error?.message || "Failed to update helper status.");
        await loadAll();
      }
    } finally {
      setBusyHelperId(null);
    }
  };

  const handleToggleAlert = async (alertId: string, isActive: boolean) => {
    setIsBusy(true);
    try {
      const res = await toggleAwarenessAlert(alertId, isActive, token);
      if (res.success) {
        notify("success", `Awareness alert ${isActive ? "activated" : "archived"}.`);
        await loadAll();
      } else {
        notify("error", res.error?.message || "Failed to toggle alert status.");
      }
    } finally {
      setIsBusy(false);
    }
  };

  const handleCaseStatusChange = async (caseId: string, newStatus: string) => {
    const res = await updateAdminCaseStatus(caseId, newStatus, token);
    if (res.success) {
      notify("success", `Case status updated to ${newStatus}.`);
      await Promise.all([loadCases(), loadAll()]);
      if (selectedCaseDetail?.id === caseId) {
        await handleSelectCase(caseId);
      }
    } else {
      notify("error", res.error?.message || "Failed to update case status.");
    }
  };

  const handleSelectCase = async (caseId: string) => {
    setIsLoadingDetail(true);
    try {
      const res = await fetchAdminCaseDetail(caseId, token);
      if (res.success && res.data) {
        setSelectedCaseDetail(res.data);
      } else {
        notify("error", res.error?.message || "Failed to load case details.");
      }
    } finally {
      setIsLoadingDetail(false);
    }
  };

  const handleResetFilters = () => {
    setRangePreset("all");
    setStartDate("");
    setEndDate("");
    setDatasetFilter("all");
  };

  const pendingHelpersCount = helpers.filter((h) => h.helper_status === "PENDING").length;

  const navItems: Array<{
    id: AdminSection;
    label: string;
    icon: React.ComponentType<{ className?: string }>;
    badge?: string | number;
    badgeTone?: "navy" | "amber";
  }> = [
    { id: "dashboard", label: t("admin.nav_dashboard", "Dashboard"), icon: LayoutDashboard },
    { id: "analytics", label: t("admin.nav_analytics", "Analytics"), icon: BarChart3 },
    {
      id: "clusters",
      label: t("admin.nav_clusters", "Fraud Clusters"),
      icon: ShieldAlert,
      badge: insights?.clusters.length ?? 0,
      badgeTone: "navy",
    },
    {
      id: "alerts",
      label: t("admin.nav_alerts", "Awareness Alerts"),
      icon: Bell,
      badge: analytics?.alerts_active ?? 0,
      badgeTone: "amber",
    },
    {
      id: "cases",
      label: t("admin.nav_cases", "Case Management"),
      icon: FolderLock,
      badge: casesData.total,
      badgeTone: "navy",
    },
    {
      id: "helpers",
      label: t("admin.nav_helpers", "Helper Management"),
      icon: Users,
      badge: pendingHelpersCount > 0 ? `${pendingHelpersCount} pending` : helpers.length,
      badgeTone: pendingHelpersCount > 0 ? "amber" : "navy",
    },
    {
      id: "assistance",
      label: t("admin.nav_assistance", "Assistance Monitor"),
      icon: HeartHandshake,
      badge: assistanceList.length,
      badgeTone: "navy",
    },
    { id: "audit", label: t("admin.nav_audit", "Audit Trail"), icon: ShieldCheck },
    { id: "settings", label: t("admin.nav_settings", "Settings"), icon: Settings },
  ];

  const sectionMeta: Record<AdminSection, { title: string; subtitle: string }> = {
    dashboard: {
      title: "Admin Command Overview",
      subtitle: "Live database intelligence, pending helper governance, and R3 fraud ring visibility.",
    },
    analytics: {
      title: "Analytics & Interactive Charts",
      subtitle: "Daily/weekly/monthly trends, UPI app distribution, and top reported payee VPAs.",
    },
    clusters: {
      title: "R3 Fraud Pattern Clusters",
      subtitle: "Shared modus operandi groupings, repeated payee UPI IDs, and unclustered cases.",
    },
    alerts: {
      title: "Awareness Alerts & History",
      subtitle: "Deduplicated public warnings, safety advisories, and alert lifecycle controls.",
    },
    cases: {
      title: "Case Management",
      subtitle: "Search, filter, inspect protected victim summaries, evidence previews, and complaint PDFs.",
    },
    helpers: {
      title: "Helper Management & Approvals",
      subtitle: "Review registrations, approve/reject applicants, activate/deactivate accounts, and audit history.",
    },
    assistance: {
      title: "Assistance Monitor",
      subtitle: "Track incoming victim assistance requests, assigned helpers, proposals, and support notes.",
    },
    audit: {
      title: "R4 Security & Governance Audit Trail",
      subtitle: "Inspect tamper-resistant logs of authentication, access denials, rate limits, and case/helper actions.",
    },
    settings: {
      title: "Admin Governance & Settings",
      subtitle: "System health, Supabase connection readiness, RBAC rules, and R3 dataset controls.",
    },
  };

  const kpis = [
    {
      label: "Total Fraud Cases",
      value: analytics ? String(analytics.total_cases) : "—",
      sub: analytics
        ? `${analytics.real_case_count} real • ${analytics.sample_case_count} sample`
        : "Loading...",
      accent: "text-[#172F4D]",
      icon: FolderLock,
    },
    {
      label: "Total Reported Fraud",
      value: analytics ? formatCurrency(analytics.total_amount) : "—",
      sub: "Across all recorded cases",
      accent: "text-red-600",
      icon: IndianRupee,
    },
    {
      label: "New Cases Today",
      value: analytics ? String(analytics.new_cases_today) : "—",
      sub: "Reported in current UTC day",
      accent: "text-[#477DA8]",
      icon: TrendingUp,
    },
    {
      label: "Fraud Amount Today",
      value: analytics ? formatCurrency(analytics.fraud_amount_today) : "—",
      sub: "Today's reported loss",
      accent: "text-red-600",
      icon: FileWarning,
    },
    {
      label: "R3 Fraud Clusters",
      value: analytics ? String(analytics.clusters.length) : "—",
      sub: analytics ? `${analytics.unclustered_count} unclustered cases` : "Loading...",
      accent: "text-[#172F4D]",
      icon: ShieldAlert,
    },
    {
      label: "Active Awareness Alerts",
      value: analytics ? String(analytics.alerts_active) : "—",
      sub: analytics ? `${analytics.alerts_total} total in alert history` : "Loading...",
      accent: "text-amber-600",
      icon: Bell,
    },
    {
      label: "Total Helpers / Pending",
      value: analytics
        ? `${analytics.assistance_stats.total_helpers ?? helpers.length} / ${analytics.assistance_stats.pending_helpers ?? 0}`
        : "—",
      sub: analytics
        ? `${analytics.assistance_stats.approved_helpers ?? 0} approved active`
        : "Loading...",
      accent: "text-emerald-700",
      icon: Users,
    },
    {
      label: "Pending Assistance Requests",
      value: analytics ? String(analytics.assistance_stats.pending_requests ?? 0) : "—",
      sub: analytics
        ? `${analytics.assistance_stats.total_requests ?? 0} total (${analytics.assistance_stats.accepted_or_in_progress ?? 0} active)`
        : "Loading...",
      accent: "text-[#477DA8]",
      icon: Clock,
    },
  ];

  const handleSelectSection = (sec: AdminSection) => {
    setActiveSection(sec);
    setMobileMenuOpen(false);
  };

  const renderSidebarContent = (isMobile = false) => {
    const collapsed = !isMobile && sidebarCollapsed;
    return (
      <div className="flex flex-col h-full bg-[#172F4D] text-white select-none">
        {/* Branding Header */}
        <div className="h-16 px-4 flex items-center justify-between border-b border-white/10 shrink-0">
          <button
            onClick={() => handleSelectSection("dashboard")}
            className="flex items-center gap-2.5 text-left min-w-0"
          >
            <div className="w-9 h-9 rounded-xl bg-white/10 border border-white/20 flex items-center justify-center shrink-0">
              <ShieldCheck className="w-5 h-5 text-[#7CC4FA]" />
            </div>
            {!collapsed && (
              <div className="min-w-0">
                <span className="text-sm font-extrabold tracking-tight block truncate">
                  Golden<span className="text-[#7CC4FA]">Hour</span>
                </span>
                <span className="text-[10px] font-mono text-white/60 block truncate">
                  ADMIN COMMAND
                </span>
              </div>
            )}
          </button>

          {isMobile ? (
            <button
              onClick={() => setMobileMenuOpen(false)}
              className="p-1.5 rounded-lg text-white/70 hover:text-white hover:bg-white/10"
              aria-label="Close sidebar"
            >
              <X className="w-4 h-4" />
            </button>
          ) : (
            <button
              onClick={() => setSidebarCollapsed((c) => !c)}
              className="p-1.5 rounded-lg text-white/70 hover:text-white hover:bg-white/10 hidden lg:inline-flex"
              aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
              title={collapsed ? "Expand sidebar" : "Collapse sidebar"}
            >
              {collapsed ? <PanelLeftOpen className="w-4 h-4" /> : <PanelLeftClose className="w-4 h-4" />}
            </button>
          )}
        </div>

        {/* Navigation Links */}
        <nav className="flex-1 p-3 space-y-1 overflow-y-auto">
          {navItems.map((item) => {
            const Icon = item.icon;
            const active = activeSection === item.id;
            return (
              <button
                key={item.id}
                onClick={() => handleSelectSection(item.id)}
                title={collapsed ? item.label : undefined}
                className={`w-full flex items-center ${
                  collapsed ? "justify-center px-2" : "justify-between px-3"
                } py-2.5 rounded-xl text-xs font-semibold transition-all ${
                  active
                    ? "bg-white text-[#172F4D] shadow-sm"
                    : "text-white/80 hover:text-white hover:bg-white/10"
                }`}
              >
                <span className="flex items-center gap-2.5 min-w-0">
                  <Icon className={`w-4 h-4 shrink-0 ${active ? "text-[#172F4D]" : "text-[#7CC4FA]"}`} />
                  {!collapsed && <span className="truncate">{item.label}</span>}
                </span>
                {!collapsed && item.badge !== undefined && (
                  <span
                    className={`ml-2 px-1.5 py-0.5 rounded-md text-[10px] font-bold shrink-0 ${
                      item.badgeTone === "amber"
                        ? active
                          ? "bg-amber-100 text-amber-900"
                          : "bg-amber-500/20 text-amber-200"
                        : active
                        ? "bg-[#E1F1FB] text-[#172F4D]"
                        : "bg-white/10 text-white/80"
                    }`}
                  >
                    {item.badge}
                  </span>
                )}
              </button>
            );
          })}
        </nav>

        {/* Footer User Info & Sign Out */}
        <div className="p-3 border-t border-white/10 space-y-2 shrink-0">
          {!collapsed && user && (
            <div className="px-2.5 py-2 rounded-xl bg-white/5 border border-white/10">
              <p className="text-xs font-bold text-white truncate">{user.full_name}</p>
              <p className="text-[10px] font-mono text-white/60 truncate">{user.email}</p>
            </div>
          )}
          <button
            onClick={async () => {
              await logout();
              router.replace("/login");
            }}
            title="Sign Out"
            className={`w-full flex items-center ${
              collapsed ? "justify-center px-2" : "gap-2 px-3"
            } py-2 rounded-xl text-xs font-semibold text-red-200 hover:bg-red-500/20 hover:text-white transition-colors`}
          >
            <LogOut className="w-4 h-4 shrink-0" />
            {!collapsed && <span>Sign Out</span>}
          </button>
        </div>
      </div>
    );
  };

  return (
    <div className="min-h-screen bg-[#F1F6FB] flex">
      {/* Desktop Sticky Collapsible Sidebar */}
      <aside
        className={`hidden lg:block shrink-0 sticky top-0 h-screen transition-all duration-200 border-r border-[#DCE7F0] ${
          sidebarCollapsed ? "w-20" : "w-64"
        }`}
      >
        {renderSidebarContent(false)}
      </aside>

      {/* Mobile Slide-Over Sidebar */}
      {mobileMenuOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div
            className="fixed inset-0 bg-[#172F4D]/40 backdrop-blur-xs"
            onClick={() => setMobileMenuOpen(false)}
          />
          <aside className="relative w-72 max-w-[85vw] h-full z-10 shadow-xl">
            {renderSidebarContent(true)}
          </aside>
        </div>
      )}

      {/* Main Content Area */}
      <div className="flex-1 min-w-0 flex flex-col">
        {/* Top Command Bar */}
        <header className="sticky top-0 z-30 bg-white/95 backdrop-blur border-b border-[#DCE7F0] px-4 sm:px-6 py-3 flex flex-col xl:flex-row xl:items-center justify-between gap-3 shadow-xs">
          <div className="flex items-center gap-3 min-w-0">
            <button
              onClick={() => setMobileMenuOpen(true)}
              className="lg:hidden p-2 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] text-[#172F4D]"
              aria-label="Open navigation menu"
            >
              <Menu className="w-4 h-4" />
            </button>
            <div className="min-w-0">
              <div className="flex items-center gap-2">
                <h1 className="text-lg sm:text-xl font-extrabold text-[#172F4D] tracking-tight truncate">
                  {sectionMeta[activeSection].title}
                </h1>
                <Badge variant="default" className="hidden sm:inline-flex text-[10px] bg-[#172F4D] text-white">
                  R3 INTELLIGENCE
                </Badge>
              </div>
              <p className="text-[11px] text-[#71849A] truncate">
                {sectionMeta[activeSection].subtitle}
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <LanguageSelector compact />
            <Button
              variant="outline"
              size="sm"
              onClick={handleRefreshAll}
              isLoading={isLoading}
              className="text-xs border-[#DCE7F0] bg-white text-[#172F4D]"
            >
              <RefreshCw className="w-3.5 h-3.5 mr-1.5" />
              {t("common.refresh", "Refresh")}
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
        </header>

        {/* Main Scrollable Workspace */}
        <main className="flex-1 p-4 sm:p-6 max-w-7xl w-full mx-auto space-y-6 pb-12">
          {/* Explicit Error Alert */}
          {loadErrors.length > 0 && (
            <div className="p-3.5 rounded-xl bg-red-50 border border-red-200 text-red-900 text-xs space-y-1">
              <div className="flex items-center gap-2 font-bold">
                <AlertCircle className="w-4 h-4 text-red-600 shrink-0" />
                <span>One or more Admin API requests reported an issue:</span>
              </div>
              <ul className="list-disc pl-6 space-y-0.5">
                {loadErrors.map((err, i) => (
                  <li key={i}>{err}</li>
                ))}
              </ul>
            </div>
          )}

          {/* Explicit Sample / Demo Data Indicator */}
          {analytics?.has_sample_data && (
            <div className="p-3.5 rounded-xl bg-amber-50 border border-amber-200 text-amber-900 text-xs flex flex-col sm:flex-row sm:items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <AlertTriangle className="w-4 h-4 text-amber-600 shrink-0" />
                <span>
                  <strong>Sample / Demo Dataset Active:</strong> {analytics.sample_case_count} of{" "}
                  {analytics.total_cases} database cases are tagged sample fraud cases (GH-R3-001 to GH-R3-030) for R3 demonstration, separate from {analytics.real_case_count} real victim reports.
                </span>
              </div>
              <Badge variant="gold" className="text-[10px] shrink-0 self-start sm:self-center">
                SAMPLE DATA IDENTIFIED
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
              {feedback.type === "success" ? (
                <CheckCircle2 className="w-4 h-4 shrink-0" />
              ) : (
                <AlertCircle className="w-4 h-4 shrink-0" />
              )}
              <span>{feedback.text}</span>
            </div>
          )}

          {/* KPI Summary Grid (visible on Dashboard & Analytics) */}
          {(activeSection === "dashboard" || activeSection === "analytics") && (
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
              {kpis.map((kpi) => {
                const Icon = kpi.icon;
                return (
                  <Card key={kpi.label} className="border-[#DCE7F0] bg-white shadow-card">
                    <CardContent className="p-4 flex items-start justify-between gap-3">
                      <div className="min-w-0">
                        <p className="text-[11px] font-semibold text-[#71849A]">{kpi.label}</p>
                        {isLoading && !analytics ? (
                          <div className="h-7 w-24 bg-[#F1F6FB] rounded animate-pulse mt-1.5" />
                        ) : (
                          <p className={`text-xl sm:text-2xl font-extrabold mt-1 truncate ${kpi.accent}`}>
                            {kpi.value}
                          </p>
                        )}
                        <p className="text-[10px] text-[#71849A] mt-1 truncate">{kpi.sub}</p>
                      </div>
                      <div className="w-9 h-9 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] flex items-center justify-center shrink-0">
                        <Icon className="w-4 h-4 text-[#477DA8]" />
                      </div>
                    </CardContent>
                  </Card>
                );
              })}
            </div>
          )}

          {/* Section Content */}
          {activeSection === "dashboard" && (
            <AdminOverviewSection
              analytics={analytics}
              insights={insights}
              helpers={helpers}
              recentCases={casesData.items}
              busyHelperId={busyHelperId}
              isBusy={isBusy}
              onNavigate={setActiveSection}
              onUpdateHelperStatus={handleHelperStatus}
              onRunClustering={handleRunR3Analysis}
              onSeedSampleCases={handleSeed30Cases}
              formatCurrency={formatCurrency}
              formatDateTime={formatDateTime}
            />
          )}

          {activeSection === "analytics" && (
            <AdminAnalyticsTab
              analytics={analytics}
              isLoading={isLoading}
              trendMode={trendMode}
              setTrendMode={setTrendMode}
              rangePreset={rangePreset}
              setRangePreset={setRangePreset}
              startDate={startDate}
              setStartDate={setStartDate}
              endDate={endDate}
              setEndDate={setEndDate}
              datasetFilter={datasetFilter}
              setDatasetFilter={setDatasetFilter}
              onResetFilters={handleResetFilters}
              formatCurrency={formatCurrency}
            />
          )}

          {activeSection === "clusters" && (
            <AdminR3Tab
              insights={insights}
              isLoading={isLoading}
              isBusy={isBusy}
              view="clusters"
              onToggleAlert={handleToggleAlert}
              onRunClustering={handleRunR3Analysis}
              formatCurrency={formatCurrency}
              formatDateTime={formatDateTime}
            />
          )}

          {activeSection === "alerts" && (
            <AdminR3Tab
              insights={insights}
              isLoading={isLoading}
              isBusy={isBusy}
              view="alerts"
              onToggleAlert={handleToggleAlert}
              onRunClustering={handleRunR3Analysis}
              formatCurrency={formatCurrency}
              formatDateTime={formatDateTime}
            />
          )}

          {activeSection === "cases" && (
            <AdminCasesTab
              token={token}
              casesData={casesData}
              isLoading={isLoadingCases}
              caseSearch={caseSearch}
              setCaseSearch={setCaseSearch}
              caseCategory={caseCategory}
              setCaseCategory={setCaseCategory}
              caseStatusFilter={caseStatusFilter}
              setCaseStatusFilter={setCaseStatusFilter}
              caseDatasetFilter={caseDatasetFilter}
              setCaseDatasetFilter={setCaseDatasetFilter}
              caseSortBy={caseSortBy}
              setCaseSortBy={setCaseSortBy}
              caseSortDir={caseSortDir}
              setCaseSortDir={setCaseSortDir}
              casePage={casePage}
              setCasePage={setCasePage}
              onCaseStatusChange={handleCaseStatusChange}
              selectedCaseDetail={selectedCaseDetail}
              isLoadingDetail={isLoadingDetail}
              onSelectCase={handleSelectCase}
              onCloseCaseDetail={() => setSelectedCaseDetail(null)}
              formatCurrency={formatCurrency}
              formatDateTime={formatDateTime}
            />
          )}

          {activeSection === "helpers" && (
            <AdminHelpersTab
              helpers={helpers}
              helperActivity={helperActivity}
              isLoading={isLoading}
              busyHelperId={busyHelperId}
              onUpdateStatus={handleHelperStatus}
              formatDateTime={formatDateTime}
            />
          )}

          {activeSection === "assistance" && (
            <AdminAssistanceTab
              assistanceList={assistanceList}
              isLoading={isLoading}
              schemaReady={analytics?.assistance_stats?.assistance_schema_ready !== false}
              schemaNotice={analytics?.assistance_stats?.schema_notice}
              formatCurrency={formatCurrency}
              formatDateTime={formatDateTime}
            />
          )}

          {activeSection === "audit" && (
            <AdminAuditTab
              token={token}
              formatDateTime={formatDateTime}
            />
          )}

          {activeSection === "settings" && (
            <AdminSettingsTab
              adminUser={user}
              health={health}
              analytics={analytics}
              isBusy={isBusy}
              onRunClustering={handleRunR3Analysis}
              onSeedSampleCases={handleSeed30Cases}
            />
          )}
        </main>
      </div>
    </div>
  );
}
