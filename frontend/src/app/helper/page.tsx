"use client";

import React, { useState, useEffect, useCallback } from "react";
import { useRouter } from "next/navigation";
import {
  LayoutDashboard,
  Inbox,
  Briefcase,
  ClipboardList,
  Activity,
  CheckSquare,
  Bell,
  Settings,
  LogOut,
  HeartHandshake,
  RefreshCw,
  AlertCircle,
  CheckCircle2,
  Clock,
  ShieldCheck,
  PanelLeftClose,
  PanelLeftOpen,
  Menu,
  X,
  ArrowRight,
  MessageSquare,
} from "lucide-react";
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { LanguageSelector } from "@/components/ui/language-selector";
import { useAuth } from "@/context/auth-context";
import { useLanguage } from "@/context/language-context";
import {
  fetchHelperOverview,
  fetchHelperRequests,
  fetchHelperRequestDetail,
  fetchAssistanceNotifications,
  acceptAssistanceRequest,
  rejectAssistanceRequest,
  submitHelperProposal,
  updateAssistanceProgress,
  sendAssistanceMessage,
} from "@/lib/api-client";
import {
  AssistanceNotificationItem,
  AssistanceRequestDetail,
  AssistanceStatus,
} from "@/types";
import {
  HelperRequestDetailPanel,
  statusBadge,
} from "@/components/helper/HelperRequestDetailPanel";
import { HelperProfileSettings } from "@/components/helper/HelperProfileSettings";

type HelperSection =
  | "dashboard"
  | "incoming"
  | "accepted"
  | "proposals"
  | "progress"
  | "completed"
  | "notifications"
  | "profile";

