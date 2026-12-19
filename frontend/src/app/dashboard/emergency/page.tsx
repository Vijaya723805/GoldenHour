"use client";

import React, { useState, useEffect } from "react";
import Link from "next/link";
import {
  PhoneCall,
  Clock,
  CheckCircle2,
  AlertTriangle,
  RefreshCw,
  FolderLock,
  ChevronDown,
  ExternalLink,
  ShieldCheck,
  CheckSquare,
  Square,
  FileText,
  Send,
  Trash2,
  Edit3,
  Download,
  Eye,
  Sparkles,
  Hash,
  History,
  X,
  Copy,
  Check,
  Mail,
  BellRing,
  Lock,
  Play,
  Timer
} from "lucide-react";
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { VoiceReader } from "@/components/ui/voice-reader";
import { GoldenHourTimer } from "@/components/dashboard/golden-hour-timer";
import { useAuth } from "@/context/auth-context";
import { useLanguage } from "@/context/language-context";
import {
  fetchDashboardCases,
  fetchCaseTracking,
  toggleChecklistItem,
  updateReferenceNumbers,
  addFollowUpNote,
  editFollowUpNote,
  deleteFollowUpNote,
  updateComplaintStatus,
  generateCaseComplaints,
  fetchCaseComplaints,
  confirmCaseDetails,
  fetchOfficialReportingLinks,
  downloadComplaintPdfBlob,
  getComplaintPdfDownloadUrl,
  fetchBankEmailDraft,
  sendOrConfirmBankEmail,
  fetchCaseReminders,
  checkCaseReminders,
  acknowledgeReminder,
  demoAdvanceReminderClock
} from "@/lib/api-client";
import {
  FraudCaseSummary,
  CaseTrackingDetail,
  EmergencyChecklistItem,
  ComplaintStatus,
  OfficialLinkItem,
  BankEmailDraft,
  ReminderNotification,
  ActiveStepSlaStatus,
  CaseComplaintBundle
} from "@/types";

type TrackingTab = "checklist" | "email" | "timeline" | "references" | "notes" | "documents" | "links";

const STATUS_LABELS: Record<ComplaintStatus, { label: string; badgeClass: string }> = {
  NOT_SUBMITTED: { label: "Not Submitted", badgeClass: "bg-slate-100 text-slate-700 border-slate-300" },
  SUBMITTED: { label: "Submitted to Authorities", badgeClass: "bg-sky-100 text-sky-800 border-sky-200" },
  UNDER_REVIEW: { label: "Under Review", badgeClass: "bg-amber-100 text-amber-800 border-amber-200" },
  ACTION_TAKEN: { label: "Action Taken / Lien Placed", badgeClass: "bg-purple-100 text-purple-800 border-purple-200" },
  RESOLVED: { label: "Resolved / Funds Recovered", badgeClass: "bg-emerald-100 text-emerald-800 border-emerald-200" },
  REJECTED_CLOSED: { label: "Rejected / Closed", badgeClass: "bg-rose-100 text-rose-800 border-rose-200" },
};

