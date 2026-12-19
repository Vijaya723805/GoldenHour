"use client";

import React, { useState, useEffect } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import {
  ShieldAlert,
  Clock,
  CheckCircle2,
  AlertCircle,
  ExternalLink,
  PhoneCall,
  FileText,
  Download,
  RefreshCw,
  ArrowLeft,
  ShieldCheck,
  Send,
  MessageSquare,
  AlertOctagon,
  Bot,
  Info,
  Hash,
  UploadCloud,
  Sparkles,
  Eye
} from "lucide-react";
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Alert } from "@/components/ui/alert";
import { VoiceReader } from "@/components/ui/voice-reader";
import { GoldenHourTimer } from "@/components/dashboard/golden-hour-timer";
import { parseExtractedDateTimeToLocalInput, localInputToUtcIso } from "@/lib/datetime";
import { useAuth } from "@/context/auth-context";
import { useLanguage } from "@/context/language-context";
import {
  fetchCaseTracking,
  fetchEmergencyDashboard,
  updateReferenceNumbers,
  updateCaseTrackingStatus,
  addFollowUpNote,
  toggleChecklistItem,
  getComplaintPdfDownloadUrl,
  uploadCaseEvidence,
  triggerEvidenceExtraction,
  verifyExtractionResult,
  confirmCaseDetails,
  generateCaseComplaints,
  createAssistanceRequest,
  fetchMyAssistanceRequests,
  sendAssistanceMessage
} from "@/lib/api-client";
import {
  CaseTrackingDetail,
  EmergencyDashboardData,
  TrackingStatus,
  EvidenceExtractionResult,
  AssistanceRequestDetail
} from "@/types";