export default function HelperDashboardPage() {
  const { user, token, logout } = useAuth();
  const { t, formatCurrency, formatDateTime } = useLanguage();
  const router = useRouter();

  const [activeSection, setActiveSection] = useState<HelperSection>("dashboard");
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  const [overview, setOverview] = useState<{
    pending_requests: number;
    accepted_requests: number;
    completed_cases: number;
    total_proposals?: number;
    total_visible: number;
  }>({ pending_requests: 0, accepted_requests: 0, completed_cases: 0, total_proposals: 0, total_visible: 0 });

  const [requests, setRequests] = useState<AssistanceRequestDetail[]>([]);
  const [notifications, setNotifications] = useState<AssistanceNotificationItem[]>([]);
  const [selectedReq, setSelectedReq] = useState<AssistanceRequestDetail | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [isActionLoading, setIsActionLoading] = useState(false);
  const [loadErrors, setLoadErrors] = useState<string[]>([]);
  const [feedback, setFeedback] = useState<{ type: "success" | "error"; text: string } | null>(null);

  // Proposal form
  const [proposedActions, setProposedActions] = useState("");
  const [guidanceNotes, setGuidanceNotes] = useState("");
  const [estimatedTimeline, setEstimatedTimeline] = useState("Within 2 hours");

  // Progress & support note form
  const [progressStatus, setProgressStatus] = useState<AssistanceStatus>("IN_PROGRESS");
  const [progressSummary, setProgressSummary] = useState("");
  const [supportNote, setSupportNote] = useState("");

  // Communication
  const [chatMessage, setChatMessage] = useState("");

  const notify = (type: "success" | "error", text: string) => {
    setFeedback({ type, text });
    setTimeout(() => setFeedback(null), 6000);
  };

  const loadData = useCallback(
    async (preserveSelectedId?: string, showToast = false) => {
      setIsLoading(true);
      setLoadErrors([]);
      try {
        const [ovRes, reqRes, notifRes] = await Promise.all([
          fetchHelperOverview(token),
          fetchHelperRequests(token),
          fetchAssistanceNotifications(token),
        ]);

        const errs: string[] = [];
        if (ovRes.success && ovRes.data) {
          setOverview(ovRes.data);
        } else {
          errs.push(`Overview: ${ovRes.error?.message || "Failed to load helper overview."}`);
        }

        if (reqRes.success && reqRes.data) {
          setRequests(reqRes.data);
          const targetId = preserveSelectedId || selectedReq?.id || reqRes.data[0]?.id;
          if (targetId && reqRes.data.some((r) => r.id === targetId)) {
            const detRes = await fetchHelperRequestDetail(targetId, token);
            if (detRes.success && detRes.data) {
              setSelectedReq(detRes.data);
              setProgressStatus(detRes.data.status === "PENDING" ? "IN_PROGRESS" : detRes.data.status);
            } else {
              errs.push(`Case Detail: ${detRes.error?.message || "Could not load case detail."}`);
            }
          } else {
            setSelectedReq(null);
          }
        } else {
          errs.push(`Request Queue: ${reqRes.error?.message || "Failed to load assistance requests."}`);
        }

        if (notifRes.success && notifRes.data) {
          setNotifications(notifRes.data);
        } else if (!notifRes.success) {
          errs.push(`Notifications: ${notifRes.error?.message || "Unavailable."}`);
        }

        setLoadErrors(errs);
        if (showToast && errs.length === 0) {
          notify("success", "Assistance queue refreshed from Supabase.");
        }
      } finally {
        setIsLoading(false);
      }
    },
    [token, selectedReq?.id]
  );

  useEffect(() => {
    loadData();
  }, [token]);

  const handleSelectRequest = async (reqId: string) => {
    const detRes = await fetchHelperRequestDetail(reqId, token);
    if (detRes.success && detRes.data) {
      setSelectedReq(detRes.data);
      setProgressStatus(detRes.data.status === "PENDING" ? "IN_PROGRESS" : detRes.data.status);
    } else {
      notify("error", detRes.error?.message || "Could not load case details.");
    }
  };

  const handleAccept = async (reqId: string) => {
    setIsActionLoading(true);
    try {
      const res = await acceptAssistanceRequest(reqId, token);
      if (res.success && res.data) {
        notify("success", "Request accepted and atomically assigned to you. Victim notified.");
        setSelectedReq(res.data);
        await loadData(reqId);
      } else {
        notify("error", res.error?.message || "Could not accept request.");
        await loadData();
      }
    } finally {
      setIsActionLoading(false);
    }
  };

  const handleReject = async (reqId: string, reason = "Declined by responder") => {
    setIsActionLoading(true);
    try {
      const res = await rejectAssistanceRequest(reqId, reason, token);
      if (res.success) {
        notify("success", "Request declined. Victim notified.");
        setSelectedReq(null);
        await loadData();
      } else {
        notify("error", res.error?.message || "Failed to decline request.");
      }
    } finally {
      setIsActionLoading(false);
    }
  };

  const handleSubmitProposal = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedReq || proposedActions.trim().length < 10) {
      notify("error", "Please describe proposed actions (at least 10 characters).");
      return;
    }
    setIsActionLoading(true);
    try {
      const res = await submitHelperProposal(
        selectedReq.id,
        {
          proposed_actions: proposedActions,
          guidance_notes: guidanceNotes,
          estimated_timeline: estimatedTimeline,
        },
        token
      );
      if (res.success && res.data) {
        setSelectedReq(res.data);
        setProposedActions("");
        setGuidanceNotes("");
        notify("success", "Action proposal submitted to the victim.");
        await loadData(selectedReq.id);
      } else {
        notify("error", res.error?.message || "Failed to submit proposal.");
      }
    } finally {
      setIsActionLoading(false);
    }
  };

  const handleUpdateProgress = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedReq) return;
    setIsActionLoading(true);
    try {
      const res = await updateAssistanceProgress(
        selectedReq.id,
        {
          status: progressStatus,
          progress_summary: progressSummary || undefined,
          support_note: supportNote || undefined,
        },
        token
      );
      if (res.success && res.data) {
        setSelectedReq(res.data);
        setProgressSummary("");
        setSupportNote("");
        notify("success", `Progress updated to ${res.data.status}. Victim notified.`);
        await loadData(selectedReq.id);
      } else {
        notify("error", res.error?.message || "Failed to update progress.");
      }
    } finally {
      setIsActionLoading(false);
    }
  };

  const handleSendMessage = async () => {
    if (!selectedReq || !chatMessage.trim()) return;
    setIsActionLoading(true);
    try {
      const res = await sendAssistanceMessage(selectedReq.id, chatMessage, token);
      if (res.success && res.data) {
        setSelectedReq((prev) =>
          prev ? { ...prev, ...res.data!, authorised_case: prev.authorised_case } : res.data!
        );
        setChatMessage("");
        await loadData(selectedReq.id);
      } else {
        notify("error", res.error?.message || "Failed to send message.");
      }
    } finally {
      setIsActionLoading(false);
    }
  };

  const pendingRequests = requests.filter((r) => r.status === "PENDING");
  const acceptedActiveRequests = requests.filter(
    (r) => r.assigned_helper_id === user?.id && r.status !== "COMPLETED"
  );
  const completedRequests = requests.filter(
    (r) => r.assigned_helper_id === user?.id && r.status === "COMPLETED"
  );
  const allAssignedRequests = requests.filter((r) => r.assigned_helper_id === user?.id);

  const navItems: Array<{
    id: HelperSection;
    label: string;
    icon: React.ComponentType<{ className?: string }>;
    badge?: number;
    badgeTone?: "navy" | "amber";
  }> = [
    { id: "dashboard", label: t("helper.nav_dashboard", "Dashboard"), icon: LayoutDashboard },
    {
      id: "incoming",
      label: t("helper.nav_incoming", "Incoming Requests"),
      icon: Inbox,
      badge: pendingRequests.length,
      badgeTone: pendingRequests.length > 0 ? "amber" : "navy",
    },
    {
      id: "accepted",
      label: t("helper.nav_accepted", "My Accepted Cases"),
      icon: Briefcase,
      badge: acceptedActiveRequests.length,
      badgeTone: "navy",
    },
    {
      id: "proposals",
      label: t("helper.nav_proposals", "Action Proposals"),
      icon: ClipboardList,
      badge: allAssignedRequests.reduce((acc, r) => acc + r.proposals.length, 0),
      badgeTone: "navy",
    },
    { id: "progress", label: t("helper.nav_progress", "Progress Tracking"), icon: Activity },
    {
      id: "completed",
      label: t("helper.nav_completed", "Completed Cases"),
      icon: CheckSquare,
      badge: completedRequests.length,
      badgeTone: "navy",
    },
    {
      id: "notifications",
      label: t("helper.nav_notifications", "Notifications"),
      icon: Bell,
      badge: notifications.length,
      badgeTone: notifications.length > 0 ? "amber" : "navy",
    },
    { id: "profile", label: t("helper.nav_profile", "Profile and Settings"), icon: Settings },
  ];

  const sectionMeta: Record<HelperSection, { title: string; subtitle: string }> = {
    dashboard: {
      title: "Helper Assistance Dashboard",
      subtitle: "Overview of pending victim requests, active assigned cases, and completed support.",
    },
    incoming: {
      title: "Incoming Authorised Requests",
      subtitle: "Review pending victim requests and atomically claim cases to begin assistance.",
    },
    accepted: {
      title: "My Accepted Cases",
      subtitle: "Manage active cases assigned exclusively to your responder account.",
    },
    proposals: {
      title: "Action Proposals",
      subtitle: "Submit structured escalation plans and track proposal status and victim replies.",
    },
    progress: {
      title: "Progress Tracking",
      subtitle: "Update assistance status, log support notes, and mark resolved cases completed.",
    },
    completed: {
      title: "Completed Cases & History",
      subtitle: "Archive of completed victim assistance cases, proposals, and communication.",
    },
    notifications: {
      title: "Helper Notifications",
      subtitle: "Real-time database notifications for new requests, assignments, and victim messages.",
    },
    profile: {
      title: "Profile and Settings",
      subtitle: "Verified helper credentials, contact settings, and notification preferences.",
    },
  };

  const handleSelectSection = (sec: HelperSection) => {
    setActiveSection(sec);
    setMobileMenuOpen(false);
    // Auto-select a relevant request for that section
    if (sec === "incoming" && pendingRequests.length > 0 && selectedReq?.status !== "PENDING") {
      handleSelectRequest(pendingRequests[0].id);
    } else if (
      (sec === "accepted" || sec === "proposals" || sec === "progress") &&
      acceptedActiveRequests.length > 0 &&
      selectedReq?.assigned_helper_id !== user?.id
    ) {
      handleSelectRequest(acceptedActiveRequests[0].id);
    } else if (sec === "completed" && completedRequests.length > 0 && selectedReq?.status !== "COMPLETED") {
      handleSelectRequest(completedRequests[0].id);
    }
  };

  const renderSidebarContent = (isMobile = false) => {
    const collapsed = !isMobile && sidebarCollapsed;
    return (
      <div className="flex flex-col h-full bg-[#172F4D] text-white select-none">
        {/* Branding */}
        <div className="h-16 px-4 flex items-center justify-between border-b border-white/10 shrink-0">
          <button
            onClick={() => handleSelectSection("dashboard")}
            className="flex items-center gap-2.5 text-left min-w-0"
          >
            <div className="w-9 h-9 rounded-xl bg-white/10 border border-white/20 flex items-center justify-center shrink-0">
              <HeartHandshake className="w-5 h-5 text-[#7CC4FA]" />
            </div>
            {!collapsed && (
              <div className="min-w-0">
                <span className="text-sm font-extrabold tracking-tight block truncate">
                  Golden<span className="text-[#7CC4FA]">Hour</span>
                </span>
                <span className="text-[10px] font-mono text-white/60 block truncate">
                  APPROVED HELPER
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
            >
              {collapsed ? <PanelLeftOpen className="w-4 h-4" /> : <PanelLeftClose className="w-4 h-4" />}
            </button>
          )}
        </div>

        {/* Nav Items */}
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

        {/* User Info & Sign Out */}
        <div className="p-3 border-t border-white/10 space-y-2 shrink-0">
          {!collapsed && user && (
            <div className="px-2.5 py-2 rounded-xl bg-white/5 border border-white/10">
              <p className="text-xs font-bold text-white truncate">{user.full_name}</p>
              <p className="text-[10px] text-white/60 truncate">
                {user.helper_organization || "Verified Responder"}
              </p>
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

  const renderSplitQueue = (list: AssistanceRequestDetail[], emptyTitle: string, emptyDesc: string) => (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
      <div className="lg:col-span-5">
        <Card className="border-[#DCE7F0] bg-white shadow-card">
          <CardHeader className="pb-3 border-b border-[#DCE7F0]">
            <CardTitle className="text-sm font-bold text-[#172F4D]">
              Queue ({list.length})
            </CardTitle>
          </CardHeader>
          <CardContent className="p-3 space-y-2.5 max-h-[680px] overflow-y-auto">
            {isLoading && list.length === 0 ? (
              <div className="p-6 text-center text-xs text-[#71849A]">Loading requests...</div>
            ) : list.length === 0 ? (
              <div className="p-8 text-center space-y-1">
                <p className="text-xs font-bold text-[#172F4D]">{emptyTitle}</p>
                <p className="text-[11px] text-[#71849A]">{emptyDesc}</p>
              </div>
            ) : (
              list.map((req) => {
                const isSelected = selectedReq?.id === req.id;
                return (
                  <button
                    key={req.id}
                    onClick={() => handleSelectRequest(req.id)}
                    className={`w-full text-left p-3.5 rounded-xl border transition-all space-y-1.5 ${
                      isSelected
                        ? "bg-[#E1F1FB] border-[#172F4D] shadow-sm"
                        : "bg-[#F1F6FB]/60 border-[#DCE7F0] hover:border-[#477DA8]"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-mono font-bold text-[#477DA8]">{req.case_number}</span>
                      {statusBadge(req.status)}
                    </div>
                    <p className="text-xs font-bold text-[#172F4D] line-clamp-1">{req.case_title}</p>
                    <p className="text-[11px] text-[#71849A] line-clamp-2">{req.victim_message}</p>
                    <div className="flex items-center justify-between text-[10px] text-[#71849A] pt-1">
                      <span>Victim: {req.victim_name}</span>
                      <span className="font-mono font-bold text-[#172F4D]">
                        {formatCurrency(req.amount_lost)}
                      </span>
                    </div>
                  </button>
                );
              })
            )}
          </CardContent>
        </Card>
      </div>

      <div className="lg:col-span-7">
        <HelperRequestDetailPanel
          selectedReq={selectedReq}
          currentHelperId={user?.id}
          token={token}
          isActionLoading={isActionLoading}
          proposedActions={proposedActions}
          setProposedActions={setProposedActions}
          guidanceNotes={guidanceNotes}
          setGuidanceNotes={setGuidanceNotes}
          estimatedTimeline={estimatedTimeline}
          setEstimatedTimeline={setEstimatedTimeline}
          progressStatus={progressStatus}
          setProgressStatus={setProgressStatus}
          progressSummary={progressSummary}
          setProgressSummary={setProgressSummary}
          supportNote={supportNote}
          setSupportNote={setSupportNote}
          chatMessage={chatMessage}
          setChatMessage={setChatMessage}
          onAccept={handleAccept}
          onReject={handleReject}
          onSubmitProposal={handleSubmitProposal}
          onUpdateProgress={handleUpdateProgress}
          onSendMessage={handleSendMessage}
          formatCurrency={formatCurrency}
          formatDateTime={formatDateTime}
        />
      </div>
    </div>
  );

  return (
    <div className="min-h-screen bg-[#F1F6FB] flex">
      {/* Desktop Sticky Sidebar */}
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

      {/* Main Content */}
      <div className="flex-1 min-w-0 flex flex-col">
        {/* Top Bar */}
        <header className="sticky top-0 z-30 bg-white/95 backdrop-blur border-b border-[#DCE7F0] px-4 sm:px-6 py-3 flex flex-col sm:flex-row sm:items-center justify-between gap-3 shadow-xs">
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
                <Badge variant="success" className="hidden sm:inline-flex text-[10px]">
                  APPROVED HELPER
                </Badge>
              </div>
              <p className="text-[11px] text-[#71849A] truncate">
                {sectionMeta[activeSection].subtitle}
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2 self-start sm:self-center">
            <LanguageSelector compact />
            <Button
              variant="outline"
              size="sm"
              onClick={() => loadData(selectedReq?.id, true)}
              isLoading={isLoading}
              className="text-xs border-[#DCE7F0] bg-white text-[#172F4D]"
            >
              <RefreshCw className="w-3.5 h-3.5 mr-1.5" />
              {t("helper.refresh_queue", "Refresh Queue")}
            </Button>
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6 max-w-7xl w-full mx-auto space-y-6 pb-12">
          {/* API / Schema Error Banner */}
          {loadErrors.length > 0 && (
            <div className="p-4 rounded-xl bg-red-50 border border-red-200 text-red-900 text-xs space-y-1.5">
              <div className="flex items-center gap-2 font-bold">
                <AlertCircle className="w-4 h-4 text-red-600 shrink-0" />
                <span>Helper Dashboard Backend Error(s):</span>
              </div>
              <ul className="list-disc pl-6 space-y-0.5">
                {loadErrors.map((err, i) => (
                  <li key={i}>{err}</li>
                ))}
              </ul>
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
                <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
              ) : (
                <AlertCircle className="w-4 h-4 text-red-600 shrink-0" />
              )}
              <span>{feedback.text}</span>
            </div>
          )}

          {/* OVERVIEW KPI CARDS (Dashboard & Incoming) */}
          {(activeSection === "dashboard" || activeSection === "incoming") && (
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
              <Card className="border-[#DCE7F0] bg-white shadow-card">
                <CardContent className="p-4 flex items-center justify-between">
                  <div>
                    <p className="text-[11px] font-semibold text-[#71849A]">Pending Requests</p>
                    <p className="text-2xl font-extrabold text-[#172F4D] mt-1">
                      {isLoading && loadErrors.length === 0 ? "—" : overview.pending_requests}
                    </p>
                  </div>
                  <div className="w-9 h-9 rounded-xl bg-amber-50 border border-amber-200 flex items-center justify-center text-amber-700">
                    <Clock className="w-4 h-4" />
                  </div>
                </CardContent>
              </Card>
              <Card className="border-[#DCE7F0] bg-white shadow-card">
                <CardContent className="p-4 flex items-center justify-between">
                  <div>
                    <p className="text-[11px] font-semibold text-[#71849A]">My Accepted / Active</p>
                    <p className="text-2xl font-extrabold text-[#477DA8] mt-1">
                      {isLoading && loadErrors.length === 0 ? "—" : overview.accepted_requests}
                    </p>
                  </div>
                  <div className="w-9 h-9 rounded-xl bg-[#E1F1FB] border border-[#DCE7F0] flex items-center justify-center text-[#172F4D]">
                    <ShieldCheck className="w-4 h-4" />
                  </div>
                </CardContent>
              </Card>
              <Card className="border-[#DCE7F0] bg-white shadow-card">
                <CardContent className="p-4 flex items-center justify-between">
                  <div>
                    <p className="text-[11px] font-semibold text-[#71849A]">Completed Cases</p>
                    <p className="text-2xl font-extrabold text-emerald-700 mt-1">
                      {isLoading && loadErrors.length === 0 ? "—" : overview.completed_cases}
                    </p>
                  </div>
                  <div className="w-9 h-9 rounded-xl bg-emerald-50 border border-emerald-200 flex items-center justify-center text-emerald-700">
                    <CheckCircle2 className="w-4 h-4" />
                  </div>
                </CardContent>
              </Card>
              <Card className="border-[#DCE7F0] bg-white shadow-card">
                <CardContent className="p-4 flex items-center justify-between">
                  <div>
                    <p className="text-[11px] font-semibold text-[#71849A]">Action Proposals</p>
                    <p className="text-2xl font-extrabold text-[#172F4D] mt-1">
                      {isLoading && loadErrors.length === 0
                        ? "—"
                        : overview.total_proposals ??
                          allAssignedRequests.reduce((acc, r) => acc + r.proposals.length, 0)}
                    </p>
                  </div>
                  <div className="w-9 h-9 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] flex items-center justify-center text-[#477DA8]">
                    <ClipboardList className="w-4 h-4" />
                  </div>
                </CardContent>
              </Card>
            </div>
          )}

          {/* SECTION 1: DASHBOARD */}
          {activeSection === "dashboard" && (
            <div className="space-y-6">
              <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                <Card className="border-[#DCE7F0] bg-white shadow-card">
                  <CardHeader className="pb-3 flex flex-row items-center justify-between">
                    <div>
                      <CardTitle className="text-sm font-bold text-[#172F4D]">
                        Incoming Requests ({pendingRequests.length})
                      </CardTitle>
                      <CardDescription className="text-[11px] text-[#71849A]">
                        Victim assistance requests ready for review
                      </CardDescription>
                    </div>
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => handleSelectSection("incoming")}
                      className="h-7 text-[11px] border-[#DCE7F0]"
                    >
                      Open Queue <ArrowRight className="w-3 h-3 ml-1" />
                    </Button>
                  </CardHeader>
                  <CardContent className="space-y-2.5">
                    {pendingRequests.length === 0 ? (
                      <p className="text-xs text-[#71849A] py-6 text-center">
                        No pending incoming victim requests right now.
                      </p>
                    ) : (
                      pendingRequests.slice(0, 4).map((req) => (
                        <div
                          key={req.id}
                          className="p-3 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] flex items-center justify-between gap-3"
                        >
                          <div className="min-w-0">
                            <div className="flex items-center gap-2">
                              <span className="text-[11px] font-mono font-bold text-[#477DA8]">
                                {req.case_number}
                              </span>
                              <Badge variant="gold" className="text-[9px]">
                                {req.urgency_level}
                              </Badge>
                            </div>
                            <p className="text-xs font-bold text-[#172F4D] truncate">{req.case_title}</p>
                            <p className="text-[10px] text-[#71849A] truncate">Victim: {req.victim_name}</p>
                          </div>
                          <Button
                            variant="primary"
                            size="sm"
                            onClick={() => {
                              handleSelectRequest(req.id);
                              setActiveSection("incoming");
                            }}
                            className="h-7 text-[11px] bg-[#172F4D] text-white shrink-0"
                          >
                            Review
                          </Button>
                        </div>
                      ))
                    )}
                  </CardContent>
                </Card>

                <Card className="border-[#DCE7F0] bg-white shadow-card">
                  <CardHeader className="pb-3 flex flex-row items-center justify-between">
                    <div>
                      <CardTitle className="text-sm font-bold text-[#172F4D]">
                        My Accepted / Active Cases ({acceptedActiveRequests.length})
                      </CardTitle>
                      <CardDescription className="text-[11px] text-[#71849A]">
                        Cases currently assigned to you
                      </CardDescription>
                    </div>
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => handleSelectSection("accepted")}
                      className="h-7 text-[11px] border-[#DCE7F0]"
                    >
                      Manage <ArrowRight className="w-3 h-3 ml-1" />
                    </Button>
                  </CardHeader>
                  <CardContent className="space-y-2.5">
                    {acceptedActiveRequests.length === 0 ? (
                      <p className="text-xs text-[#71849A] py-6 text-center">
                        You have no active assigned cases yet.
                      </p>
                    ) : (
                      acceptedActiveRequests.slice(0, 4).map((req) => (
                        <div
                          key={req.id}
                          className="p-3 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] flex items-center justify-between gap-3"
                        >
                          <div className="min-w-0">
                            <div className="flex items-center gap-2">
                              <span className="text-[11px] font-mono font-bold text-[#477DA8]">
                                {req.case_number}
                              </span>
                              {statusBadge(req.status)}
                            </div>
                            <p className="text-xs font-bold text-[#172F4D] truncate">{req.case_title}</p>
                            <p className="text-[10px] text-[#71849A] truncate">
                              Proposals: {req.proposals.length} • Messages: {req.messages.length}
                            </p>
                          </div>
                          <Button
                            variant="outline"
                            size="sm"
                            onClick={() => {
                              handleSelectRequest(req.id);
                              setActiveSection("accepted");
                            }}
                            className="h-7 text-[11px] bg-white border-[#DCE7F0] shrink-0"
                          >
                            Open
                          </Button>
                        </div>
                      ))
                    )}
                  </CardContent>
                </Card>
              </div>
            </div>
          )}

          {/* SECTION 2: INCOMING REQUESTS */}
          {activeSection === "incoming" &&
            renderSplitQueue(
              pendingRequests,
              "No Pending Requests",
              "All incoming victim requests have been reviewed or assigned."
            )}

          {/* SECTION 3: MY ACCEPTED CASES */}
          {activeSection === "accepted" &&
            renderSplitQueue(
              acceptedActiveRequests,
              "No Active Accepted Cases",
              "Accept a request from Incoming Requests to begin assisting a victim."
            )}

          {/* SECTION 4: ACTION PROPOSALS */}
          {activeSection === "proposals" && (
            <div className="space-y-6">
              {renderSplitQueue(
                allAssignedRequests,
                "No Assigned Cases for Proposals",
                "Accept a pending victim request first before submitting an action proposal."
              )}

              <Card className="border-[#DCE7F0] bg-white shadow-card">
                <CardHeader>
                  <CardTitle className="text-sm font-bold text-[#172F4D]">
                    All Submitted Action Proposals &amp; Victim Responses
                  </CardTitle>
                </CardHeader>
                <CardContent className="space-y-3">
                  {allAssignedRequests.every((r) => r.proposals.length === 0) ? (
                    <p className="text-xs text-[#71849A] py-4 text-center">
                      No action proposals submitted yet.
                    </p>
                  ) : (
                    allAssignedRequests.flatMap((req) =>
                      req.proposals.map((prop) => {
                        const victimReplies = req.messages.filter((m) => m.sender_role === "VICTIM");
                        return (
                          <div
                            key={prop.id}
                            className="p-4 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] space-y-2 text-xs"
                          >
                            <div className="flex flex-wrap items-center justify-between gap-2">
                              <div>
                                <span className="font-mono font-bold text-[#477DA8] mr-2">
                                  {req.case_number}
                                </span>
                                <span className="font-bold text-[#172F4D]">{req.case_title}</span>
                              </div>
                              <div className="flex items-center gap-2">
                                <Badge variant="outline" className="text-[10px] bg-white">
                                  {prop.status}
                                </Badge>
                                <Badge variant="default" className="text-[10px] bg-[#172F4D] text-white">
                                  {prop.estimated_timeline}
                                </Badge>
                              </div>
                            </div>
                            <p className="text-[#172F4D] whitespace-pre-line">{prop.proposed_actions}</p>
                            {prop.guidance_notes && (
                              <p className="text-[11px] text-[#71849A]">Guidance: {prop.guidance_notes}</p>
                            )}
                            <div className="flex flex-wrap items-center justify-between gap-2 pt-1 text-[10px] text-[#71849A]">
                              <span>Submitted: {formatDateTime(prop.created_at)}</span>
                              <span className="inline-flex items-center gap-1 text-[#477DA8] font-semibold">
                                <MessageSquare className="w-3 h-3" />
                                Victim replies on case: {victimReplies.length}
                              </span>
                            </div>
                          </div>
                        );
                      })
                    )
                  )}
                </CardContent>
              </Card>
            </div>
          )}

          {/* SECTION 5: PROGRESS TRACKING */}
          {activeSection === "progress" &&
            renderSplitQueue(
              acceptedActiveRequests,
              "No Active Cases to Track",
              "Accepted cases appear here so you can update progress, add support notes, and mark completion."
            )}

          {/* SECTION 6: COMPLETED CASES */}
          {activeSection === "completed" &&
            renderSplitQueue(
              completedRequests,
              "No Completed Cases Yet",
              "Cases marked COMPLETED in Progress Tracking will appear in your history here."
            )}

          {/* SECTION 7: NOTIFICATIONS */}
          {activeSection === "notifications" && (
            <Card className="border-[#DCE7F0] bg-white shadow-card">
              <CardHeader>
                <CardTitle className="text-base font-bold text-[#172F4D] flex items-center gap-2">
                  <Bell className="w-4 h-4 text-[#477DA8]" />
                  Notifications ({notifications.length})
                </CardTitle>
                <CardDescription className="text-xs text-[#71849A]">
                  Derived directly from live Supabase assistance requests, assignments, and victim messages.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-3">
                {notifications.length === 0 ? (
                  <p className="text-xs text-[#71849A] py-8 text-center">
                    No assistance notifications yet.
                  </p>
                ) : (
                  notifications.map((n) => (
                    <div
                      key={n.id}
                      className="p-3.5 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] flex flex-col sm:flex-row sm:items-center justify-between gap-3"
                    >
                      <div className="space-y-1">
                        <div className="flex items-center gap-2">
                          <Badge
                            variant={
                              n.severity === "HIGH"
                                ? "crimson"
                                : n.severity === "SUCCESS"
                                ? "success"
                                : n.severity === "WARNING"
                                ? "gold"
                                : "outline"
                            }
                            className="text-[9px]"
                          >
                            {n.type}
                          </Badge>
                          <span className="text-xs font-bold text-[#172F4D]">{n.title}</span>
                        </div>
                        <p className="text-xs text-[#71849A]">{n.message}</p>
                        <p className="text-[10px] font-mono text-[#71849A]">{formatDateTime(n.created_at)}</p>
                      </div>
                      <Button
                        variant="outline"
                        size="sm"
                        onClick={() => {
                          handleSelectRequest(n.request_id);
                          setActiveSection(n.type === "INCOMING_REQUEST" ? "incoming" : "accepted");
                        }}
                        className="h-7 text-[11px] bg-white border-[#DCE7F0] shrink-0"
                      >
                        Open Case
                      </Button>
                    </div>
                  ))
                )}
              </CardContent>
            </Card>
          )}

          {/* SECTION 8: PROFILE AND SETTINGS */}
          {activeSection === "profile" && (
            <HelperProfileSettings
              user={user}
              onNotify={notify}
              formatDateTime={formatDateTime}
            />
          )}
        </main>
      </div>
    </div>
  );
}