export default function EmergencyResponseDashboardPage() {
  const { token } = useAuth();
  const { language, t, formatCurrency, formatDateTime } = useLanguage();

  const [cases, setCases] = useState<FraudCaseSummary[]>([]);
  const [selectedCaseId, setSelectedCaseId] = useState<string>("");
  const [tracking, setTracking] = useState<CaseTrackingDetail | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [activeTab, setActiveTab] = useState<TrackingTab>("checklist");

  // Checklist item updating
  const [updatingItemId, setUpdatingItemId] = useState<string | null>(null);

  // Manual Complaint Status State
  const [selectedStatus, setSelectedStatus] = useState<ComplaintStatus>("NOT_SUBMITTED");
  const [statusNote, setStatusNote] = useState<string>("");
  const [isUpdatingStatus, setIsUpdatingStatus] = useState<boolean>(false);
  const [showStatusHistory, setShowStatusHistory] = useState<boolean>(false);

  // Reference numbers form state
  const [ncrpToken, setNcrpToken] = useState("");
  const [bankSr, setBankSr] = useState("");
  const [policeRef, setPoliceRef] = useState("");
  const [ncrpSubmitted, setNcrpSubmitted] = useState(false);
  const [bankSubmitted, setBankSubmitted] = useState(false);
  const [isSavingRefs, setIsSavingRefs] = useState(false);

  // Notes state
  const [noteText, setNoteText] = useState("");
  const [noteCategory, setNoteCategory] = useState("Bank Communication");
  const [noteFollowUpDate, setNoteFollowUpDate] = useState("");
  const [isSavingNote, setIsSavingNote] = useState(false);
  const [editingNoteId, setEditingNoteId] = useState<string | null>(null);
  const [editingNoteText, setEditingNoteText] = useState("");

  // Documents state
  const [isGeneratingDocs, setIsGeneratingDocs] = useState(false);
  const [downloadingDocType, setDownloadingDocType] = useState<string | null>(null);
  const [complaintBundle, setComplaintBundle] = useState<CaseComplaintBundle | null>(null);
  const [previewDoc, setPreviewDoc] = useState<{ type?: string; title: string; content: string } | null>(null);
  const [copiedDoc, setCopiedDoc] = useState(false);

  // Official links
  const [officialLinks, setOfficialLinks] = useState<OfficialLinkItem[]>([]);

  // Feedback banner
  const [feedbackMsg, setFeedbackMsg] = useState<{ type: "success" | "error"; text: string } | null>(null);

  // R2: Bank Alert Email Draft State
  const [bankEmailDraft, setBankEmailDraft] = useState<BankEmailDraft | null>(null);
  const [emailTo, setEmailTo] = useState("");
  const [emailSubject, setEmailSubject] = useState("");
  const [emailBody, setEmailBody] = useState("");
  const [isSendingEmail, setIsSendingEmail] = useState(false);
  const [copiedEmail, setCopiedEmail] = useState(false);

  // R2: 30-Min Step SLA & Reminders State
  const [reminders, setReminders] = useState<ReminderNotification[]>([]);
  const [activeSla, setActiveSla] = useState<ActiveStepSlaStatus | null>(null);
  const [isCheckingSla, setIsCheckingSla] = useState(false);
  const [liveClockTick, setLiveClockTick] = useState<number>(Date.now());

  // Live 1-second timer tick for smooth SLA countdown
  useEffect(() => {
    const timer = setInterval(() => setLiveClockTick(Date.now()), 1000);
    return () => clearInterval(timer);
  }, []);

  // Load user's fraud cases
  useEffect(() => {
    async function loadCases() {
      setIsLoading(true);
      try {
        const res = await fetchDashboardCases(token);
        if (res.success && res.data && res.data.length > 0) {
          setCases(res.data);
          const activeCase = res.data.find((c) => c.golden_hour_active) || res.data[0];
          setSelectedCaseId(activeCase.id);
        }
      } finally {
        setIsLoading(false);
      }
    }
    loadCases();
  }, [token]);

  // Load tracking details, complaint bundle, bank email draft & reminders; poll SLA every 30s
  useEffect(() => {
    if (!selectedCaseId) return;

    async function loadTrackingAndR2() {
      const [trackRes, compRes, emailRes, remRes] = await Promise.all([
        fetchCaseTracking(selectedCaseId, token),
        fetchCaseComplaints(selectedCaseId, language || "en", token),
        fetchBankEmailDraft(selectedCaseId, token),
        fetchCaseReminders(selectedCaseId, token)
      ]);

      if (trackRes.success && trackRes.data) {
        setTracking(trackRes.data);
        setSelectedStatus(trackRes.data.complaint_status || "NOT_SUBMITTED");
        setNcrpToken(trackRes.data.ncrp_acknowledgement_token || "");
        setBankSr(trackRes.data.bank_dispute_sr_number || "");
        setPoliceRef(trackRes.data.police_station_ref || "");
        setNcrpSubmitted(trackRes.data.ncrp_submission_confirmed || false);
        setBankSubmitted(trackRes.data.bank_submission_confirmed || false);
        if (trackRes.data.active_step_sla) setActiveSla(trackRes.data.active_step_sla);
        if (trackRes.data.reminders) setReminders(trackRes.data.reminders);
      }

      if (compRes.success && compRes.data) {
        setComplaintBundle(compRes.data);
      }

      if (emailRes.success && emailRes.data) {
        setBankEmailDraft(emailRes.data);
        setEmailTo(emailRes.data.to_email);
        setEmailSubject(emailRes.data.subject);
        setEmailBody(emailRes.data.body);
      }

      if (remRes.success && remRes.data) {
        setActiveSla(remRes.data.active_step_sla);
        setReminders(remRes.data.reminders || []);
      }
    }

    loadTrackingAndR2();

    const slaPoll = setInterval(async () => {
      const remRes = await fetchCaseReminders(selectedCaseId, token);
      if (remRes.success && remRes.data) {
        setActiveSla(remRes.data.active_step_sla);
        setReminders(remRes.data.reminders || []);
        if (remRes.data.newly_dispatched_count > 0 && typeof window !== "undefined" && "Notification" in window && Notification.permission === "granted") {
          new Notification("GoldenHour 30-Min Step Reminder", {
            body: remRes.data.reminders[0]?.message || "A checklist step is overdue (>30 min)."
          });
        }
      }
    }, 30000);

    return () => clearInterval(slaPoll);
  }, [selectedCaseId, token, language]);

  // Load official links
  useEffect(() => {
    async function loadLinks() {
      const res = await fetchOfficialReportingLinks();
      if (res.success && res.data) {
        setOfficialLinks(res.data);
      }
    }
    loadLinks();
  }, []);

  const showToast = (type: "success" | "error", text: string) => {
    setFeedbackMsg({ type, text });
    setTimeout(() => setFeedbackMsg(null), 5000);
  };

  // Toggle checklist item state (enforces step order & records exact timestamp)
  const handleToggle = async (itemId: string, currentState: boolean) => {
    if (!selectedCaseId || updatingItemId) return;
    setUpdatingItemId(itemId);

    try {
      const res = await toggleChecklistItem(selectedCaseId, itemId, !currentState, token);
      if (res.success && res.data) {
        setTracking(res.data);
        if (res.data.active_step_sla) setActiveSla(res.data.active_step_sla);
        if (res.data.reminders) setReminders(res.data.reminders);
        showToast(
          "success",
          !currentState
            ? "Step completed & timestamp recorded! Next guided step unlocked."
            : "Step marked pending."
        );
      } else {
        showToast("error", res.error?.message || "Complete earlier steps first to stay in guided order.");
      }
    } catch (err: any) {
      showToast("error", err.message || "Failed to update item.");
    } finally {
      setUpdatingItemId(null);
    }
  };

  const handleConfirmOrSendBankEmail = async (sendViaSmtp: boolean = false) => {
    if (!selectedCaseId || isSendingEmail) return;
    setIsSendingEmail(true);
    try {
      const res = await sendOrConfirmBankEmail(
        selectedCaseId,
        {
          to_email: emailTo,
          subject: emailSubject,
          body: emailBody,
          send_via_smtp: sendViaSmtp,
          auto_complete_bank_step: true
        },
        token
      );
      if (res.success && res.data) {
        setBankEmailDraft(res.data.draft);
        setTracking(res.data.tracking);
        if (res.data.tracking.active_step_sla) setActiveSla(res.data.tracking.active_step_sla);
        showToast("success", res.data.delivery_message || "Bank alert email confirmed & timestamp recorded!");
      } else {
        showToast("error", res.error?.message || "Could not send/confirm bank alert email.");
      }
    } catch (err: any) {
      showToast("error", err.message || "Failed to confirm bank email.");
    } finally {
      setIsSendingEmail(false);
    }
  };

  const handleCheckSlaNow = async () => {
    if (!selectedCaseId || isCheckingSla) return;
    setIsCheckingSla(true);
    try {
      if (typeof window !== "undefined" && "Notification" in window && Notification.permission === "default") {
        Notification.requestPermission().catch(() => {});
      }
      const res = await checkCaseReminders(selectedCaseId, token);
      if (res.success && res.data) {
        setActiveSla(res.data.active_step_sla);
        setReminders(res.data.reminders || []);
        const trackRes = await fetchCaseTracking(selectedCaseId, token);
        if (trackRes.success && trackRes.data) setTracking(trackRes.data);
        showToast(
          res.data.newly_dispatched_count > 0 ? "error" : "success",
          res.data.newly_dispatched_count > 0
            ? `30-Min Overdue Alert Triggered: ${res.data.newly_dispatched_count} reminder(s) sent!`
            : res.data.active_step_sla.is_overdue
            ? "Active step is overdue; reminder already dispatched."
            : "30-Min SLA checked: active step is still within the 30-minute target."
        );
      }
    } finally {
      setIsCheckingSla(false);
    }
  };

  const handleDemoSimulateOverdue = async () => {
    if (!selectedCaseId || isCheckingSla) return;
    setIsCheckingSla(true);
    try {
      if (typeof window !== "undefined" && "Notification" in window && Notification.permission === "default") {
        Notification.requestPermission().catch(() => {});
      }
      const res = await demoAdvanceReminderClock(selectedCaseId, 31, token);
      if (res.success && res.data) {
        setActiveSla(res.data.active_step_sla);
        setReminders(res.data.reminders || []);
        const trackRes = await fetchCaseTracking(selectedCaseId, token);
        if (trackRes.success && trackRes.data) setTracking(trackRes.data);
        if (typeof window !== "undefined" && "Notification" in window && Notification.permission === "granted" && res.data.reminders[0]) {
          new Notification("GoldenHour 30-Min Overdue Reminder", {
            body: res.data.reminders[0].message
          });
        }
        showToast(
          "error",
          `Simulated 31m elapsed -> Reminder sent for Step ${res.data.active_step_sla.active_step_order}!`
        );
      } else {
        showToast("error", res.error?.message || "Could not simulate overdue step.");
      }
    } finally {
      setIsCheckingSla(false);
    }
  };

  const handleAcknowledgeReminder = async (reminderId: string) => {
    if (!selectedCaseId) return;
    const res = await acknowledgeReminder(selectedCaseId, reminderId, token);
    if (res.success) {
      setReminders((prev) =>
        prev.map((r) => (r.id === reminderId ? { ...r, acknowledged: true } : r))
      );
      showToast("success", "Reminder acknowledged.");
    }
  };

  const handleChecklistStepAction = (item: EmergencyChecklistItem) => {
    if (item.action_url === "#bank-email-draft") {
      setActiveTab("email");
      return;
    }
    if (item.action_url === "#ref-numbers-card") {
      setActiveTab("references");
      return;
    }
    if (item.action_url?.startsWith("http")) {
      window.open(item.action_url, "_blank", "noopener,noreferrer");
      return;
    }
    if (item.action_url?.startsWith("tel:")) {
      window.location.href = item.action_url;
      return;
    }
    if (item.action_url) {
      window.location.href = item.action_url;
    }
  };

  // Manual Complaint Status Save
  const handleSaveComplaintStatus = async () => {
    if (!selectedCaseId || isUpdatingStatus) return;
    setIsUpdatingStatus(true);

    try {
      const res = await updateComplaintStatus(selectedCaseId, selectedStatus, statusNote, token);
      if (res.success && res.data) {
        setTracking(res.data);
        setStatusNote("");
        showToast("success", `Complaint status updated to "${t(`status.${selectedStatus}`, STATUS_LABELS[selectedStatus]?.label || selectedStatus)}".`);
      } else {
        showToast("error", res.error?.message || "Failed to update status.");
      }
    } catch (err: any) {
      showToast("error", err.message || "Failed to update status.");
    } finally {
      setIsUpdatingStatus(false);
    }
  };

  // Save Reference Numbers
  const handleSaveReferences = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedCaseId || isSavingRefs) return;
    setIsSavingRefs(true);

    try {
      const res = await updateReferenceNumbers(
        selectedCaseId,
        {
          ncrp_token: ncrpToken,
          bank_sr_number: bankSr,
          police_ref: policeRef,
          confirm_ncrp_submitted: ncrpSubmitted,
          confirm_bank_submitted: bankSubmitted
        },
        token
      );

      if (res.success && res.data) {
        setTracking(res.data);
        showToast("success", "Reference numbers saved. Submission checklist items automatically verified.");
      } else {
        showToast("error", res.error?.message || "Failed to save references.");
      }
    } catch (err: any) {
      showToast("error", err.message || "Failed to save references.");
    } finally {
      setIsSavingRefs(false);
    }
  };

  // Add Follow-up Note
  const handleAddNote = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedCaseId || !noteText.trim() || isSavingNote) return;
    setIsSavingNote(true);

    try {
      const res = await addFollowUpNote(
        selectedCaseId,
        { note_text: noteText.trim(), category: noteCategory },
        token
      );
      if (res.success && res.data) {
        setTracking(res.data);
        setNoteText("");
        setNoteFollowUpDate("");
        showToast("success", "Follow-up note logged successfully.");
      }
    } catch (err: any) {
      showToast("error", err.message || "Failed to save note.");
    } finally {
      setIsSavingNote(false);
    }
  };

  // Edit Note
  const handleEditNoteSave = async (noteId: string) => {
    if (!selectedCaseId || !editingNoteText.trim()) return;

    try {
      const res = await editFollowUpNote(selectedCaseId, noteId, editingNoteText.trim(), undefined, undefined, token);
      if (res.success && res.data) {
        setTracking(res.data);
        setEditingNoteId(null);
        showToast("success", "Note updated.");
      }
    } catch (err: any) {
      showToast("error", err.message || "Failed to edit note.");
    }
  };

  // Delete Note
  const handleDeleteNote = async (noteId: string) => {
    if (!selectedCaseId) return;

    try {
      const res = await deleteFollowUpNote(selectedCaseId, noteId, token);
      if (res.success && res.data) {
        setTracking(res.data);
        showToast("success", "Note removed.");
      }
    } catch (err: any) {
      showToast("error", err.message || "Failed to delete note.");
    }
  };

  // Generate / Refresh Legal Package
  const handleGenerateLegalPackage = async () => {
    if (!selectedCaseId || isGeneratingDocs) return;
    setIsGeneratingDocs(true);

    try {
      const res = await generateCaseComplaints(selectedCaseId, language || "en", true, token);
      if (res.success && res.data) {
        setComplaintBundle(res.data);
        const trackRes = await fetchCaseTracking(selectedCaseId, token);
        if (trackRes.success && trackRes.data) {
          setTracking(trackRes.data);
        }
        showToast(
          "success",
          `All 5 complaint pack documents generated in ${res.data.generation_duration_seconds?.toFixed(2) || "<1"}s. Checklist tasks auto-verified.`
        );
      } else {
        showToast("error", res.error?.message || "Failed to generate documents.");
      }
    } catch (err: any) {
      showToast("error", err.message || "Failed to generate documents.");
    } finally {
      setIsGeneratingDocs(false);
    }
  };

  // Preview or Download Document
  const handlePreviewDoc = (type: string, title: string, content: string) => {
    setPreviewDoc({ type, title, content });
    setCopiedDoc(false);
  };

  const handleDownloadDoc = async (docType: string, title: string) => {
    const activeCase = selectedCaseId || cases[0]?.id || "case_101";
    setDownloadingDocType(docType);
    try {
      const blob = await downloadComplaintPdfBlob(activeCase, docType, language, token);
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = `${title.toLowerCase().replace(/[^a-z0-9]/g, "_")}.pdf`;
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
      URL.revokeObjectURL(url);
      showToast("success", `${title} PDF downloaded successfully.`);
    } catch (err: any) {
      console.error("PDF download error:", err);
      showToast("error", "Could not generate PDF. Please ensure backend is running.");
    } finally {
      setDownloadingDocType(null);
    }
  };

  const stage10m = tracking?.checklist_items.filter((i) => i.stage === "WITHIN_10_MINUTES") || [];
  const stage1h = tracking?.checklist_items.filter((i) => i.stage === "WITHIN_1_HOUR") || [];
  const stage24h = tracking?.checklist_items.filter((i) => i.stage === "WITHIN_24_HOURS") || [];

  const completed10m = stage10m.filter((i) => i.is_completed).length;
  const completed1h = stage1h.filter((i) => i.is_completed).length;
  const completed24h = stage24h.filter((i) => i.is_completed).length;
  const totalCompleted = completed10m + completed1h + completed24h;
  const totalItems = (stage10m.length + stage1h.length + stage24h.length) || 12;
  const overallPercentage = Math.round((totalCompleted / totalItems) * 100);

  const selectedCase = cases.find((c) => c.id === selectedCaseId);
  const currentStatusConfig = STATUS_LABELS[tracking?.complaint_status || "NOT_SUBMITTED"];
  const currentStatusLabel = t(`status.${tracking?.complaint_status || "NOT_SUBMITTED"}`, currentStatusConfig.label);

  // Compute live SLA countdown text using liveClockTick
  const slaDueMs = activeSla?.due_at ? new Date(activeSla.due_at).getTime() : null;
  const liveDiffSec = slaDueMs !== null ? Math.floor((slaDueMs - liveClockTick) / 1000) : null;
  const liveIsOverdue = liveDiffSec !== null ? liveDiffSec <= 0 : Boolean(activeSla?.is_overdue);
  const formatCountdown = (sec: number | null): string => {
    if (sec === null) return "30m 00s";
    const abs = Math.abs(sec);
    const mins = Math.floor(abs / 60);
    const rem = abs % 60;
    return `${mins}m ${rem.toString().padStart(2, "0")}s`;
  };
  const unacknowledgedReminders = reminders.filter((r) => !r.acknowledged);

  return (
    <div className="space-y-8 max-w-5xl mx-auto animate-fadeIn pb-16">
      {/* Top Header & Case Selector */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl sm:text-3xl font-extrabold text-[#172F4D] tracking-tight">
            {t("emer.title", "Emergency Response & Case Tracking (M7)")}
          </h1>
          <p className="text-xs sm:text-sm text-[#71849A] mt-1">
            {t(
              "emer.subtitle",
              "Golden Hour response console with verified 1930 protocol, automated legal drafting, and real-time case tracking."
            )}
          </p>
        </div>

        {/* Case Switcher Dropdown */}
        {cases.length > 1 && (
          <div className="relative">
            <select
              value={selectedCaseId}
              onChange={(e) => setSelectedCaseId(e.target.value)}
              className="appearance-none bg-white border border-[#DCE7F0] text-xs font-semibold text-[#172F4D] py-2.5 pl-3.5 pr-8 rounded-xl shadow-sm focus:outline-none focus:border-[#172F4D] cursor-pointer"
            >
              {cases.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.case_number} - {c.title.slice(0, 32)}...
                </option>
              ))}
            </select>
            <ChevronDown className="w-4 h-4 text-[#71849A] absolute right-2.5 top-1/2 -translate-y-1/2 pointer-events-none" />
          </div>
        )}
      </div>

      {/* Toast Feedback Banner */}
      {feedbackMsg && (
        <div
          className={`p-3.5 rounded-xl border text-xs sm:text-sm flex items-center justify-between shadow-sm animate-fadeIn ${
            feedbackMsg.type === "success"
              ? "bg-emerald-50 border-emerald-200 text-emerald-900"
              : "bg-red-50 border-red-200 text-red-900"
          }`}
        >
          <div className="flex items-center gap-2">
            {feedbackMsg.type === "success" ? (
              <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
            ) : (
              <AlertTriangle className="w-4 h-4 text-red-600 shrink-0" />
            )}
            <span className="font-medium">{feedbackMsg.text}</span>
          </div>
          <button onClick={() => setFeedbackMsg(null)} className="text-xs text-slate-500 hover:text-slate-800">
            <X className="w-4 h-4" />
          </button>
        </div>
      )}

      {/* Critical 1930 Helpline Emergency Banner */}
      <div className="p-5 sm:p-6 rounded-2xl bg-[#E1F1FB] border border-[#BCE1F8] flex flex-col sm:flex-row sm:items-center justify-between gap-4 shadow-sm">
        <div className="flex items-start sm:items-center gap-4">
          <div className="w-12 h-12 rounded-2xl bg-red-600 text-white flex items-center justify-center shrink-0 shadow-sm animate-pulse">
            <PhoneCall className="w-6 h-6 text-white" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <span className="text-xs font-bold uppercase tracking-wider text-red-600 bg-red-50 border border-red-200 px-2 py-0.5 rounded-md">
                {t("nav.emergency_priority", "Critical Helpline")}
              </span>
              <span className="text-xs text-[#71849A]">{t("nav.app_subtitle", "Citizen Financial Cyber Fraud Reporting System")}</span>
            </div>
            <h2 className="text-base sm:text-lg font-bold text-[#172F4D] mt-1">
              {t("nav.helpline", "National Cyber Helpline: Dial 1930")}
            </h2>
            <p className="text-xs text-[#477DA8] mt-0.5 max-w-xl">
              Connects directly with the MHA Cyber Crime Cell to freeze fraudulent beneficiary wallets/accounts across banks.
            </p>
            <VoiceReader
              compact
              className="mt-2.5"
              label={t("tts.listen_instructions", "Listen to Emergency Instructions")}
              text={`${t("nav.helpline", "National Cyber Helpline: Dial 1930")}. ${t(
                "nav.emergency_banner_text",
                "Action in the first 2 hours gives the highest chance to freeze stolen funds."
              )} ${tracking?.important_next_actions?.join(". ") || ""}`}
            />
          </div>
        </div>

        <a
          href="tel:1930"
          className="inline-flex items-center justify-center gap-2 bg-red-600 hover:bg-red-700 text-white font-bold px-6 py-3 rounded-xl text-sm shadow-sm transition-colors shrink-0"
        >
          <PhoneCall className="w-4 h-4" />
          {t("nav.call_1930", "Call 1930 Now (Toll-Free)")}
        </a>
      </div>

      {/* Live R1.4 Golden Hour Countdown Timer */}
      {tracking && (
        <GoldenHourTimer
          caseNumber={tracking.case_number}
          incidentTimestampUtc={tracking.incident_timestamp_utc}
          incidentTimestampConfirmed={tracking.incident_timestamp_confirmed}
          onConfirmTimestamp={async (utcIso) => {
            if (!selectedCaseId) return;
            const res = await confirmCaseDetails(
              selectedCaseId,
              { incident_timestamp_utc: utcIso, incident_timestamp_confirmed: true },
              token
            );
            if (!res.success || !res.data) {
              throw new Error(res.error?.message || "Failed to save confirmed incident timestamp.");
            }
            const trackRes = await fetchCaseTracking(selectedCaseId, token);
            if (trackRes.success && trackRes.data) setTracking(trackRes.data);
            showToast("success", "Confirmed incident timestamp saved (UTC). Golden Hour countdown updated.");
          }}
        />
      )}

      {/* Case Overview & Progress Bar */}
      {selectedCase && (
        <Card className="border-[#DCE7F0] shadow-sm bg-white">
          <CardContent className="p-5 sm:p-6 space-y-4">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-[#DCE7F0] pb-4">
              <div>
                <span className="text-[11px] font-bold text-[#71849A] uppercase tracking-wider">
                  {t("table.case_id", "Active Case")}: {selectedCase.case_number}
                </span>
                <h3 className="text-sm sm:text-base font-bold text-[#172F4D] mt-0.5">
                  {selectedCase.title}
                </h3>
              </div>
              <div className="flex items-center gap-3">
                <div className="text-right">
                  <span className="text-[11px] text-[#71849A] block">{t("table.amount", "Defrauded Amount")}</span>
                  <span className="text-sm font-bold text-[#172F4D]">
                    {formatCurrency(selectedCase.amount_lost)}
                  </span>
                </div>
                {selectedCase.transaction_id_utr && (
                  <div className="text-right border-l border-[#DCE7F0] pl-3">
                    <span className="text-[11px] text-[#71849A] block">{t("table.utr", "12-Digit UTR")}</span>
                    <span className="text-sm font-bold text-[#172F4D] font-mono">
                      {selectedCase.transaction_id_utr}
                    </span>
                  </div>
                )}
              </div>
            </div>

            {/* Checklist Progress Bar */}
            <div className="space-y-2">
              <div className="flex items-center justify-between text-xs font-semibold text-[#172F4D]">
                <span>{t("emer.progress_label", "Emergency Action Progress")}</span>
                <span>
                  {totalCompleted} / {totalItems} {t("common.completed", "completed")} ({overallPercentage}%)
                </span>
              </div>
              <div className="w-full h-2.5 bg-[#F1F6FB] rounded-full overflow-hidden border border-[#DCE7F0]">
                <div
                  className="h-full bg-[#172F4D] rounded-full transition-all duration-300"
                  style={{ width: `${overallPercentage}%` }}
                />
              </div>
            </div>
          </CardContent>
        </Card>
      )}

      {/* R2: GUIDED STEP 30-MINUTE SLA & OVERDUE REMINDERS PANEL */}
      {selectedCase && activeSla && (
        <Card
          className={`shadow-sm overflow-hidden border ${
            liveIsOverdue && !activeSla.all_completed
              ? "border-red-300 bg-red-50/60"
              : "border-[#BCE1F8] bg-white"
          }`}
        >
          <CardContent className="p-4 sm:p-5 space-y-4">
            <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
              <div className="flex items-start gap-3">
                <div
                  className={`w-10 h-10 rounded-xl flex items-center justify-center shrink-0 ${
                    activeSla.all_completed
                      ? "bg-emerald-600 text-white"
                      : liveIsOverdue
                      ? "bg-red-600 text-white animate-pulse"
                      : "bg-[#172F4D] text-white"
                  }`}
                >
                  {activeSla.all_completed ? (
                    <CheckCircle2 className="w-5 h-5" />
                  ) : liveIsOverdue ? (
                    <BellRing className="w-5 h-5" />
                  ) : (
                    <Timer className="w-5 h-5" />
                  )}
                </div>
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-[11px] font-bold uppercase tracking-wider text-[#172F4D]">
                      {activeSla.all_completed
                        ? "All Guided Steps Completed"
                        : `Active Next Step: Step ${activeSla.active_step_order} of ${totalItems}`}
                    </span>
                    {!activeSla.all_completed && (
                      <Badge
                        className={`text-[10px] font-bold ${
                          liveIsOverdue
                            ? "bg-red-600 text-white border-red-700"
                            : "bg-sky-100 text-sky-900 border-sky-200"
                        }`}
                      >
                        {liveIsOverdue
                          ? `OVERDUE by ${formatCountdown(liveDiffSec)} — 30m SLA Exceeded`
                          : `30m SLA: ${formatCountdown(liveDiffSec)} left`}
                      </Badge>
                    )}
                  </div>
                  <p className="text-xs sm:text-sm font-bold text-[#172F4D] mt-1">
                    {activeSla.all_completed
                      ? "Every guided recovery step has been completed and timestamped."
                      : activeSla.active_step_title}
                  </p>
                  <p className="text-[11px] text-[#71849A] mt-0.5">
                    Steps are strictly ordered. Reminders automatically dispatch if an active step stays incomplete past 30 minutes.
                  </p>
                </div>
              </div>

              {!activeSla.all_completed && (
                <div className="flex flex-wrap items-center gap-2 shrink-0">
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={handleCheckSlaNow}
                    disabled={isCheckingSla}
                    className="text-xs border-[#DCE7F0] bg-white text-[#172F4D] hover:bg-[#F1F6FB] flex items-center gap-1.5"
                  >
                    <RefreshCw className={`w-3.5 h-3.5 ${isCheckingSla ? "animate-spin" : ""}`} />
                    Check 30m SLA
                  </Button>
                  <Button
                    size="sm"
                    onClick={handleDemoSimulateOverdue}
                    disabled={isCheckingSla}
                    className="text-xs bg-amber-600 hover:bg-amber-700 text-white flex items-center gap-1.5 shadow-sm"
                    title="Shifts active step start time back 31 minutes to test real 30-min SLA reminder dispatch"
                  >
                    <Play className="w-3.5 h-3.5" />
                    Test +31m Reminder
                  </Button>
                </div>
              )}
            </div>

            {/* Active 30-Minute Overdue Reminders List */}
            {reminders.length > 0 && (
              <div className="pt-3 border-t border-[#DCE7F0] space-y-2">
                <div className="flex items-center justify-between text-xs font-bold text-red-800">
                  <span className="flex items-center gap-1.5">
                    <BellRing className="w-4 h-4 text-red-600" />
                    Dispatched 30-Minute Overdue Reminders ({reminders.length})
                    {unacknowledgedReminders.length > 0 && (
                      <span className="bg-red-600 text-white text-[10px] px-2 py-0.5 rounded-full">
                        {unacknowledgedReminders.length} New
                      </span>
                    )}
                  </span>
                </div>
                <div className="space-y-2 max-h-48 overflow-y-auto">
                  {reminders.map((rem) => (
                    <div
                      key={rem.id}
                      className={`p-3 rounded-xl border text-xs flex flex-col sm:flex-row sm:items-center justify-between gap-2 ${
                        rem.acknowledged
                          ? "bg-white/80 border-[#DCE7F0] text-[#71849A]"
                          : "bg-red-100/80 border-red-300 text-red-950"
                      }`}
                    >
                      <div className="space-y-0.5">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="font-bold">Step {rem.step_order} Overdue Reminder</span>
                          <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-white border border-red-200 text-red-800">
                            {rem.channel}
                          </span>
                          <span className="text-[10px] opacity-80">
                            Sent: {formatDateTime(rem.sent_at)}
                          </span>
                        </div>
                        <p className="text-[11px] leading-relaxed">{rem.message}</p>
                      </div>
                      {!rem.acknowledged ? (
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() => handleAcknowledgeReminder(rem.id)}
                          className="text-[11px] bg-white border-red-300 text-red-800 hover:bg-red-50 shrink-0"
                        >
                          Acknowledge
                        </Button>
                      ) : (
                        <span className="text-[10px] font-semibold text-emerald-700 shrink-0">
                          Acknowledged
                        </span>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            )}
          </CardContent>
        </Card>
      )}

      {/* DEDICATED MANUAL COMPLAINT STATUS CARD */}
      <Card className="border-[#DCE7F0] shadow-sm bg-white overflow-hidden">
        <CardHeader className="bg-[#F1F6FB]/80 border-b border-[#DCE7F0] p-4 sm:p-5">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div className="flex items-center gap-2.5">
              <div className="w-8 h-8 rounded-xl bg-[#172F4D] text-white flex items-center justify-center">
                <ShieldCheck className="w-4 h-4" />
              </div>
              <div>
                <CardTitle className="text-sm sm:text-base font-bold text-[#172F4D]">
                  {t("emer.status_update_title", "Official Complaint Status (Manual Tracking)")}
                </CardTitle>
                <CardDescription className="text-xs text-[#71849A]">
                  {t(
                    "emer.status_update_desc",
                    "Track legal and banking progress. Never auto-switches; updates only on your explicit confirmation."
                  )}
                </CardDescription>
              </div>
            </div>

            {/* Current Status Pill */}
            <div className="flex items-center gap-2">
              <span className="text-xs text-[#71849A]">{t("table.status", "Current Status")}:</span>
              <span className={`text-xs font-bold px-3 py-1 rounded-full border ${currentStatusConfig.badgeClass}`}>
                {currentStatusLabel}
              </span>
            </div>
          </div>
        </CardHeader>

        <CardContent className="p-4 sm:p-6 space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-12 gap-3 items-end">
            {/* Status Dropdown */}
            <div className="sm:col-span-4">
              <label className="block text-xs font-semibold text-[#172F4D] mb-1.5">
                {t("emer.status_label", "Update Status To")}
              </label>
              <select
                value={selectedStatus}
                onChange={(e) => setSelectedStatus(e.target.value as ComplaintStatus)}
                className="w-full px-3 py-2.5 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] text-xs font-semibold text-[#172F4D] focus:outline-none focus:border-[#172F4D]"
              >
                <option value="NOT_SUBMITTED">1. {t("status.NOT_SUBMITTED", "Not Submitted")}</option>
                <option value="SUBMITTED">2. {t("status.SUBMITTED", "Submitted to Authorities")}</option>
                <option value="UNDER_REVIEW">3. {t("status.UNDER_REVIEW", "Under Review (NCRP / Bank)")}</option>
                <option value="ACTION_TAKEN">4. {t("status.ACTION_TAKEN", "Action Taken / Lien Placed")}</option>
                <option value="RESOLVED">5. {t("status.RESOLVED", "Resolved / Funds Recovered")}</option>
                <option value="REJECTED_CLOSED">6. {t("status.REJECTED_CLOSED", "Rejected / Closed")}</option>
              </select>
            </div>

            {/* Optional Note */}
            <div className="sm:col-span-5">
              <label className="block text-xs font-semibold text-[#172F4D] mb-1.5">
                {t("emer.status_note_label", "Status Change Note (Optional)")}
              </label>
              <input
                type="text"
                value={statusNote}
                onChange={(e) => setStatusNote(e.target.value)}
                placeholder="e.g. Bank nodal officer confirmed lien on beneficiary VPA"
                className="w-full px-3 py-2.5 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] text-xs text-[#172F4D] focus:outline-none focus:border-[#172F4D]"
              />
            </div>

            {/* Save Status Button */}
            <div className="sm:col-span-3">
              <Button
                onClick={handleSaveComplaintStatus}
                disabled={isUpdatingStatus}
                className="w-full bg-[#172F4D] hover:bg-[#263F61] text-white font-bold text-xs py-2.5 rounded-xl flex items-center justify-center gap-1.5 shadow-sm"
              >
                {isUpdatingStatus ? (
                  <RefreshCw className="w-3.5 h-3.5 animate-spin" />
                ) : (
                  <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" />
                )}
                {t("emer.status_save", "Save Status")}
              </Button>
            </div>
          </div>

          {/* Timestamp & Audit History Toggle */}
          <div className="flex items-center justify-between pt-2 border-t border-[#DCE7F0] text-[11px] text-[#71849A]">
            <span>
              Last updated:{" "}
              <strong className="text-[#172F4D]">
                {tracking?.complaint_status_updated_at
                  ? formatDateTime(tracking.complaint_status_updated_at)
                  : "Never updated"}
              </strong>
            </span>

            {tracking?.status_history && tracking.status_history.length > 0 && (
              <button
                type="button"
                onClick={() => setShowStatusHistory(!showStatusHistory)}
                className="text-[#172F4D] hover:underline font-semibold flex items-center gap-1"
              >
                <History className="w-3.5 h-3.5" />
                {showStatusHistory
                  ? "Hide Status History"
                  : `${t("emer.status_history_btn", "View Status History")} (${tracking.status_history.length})`}
              </button>
            )}
          </div>

          {/* Collapsible Status History List */}
          {showStatusHistory && tracking?.status_history && (
            <div className="mt-3 p-3 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] space-y-2">
              <h4 className="text-xs font-bold text-[#172F4D]">Status Audit Trail</h4>
              <div className="space-y-1.5 max-h-48 overflow-y-auto">
                {tracking.status_history.map((hist, idx) => (
                  <div key={idx} className="p-2 rounded-lg bg-white border border-[#DCE7F0] text-xs flex items-start justify-between gap-2">
                    <div>
                      <span className="font-bold text-[#172F4D]">
                        {t(`status.${hist.status}`, STATUS_LABELS[hist.status]?.label || hist.status)}
                      </span>
                      {hist.note && <p className="text-[#71849A] mt-0.5">{hist.note}</p>}
                    </div>
                    <span className="text-[10px] text-[#71849A] shrink-0">
                      {formatDateTime(hist.changed_at)}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </CardContent>
      </Card>

      {/* 6 TABS NAVIGATION */}
      <div className="border-b border-[#DCE7F0]">
        <nav className="flex space-x-2 sm:space-x-4 overflow-x-auto pb-1 scrollbar-none">
          <button
            onClick={() => setActiveTab("checklist")}
            className={`py-2.5 px-4 rounded-xl text-xs sm:text-sm font-bold flex items-center gap-2 whitespace-nowrap transition-colors ${
              activeTab === "checklist"
                ? "bg-[#172F4D] text-white shadow-sm"
                : "bg-white text-[#71849A] hover:text-[#172F4D] hover:bg-[#F1F6FB] border border-[#DCE7F0]"
            }`}
          >
            <CheckSquare className="w-4 h-4" />
            {t("emer.tabs_checklist", "1. Guided Checklist")} ({totalCompleted}/{totalItems})
          </button>

          <button
            onClick={() => setActiveTab("email")}
            className={`py-2.5 px-4 rounded-xl text-xs sm:text-sm font-bold flex items-center gap-2 whitespace-nowrap transition-colors ${
              activeTab === "email"
                ? "bg-[#172F4D] text-white shadow-sm"
                : "bg-white text-[#71849A] hover:text-[#172F4D] hover:bg-[#F1F6FB] border border-[#DCE7F0]"
            }`}
          >
            <Mail className="w-4 h-4" />
            Bank Alert Email {tracking?.bank_email_sent ? "✓" : ""}
          </button>

          <button
            onClick={() => setActiveTab("timeline")}
            className={`py-2.5 px-4 rounded-xl text-xs sm:text-sm font-bold flex items-center gap-2 whitespace-nowrap transition-colors ${
              activeTab === "timeline"
                ? "bg-[#172F4D] text-white shadow-sm"
                : "bg-white text-[#71849A] hover:text-[#172F4D] hover:bg-[#F1F6FB] border border-[#DCE7F0]"
            }`}
          >
            <Clock className="w-4 h-4" />
            {t("emer.tabs_timeline", "2. Action Timeline")} ({tracking?.timeline.length || 0})
          </button>

          <button
            onClick={() => setActiveTab("references")}
            className={`py-2.5 px-4 rounded-xl text-xs sm:text-sm font-bold flex items-center gap-2 whitespace-nowrap transition-colors ${
              activeTab === "references"
                ? "bg-[#172F4D] text-white shadow-sm"
                : "bg-white text-[#71849A] hover:text-[#172F4D] hover:bg-[#F1F6FB] border border-[#DCE7F0]"
            }`}
          >
            <Hash className="w-4 h-4" />
            {t("emer.tabs_references", "3. Reference Numbers")}
          </button>

          <button
            onClick={() => setActiveTab("notes")}
            className={`py-2.5 px-4 rounded-xl text-xs sm:text-sm font-bold flex items-center gap-2 whitespace-nowrap transition-colors ${
              activeTab === "notes"
                ? "bg-[#172F4D] text-white shadow-sm"
                : "bg-white text-[#71849A] hover:text-[#172F4D] hover:bg-[#F1F6FB] border border-[#DCE7F0]"
            }`}
          >
            <FileText className="w-4 h-4" />
            {t("emer.tabs_notes", "4. Follow-up & Notes")} ({tracking?.follow_up_notes.length || 0})
          </button>

          <button
            onClick={() => setActiveTab("documents")}
            className={`py-2.5 px-4 rounded-xl text-xs sm:text-sm font-bold flex items-center gap-2 whitespace-nowrap transition-colors ${
              activeTab === "documents"
                ? "bg-[#172F4D] text-white shadow-sm"
                : "bg-white text-[#71849A] hover:text-[#172F4D] hover:bg-[#F1F6FB] border border-[#DCE7F0]"
            }`}
          >
            <FolderLock className="w-4 h-4" />
            {t("emer.tabs_documents", "5. Legal Package / Documents")}
          </button>

          <button
            onClick={() => setActiveTab("links")}
            className={`py-2.5 px-4 rounded-xl text-xs sm:text-sm font-bold flex items-center gap-2 whitespace-nowrap transition-colors ${
              activeTab === "links"
                ? "bg-[#172F4D] text-white shadow-sm"
                : "bg-white text-[#71849A] hover:text-[#172F4D] hover:bg-[#F1F6FB] border border-[#DCE7F0]"
            }`}
          >
            <ExternalLink className="w-4 h-4" />
            {t("emer.tabs_links", "6. Official Links")}
          </button>
        </nav>
      </div>

      {/* TAB CONTENT AREAS */}
      {isLoading ? (
        <div className="p-12 text-center text-[#71849A] space-y-3">
          <RefreshCw className="w-6 h-6 animate-spin mx-auto text-[#172F4D]" />
          <p className="text-xs">{t("common.loading", "Loading case tracking data...")}</p>
        </div>
      ) : (
        <>
          {/* TAB 1: GUIDED EMERGENCY CHECKLIST */}
          {activeTab === "checklist" && (
            <div className="space-y-6 animate-fadeIn">
              <StageCard
                stageNumber="1"
                title={t("emer.priority1_title", "Priority 1: First 10 Minutes")}
                subtitle={t("emer.priority1_desc", "Immediate containment: Call 1930, alert bank & preserve evidence")}
                completedCount={completed10m}
                totalCount={stage10m.length}
                items={stage10m}
                activeStepId={activeSla?.active_step_id || null}
                onToggle={handleToggle}
                onStepAction={handleChecklistStepAction}
                updatingItemId={updatingItemId}
                t={t}
                formatDateTime={formatDateTime}
              />

              <StageCard
                stageNumber="2"
                title={t("emer.priority2_title", "Priority 2: Within 1 Hour")}
                subtitle={t("emer.priority2_desc", "Formal cybercrime.gov.in portal filing & bank email dispatch")}
                completedCount={completed1h}
                totalCount={stage1h.length}
                items={stage1h}
                activeStepId={activeSla?.active_step_id || null}
                onToggle={handleToggle}
                onStepAction={handleChecklistStepAction}
                updatingItemId={updatingItemId}
                t={t}
                formatDateTime={formatDateTime}
              />

              <StageCard
                stageNumber="3"
                title={t("emer.priority3_title", "Priority 3: Within 24 Hours")}
                subtitle={t("emer.priority3_desc", "Follow-up, document archival & status monitoring")}
                completedCount={completed24h}
                totalCount={stage24h.length}
                items={stage24h}
                activeStepId={activeSla?.active_step_id || null}
                onToggle={handleToggle}
                onStepAction={handleChecklistStepAction}
                updatingItemId={updatingItemId}
                t={t}
                formatDateTime={formatDateTime}
              />
            </div>
          )}

          {/* TAB: BANK ALERT EMAIL DRAFT */}
          {activeTab === "email" && (
            <Card className="border-[#DCE7F0] shadow-sm bg-white overflow-hidden animate-fadeIn">
              <CardHeader className="bg-[#F1F6FB]/80 border-b border-[#DCE7F0] p-4 sm:p-5">
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                  <div className="flex items-center gap-2.5">
                    <div className="w-9 h-9 rounded-xl bg-[#172F4D] text-white flex items-center justify-center">
                      <Mail className="w-4 h-4" />
                    </div>
                    <div>
                      <CardTitle className="text-sm sm:text-base font-bold text-[#172F4D]">
                        Drafted Bank Fraud Alert & Lien Request Email
                      </CardTitle>
                      <CardDescription className="text-xs text-[#71849A]">
                        Pre-filled with all extracted transaction details ({bankEmailDraft?.victim_bank || "Issuing Bank"}) for immediate bank nodal escalation.
                      </CardDescription>
                    </div>
                  </div>

                  {bankEmailDraft?.email_sent_confirmed ? (
                    <Badge className="bg-emerald-100 text-emerald-800 border-emerald-200 text-xs font-bold px-3 py-1">
                      Sent at {formatDateTime(bankEmailDraft.email_sent_at)}
                    </Badge>
                  ) : (
                    <Badge className="bg-amber-100 text-amber-800 border-amber-200 text-xs font-bold px-3 py-1">
                      Draft Ready to Send
                    </Badge>
                  )}
                </div>
              </CardHeader>

              <CardContent className="p-4 sm:p-6 space-y-5">
                {/* Transaction Fields Coverage Checklist */}
                {bankEmailDraft && (
                  <div className="p-3.5 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] space-y-2">
                    <span className="text-[11px] font-bold uppercase tracking-wider text-[#172F4D] block">
                      Transaction Parameters Included ({bankEmailDraft.included_fields.length})
                    </span>
                    <div className="flex flex-wrap gap-1.5">
                      {bankEmailDraft.included_fields.map((field) => (
                        <span
                          key={field}
                          className="text-[11px] font-semibold px-2.5 py-0.5 rounded-full bg-emerald-50 text-emerald-800 border border-emerald-200"
                        >
                          ✓ {field}
                        </span>
                      ))}
                      {bankEmailDraft.missing_fields.map((field) => (
                        <span
                          key={field}
                          className="text-[11px] font-semibold px-2.5 py-0.5 rounded-full bg-amber-50 text-amber-800 border border-amber-200"
                        >
                          Pending: {field}
                        </span>
                      ))}
                    </div>
                  </div>
                )}

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <div>
                    <label className="block text-xs font-bold text-[#172F4D] mb-1">
                      To (Bank Nodal / Fraud Desk Email)
                    </label>
                    <input
                      type="email"
                      value={emailTo}
                      onChange={(e) => setEmailTo(e.target.value)}
                      className="w-full px-3.5 py-2.5 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] text-xs font-mono text-[#172F4D] focus:outline-none focus:border-[#172F4D]"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-bold text-[#172F4D] mb-1">
                      CC (Beneficiary Bank Escalation)
                    </label>
                    <input
                      type="text"
                      readOnly
                      value={bankEmailDraft?.cc_emails?.join(", ") || "None"}
                      className="w-full px-3.5 py-2.5 rounded-xl bg-slate-50 border border-[#DCE7F0] text-xs font-mono text-[#71849A]"
                    />
                  </div>
                </div>

                <div>
                  <label className="block text-xs font-bold text-[#172F4D] mb-1">
                    Email Subject
                  </label>
                  <input
                    type="text"
                    value={emailSubject}
                    onChange={(e) => setEmailSubject(e.target.value)}
                    className="w-full px-3.5 py-2.5 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] text-xs font-semibold text-[#172F4D] focus:outline-none focus:border-[#172F4D]"
                  />
                </div>

                <div>
                  <label className="block text-xs font-bold text-[#172F4D] mb-1">
                    Email Body (Full Transaction Details)
                  </label>
                  <textarea
                    rows={14}
                    value={emailBody}
                    onChange={(e) => setEmailBody(e.target.value)}
                    className="w-full px-4 py-3 rounded-xl bg-[#FAFDFE] border border-[#DCE7F0] text-xs font-mono text-[#172F4D] leading-relaxed focus:outline-none focus:border-[#172F4D]"
                  />
                </div>

                <div className="flex flex-wrap items-center justify-between gap-3 pt-2 border-t border-[#DCE7F0]">
                  <div className="flex flex-wrap items-center gap-2">
                    <a
                      href={bankEmailDraft?.mailto_url || `mailto:${emailTo}?subject=${encodeURIComponent(emailSubject)}&body=${encodeURIComponent(emailBody)}`}
                      className="inline-flex"
                    >
                      <Button
                        type="button"
                        className="bg-[#172F4D] hover:bg-[#263F61] text-white font-bold text-xs px-4 py-2.5 rounded-xl flex items-center gap-2 shadow-sm"
                      >
                        <ExternalLink className="w-4 h-4" />
                        Open in Email App (mailto)
                      </Button>
                    </a>

                    <Button
                      type="button"
                      variant="outline"
                      onClick={() => {
                        navigator.clipboard.writeText(`To: ${emailTo}\nSubject: ${emailSubject}\n\n${emailBody}`);
                        setCopiedEmail(true);
                        setTimeout(() => setCopiedEmail(false), 2500);
                        showToast("success", "Bank alert email copied to clipboard.");
                      }}
                      className="text-xs border-[#DCE7F0] text-[#172F4D] hover:bg-[#F1F6FB] flex items-center gap-1.5"
                    >
                      {copiedEmail ? <Check className="w-4 h-4 text-emerald-600" /> : <Copy className="w-4 h-4" />}
                      {copiedEmail ? "Copied!" : "Copy Full Email"}
                    </Button>
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    {bankEmailDraft?.smtp_configured && (
                      <Button
                        type="button"
                        disabled={isSendingEmail}
                        onClick={() => handleConfirmOrSendBankEmail(true)}
                        className="bg-emerald-600 hover:bg-emerald-700 text-white font-bold text-xs px-4 py-2.5 rounded-xl flex items-center gap-2 shadow-sm"
                      >
                        {isSendingEmail ? <RefreshCw className="w-4 h-4 animate-spin" /> : <Send className="w-4 h-4" />}
                        Send Directly via SMTP
                      </Button>
                    )}

                    <Button
                      type="button"
                      disabled={isSendingEmail}
                      onClick={() => handleConfirmOrSendBankEmail(false)}
                      className="bg-emerald-700 hover:bg-emerald-800 text-white font-bold text-xs px-4 py-2.5 rounded-xl flex items-center gap-2 shadow-sm"
                    >
                      {isSendingEmail ? <RefreshCw className="w-4 h-4 animate-spin" /> : <CheckCircle2 className="w-4 h-4" />}
                      Confirm Email Sent & Record Time
                    </Button>
                  </div>
                </div>
              </CardContent>
            </Card>
          )}

          {/* TAB 2: ACTION TIMELINE */}
          {activeTab === "timeline" && (
            <Card className="border-[#DCE7F0] shadow-sm bg-white overflow-hidden animate-fadeIn">
              <CardHeader className="bg-[#F1F6FB]/80 border-b border-[#DCE7F0] p-4 sm:p-5">
                <CardTitle className="text-sm sm:text-base font-bold text-[#172F4D] flex items-center gap-2">
                  <Clock className="w-4 h-4 text-[#172F4D]" />
                  {t("emer.tabs_timeline", "Chronological Action Timeline")}
                </CardTitle>
                <CardDescription className="text-xs text-[#71849A]">
                  Real events automatically logged with timestamps as actions and submissions occur.
                </CardDescription>
              </CardHeader>
              <CardContent className="p-4 sm:p-6">
                {(!tracking?.timeline || tracking.timeline.length === 0) ? (
                  <p className="text-xs text-[#71849A] text-center py-8">No timeline events recorded yet.</p>
                ) : (
                  <div className="relative border-l-2 border-[#DCE7F0] ml-3 sm:ml-4 space-y-6 py-2">
                    {tracking.timeline.map((ev) => {
                      const isEmerald = ev.badge_variant === "emerald";
                      const isCrimson = ev.badge_variant === "crimson";
                      return (
                        <div key={ev.id} className="relative pl-6 sm:pl-8">
                          <div
                            className={`absolute -left-[9px] top-1 w-4 h-4 rounded-full border-2 bg-white ${
                              isEmerald
                                ? "border-emerald-600 bg-emerald-50"
                                : isCrimson
                                ? "border-red-600 bg-red-50"
                                : "border-[#172F4D] bg-[#E1F1FB]"
                            }`}
                          />
                          <div className="p-3.5 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] space-y-1">
                            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-1">
                              <h4 className="text-xs sm:text-sm font-bold text-[#172F4D]">
                                {ev.title}
                              </h4>
                              <span className="text-[10px] text-[#71849A] shrink-0 font-medium">
                                {formatDateTime(ev.timestamp)}
                              </span>
                            </div>
                            <p className="text-xs text-[#477DA8] leading-relaxed">
                              {ev.description}
                            </p>
                            {ev.reference_id && (
                              <span className="inline-block text-[10px] font-mono text-[#172F4D] bg-white px-2 py-0.5 rounded border border-[#DCE7F0] mt-1">
                                Ref: {ev.reference_id}
                              </span>
                            )}
                          </div>
                        </div>
                      );
                    })}
                  </div>
                )}
              </CardContent>
            </Card>
          )}

          {/* TAB 3: REFERENCE NUMBERS */}
          {activeTab === "references" && (
            <Card className="border-[#DCE7F0] shadow-sm bg-white overflow-hidden animate-fadeIn">
              <CardHeader className="bg-[#F1F6FB]/80 border-b border-[#DCE7F0] p-4 sm:p-5">
                <CardTitle className="text-sm sm:text-base font-bold text-[#172F4D] flex items-center gap-2">
                  <Hash className="w-4 h-4 text-[#172F4D]" />
                  {t("emer.ref_title", "Official Reference & Token Numbers")}
                </CardTitle>
                <CardDescription className="text-xs text-[#71849A]">
                  {t(
                    "emer.ref_desc",
                    "Store official reference numbers. Once entered, GoldenHour automatically updates your case status and verifies checklist steps."
                  )}
                </CardDescription>
              </CardHeader>
              <CardContent className="p-4 sm:p-6 space-y-6">
                <div className="p-4 rounded-xl bg-[#E1F1FB] border border-[#BCE1F8] text-xs text-[#172F4D] flex items-start gap-3">
                  <ShieldCheck className="w-5 h-5 text-[#172F4D] shrink-0 mt-0.5" />
                  <div>
                    <strong className="block font-bold">Automatic Checklist Verification</strong>
                    <p className="text-[#477DA8] mt-0.5">
                      Saving your reference numbers automatically checks off formal filing steps in your emergency checklist.
                    </p>
                  </div>
                </div>

                <form onSubmit={handleSaveReferences} className="space-y-4">
                  {/* NCRP Token */}
                  <div className="p-4 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] space-y-3">
                    <label className="block text-xs font-bold text-[#172F4D] uppercase tracking-wider">
                      {t("emer.ref_ncrp", "1930 NCRP Cyber Crime Acknowledgement Number")}
                    </label>
                    <input
                      type="text"
                      value={ncrpToken}
                      onChange={(e) => setNcrpToken(e.target.value)}
                      placeholder={t("emer.ref_ncrp_placeholder", "e.g. 2026/089123/NCRP or 1930-TKN-88341")}
                      className="w-full px-3.5 py-2.5 rounded-xl bg-white border border-[#DCE7F0] text-sm text-[#172F4D] font-mono focus:outline-none focus:border-[#172F4D]"
                    />
                    <label className="flex items-center gap-2 text-xs text-[#172F4D] cursor-pointer">
                      <input
                        type="checkbox"
                        checked={ncrpSubmitted}
                        onChange={(e) => setNcrpSubmitted(e.target.checked)}
                        className="rounded border-[#DCE7F0] text-[#172F4D] focus:ring-0"
                      />
                      <span>{t("emer.ref_confirm_ncrp", "Confirmed submitted on National Cyber Crime Reporting Portal (cybercrime.gov.in)")}</span>
                    </label>
                  </div>

                  {/* Bank SR Number */}
                  <div className="p-4 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] space-y-3">
                    <label className="block text-xs font-bold text-[#172F4D] uppercase tracking-wider">
                      {t("emer.ref_bank_sr", "Bank Dispute Service Request (SR) / Reference")}
                    </label>
                    <input
                      type="text"
                      value={bankSr}
                      onChange={(e) => setBankSr(e.target.value)}
                      placeholder={t("emer.ref_bank_placeholder", "e.g. AXIS-SR-992144 or HDFC-CC-77812")}
                      className="w-full px-3.5 py-2.5 rounded-xl bg-white border border-[#DCE7F0] text-sm text-[#172F4D] font-mono focus:outline-none focus:border-[#172F4D]"
                    />
                    <label className="flex items-center gap-2 text-xs text-[#172F4D] cursor-pointer">
                      <input
                        type="checkbox"
                        checked={bankSubmitted}
                        onChange={(e) => setBankSubmitted(e.target.checked)}
                        className="rounded border-[#DCE7F0] text-[#172F4D] focus:ring-0"
                      />
                      <span>{t("emer.ref_confirm_bank", "Confirmed registered with Bank Nodal Officer / Fraud Desk")}</span>
                    </label>
                  </div>

                  {/* Police Station Ref */}
                  <div className="p-4 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] space-y-3">
                    <label className="block text-xs font-bold text-[#172F4D] uppercase tracking-wider">
                      {t("emer.ref_police", "Local Cyber Police Station Reference / GD Entry (Optional)")}
                    </label>
                    <input
                      type="text"
                      value={policeRef}
                      onChange={(e) => setPoliceRef(e.target.value)}
                      placeholder={t("emer.ref_police_placeholder", "e.g. Cyber PS East Zone / DD No. 42A")}
                      className="w-full px-3.5 py-2.5 rounded-xl bg-white border border-[#DCE7F0] text-sm text-[#172F4D] font-mono focus:outline-none focus:border-[#172F4D]"
                    />
                  </div>

                  <Button
                    type="submit"
                    disabled={isSavingRefs}
                    className="bg-[#172F4D] hover:bg-[#263F61] text-white font-bold text-xs px-6 py-2.5 rounded-xl flex items-center gap-2 shadow-sm"
                  >
                    {isSavingRefs ? <RefreshCw className="w-4 h-4 animate-spin" /> : <CheckCircle2 className="w-4 h-4 text-emerald-400" />}
                    {t("emer.ref_save", "Save Reference Numbers")}
                  </Button>
                </form>
              </CardContent>
            </Card>
          )}

          {/* TAB 4: FOLLOW-UP & NOTES */}
          {activeTab === "notes" && (
            <div className="space-y-6 animate-fadeIn">
              {/* Add Note Form */}
              <Card className="border-[#DCE7F0] shadow-sm bg-white overflow-hidden">
                <CardHeader className="bg-[#F1F6FB]/80 border-b border-[#DCE7F0] p-4 sm:p-5">
                  <CardTitle className="text-sm sm:text-base font-bold text-[#172F4D] flex items-center gap-2">
                    <Edit3 className="w-4 h-4 text-[#172F4D]" />
                    {t("emer.notes_title", "Follow-up Communication Notes")}
                  </CardTitle>
                  <CardDescription className="text-xs text-[#71849A]">
                    {t("emer.notes_desc", "Keep an audit trail of every conversation with bank officers, 1930 helpline operators, or cyber police.")}
                  </CardDescription>
                </CardHeader>
                <CardContent className="p-4 sm:p-6 space-y-4">
                  <form onSubmit={handleAddNote} className="space-y-3">
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                      <div>
                        <label className="block text-xs font-semibold text-[#172F4D] mb-1">
                          {t("emer.notes_category", "Communication Category")}
                        </label>
                        <select
                          value={noteCategory}
                          onChange={(e) => setNoteCategory(e.target.value)}
                          className="w-full px-3 py-2 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] text-xs font-semibold text-[#172F4D] focus:outline-none focus:border-[#172F4D]"
                        >
                          <option value="Bank Communication">Bank Nodal Officer / Branch</option>
                          <option value="1930 Cyber Helpline">1930 Cyber Helpline Operator</option>
                          <option value="Police Interaction">Cyber Crime Police Station</option>
                          <option value="General Investigation">General Citizen Log</option>
                        </select>
                      </div>

                      <div>
                        <label className="block text-xs font-semibold text-[#172F4D] mb-1">
                          {t("emer.notes_follow_up", "Next Follow-up Date (Optional)")}
                        </label>
                        <input
                          type="date"
                          value={noteFollowUpDate}
                          onChange={(e) => setNoteFollowUpDate(e.target.value)}
                          className="w-full px-3 py-2 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] text-xs text-[#172F4D] focus:outline-none focus:border-[#172F4D]"
                        />
                      </div>
                    </div>

                    <div>
                      <label className="block text-xs font-semibold text-[#172F4D] mb-1">
                        {t("emer.notes_content", "Note Details")}
                      </label>
                      <textarea
                        rows={3}
                        required
                        value={noteText}
                        onChange={(e) => setNoteText(e.target.value)}
                        placeholder="e.g. Spoke to dispute manager. They confirmed the freeze request is initiated under RBI 3-day limited liability rule."
                        className="w-full px-3.5 py-2.5 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] text-xs text-[#172F4D] focus:outline-none focus:border-[#172F4D]"
                      />
                    </div>

                    <Button
                      type="submit"
                      disabled={isSavingNote || !noteText.trim()}
                      className="bg-[#172F4D] hover:bg-[#263F61] text-white font-bold text-xs px-5 py-2 rounded-xl flex items-center gap-1.5 shadow-sm"
                    >
                      {isSavingNote ? <RefreshCw className="w-3.5 h-3.5 animate-spin" /> : <Send className="w-3.5 h-3.5" />}
                      {t("emer.notes_save", "Save Follow-up Note")}
                    </Button>
                  </form>
                </CardContent>
              </Card>

              {/* Saved Notes List */}
              <div className="space-y-3">
                <h3 className="text-xs font-bold text-[#172F4D] uppercase tracking-wider">
                  Saved Communication History ({tracking?.follow_up_notes.length || 0})
                </h3>

                {(!tracking?.follow_up_notes || tracking.follow_up_notes.length === 0) ? (
                  <p className="text-xs text-[#71849A] text-center py-6 bg-white rounded-xl border border-[#DCE7F0]">
                    {t("emer.notes_empty", "No follow-up notes recorded yet.")}
                  </p>
                ) : (
                  tracking.follow_up_notes.map((note) => (
                    <Card key={note.id} className="border-[#DCE7F0] shadow-sm bg-white">
                      <CardContent className="p-4 space-y-2">
                        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-1 text-[11px] text-[#71849A] border-b border-[#DCE7F0] pb-2">
                          <div className="flex items-center gap-2">
                            <span className="font-bold text-[#172F4D] px-2 py-0.5 rounded bg-[#E1F1FB] border border-[#BCE1F8]">
                              {note.category}
                            </span>
                            <span>By: {note.author}</span>
                          </div>
                          <div className="flex items-center gap-2">
                            <span>{formatDateTime(note.created_at)}</span>
                            {note.follow_up_date && (
                              <span className="text-amber-700 bg-amber-50 px-2 py-0.5 rounded border border-amber-200 font-semibold">
                                Follow-up: {note.follow_up_date}
                              </span>
                            )}
                          </div>
                        </div>

                        {editingNoteId === note.id ? (
                          <div className="space-y-2 pt-1">
                            <textarea
                              rows={2}
                              value={editingNoteText}
                              onChange={(e) => setEditingNoteText(e.target.value)}
                              className="w-full px-3 py-2 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] text-xs text-[#172F4D]"
                            />
                            <div className="flex items-center gap-2">
                              <Button
                                size="sm"
                                onClick={() => handleEditNoteSave(note.id)}
                                className="bg-[#172F4D] text-white text-xs py-1 px-3"
                              >
                                {t("common.save", "Save Changes")}
                              </Button>
                              <Button
                                size="sm"
                                variant="outline"
                                onClick={() => setEditingNoteId(null)}
                                className="text-xs py-1 px-3"
                              >
                                {t("common.cancel", "Cancel")}
                              </Button>
                            </div>
                          </div>
                        ) : (
                          <div className="flex items-start justify-between gap-3 pt-1">
                            <p className="text-xs text-[#172F4D] leading-relaxed whitespace-pre-wrap">
                              {note.note_text}
                            </p>
                            <div className="flex items-center gap-1 shrink-0">
                              <button
                                onClick={() => {
                                  setEditingNoteId(note.id);
                                  setEditingNoteText(note.note_text);
                                }}
                                className="p-1 text-[#71849A] hover:text-[#172F4D] rounded"
                                title="Edit Note"
                              >
                                <Edit3 className="w-3.5 h-3.5" />
                              </button>
                              <button
                                onClick={() => handleDeleteNote(note.id)}
                                className="p-1 text-red-500 hover:text-red-700 rounded"
                                title="Delete Note"
                              >
                                <Trash2 className="w-3.5 h-3.5" />
                              </button>
                            </div>
                          </div>
                        )}
                      </CardContent>
                    </Card>
                  ))
                )}
              </div>
            </div>
          )}

          {/* TAB 5: DOCUMENTS READY */}
          {activeTab === "documents" && (
            <div className="space-y-6 animate-fadeIn">
              <Card className="border-[#DCE7F0] shadow-sm bg-white overflow-hidden">
                <CardHeader className="bg-[#E1F1FB]/70 border-b border-[#DCE7F0] p-4 sm:p-5">
                  <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                    <div className="flex items-center gap-3">
                      <div className="w-10 h-10 rounded-2xl bg-[#172F4D] text-white flex items-center justify-center">
                        <Sparkles className="w-5 h-5 text-sky-300" />
                      </div>
                      <div>
                        <CardTitle className="text-sm sm:text-base font-bold text-[#172F4D]">
                          {t("emer.docs_title", "Official Complaint Documents Ready")}
                        </CardTitle>
                        <CardDescription className="text-xs text-[#71849A]">
                          {t("emer.docs_desc", "Pre-filled, legally structured complaint letters ready for download or copying.")}
                        </CardDescription>
                      </div>
                    </div>

                    <Button
                      onClick={handleGenerateLegalPackage}
                      disabled={isGeneratingDocs}
                      className="bg-[#172F4D] hover:bg-[#263F61] text-white font-bold text-xs px-5 py-2.5 rounded-xl flex items-center justify-center gap-2 shadow-sm shrink-0"
                    >
                      {isGeneratingDocs ? (
                        <>
                          <RefreshCw className="w-4 h-4 animate-spin" />
                          Generating...
                        </>
                      ) : (
                        <>
                          <FolderLock className="w-4 h-4" />
                          Generate / Refresh Documents
                        </>
                      )}
                    </Button>
                  </div>
                </CardHeader>
              </Card>

              {/* 5 Documents Grid */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {(tracking?.ready_documents || []).map((doc) => {
                  const bundleDoc = complaintBundle?.documents?.[doc.doc_type];
                  const previewTitle = bundleDoc?.title || doc.title;
                  const previewBody =
                    bundleDoc?.content ||
                    `${doc.title}\n\n${doc.description}\n\nClick "Generate / Refresh Documents" or open Complaint Studio to view and edit the full generated draft.`;
                  return (
                    <Card key={doc.doc_type} className="border-[#DCE7F0] shadow-sm bg-white flex flex-col justify-between">
                      <CardHeader className="p-4 border-b border-[#DCE7F0] bg-[#F1F6FB]/50">
                        <div className="flex items-start justify-between gap-2">
                          <CardTitle className="text-xs sm:text-sm font-bold text-[#172F4D]">
                            {previewTitle}
                          </CardTitle>
                          <Badge className="bg-emerald-100 text-emerald-800 border-emerald-200 text-[10px] font-semibold shrink-0">
                            {doc.status || "Ready"}
                          </Badge>
                        </div>
                        <CardDescription className="text-xs text-[#71849A] mt-1">
                          {doc.description}
                        </CardDescription>
                        <p className="text-[10px] font-mono text-[#71849A] mt-1">
                          Generated: {doc.generated_at ? formatDateTime(doc.generated_at) : "Ready"}
                        </p>
                      </CardHeader>
                      <CardContent className="p-4 pt-3 flex items-center justify-between gap-2 flex-wrap">
                        <div className="flex items-center gap-2">
                          <Button
                            size="sm"
                            variant="outline"
                            onClick={() => handlePreviewDoc(doc.doc_type, previewTitle, previewBody)}
                            className="text-xs border-[#DCE7F0] text-[#172F4D] hover:bg-[#F1F6FB] flex items-center gap-1.5"
                          >
                            <Eye className="w-3.5 h-3.5" />
                            {t("emer.doc_preview", "Preview")}
                          </Button>
                          <Link href={doc.view_url}>
                            <Button
                              size="sm"
                              variant="ghost"
                              className="text-xs text-[#172F4D] hover:bg-[#E1F1FB]"
                            >
                              <Edit3 className="w-3.5 h-3.5 mr-1" />
                              Edit
                            </Button>
                          </Link>
                        </div>
                        <a
                          href={getComplaintPdfDownloadUrl(selectedCaseId || cases[0]?.id || "case_101", doc.doc_type, language, token)}
                          target="_blank"
                          rel="noreferrer"
                          download
                          className="inline-flex"
                        >
                          <Button
                            size="sm"
                            className="bg-[#172F4D] text-white hover:bg-[#263F61] text-xs flex items-center gap-1.5 shadow-sm min-w-[115px] justify-center cursor-pointer"
                          >
                            <Download className="w-3.5 h-3.5" />
                            <span>{t("emer.doc_download", "Download PDF")}</span>
                          </Button>
                        </a>
                      </CardContent>
                    </Card>
                  );
                })}
              </div>
            </div>
          )}

          {/* TAB 6: OFFICIAL LINKS */}
          {activeTab === "links" && (
            <Card className="border-[#DCE7F0] shadow-sm bg-white overflow-hidden animate-fadeIn">
              <CardHeader className="bg-[#F1F6FB]/80 border-b border-[#DCE7F0] p-4 sm:p-5">
                <CardTitle className="text-sm sm:text-base font-bold text-[#172F4D] flex items-center gap-2">
                  <ExternalLink className="w-4 h-4 text-[#172F4D]" />
                  {t("emer.links_title", "Official Government & Banking Portals")}
                </CardTitle>
                <CardDescription className="text-xs text-[#71849A]">
                  {t("emer.links_desc", "Direct links to verified reporting portals and regulatory bodies.")}
                </CardDescription>
              </CardHeader>
              <CardContent className="p-4 sm:p-6 space-y-4">
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  {(officialLinks.length > 0 ? officialLinks : [
                    {
                      name: "National Cyber Crime Reporting Portal (NCRP)",
                      url: "https://cybercrime.gov.in",
                      category: "GOVERNMENT",
                      description: "Official Ministry of Home Affairs citizen portal for reporting financial cyber fraud.",
                      verified: true,
                      helpline_number: "1930",
                      badge_text: "Official Government Portal"
                    },
                    {
                      name: "RBI Sachet Portal",
                      url: "https://sachet.rbi.org.in",
                      category: "REGULATOR",
                      description: "Reserve Bank of India portal for tracking unauthorized financial entities and deposit scams.",
                      verified: true,
                      helpline_number: "14440",
                      badge_text: "Reserve Bank of India"
                    },
                    {
                      name: "State Bank of India (SBI) Fraud Desk",
                      url: "https://bank.sbi",
                      category: "BANK",
                      description: "SBI 24x7 customer helpline for blocking UPI, net banking, and cards.",
                      verified: true,
                      helpline_number: "1800111109",
                      badge_text: "Verified Bank Desk"
                    },
                    {
                      name: "HDFC Bank Fraud Incident Desk",
                      url: "https://www.hdfcbank.com",
                      category: "BANK",
                      description: "HDFC Bank emergency fraud reporting and stop-payment contact.",
                      verified: true,
                      helpline_number: "18002583838",
                      badge_text: "Verified Bank Desk"
                    }
                  ]).map((link, idx) => (
                    <div key={idx} className="p-4 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] flex flex-col justify-between space-y-3">
                      <div>
                        <div className="flex items-center justify-between gap-2">
                          <span className="text-xs font-bold text-[#172F4D]">{link.name}</span>
                          <span className="text-[10px] font-bold px-2 py-0.5 rounded bg-emerald-100 text-emerald-800 border border-emerald-200">
                            {link.badge_text}
                          </span>
                        </div>
                        <p className="text-xs text-[#71849A] mt-1.5 leading-relaxed">
                          {link.description}
                        </p>
                        {link.helpline_number && (
                          <div className="mt-2 flex items-center gap-1.5 text-xs font-bold text-red-600">
                            <PhoneCall className="w-3.5 h-3.5" />
                            Helpline: {link.helpline_number}
                          </div>
                        )}
                      </div>

                      <a
                        href={link.url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="inline-flex items-center justify-center gap-1.5 bg-white hover:bg-[#E1F1FB] text-[#172F4D] border border-[#DCE7F0] font-semibold text-xs py-2 px-3 rounded-xl transition-colors shadow-2xs"
                      >
                        {t("emer.links_open", "Open Portal")}
                        <ExternalLink className="w-3.5 h-3.5" />
                      </a>
                    </div>
                  ))}
                </div>
              </CardContent>
            </Card>
          )}
        </>
      )}

      {/* DOCUMENT PREVIEW MODAL */}
      {previewDoc && (
        <div className="fixed inset-0 z-50 bg-black/50 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-2xl w-full border border-[#DCE7F0] shadow-xl overflow-hidden flex flex-col max-h-[85vh]">
            <div className="p-4 sm:p-5 border-b border-[#DCE7F0] bg-[#F1F6FB] flex items-center justify-between">
              <h3 className="text-sm sm:text-base font-bold text-[#172F4D]">
                {previewDoc.title}
              </h3>
              <button
                onClick={() => setPreviewDoc(null)}
                className="text-slate-400 hover:text-slate-700 p-1"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="p-4 sm:p-6 overflow-y-auto font-mono text-xs text-[#172F4D] whitespace-pre-wrap leading-relaxed bg-[#FAFDFE]">
              {previewDoc.content}
            </div>

            <div className="p-4 border-t border-[#DCE7F0] bg-white flex items-center justify-between gap-3">
              <Button
                variant="outline"
                size="sm"
                onClick={() => {
                  navigator.clipboard.writeText(previewDoc.content);
                  setCopiedDoc(true);
                  setTimeout(() => setCopiedDoc(false), 2000);
                }}
                className="text-xs flex items-center gap-1.5"
              >
                {copiedDoc ? <Check className="w-4 h-4 text-emerald-600" /> : <Copy className="w-4 h-4" />}
                {copiedDoc ? t("common.copied", "Copied to Clipboard!") : t("common.copy", "Copy Text")}
              </Button>

              <div className="flex items-center gap-2">
                <a
                  href={getComplaintPdfDownloadUrl(selectedCaseId || cases[0]?.id || "case_101", previewDoc?.type || "BANK_FRAUD_COMPLAINT", language, token)}
                  target="_blank"
                  rel="noreferrer"
                  download
                  className="inline-flex"
                >
                  <Button
                    size="sm"
                    className="bg-[#172F4D] text-white hover:bg-[#263F61] text-xs flex items-center gap-1.5 cursor-pointer"
                  >
                    <Download className="w-4 h-4" />
                    <span>Download Official PDF</span>
                  </Button>
                </a>
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => setPreviewDoc(null)}
                  className="text-xs"
                >
                  {t("common.close", "Close")}
                </Button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

// Stage Card Component with Guided Order, Lock States, Direct Actions, and Timestamps
function StageCard({
  stageNumber,
  title,
  subtitle,
  completedCount,
  totalCount,
  items,
  activeStepId,
  onToggle,
  onStepAction,
  updatingItemId,
  t,
  formatDateTime
}: {
  stageNumber: string;
  title: string;
  subtitle: string;
  completedCount: number;
  totalCount: number;
  items: EmergencyChecklistItem[];
  activeStepId: string | null;
  onToggle: (itemId: string, currentState: boolean) => void;
  onStepAction: (item: EmergencyChecklistItem) => void;
  updatingItemId: string | null;
  t: (key: string, defaultText?: string) => string;
  formatDateTime: (dateString: string | null | undefined) => string;
}) {
  const isAllDone = totalCount > 0 && completedCount === totalCount;

  const formatDuration = (secs?: number | null) => {
    if (secs === undefined || secs === null) return null;
    if (secs < 60) return `${secs}s`;
    const m = Math.floor(secs / 60);
    const s = secs % 60;
    return `${m}m ${s}s`;
  };

  return (
    <Card className="border-[#DCE7F0] shadow-sm bg-white overflow-hidden">
      <CardHeader className="bg-[#F1F6FB]/80 border-b border-[#DCE7F0] p-4 sm:p-5">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-8 h-8 rounded-xl bg-[#172F4D] text-white flex items-center justify-center font-bold text-sm">
              {stageNumber}
            </div>
            <div>
              <CardTitle className="text-sm sm:text-base font-bold text-[#172F4D]">
                {title}
              </CardTitle>
              <CardDescription className="text-xs text-[#71849A]">
                {subtitle}
              </CardDescription>
            </div>
          </div>

          {/* Completed Count Badge */}
          <Badge
            className={`text-xs font-bold px-2.5 py-1 ${
              isAllDone
                ? "bg-emerald-100 text-emerald-800 border-emerald-200"
                : "bg-white text-[#172F4D] border-[#DCE7F0]"
            }`}
          >
            {completedCount}/{totalCount} {t("common.completed", "completed")}
          </Badge>
        </div>
      </CardHeader>

      <CardContent className="p-4 sm:p-5 space-y-3">
        {items.map((item) => {
          const isBusy = updatingItemId === item.id;
          const isAuto = item.completion_source === "AUTOMATIC";
          const isLocked = Boolean(item.is_locked && !item.is_completed);
          const isActive = !item.is_completed && (item.id === activeStepId || !isLocked);
          const durationText = formatDuration(item.elapsed_seconds);

          return (
            <div
              key={item.id}
              onClick={() => {
                if (isBusy) return;
                onToggle(item.id, item.is_completed);
              }}
              className={`p-3.5 sm:p-4 rounded-xl border transition-all flex items-start gap-3.5 select-none ${
                item.is_completed
                  ? "bg-emerald-50/50 border-emerald-200 text-[#172F4D] cursor-pointer"
                  : isLocked
                  ? "bg-slate-50/70 border-slate-200 text-slate-500 opacity-80 cursor-not-allowed"
                  : isActive
                  ? "bg-[#E1F1FB]/40 border-[#172F4D] ring-1 ring-[#172F4D]/30 text-[#172F4D] cursor-pointer shadow-xs"
                  : "bg-white border-[#DCE7F0] hover:border-[#172F4D] text-[#172F4D] cursor-pointer"
              }`}
            >
              {/* Step Order / Checkbox Icon */}
              <div className="mt-0.5 shrink-0 flex flex-col items-center gap-1">
                {isBusy ? (
                  <RefreshCw className="w-5 h-5 text-[#172F4D] animate-spin" />
                ) : item.is_completed ? (
                  <CheckSquare className="w-5 h-5 text-emerald-600" />
                ) : isLocked ? (
                  <Lock className="w-5 h-5 text-slate-400" />
                ) : (
                  <Square className="w-5 h-5 text-[#172F4D]" />
                )}
              </div>

              {/* Title, Badges, Timestamps & Direct Action Button */}
              <div className="flex-1 min-w-0">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-[10px] font-extrabold uppercase tracking-wider px-2 py-0.5 rounded bg-[#172F4D] text-white">
                    Step {item.step_order}
                  </span>

                  <h4
                    className={`text-xs sm:text-sm font-semibold transition-all ${
                      item.is_completed ? "text-emerald-900 line-through opacity-85" : isLocked ? "text-slate-600" : "text-[#172F4D]"
                    }`}
                  >
                    {item.title}
                  </h4>

                  {isActive && (
                    <span className="text-[10px] font-bold uppercase tracking-wider px-2 py-0.5 rounded-full bg-amber-100 text-amber-900 border border-amber-300">
                      Current Next Step
                    </span>
                  )}

                  {isLocked && (
                    <span className="text-[10px] font-semibold px-2 py-0.5 rounded-full bg-slate-200/80 text-slate-600">
                      Complete Step {Math.max(1, item.step_order - 1)} first
                    </span>
                  )}

                  {item.is_overdue && !item.is_completed && (
                    <span className="text-[10px] font-bold uppercase tracking-wider px-2 py-0.5 rounded-full bg-red-600 text-white">
                      Overdue (&gt;30m)
                    </span>
                  )}

                  {/* Verification Source Indicator Badge */}
                  {item.is_completed ? (
                    <span
                      className={`text-[10px] font-bold uppercase tracking-wider px-2 py-0.5 rounded-full border ${
                        isAuto
                          ? "bg-sky-100 text-sky-800 border-sky-200"
                          : "bg-emerald-100 text-emerald-800 border-emerald-200"
                      }`}
                    >
                      {isAuto ? "System Verified" : "Citizen Confirmed"}
                    </span>
                  ) : item.is_auto_completable && !isLocked ? (
                    <span className="text-[10px] font-medium text-slate-500 bg-slate-100 px-1.5 py-0.5 rounded border border-slate-200">
                      Auto-Verifies on Action
                    </span>
                  ) : null}
                </div>

                <p className="text-xs text-[#71849A] mt-1 leading-relaxed">
                  {item.description}
                </p>

                <div className="mt-2 flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-3 text-[11px]">
                    {item.completed_at && (
                      <span className="text-emerald-800 font-medium">
                        Completed: {formatDateTime(item.completed_at)}
                        {durationText ? ` (${durationText} elapsed)` : ""}
                      </span>
                    )}
                    {!item.is_completed && item.due_at && (
                      <span className={item.is_overdue ? "text-red-700 font-bold" : "text-[#477DA8] font-medium"}>
                        30m SLA Due: {formatDateTime(item.due_at)}
                      </span>
                    )}
                  </div>

                  {!isLocked && item.action_label && (
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        onStepAction(item);
                      }}
                      className="text-[11px] font-bold px-3 py-1.5 rounded-lg bg-white border border-[#BCE1F8] text-[#172F4D] hover:bg-[#172F4D] hover:text-white transition-colors inline-flex items-center gap-1.5 shadow-2xs"
                    >
                      {item.action_label}
                      <ExternalLink className="w-3 h-3" />
                    </button>
                  )}
                </div>
              </div>
            </div>
          );
        })}
      </CardContent>
    </Card>
  );
}