export default function CaseTrackingPage() {
  const params = useParams();
  const router = useRouter();
  const caseId = params?.caseId as string;
  const { token, isLoading: isAuthLoading } = useAuth();
  const { language, t, formatCurrency, formatDateTime } = useLanguage();

  const [activeTab, setActiveTab] = useState<"checklist" | "timeline" | "references" | "notes" | "documents" | "links" | "assistance">("checklist");
  const [tracking, setTracking] = useState<CaseTrackingDetail | null>(null);
  const [dashboardData, setDashboardData] = useState<EmergencyDashboardData | null>(null);
  const [assistanceRequests, setAssistanceRequests] = useState<AssistanceRequestDetail[]>([]);
  const [asstMessageInput, setAsstMessageInput] = useState("");
  const [asstUrgency, setAsstUrgency] = useState<"HIGH" | "CRITICAL" | "MEDIUM">("HIGH");
  const [isSubmittingAsst, setIsSubmittingAsst] = useState(false);
  const [chatInput, setChatInput] = useState("");
  const [isSendingChat, setIsSendingChat] = useState(false);
  const [isLoading, setIsLoading] = useState(true);
  const [loadError, setLoadError] = useState<{ status?: number; message: string } | null>(null);
  const [feedbackMessage, setFeedbackMessage] = useState<{ type: "success" | "error"; text: string } | null>(null);

  // Form states for Reference Numbers
  const [ncrpTokenInput, setNcrpTokenInput] = useState("");
  const [bankSrInput, setBankSrInput] = useState("");
  const [policeRefInput, setPoliceRefInput] = useState("");
  const [confirmNcrp, setConfirmNcrp] = useState(false);
  const [confirmBank, setConfirmBank] = useState(false);
  const [isSavingRefs, setIsSavingRefs] = useState(false);

  // Form states for Status Update
  const [selectedStatus, setSelectedStatus] = useState<TrackingStatus>("CASE_INITIALIZED");
  const [statusNoteInput, setStatusNoteInput] = useState("");
  const [isUpdatingStatus, setIsUpdatingStatus] = useState(false);

  // Form states for Note
  const [newNoteText, setNewNoteText] = useState("");
  const [noteCategory, setNoteCategory] = useState("Bank Call");
  const [isAddingNote, setIsAddingNote] = useState(false);

  // R1 Screenshot-to-Complaint Pack inline workflow inside Case Details
  const [showR1Panel, setShowR1Panel] = useState(false);
  const [r1Uploading, setR1Uploading] = useState(false);
  const [r1Generating, setR1Generating] = useState(false);
  const [r1ElapsedSec, setR1ElapsedSec] = useState(0);
  const [r1LastDurationSec, setR1LastDurationSec] = useState<number | null>(null);
  const [r1Extraction, setR1Extraction] = useState<EvidenceExtractionResult | null>(null);
  const [r1Utr, setR1Utr] = useState("");
  const [r1Amount, setR1Amount] = useState("");
  const [r1Date, setR1Date] = useState("");
  const [r1Time, setR1Time] = useState("");
  const [r1Vpa, setR1Vpa] = useState("");
  const [r1LocalTs, setR1LocalTs] = useState("");

  useEffect(() => {
    if (!r1Uploading && !r1Generating) return;
    const t0 = performance.now();
    const id = setInterval(() => {
      setR1ElapsedSec(Number(((performance.now() - t0) / 1000).toFixed(1)));
    }, 100);
    return () => clearInterval(id);
  }, [r1Uploading, r1Generating]);

  const handleR1UploadScreenshot = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file || !caseId) return;
    setR1Uploading(true);
    const t0 = performance.now();
    try {
      const upRes = await uploadCaseEvidence(caseId, file, "UPI_RECEIPT", "UPI payment screenshot uploaded for R1 extraction", token);
      if (!upRes.success || !upRes.data) {
        throw new Error(upRes.error?.message || "Failed to upload screenshot.");
      }
      const extRes = await triggerEvidenceExtraction(caseId, upRes.data.id, token);
      if (!extRes.success || !extRes.data) {
        throw new Error(extRes.error?.message || "Failed to extract transaction details.");
      }
      const ext = extRes.data;
      setR1Extraction(ext);
      setR1Utr(ext.transaction_info.transaction_id_utr.value || "");
      setR1Amount(
        ext.transaction_info.amount.value != null
          ? String(ext.transaction_info.amount.value)
          : tracking?.amount_lost
          ? String(tracking.amount_lost)
          : ""
      );
      setR1Date(ext.transaction_info.transaction_date.value || "");
      setR1Time(ext.transaction_info.transaction_time.value || "");
      setR1Vpa(ext.transaction_info.beneficiary_upi_id.value || "");
      const parsedLocal = parseExtractedDateTimeToLocalInput(
        ext.transaction_info.transaction_date.value,
        ext.transaction_info.transaction_time.value
      );
      if (parsedLocal) {
        setR1LocalTs(parsedLocal);
      } else if (tracking?.incident_timestamp_utc) {
        // Leave existing confirmed timestamp if extraction didn't yield one, never invent now()
      } else {
        setR1LocalTs("");
      }
      setShowR1Panel(true);
      setR1ElapsedSec(Number(((performance.now() - t0) / 1000).toFixed(2)));
      showNotification("success", "Screenshot preserved & 5 mandatory fields extracted. Please review and confirm.");
    } catch (err: any) {
      showNotification("error", err.message || "Screenshot upload/extraction failed.");
    } finally {
      setR1Uploading(false);
    }
  };

  const handleR1ConfirmAndGeneratePack = async () => {
    if (!caseId) return;
    const amtNum = parseFloat(r1Amount);
    if (Number.isNaN(amtNum) || amtNum <= 0) {
      showNotification("error", "Please confirm a valid amount defrauded (INR) before generating the complaint pack.");
      return;
    }

    setR1Generating(true);
    const t0 = performance.now();
    try {
      if (r1Extraction) {
        await verifyExtractionResult(
          caseId,
          r1Extraction.evidence_id,
          {
            user_verified: true,
            corrections: {
              transaction_id_utr: r1Utr.trim() || undefined,
              amount: amtNum,
              transaction_date: r1Date.trim() || undefined,
              transaction_time: r1Time.trim() || undefined,
              beneficiary_upi_id: r1Vpa.trim() || undefined,
            },
          },
          token
        );
      }

      let utcIso: string | undefined = undefined;
      if (r1LocalTs) {
        utcIso = localInputToUtcIso(r1LocalTs);
      }

      const confRes = await confirmCaseDetails(
        caseId,
        {
          transaction_id_utr: r1Utr.trim() || null,
          amount_lost: amtNum,
          transaction_date: r1Date.trim() || null,
          transaction_time: r1Time.trim() || null,
          beneficiary_upi_id: r1Vpa.trim() || null,
          incident_timestamp_utc: utcIso,
          incident_timestamp_confirmed: Boolean(utcIso),
          extraction_confirmed: true,
        },
        token
      );
      if (!confRes.success) {
        throw new Error(confRes.error?.message || "Failed to confirm extracted case details.");
      }

      const genRes = await generateCaseComplaints(caseId, language || "en", true, token);
      if (!genRes.success || !genRes.data) {
        throw new Error(genRes.error?.message || "Failed to generate complaint pack.");
      }

      const docs = genRes.data.documents || {};
      const required = [
        "HELPLINE_1930_SCRIPT",
        "CYBERCRIME_PORTAL_DRAFT",
        "BANK_FRAUD_COMPLAINT",
        "BANK_FREEZE_REQUEST",
        "SUPPORTING_EVIDENCE_SUMMARY",
      ];
      const missing = required.filter((k) => !docs[k]);
      if (missing.length > 0) {
        throw new Error(`Complaint pack incomplete (missing: ${missing.join(", ")})`);
      }

      const elapsed = Number(((performance.now() - t0) / 1000).toFixed(2));
      setR1LastDurationSec(elapsed);
      await loadCaseData();
      setActiveTab("documents");
      showNotification("success", `All 5 complaint pack documents generated and saved in ${elapsed}s! See Documents Ready.`);
    } catch (err: any) {
      showNotification("error", err.message || "Failed to confirm and generate complaint pack.");
    } finally {
      setR1Generating(false);
    }
  };

  const loadCaseData = async () => {
    if (!caseId || isAuthLoading) return;
    if (!token) {
      setLoadError({ status: 401, message: "Your session has expired or is missing. Please sign in again." });
      setIsLoading(false);
      return;
    }
    setIsLoading(true);
    setLoadError(null);
    try {
      const [trackRes, dashRes, asstRes] = await Promise.all([
        fetchCaseTracking(caseId, token),
        fetchEmergencyDashboard(caseId, token),
        fetchMyAssistanceRequests(caseId, token),
      ]);

      if (trackRes.success && trackRes.data) {
        setTracking(trackRes.data);
        setSelectedStatus(trackRes.data.current_status);
        setNcrpTokenInput(trackRes.data.ncrp_acknowledgement_token || "");
        setBankSrInput(trackRes.data.bank_dispute_sr_number || "");
        setPoliceRefInput(trackRes.data.police_station_ref || "");
        setConfirmNcrp(trackRes.data.ncrp_submission_confirmed || false);
        setConfirmBank(trackRes.data.bank_submission_confirmed || false);
      } else {
        setTracking(null);
        setLoadError({
          status: trackRes.status,
          message: trackRes.error?.message || "Failed to load case details.",
        });
      }
      if (dashRes.success && dashRes.data) {
        setDashboardData(dashRes.data);
      }
      if (asstRes.success && asstRes.data) {
        setAssistanceRequests(asstRes.data);
      }
    } catch (err: any) {
      setTracking(null);
      setLoadError({ message: err?.message || "Unable to connect to GoldenHour backend." });
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    if (!isAuthLoading) {
      loadCaseData();
    }
  }, [caseId, token, isAuthLoading]);

  const showNotification = (type: "success" | "error", text: string) => {
    setFeedbackMessage({ type, text });
    setTimeout(() => {
      setFeedbackMessage(null);
    }, 6000);
  };

  const handleToggleChecklist = async (itemId: string, currentState: boolean) => {
    try {
      const res = await toggleChecklistItem(caseId, itemId, !currentState, token);
      if (res.success && res.data) {
        setTracking(res.data);
        showNotification(
          "success",
          !currentState ? "Checklist item marked as completed." : "Checklist item marked as incomplete."
        );
        const dashRes = await fetchEmergencyDashboard(caseId, token);
        if (dashRes.success && dashRes.data) setDashboardData(dashRes.data);
      } else {
        showNotification("error", res.error?.message || "Failed to update checklist item");
      }
    } catch (err: any) {
      showNotification("error", err.message || "Network error occurred");
    }
  };

  const handleSaveReferenceNumbers = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsSavingRefs(true);
    try {
      const res = await updateReferenceNumbers(
        caseId,
        {
          ncrp_token: ncrpTokenInput,
          bank_sr_number: bankSrInput,
          police_ref: policeRefInput,
          confirm_ncrp_submitted: confirmNcrp,
          confirm_bank_submitted: confirmBank,
        },
        token
      );

      if (res.success && res.data) {
        setTracking(res.data);
        showNotification("success", "Official reference numbers and submission confirmations saved.");
        const dashRes = await fetchEmergencyDashboard(caseId, token);
        if (dashRes.success && dashRes.data) setDashboardData(dashRes.data);
      } else {
        showNotification("error", res.error?.message || "Failed to save reference numbers");
      }
    } catch (err: any) {
      showNotification("error", err.message || "Failed to save reference numbers");
    } finally {
      setIsSavingRefs(false);
    }
  };

  const handleUpdateStatus = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsUpdatingStatus(true);
    try {
      const res = await updateCaseTrackingStatus(
        caseId,
        {
          status: selectedStatus,
          status_change_note: statusNoteInput.trim() || undefined,
        },
        token
      );

      if (res.success && res.data) {
        setTracking(res.data);
        setStatusNoteInput("");
        showNotification("success", `Case status successfully updated to ${selectedStatus}.`);
        const dashRes = await fetchEmergencyDashboard(caseId, token);
        if (dashRes.success && dashRes.data) setDashboardData(dashRes.data);
      } else {
        showNotification("error", res.error?.message || "Failed to update case status");
      }
    } catch (err: any) {
      showNotification("error", err.message || "Network error updating status");
    } finally {
      setIsUpdatingStatus(false);
    }
  };

  const handleAddNote = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newNoteText.trim()) return;
    setIsAddingNote(true);
    try {
      const res = await addFollowUpNote(
        caseId,
        {
          note_text: newNoteText.trim(),
          category: noteCategory,
        },
        token
      );

      if (res.success && res.data) {
        setTracking(res.data);
        setNewNoteText("");
        showNotification("success", "Follow-up note logged successfully.");
      } else {
        showNotification("error", res.error?.message || "Failed to log note");
      }
    } catch (err: any) {
      showNotification("error", err.message || "Network error adding note");
    } finally {
      setIsAddingNote(false);
    }
  };

  const getStatusBadge = (status: TrackingStatus) => {
    return <Badge variant="gold">{t(`status.${status}`, status.replace(/_/g, " "))}</Badge>;
  };

  if (isAuthLoading || (isLoading && !tracking)) {
    return (
      <div className="p-16 text-center space-y-4">
        <div className="w-10 h-10 mx-auto rounded-full border-2 border-[#172F4D] border-t-transparent animate-spin" />
        <p className="text-sm font-mono text-[#71849A]">{t("common.loading", "Loading emergency case tracker and timeline...")}</p>
      </div>
    );
  }

  if (!tracking) {
    const errStatus = loadError?.status;
    const isForbidden = errStatus === 403;
    const isNotFound = errStatus === 404;
    const errorTitle = isForbidden
      ? t("case_detail.access_denied", "Access Denied")
      : isNotFound || !loadError
      ? t("case_detail.not_found", "Case Not Found")
      : t("case_detail.load_error", "Unable to Load Case");
    const errorDesc = isForbidden
      ? loadError?.message || t("case_detail.access_denied_desc", "You do not have permission to view this fraud case.")
      : isNotFound || !loadError
      ? t("case_detail.not_found_desc", "The requested case could not be located in your profile.")
      : loadError.message;

    return (
      <div className="p-8 sm:p-12 text-center space-y-4 max-w-lg mx-auto bg-white rounded-2xl border border-[#DCE7F0] shadow-card">
        <AlertCircle className="w-12 h-12 text-red-600 mx-auto" />
        <h2 className="text-xl font-bold text-[#172F4D]">{errorTitle}</h2>
        <p className="text-xs text-[#4E6278]">{errorDesc}</p>
        <div className="flex flex-wrap items-center justify-center gap-2 pt-1">
          {!isForbidden && !isNotFound && (
            <Button variant="primary" size="sm" onClick={loadCaseData} className="bg-[#172F4D] text-white">
              <RefreshCw className="w-3.5 h-3.5 mr-1.5" />
              {t("case_detail.retry", "Retry")}
            </Button>
          )}
          <Link href="/dashboard/cases">
            <Button variant="secondary" size="sm">{t("case_detail.back_to_cases", "Back to My Cases")}</Button>
          </Link>
        </div>
      </div>
    );
  }

  const stage10m = tracking.checklist_items.filter((i) => i.stage === "WITHIN_10_MINUTES");
  const stage1h = tracking.checklist_items.filter((i) => i.stage === "WITHIN_1_HOUR");
  const stage24h = tracking.checklist_items.filter((i) => i.stage === "WITHIN_24_HOURS");

  const completedCount = tracking.checklist_items.filter((i) => i.is_completed).length;
  const totalCount = tracking.checklist_items.length;
  const progressPct = totalCount > 0 ? Math.round((completedCount / totalCount) * 100) : 0;

  return (
    <div className="space-y-6 max-w-6xl mx-auto animate-fadeIn pb-12">
      {/* Top Breadcrumb & Navigation */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-[#DCE7F0] pb-4">
        <div className="flex items-center gap-3">
          <Link href="/dashboard/cases">
            <Button variant="ghost" size="sm" className="p-2 text-[#71849A] hover:text-[#172F4D] hover:bg-[#E1F1FB]">
              <ArrowLeft className="w-4 h-4" />
            </Button>
          </Link>
          <div>
            <div className="flex items-center gap-2">
              <span className="font-mono font-extrabold text-[#172F4D] text-lg">{tracking.case_number}</span>
              {getStatusBadge(tracking.current_status)}
              {tracking.golden_hour_active && (
                <Badge variant="crimson" className="text-[10px]">
                  {t("cases.golden_hour_active", "Golden Hour Active")}
                </Badge>
              )}
            </div>
            <h1 className="text-lg sm:text-xl font-bold text-[#172F4D] mt-0.5">{tracking.title}</h1>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2 shrink-0">
          <VoiceReader
            compact
            label={t("tts.play", "Listen")}
            text={`${tracking.case_number}. ${tracking.title}. ${tracking.important_next_actions.join(". ")}`}
          />
          <Button
            variant="ghost"
            size="sm"
            onClick={loadCaseData}
            isLoading={isLoading}
            className="text-xs text-[#4E6278] hover:text-[#172F4D] hover:bg-[#E1F1FB] border border-[#DCE7F0]"
          >
            <RefreshCw className="w-3.5 h-3.5 mr-1 text-[#172F4D]" />
            {t("common.refresh", "Refresh")}
          </Button>

          <a href="tel:1930">
            <Button variant="danger" size="sm" className="font-bold gap-1.5 shadow-card bg-[#EF4444] hover:bg-[#DC2626] text-white">
              <PhoneCall className="w-3.5 h-3.5" />
              {t("nav.call_1930", "Dial 1930")}
            </Button>
          </a>
        </div>
      </div>

      {/* Global Feedback Banner */}
      {feedbackMessage && (
        <Alert
          variant={feedbackMessage.type === "success" ? "success" : "danger"}
          title={feedbackMessage.type === "success" ? "Action Recorded" : "Error"}
        >
          {feedbackMessage.text}
        </Alert>
      )}

      {/* Live R1.4 Golden Hour Countdown Timer */}
      <GoldenHourTimer
        caseNumber={tracking.case_number}
        incidentTimestampUtc={tracking.incident_timestamp_utc}
        incidentTimestampConfirmed={tracking.incident_timestamp_confirmed}
        onConfirmTimestamp={async (utcIso) => {
          const res = await confirmCaseDetails(
            caseId,
            { incident_timestamp_utc: utcIso, incident_timestamp_confirmed: true },
            token
          );
          if (!res.success || !res.data) {
            throw new Error(res.error?.message || "Failed to save confirmed incident timestamp.");
          }
          await loadCaseData();
          showNotification("success", "Confirmed incident timestamp saved (UTC). Golden Hour countdown updated.");
        }}
      />

      {/* R1 Screenshot-to-Complaint Pack Workflow Card */}
      <Card className="border-[#DCE7F0] bg-white shadow-card overflow-hidden">
        <CardHeader className="py-3.5 px-5 bg-[#F1F6FB] border-b border-[#DCE7F0] flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <Sparkles className="w-4 h-4 text-[#172F4D]" />
            <div>
              <CardTitle className="text-sm font-bold text-[#172F4D]">
                Screenshot to Complaint Pack (R1 Workflow)
              </CardTitle>
              <CardDescription className="text-xs text-[#71849A]">
                Upload a UPI screenshot &rarr; Review &amp; confirm 5 extracted fields &rarr; Auto-generate all 5 documents in &lt;60s.
              </CardDescription>
            </div>
          </div>
          <div className="flex items-center gap-2 flex-wrap">
            {r1LastDurationSec !== null && (
              <Badge variant="success" className="font-mono text-[10px]">
                Pack Ready in {r1LastDurationSec}s
              </Badge>
            )}
            <label className="cursor-pointer">
              <input
                type="file"
                accept="image/png,image/jpeg,image/jpg,image/webp,application/pdf"
                className="hidden"
                onChange={handleR1UploadScreenshot}
                disabled={r1Uploading || r1Generating}
              />
              <span className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-[#172F4D] hover:bg-[#1D3B60] text-white text-xs font-bold shadow-xs">
                {r1Uploading ? <RefreshCw className="w-3.5 h-3.5 animate-spin" /> : <UploadCloud className="w-3.5 h-3.5" />}
                {r1Uploading ? `Extracting (${r1ElapsedSec}s)...` : "Upload UPI Screenshot"}
              </span>
            </label>
            {r1Extraction && (
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => setShowR1Panel((v) => !v)}
                className="text-xs bg-white border-[#DCE7F0]"
              >
                {showR1Panel ? "Hide Review" : "Review Extracted"}
              </Button>
            )}
          </div>
        </CardHeader>

        {showR1Panel && r1Extraction && (
          <CardContent className="p-5 space-y-4">
            <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-5 gap-3">
              <div>
                <label className="block text-[11px] font-bold text-[#71849A] uppercase mb-1">1. UTR / Txn ID</label>
                <input
                  type="text"
                  value={r1Utr}
                  onChange={(e) => setR1Utr(e.target.value)}
                  placeholder="Not found in uploaded evidence"
                  className="w-full px-2.5 py-1.5 rounded-lg bg-[#F1F6FB] border border-[#DCE7F0] text-xs font-mono text-[#172F4D]"
                />
              </div>
              <div>
                <label className="block text-[11px] font-bold text-[#71849A] uppercase mb-1">2. Amount Defrauded (₹) *</label>
                <input
                  type="number"
                  min="1"
                  step="any"
                  value={r1Amount}
                  onChange={(e) => setR1Amount(e.target.value)}
                  placeholder="Enter amount"
                  className="w-full px-2.5 py-1.5 rounded-lg bg-[#F1F6FB] border border-[#DCE7F0] text-xs font-mono font-bold text-red-600"
                />
              </div>
              <div>
                <label className="block text-[11px] font-bold text-[#71849A] uppercase mb-1">3. Transaction Date</label>
                <input
                  type="text"
                  value={r1Date}
                  onChange={(e) => setR1Date(e.target.value)}
                  placeholder="Not found in uploaded evidence"
                  className="w-full px-2.5 py-1.5 rounded-lg bg-[#F1F6FB] border border-[#DCE7F0] text-xs font-mono text-[#172F4D]"
                />
              </div>
              <div>
                <label className="block text-[11px] font-bold text-[#71849A] uppercase mb-1">4. Transaction Time</label>
                <input
                  type="text"
                  value={r1Time}
                  onChange={(e) => setR1Time(e.target.value)}
                  placeholder="Not found in uploaded evidence"
                  className="w-full px-2.5 py-1.5 rounded-lg bg-[#F1F6FB] border border-[#DCE7F0] text-xs font-mono text-[#172F4D]"
                />
              </div>
              <div>
                <label className="block text-[11px] font-bold text-[#71849A] uppercase mb-1">5. Payee UPI ID / VPA</label>
                <input
                  type="text"
                  value={r1Vpa}
                  onChange={(e) => setR1Vpa(e.target.value)}
                  placeholder="Not found in uploaded evidence"
                  className="w-full px-2.5 py-1.5 rounded-lg bg-[#F1F6FB] border border-[#DCE7F0] text-xs font-mono text-[#172F4D]"
                />
              </div>
            </div>

            <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-3 pt-2 border-t border-[#DCE7F0]">
              <div>
                <label className="block text-[11px] font-bold text-[#172F4D] mb-1">
                  Confirm Incident Timestamp (Local Time for Golden Hour Timer)
                </label>
                <input
                  type="datetime-local"
                  value={r1LocalTs}
                  onChange={(e) => setR1LocalTs(e.target.value)}
                  className="px-3 py-1.5 rounded-lg bg-[#F1F6FB] border border-[#DCE7F0] text-xs font-mono text-[#172F4D]"
                />
              </div>

              <Button
                type="button"
                onClick={handleR1ConfirmAndGeneratePack}
                isLoading={r1Generating}
                className="bg-[#172F4D] hover:bg-[#1D3B60] text-white font-bold text-xs px-5 py-2.5 gap-2"
              >
                <CheckCircle2 className="w-4 h-4 text-emerald-400" />
                {r1Generating
                  ? `Generating 5 Documents (${r1ElapsedSec}s)...`
                  : "Confirm & Generate Complete 5-Doc Complaint Pack"}
              </Button>
            </div>
          </CardContent>
        )}
      </Card>

      {/* Case Summary Overview Bar */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
        <div className="p-4 rounded-xl bg-white border border-[#DCE7F0] shadow-card">
          <span className="text-[11px] text-[#71849A] font-semibold block">{t("cases.amount_lost", "Amount Lost")}</span>
          <p className="text-lg font-mono font-extrabold text-red-600 mt-0.5">
            {formatCurrency(tracking.amount_lost)}
          </p>
        </div>

        <div className="p-4 rounded-xl bg-white border border-[#DCE7F0] shadow-card">
          <span className="text-[11px] text-[#71849A] font-semibold block">{t("table.utr", "12-Digit UTR")}</span>
          <p className="text-sm font-mono font-bold text-[#172F4D] mt-0.5 truncate">
            {tracking.transaction_id_utr || t("common.pending", "Pending")}
          </p>
        </div>

        <div className="p-4 rounded-xl bg-white border border-[#DCE7F0] shadow-card">
          <span className="text-[11px] text-[#71849A] font-semibold block">{t("table.vpa", "Beneficiary VPA")}</span>
          <p className="text-xs font-mono text-[#172F4D] font-medium mt-1 truncate">
            {tracking.beneficiary_upi_id || t("common.na", "Not logged")}
          </p>
        </div>

        <div className="p-4 rounded-xl bg-white border border-[#DCE7F0] shadow-card">
          <span className="text-[11px] text-[#71849A] font-semibold block">{t("cases.created_on", "Case Created")}</span>
          <p className="text-xs text-[#172F4D] mt-1 font-mono">
            {formatDateTime(tracking.created_at)}
          </p>
        </div>
      </div>

      {/* Important Next Actions Card */}
      <div className="p-5 rounded-2xl bg-[#E1F1FB] border border-[#DCE7F0] shadow-card space-y-3">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <AlertOctagon className="w-5 h-5 text-[#172F4D] shrink-0" />
            <h3 className="font-bold text-[#172F4D] text-sm">{t("emer.progress_label", "Priority Next Actions")}</h3>
          </div>
          <span className="text-xs font-mono text-[#172F4D] font-bold">
            {completedCount} / {totalCount} {t("common.completed", "Completed")} ({progressPct}%)
          </span>
        </div>

        <div className="w-full bg-[#E5F0F8] rounded-full h-2 overflow-hidden border border-[#DCE7F0]">
          <div
            className="bg-[#172F4D] h-full transition-all duration-500 rounded-full"
            style={{ width: `${progressPct}%` }}
          />
        </div>
      </div>

      {/* Module Integration Sub-Navigation Pill Bar */}
      <div className="flex flex-wrap items-center gap-2 p-2.5 rounded-xl bg-white border border-[#DCE7F0] shadow-card text-xs">
        <span className="text-[11px] font-semibold text-[#71849A] px-2">Integrated Modules:</span>
        <Link href={`/dashboard/cases/${caseId}/complaints`}>
          <span className="px-3 py-1.5 rounded-lg bg-[#E1F1FB] text-[#172F4D] border border-[#DCE7F0] hover:bg-[#D4EBF9] font-semibold transition-colors flex items-center gap-1.5 cursor-pointer">
            <FileText className="w-3.5 h-3.5 text-[#172F4D]" />
            {t("cases.tab_complaints", "Generated Complaints")}
          </span>
        </Link>
        <Link href={`/dashboard/cases/${caseId}/verification`}>
          <span className="px-3 py-1.5 rounded-lg bg-emerald-50 text-emerald-800 border border-emerald-200 hover:bg-emerald-100 font-semibold transition-colors flex items-center gap-1.5 cursor-pointer">
            <ShieldCheck className="w-3.5 h-3.5 text-emerald-600" />
            {t("cases.tab_verification", "Smart Verification")}
          </span>
        </Link>
        <Link href={`/dashboard/cases/${caseId}/extraction`}>
          <span className="px-3 py-1.5 rounded-lg bg-[#F1F6FB] text-[#172F4D] border border-[#DCE7F0] hover:bg-[#E1F1FB] font-semibold transition-colors flex items-center gap-1.5 cursor-pointer">
            <Bot className="w-3.5 h-3.5 text-[#172F4D]" />
            {t("cases.tab_evidence", "AI Extraction")}
          </span>
        </Link>
        <Link href="/dashboard/assistant">
          <span className="px-3 py-1.5 rounded-lg bg-[#E1F1FB] text-[#172F4D] border border-[#DCE7F0] hover:bg-[#D4EBF9] font-semibold transition-colors flex items-center gap-1.5 cursor-pointer">
            <MessageSquare className="w-3.5 h-3.5 text-[#172F4D]" />
            {t("nav.assistant", "AI Assistant")}
          </span>
        </Link>
      </div>

      {/* Navigation Tabs */}
      <div className="flex border-b border-[#DCE7F0] space-x-1 sm:space-x-3 overflow-x-auto pb-1 text-xs sm:text-sm">
        <button
          onClick={() => setActiveTab("checklist")}
          className={`py-2 px-3 sm:px-4 font-semibold border-b-2 transition-all whitespace-nowrap ${
            activeTab === "checklist"
              ? "border-[#172F4D] text-[#172F4D] font-bold"
              : "border-transparent text-[#71849A] hover:text-[#172F4D]"
          }`}
        >
          {t("emer.tabs_checklist", "Emergency Checklist")} ({completedCount}/{totalCount})
        </button>
        <button
          onClick={() => setActiveTab("timeline")}
          className={`py-2 px-3 sm:px-4 font-semibold border-b-2 transition-all whitespace-nowrap ${
            activeTab === "timeline"
              ? "border-[#172F4D] text-[#172F4D] font-bold"
              : "border-transparent text-[#71849A] hover:text-[#172F4D]"
          }`}
        >
          {t("emer.tabs_timeline", "Action Timeline")} ({tracking.timeline.length})
        </button>
        <button
          onClick={() => setActiveTab("references")}
          className={`py-2 px-3 sm:px-4 font-semibold border-b-2 transition-all whitespace-nowrap ${
            activeTab === "references"
              ? "border-[#172F4D] text-[#172F4D] font-bold"
              : "border-transparent text-[#71849A] hover:text-[#172F4D]"
          }`}
        >
          {t("emer.tabs_references", "Reference Numbers")}
        </button>
        <button
          onClick={() => setActiveTab("notes")}
          className={`py-2 px-3 sm:px-4 font-semibold border-b-2 transition-all whitespace-nowrap ${
            activeTab === "notes"
              ? "border-[#172F4D] text-[#172F4D] font-bold"
              : "border-transparent text-[#71849A] hover:text-[#172F4D]"
          }`}
        >
          {t("emer.tabs_notes", "Follow-up & Notes")} ({tracking.follow_up_notes.length})
        </button>
        <button
          onClick={() => setActiveTab("documents")}
          className={`py-2 px-3 sm:px-4 font-semibold border-b-2 transition-all whitespace-nowrap ${
            activeTab === "documents"
              ? "border-[#172F4D] text-[#172F4D] font-bold"
              : "border-transparent text-[#71849A] hover:text-[#172F4D]"
          }`}
        >
          {t("emer.tabs_documents", "Documents Ready")} ({tracking.ready_documents.length})
        </button>
        <button
          onClick={() => setActiveTab("links")}
          className={`py-2 px-3 sm:px-4 font-semibold border-b-2 transition-all whitespace-nowrap ${
            activeTab === "links"
              ? "border-[#172F4D] text-[#172F4D] font-bold"
              : "border-transparent text-[#71849A] hover:text-[#172F4D]"
          }`}
        >
          {t("emer.tabs_links", "Official Links")}
        </button>
        <button
          onClick={() => setActiveTab("assistance")}
          className={`py-2 px-3 sm:px-4 font-semibold border-b-2 transition-all whitespace-nowrap ${
            activeTab === "assistance"
              ? "border-[#172F4D] text-[#172F4D] font-bold"
              : "border-transparent text-[#71849A] hover:text-[#172F4D]"
          }`}
        >
          Helper Assistance ({assistanceRequests.length})
        </button>
      </div>

      {/* TAB 1: EMERGENCY CHECKLIST */}
      {activeTab === "checklist" && (
        <div className="space-y-6 animate-fadeIn">
          {/* STAGE 1: WITHIN 10 MINUTES */}
          <Card className="border-red-200 bg-white shadow-card overflow-hidden">
            <CardHeader className="bg-red-50/80 border-b border-red-100 pb-3">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <span className="w-6 h-6 rounded-full bg-red-600 text-white font-mono font-bold flex items-center justify-center text-xs shadow-sm">
                    1
                  </span>
                  <div>
                    <CardTitle className="text-sm font-bold text-red-950">
                      {t("emer.priority1_title", "Stage 1: WITHIN 10 MINUTES")}
                    </CardTitle>
                    <CardDescription className="text-xs text-red-700">
                      {t("emer.priority1_desc", "Immediate Golden Hour Triage to freeze scammer accounts")}
                    </CardDescription>
                  </div>
                </div>
                <Badge variant="crimson" className="text-[10px]">{t("nav.emergency_priority", "Critical Urgency")}</Badge>
              </div>
            </CardHeader>
            <CardContent className="p-4 divide-y divide-[#DCE7F0]">
              {stage10m.map((item) => (
                <div key={item.id} className="py-3.5 first:pt-0 last:pb-0 flex items-start justify-between gap-4">
                  <div className="flex items-start gap-3 flex-1">
                    <input
                      type="checkbox"
                      checked={item.is_completed}
                      onChange={() => handleToggleChecklist(item.id, item.is_completed)}
                      className="w-4 h-4 mt-1 rounded bg-[#F1F6FB] border-[#DCE7F0] text-[#172F4D] focus:ring-[#172F4D] cursor-pointer"
                    />
                    <div className="space-y-1">
                      <p className={`text-xs font-semibold ${item.is_completed ? "line-through text-[#71849A]" : "text-[#172F4D]"}`}>
                        {item.title}
                      </p>
                      <p className="text-[11px] text-[#71849A] leading-relaxed">{item.description}</p>
                    </div>
                  </div>
                </div>
              ))}
            </CardContent>
          </Card>

          {/* STAGE 2: WITHIN 1 HOUR */}
          <Card className="border-[#DCE7F0] bg-white shadow-card overflow-hidden">
            <CardHeader className="bg-[#E1F1FB] border-b border-[#DCE7F0] pb-3">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <span className="w-6 h-6 rounded-full bg-[#172F4D] text-white font-mono font-bold flex items-center justify-center text-xs">
                    2
                  </span>
                  <div>
                    <CardTitle className="text-sm font-bold text-[#172F4D]">
                      {t("emer.priority2_title", "Stage 2: WITHIN 1 HOUR")}
                    </CardTitle>
                    <CardDescription className="text-xs text-[#71849A] font-medium">
                      {t("emer.priority2_desc", "Formal complaint submission & evidence sharing")}
                    </CardDescription>
                  </div>
                </div>
                <Badge variant="gold" className="text-[10px]">High Priority</Badge>
              </div>
            </CardHeader>
            <CardContent className="p-4 divide-y divide-[#DCE7F0]">
              {stage1h.map((item) => (
                <div key={item.id} className="py-3.5 first:pt-0 last:pb-0 flex items-start justify-between gap-4">
                  <div className="flex items-start gap-3 flex-1">
                    <input
                      type="checkbox"
                      checked={item.is_completed}
                      onChange={() => handleToggleChecklist(item.id, item.is_completed)}
                      className="w-4 h-4 mt-1 rounded bg-[#F1F6FB] border-[#DCE7F0] text-[#172F4D] focus:ring-[#172F4D] cursor-pointer"
                    />
                    <div className="space-y-1">
                      <p className={`text-xs font-semibold ${item.is_completed ? "line-through text-[#71849A]" : "text-[#172F4D]"}`}>
                        {item.title}
                      </p>
                      <p className="text-[11px] text-[#71849A] leading-relaxed">{item.description}</p>
                    </div>
                  </div>
                </div>
              ))}
            </CardContent>
          </Card>

          {/* STAGE 3: WITHIN 24 HOURS */}
          <Card className="border-[#DCE7F0] bg-white shadow-card overflow-hidden">
            <CardHeader className="bg-[#F1F6FB] border-b border-[#DCE7F0] pb-3">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <span className="w-6 h-6 rounded-full bg-[#172F4D] text-white font-mono font-bold flex items-center justify-center text-xs">
                    3
                  </span>
                  <div>
                    <CardTitle className="text-sm font-bold text-[#172F4D]">
                      {t("emer.priority3_title", "Stage 3: WITHIN 24 HOURS")}
                    </CardTitle>
                    <CardDescription className="text-xs text-[#71849A]">
                      {t("emer.priority3_desc", "Official bank escalation, status tracking & record preservation")}
                    </CardDescription>
                  </div>
                </div>
              </div>
            </CardHeader>
            <CardContent className="p-4 divide-y divide-[#DCE7F0]">
              {stage24h.map((item) => (
                <div key={item.id} className="py-3.5 first:pt-0 last:pb-0 flex items-start justify-between gap-4">
                  <div className="flex items-start gap-3 flex-1">
                    <input
                      type="checkbox"
                      checked={item.is_completed}
                      onChange={() => handleToggleChecklist(item.id, item.is_completed)}
                      className="w-4 h-4 mt-1 rounded bg-[#F1F6FB] border-[#DCE7F0] text-[#172F4D] focus:ring-[#172F4D] cursor-pointer"
                    />
                    <div className="space-y-1">
                      <p className={`text-xs font-semibold ${item.is_completed ? "line-through text-[#71849A]" : "text-[#172F4D]"}`}>
                        {item.title}
                      </p>
                      <p className="text-[11px] text-[#71849A] leading-relaxed">{item.description}</p>
                    </div>
                  </div>
                </div>
              ))}
            </CardContent>
          </Card>
        </div>
      )}

      {/* TAB 2: TIMELINE */}
      {activeTab === "timeline" && (
        <Card className="animate-fadeIn border-[#DCE7F0] bg-white shadow-card">
          <CardHeader className="border-b border-[#DCE7F0]">
            <CardTitle className="text-[#172F4D]">{t("emer.tabs_timeline", "Action Timeline & Case Audit Trail")}</CardTitle>
          </CardHeader>
          <CardContent className="space-y-6 pt-6">
            <div className="relative pl-6 sm:pl-8 space-y-6 before:absolute before:left-2.5 sm:before:left-3.5 before:top-2 before:bottom-2 before:w-0.5 before:bg-[#DCE7F0]">
              {tracking.timeline.map((event) => (
                <div key={event.id} className="relative group">
                  <div className="absolute -left-6 sm:-left-8 top-1 w-3 h-3 sm:w-4 sm:h-4 rounded-full bg-[#172F4D] border-2 border-white ring-4 ring-[#E1F1FB]" />
                  <div className="p-4 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] space-y-1.5 hover:border-[#172F4D] transition-colors shadow-card">
                    <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-1">
                      <h4 className="text-xs sm:text-sm font-bold text-[#172F4D] flex items-center gap-2">
                        {event.title}
                      </h4>
                      <span className="text-[10px] font-mono text-[#71849A]">
                        {formatDateTime(event.timestamp)}
                      </span>
                    </div>
                    <p className="text-xs text-[#172F4D] leading-relaxed">{event.description}</p>
                  </div>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      )}

      {/* TAB 3: REFERENCE NUMBERS */}
      {activeTab === "references" && (
        <Card className="animate-fadeIn border-[#DCE7F0] bg-white shadow-card" id="ref-numbers-card">
          <CardHeader className="border-b border-[#DCE7F0]">
            <CardTitle className="text-[#172F4D]">{t("emer.ref_title", "Manual Reference Numbers Manager")}</CardTitle>
            <CardDescription className="text-[#71849A]">
              {t("emer.ref_desc", "Record verified complaint numbers provided by the National Cyber Helpline (1930) or your issuing bank.")}
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-6 pt-6">
            <form onSubmit={handleSaveReferenceNumbers} className="space-y-5">
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div className="space-y-2 p-4 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0]">
                  <label className="text-xs font-semibold text-[#172F4D] block">
                    {t("emer.ref_ncrp", "1930 NCRP Acknowledgement Token")}
                  </label>
                  <input
                    type="text"
                    value={ncrpTokenInput}
                    onChange={(e) => setNcrpTokenInput(e.target.value)}
                    placeholder="e.g. 2024/NCRP/819203"
                    className="w-full px-3 py-2 rounded-lg bg-white border border-[#DCE7F0] text-xs text-[#172F4D] font-mono"
                  />
                  <label className="flex items-center gap-2 pt-2 cursor-pointer text-xs text-[#172F4D]">
                    <input
                      type="checkbox"
                      checked={confirmNcrp}
                      onChange={(e) => setConfirmNcrp(e.target.checked)}
                      className="rounded bg-white border-[#DCE7F0] text-[#172F4D]"
                    />
                    <span>{t("emer.ref_confirm_ncrp", "I confirm I personally called 1930 or submitted this on cybercrime.gov.in")}</span>
                  </label>
                </div>

                <div className="space-y-2 p-4 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0]">
                  <label className="text-xs font-semibold text-[#172F4D] block">
                    {t("emer.ref_bank_sr", "Bank Dispute Service Request (SR) Number")}
                  </label>
                  <input
                    type="text"
                    value={bankSrInput}
                    onChange={(e) => setBankSrInput(e.target.value)}
                    placeholder="e.g. SBI-SR-88192031"
                    className="w-full px-3 py-2 rounded-lg bg-white border border-[#DCE7F0] text-xs text-[#172F4D] font-mono"
                  />
                  <label className="flex items-center gap-2 pt-2 cursor-pointer text-xs text-[#172F4D]">
                    <input
                      type="checkbox"
                      checked={confirmBank}
                      onChange={(e) => setConfirmBank(e.target.checked)}
                      className="rounded bg-white border-[#DCE7F0] text-[#172F4D]"
                    />
                    <span>{t("emer.ref_confirm_bank", "I confirm I officially shared dispute documentation with my bank")}</span>
                  </label>
                </div>
              </div>

              <div className="flex justify-end">
                <Button
                  type="submit"
                  variant="primary"
                  size="md"
                  isLoading={isSavingRefs}
                  className="font-bold text-white bg-[#172F4D] hover:bg-[#1D3B60] shadow-card"
                >
                  {t("emer.ref_save", "Save Reference Details")}
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>
      )}

      {/* TAB 4: NOTES */}
      {activeTab === "notes" && (
        <div className="space-y-6 animate-fadeIn">
          <Card className="border-[#DCE7F0] bg-white shadow-card">
            <CardHeader className="border-b border-[#DCE7F0]">
              <CardTitle className="text-[#172F4D]">{t("emer.notes_title", "Add Follow-Up Note")}</CardTitle>
            </CardHeader>
            <CardContent className="pt-6">
              <form onSubmit={handleAddNote} className="space-y-4">
                <textarea
                  value={newNoteText}
                  onChange={(e) => setNewNoteText(e.target.value)}
                  rows={2}
                  placeholder="Enter details of conversation..."
                  className="w-full px-3 py-2 rounded-lg bg-[#F1F6FB] border border-[#DCE7F0] text-xs text-[#172F4D]"
                />
                <div className="flex justify-end">
                  <Button
                    type="submit"
                    variant="primary"
                    size="sm"
                    isLoading={isAddingNote}
                    disabled={!newNoteText.trim()}
                    className="bg-[#172F4D] text-white hover:bg-[#1D3B60] font-bold"
                  >
                    <Send className="w-3.5 h-3.5 mr-1" />
                    {t("emer.notes_save", "Save Note")}
                  </Button>
                </div>
              </form>
            </CardContent>
          </Card>

          <div className="space-y-3">
            {tracking.follow_up_notes.map((n) => (
              <div key={n.id} className="p-4 rounded-xl bg-white border border-[#DCE7F0] space-y-1.5 shadow-card">
                <div className="flex items-center justify-between text-xs">
                  <span className="font-semibold text-[#172F4D] font-mono">{n.category}</span>
                  <span className="text-[10px] text-[#71849A] font-mono">{formatDateTime(n.created_at)}</span>
                </div>
                <p className="text-xs text-[#172F4D] leading-relaxed">{n.note_text}</p>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* TAB 5: DOCUMENTS READY */}
      {activeTab === "documents" && (
        <div className="space-y-6 animate-fadeIn">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 p-4 rounded-xl bg-[#E1F1FB] border border-[#DCE7F0]">
            <div>
              <h3 className="text-sm font-bold text-[#172F4D]">
                Documents Ready ({tracking.ready_documents.length} / 5 Complete Complaint Pack)
              </h3>
              <p className="text-xs text-[#71849A]">
                All generated documents are saved against this case. Preview, edit, or download official PDFs below.
                {tracking.complaint_pack_generation_ms
                  ? ` Latest generation time: ${(tracking.complaint_pack_generation_ms / 1000).toFixed(2)}s.`
                  : ""}
              </p>
            </div>
            <Link href={`/dashboard/cases/${caseId}/complaints`}>
              <Button variant="outline" size="sm" className="text-xs bg-white border-[#DCE7F0] text-[#172F4D] font-bold">
                Open Full Complaint Studio
              </Button>
            </Link>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {tracking.ready_documents.map((doc) => (
              <Card key={doc.doc_type} className="p-5 flex flex-col justify-between space-y-4 border-[#DCE7F0] bg-white shadow-card">
                <div className="space-y-2">
                  <div className="flex items-start justify-between gap-2">
                    <h4 className="font-bold text-[#172F4D] text-sm">{doc.title}</h4>
                    <Badge variant="success" className="text-[10px] shrink-0">
                      {doc.status || "Ready"}
                    </Badge>
                  </div>
                  <p className="text-xs text-[#71849A] leading-relaxed">{doc.description}</p>
                  <p className="text-[10px] font-mono text-[#71849A]">
                    Generated: {doc.generated_at ? formatDateTime(doc.generated_at) : "Available on demand"}
                  </p>
                </div>

                <div className="pt-3 border-t border-[#DCE7F0] flex items-center justify-between gap-3">
                  <Link href={doc.view_url}>
                    <Button variant="secondary" size="sm" className="text-xs bg-[#E1F1FB] text-[#172F4D] hover:bg-[#D4EBF9] border-[#DCE7F0]">
                      {t("emer.doc_preview", "Inspect & Edit Draft")}
                    </Button>
                  </Link>

                  <a
                    href={getComplaintPdfDownloadUrl(caseId, doc.doc_type, language || "en", token)}
                    target="_blank"
                    rel="noopener noreferrer"
                  >
                    <Button variant="primary" size="sm" className="font-bold gap-1 text-white bg-[#172F4D] hover:bg-[#1D3B60] text-xs">
                      <Download className="w-3.5 h-3.5" />
                      {t("common.download_pdf", "Download PDF")}
                    </Button>
                  </a>
                </div>
              </Card>
            ))}
          </div>
        </div>
      )}

      {/* TAB 6: OFFICIAL LINKS */}
      {activeTab === "links" && (
        <div className="space-y-6 animate-fadeIn">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {dashboardData?.official_links.map((link) => (
              <div
                key={link.name}
                className="p-5 rounded-2xl bg-white border border-[#DCE7F0] shadow-card space-y-3 flex flex-col justify-between hover:border-[#172F4D] transition-colors"
              >
                <div className="space-y-2">
                  <h4 className="font-bold text-[#172F4D] text-sm">{link.name}</h4>
                  <p className="text-xs text-[#71849A] leading-relaxed">{link.description}</p>
                </div>

                <div className="pt-3 border-t border-[#DCE7F0] flex items-center justify-end">
                  <a href={link.url} target="_blank" rel="noopener noreferrer">
                    <Button variant="outline" size="sm" className="gap-1.5 text-xs font-bold border-[#DCE7F0] text-[#172F4D] hover:bg-[#E1F1FB]">
                      <ExternalLink className="w-3.5 h-3.5" />
                      {t("emer.links_open", "Open Official Portal")}
                    </Button>
                  </a>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* TAB 7: HELPER ASSISTANCE WORKFLOW */}
      {activeTab === "assistance" && (
        <div className="space-y-6 animate-fadeIn">
          {/* Request Assistance Form (shown if no active PENDING/ACCEPTED/IN_PROGRESS request) */}
          {!assistanceRequests.some((r) => ["PENDING", "ACCEPTED", "IN_PROGRESS"].includes(r.status)) && (
            <Card className="border-[#DCE7F0] bg-white shadow-card">
              <CardHeader>
                <CardTitle className="text-base font-bold text-[#172F4D]">
                  Request Certified Helper Assistance
                </CardTitle>
                <CardDescription className="text-xs text-[#71849A]">
                  Submit a request for an Admin-approved GoldenHour Helper to review your case details and guide your 1930 &amp; bank lien escalation.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                  <div className="sm:col-span-2">
                    <label className="block text-xs font-semibold text-[#172F4D] mb-1">
                      What help do you need?
                    </label>
                    <textarea
                      rows={3}
                      value={asstMessageInput}
                      onChange={(e) => setAsstMessageInput(e.target.value)}
                      placeholder="Describe what guidance or escalation support you need for this fraud case..."
                      className="w-full px-3 py-2 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] text-xs text-[#172F4D] focus:outline-none focus:border-[#172F4D] focus:bg-white"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-semibold text-[#172F4D] mb-1">
                      Urgency Level
                    </label>
                    <select
                      value={asstUrgency}
                      onChange={(e) => setAsstUrgency(e.target.value as any)}
                      className="w-full px-3 py-2 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] text-xs text-[#172F4D]"
                    >
                      <option value="CRITICAL">CRITICAL (Golden Hour)</option>
                      <option value="HIGH">HIGH</option>
                      <option value="MEDIUM">MEDIUM</option>
                    </select>
                    <Button
                      variant="primary"
                      size="sm"
                      isLoading={isSubmittingAsst}
                      className="w-full mt-3 bg-[#172F4D] hover:bg-[#1D3B60] text-white font-bold text-xs"
                      onClick={async () => {
                        if (asstMessageInput.trim().length < 5) {
                          showNotification("error", "Please enter a brief description (at least 5 characters).");
                          return;
                        }
                        setIsSubmittingAsst(true);
                        try {
                          const res = await createAssistanceRequest(
                            { case_id: caseId, victim_message: asstMessageInput, urgency_level: asstUrgency },
                            token
                          );
                          if (res.success && res.data) {
                            setAssistanceRequests((prev) => [res.data!, ...prev]);
                            setAsstMessageInput("");
                            showNotification("success", "Assistance request submitted! Approved helpers can now review it.");
                          } else {
                            showNotification("error", res.error?.message || "Failed to submit request.");
                          }
                        } finally {
                          setIsSubmittingAsst(false);
                        }
                      }}
                    >
                      Submit Assistance Request
                    </Button>
                  </div>
                </div>
              </CardContent>
            </Card>
          )}

          {/* Assistance Requests & Progress List */}
          {assistanceRequests.length === 0 ? (
            <Card className="border-[#DCE7F0] bg-white shadow-card">
              <CardContent className="p-8 text-center text-xs text-[#71849A]">
                No assistance requests submitted for this case yet. Use the form above to request help from a verified responder.
              </CardContent>
            </Card>
          ) : (
            assistanceRequests.map((req) => (
              <Card key={req.id} className="border-[#DCE7F0] bg-white shadow-card overflow-hidden">
                <CardHeader className="bg-[#F1F6FB]/70 border-b border-[#DCE7F0] pb-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <CardTitle className="text-sm font-bold text-[#172F4D]">
                        Assistance Request #{req.id}
                      </CardTitle>
                      <CardDescription className="text-[11px] text-[#71849A]">
                        Submitted {formatDateTime(req.created_at)} • Urgency: {req.urgency_level}
                      </CardDescription>
                    </div>
                    <Badge
                      variant={
                        req.status === "COMPLETED" || req.status === "ACCEPTED"
                          ? "success"
                          : req.status === "REJECTED"
                          ? "crimson"
                          : req.status === "IN_PROGRESS"
                          ? "default"
                          : "gold"
                      }
                    >
                      {req.status}
                    </Badge>
                  </div>
                </CardHeader>
                <CardContent className="p-5 space-y-5">
                  <div className="p-3 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] text-xs text-[#172F4D]">
                    <span className="font-bold block text-[11px] text-[#71849A] mb-1">Your Request Message</span>
                    {req.victim_message}
                  </div>

                  {req.progress_summary && (
                    <div className="p-3 rounded-xl bg-[#E1F1FB] border border-[#DCE7F0] text-xs text-[#172F4D]">
                      <span className="font-bold block text-[11px] text-[#477DA8] mb-0.5">Latest Progress Update</span>
                      {req.progress_summary}
                    </div>
                  )}

                  {req.assigned_helper && (
                    <div className="p-4 rounded-xl bg-emerald-50/70 border border-emerald-200 space-y-1">
                      <p className="text-xs font-bold text-emerald-900">
                        Assigned Helper: {req.assigned_helper.full_name}
                      </p>
                      <p className="text-[11px] text-emerald-800">
                        {req.assigned_helper.helper_organization || "Verified Responder"} •{" "}
                        {req.assigned_helper.helper_specialization || "Cyber Fraud Support"}
                      </p>
                    </div>
                  )}

                  {req.proposals.length > 0 && (
                    <div className="space-y-2">
                      <p className="text-xs font-bold text-[#172F4D]">Helper Action Proposals</p>
                      {req.proposals.map((prop) => (
                        <div key={prop.id} className="p-3.5 rounded-xl bg-white border border-[#DCE7F0] space-y-1.5">
                          <div className="flex items-center justify-between text-[11px]">
                            <span className="font-bold text-[#172F4D]">{prop.helper_name}</span>
                            <span className="font-mono text-[#477DA8]">Timeline: {prop.estimated_timeline}</span>
                          </div>
                          <p className="text-xs text-[#172F4D] whitespace-pre-wrap">{prop.proposed_actions}</p>
                          {prop.guidance_notes && (
                            <p className="text-[11px] text-[#71849A]">Guidance: {prop.guidance_notes}</p>
                          )}
                        </div>
                      ))}
                    </div>
                  )}

                  {req.support_notes.length > 0 && (
                    <div className="space-y-2">
                      <p className="text-xs font-bold text-[#172F4D]">Helper Support Notes</p>
                      {req.support_notes.map((n) => (
                        <div key={n.id} className="p-3 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] text-xs">
                          <div className="flex justify-between text-[10px] text-[#71849A] mb-1">
                            <span className="font-bold text-[#172F4D]">{n.author_name}</span>
                            <span>{formatDateTime(n.created_at)}</span>
                          </div>
                          <p className="text-[#172F4D]">{n.note_text}</p>
                        </div>
                      ))}
                    </div>
                  )}

                  {req.assigned_helper_id && (
                    <div className="space-y-3 pt-2 border-t border-[#DCE7F0]">
                      <p className="text-xs font-bold text-[#172F4D]">Communication with Assigned Helper</p>
                      <div className="space-y-2 max-h-56 overflow-y-auto">
                        {req.messages.length === 0 ? (
                          <p className="text-[11px] text-[#71849A]">No messages yet. Say hello or share updates below.</p>
                        ) : (
                          req.messages.map((m) => (
                            <div
                              key={m.id}
                              className={`p-2.5 rounded-xl text-xs ${
                                m.sender_role === "VICTIM"
                                  ? "bg-[#172F4D] text-white ml-8"
                                  : "bg-[#F1F6FB] text-[#172F4D] mr-8 border border-[#DCE7F0]"
                              }`}
                            >
                              <div className="flex justify-between text-[10px] opacity-80 mb-0.5">
                                <span className="font-bold">{m.sender_name} ({m.sender_role})</span>
                                <span>{formatDateTime(m.created_at)}</span>
                              </div>
                              <p>{m.message_text}</p>
                            </div>
                          ))
                        )}
                      </div>
                      <div className="flex gap-2">
                        <input
                          type="text"
                          value={chatInput}
                          onChange={(e) => setChatInput(e.target.value)}
                          placeholder="Write a message to your assigned helper..."
                          className="flex-1 px-3 py-2 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] text-xs text-[#172F4D]"
                        />
                        <Button
                          variant="primary"
                          size="sm"
                          isLoading={isSendingChat}
                          className="bg-[#172F4D] hover:bg-[#1D3B60] text-white text-xs font-bold"
                          onClick={async () => {
                            if (!chatInput.trim()) return;
                            setIsSendingChat(true);
                            try {
                              const res = await sendAssistanceMessage(req.id, chatInput, token);
                              if (res.success && res.data) {
                                setAssistanceRequests((prev) =>
                                  prev.map((item) => (item.id === req.id ? res.data! : item))
                                );
                                setChatInput("");
                              } else {
                                showNotification("error", res.error?.message || "Failed to send message.");
                              }
                            } finally {
                              setIsSendingChat(false);
                            }
                          }}
                        >
                          <Send className="w-3.5 h-3.5 mr-1" />
                          Send
                        </Button>
                      </div>
                    </div>
                  )}
                </CardContent>
              </Card>
            ))
          )}
        </div>
      )}
    </div>
  );
}
