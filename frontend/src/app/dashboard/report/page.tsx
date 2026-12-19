"use client";

import React, { useState, useRef, useEffect } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { 
  ShieldAlert, 
  UploadCloud, 
  FileText, 
  Trash2, 
  CheckCircle2, 
  AlertCircle, 
  ShieldCheck, 
  Clock, 
  Eye, 
  X, 
  ArrowRight, 
  Sparkles, 
  RefreshCw, 
  CheckCircle, 
  AlertTriangle, 
  Terminal, 
  Copy, 
  ChevronDown, 
  ChevronUp,
  Download,
  Edit3
} from "lucide-react";
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { VoiceReader } from "@/components/ui/voice-reader";
import { GoldenHourTimer } from "@/components/dashboard/golden-hour-timer";
import { parseExtractedDateTimeToLocalInput, localInputToUtcIso } from "@/lib/datetime";
import { useAuth } from "@/context/auth-context";
import { useLanguage } from "@/context/language-context";
import {
  analyzeEvidenceIntake,
  createFraudCase,
  generateCaseComplaints,
  confirmCaseDetails,
  getComplaintPdfDownloadUrl,
  checkPayeeUpi
} from "@/lib/api-client";
import { IntakeAnalysisResult, FraudCaseDetail, CaseComplaintBundle, GeneratedDocument, UpiCheckResponse } from "@/types";

interface QueuedFile {
  id: string;
  file: File;
  previewUrl: string;
}

export default function ReportFraudPage() {
  const router = useRouter();
  const { user, token } = useAuth();
  const { t, formatCurrency, formatDateTime } = useLanguage();

  // Step 1: Upload Screenshots state
  const [queuedFiles, setQueuedFiles] = useState<QueuedFile[]>([]);
  const [dragActive, setDragActive] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);

  // Step 2 & 3: AI Extraction state
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [extractionStage, setExtractionStage] = useState<number>(0);
  const [analysisProgress, setAnalysisProgress] = useState("");
  const [intakeResult, setIntakeResult] = useState<IntakeAnalysisResult | null>(null);
  const stageTimersRef = useRef<NodeJS.Timeout[]>([]);

  // Step 2: Editable/Confirmable 5 Mandatory Extracted Fields + Timestamp
  const [confirmedUtr, setConfirmedUtr] = useState<string>("");
  const [confirmedVpa, setConfirmedVpa] = useState<string>("");
  const [upiCheckResult, setUpiCheckResult] = useState<UpiCheckResponse | null>(null);
  const [isCheckingUpi, setIsCheckingUpi] = useState<boolean>(false);
  const [confirmedDate, setConfirmedDate] = useState<string>("");
  const [confirmedTime, setConfirmedTime] = useState<string>("");
  const [confirmedBank, setConfirmedBank] = useState<string>("");
  const [confirmedLocalTs, setConfirmedLocalTs] = useState<string>("");
  const [extractionConfirmed, setExtractionConfirmed] = useState<boolean>(false);
  const [isEditingExtracted, setIsEditingExtracted] = useState<boolean>(false);

  // Step 4 & 5: Incident Details & Manual Defrauded Amount
  const [amountDefrauded, setAmountDefrauded] = useState<string>("");
  const [customTitle, setCustomTitle] = useState<string>("");
  const [customDescription, setCustomDescription] = useState<string>("");
  const [selectedCategory, setSelectedCategory] = useState<string>("");

  // Developer Diagnostics State
  const [showDiagnostics, setShowDiagnostics] = useState(false);
  const [copiedDiagnostics, setCopiedDiagnostics] = useState(false);

  // Step 6: Case Submission & 5-Doc Pack Generation Timing (<60s)
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [elapsedMs, setElapsedMs] = useState<number>(0);
  const [extractionDurationMs, setExtractionDurationMs] = useState<number>(0);
  const [totalPipelineSeconds, setTotalPipelineSeconds] = useState<number | null>(null);
  const [generationStatusLabel, setGenerationStatusLabel] = useState<string>("");
  const [createdCase, setCreatedCase] = useState<FraudCaseDetail | null>(null);
  const [generatedBundle, setGeneratedBundle] = useState<CaseComplaintBundle | null>(null);
  const [previewDoc, setPreviewDoc] = useState<GeneratedDocument | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [submitErrorMsg, setSubmitErrorMsg] = useState<string | null>(null);

  useEffect(() => {
    const trimmed = confirmedVpa.trim();
    if (!trimmed || !trimmed.includes("@") || trimmed.length < 5) {
      setUpiCheckResult(null);
      return;
    }
    const timer = setTimeout(async () => {
      setIsCheckingUpi(true);
      try {
        const res = await checkPayeeUpi(trimmed, undefined, token);
        if (res.success && res.data) {
          setUpiCheckResult(res.data);
        }
      } finally {
        setIsCheckingUpi(false);
      }
    }, 350);
    return () => clearTimeout(timer);
  }, [confirmedVpa, token]);

  // Live elapsed timer during extraction or complaint pack generation
  useEffect(() => {
    if (!isAnalyzing && !isSubmitting) return;
    const t0 = performance.now();
    const id = setInterval(() => {
      setElapsedMs(performance.now() - t0);
    }, 100);
    return () => clearInterval(id);
  }, [isAnalyzing, isSubmitting]);

  const parseToLocalInput = (dateStr?: string | null, timeStr?: string | null, combined?: string | null): string => {
    return parseExtractedDateTimeToLocalInput(dateStr, timeStr, combined);
  };

  const updateConfirmedTransactionDateTime = (date: string, time: string) => {
    setConfirmedLocalTs(parseToLocalInput(date, time));
  };

  // Image Preview Modal
  const [previewModalUrl, setPreviewModalUrl] = useState<string | null>(null);
  const [previewModalName, setPreviewModalName] = useState<string>("");

  const EXTRACTION_STAGES = [
    { step: 1, label: t("report.stage_uploading", "Uploading evidence") },
    { step: 2, label: t("report.stage_processing", "Processing image") },
    { step: 3, label: t("report.stage_ocr", "Extracting text using OCR") },
    { step: 4, label: t("report.stage_claude", "Analysing screenshot using Claude Vision") },
    { step: 5, label: t("report.stage_validating", "Validating extracted transaction details") },
    { step: 6, label: t("report.stage_displaying", "Displaying extraction results") },
  ];

  const handleDrag = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    if (e.type === "dragenter" || e.type === "dragover") {
      setDragActive(true);
    } else if (e.type === "dragleave") {
      setDragActive(false);
    }
  };

  const handleFilesSelected = (fileList: FileList | File[]) => {
    const allowed = ["image/png", "image/jpeg", "image/jpg", "image/webp", "application/pdf"];
    const maxSizeBytes = 15 * 1024 * 1024;
    const newItems: QueuedFile[] = [];

    Array.from(fileList).forEach((file) => {
      if (!allowed.includes(file.type.toLowerCase())) {
        setErrorMsg(`"${file.name}" is not supported. Supported: PNG, JPG, JPEG, WEBP, PDF.`);
        return;
      }
      if (file.size > maxSizeBytes) {
        setErrorMsg(`"${file.name}" exceeds 15MB limit.`);
        return;
      }
      const previewUrl = file.type.startsWith("image/") ? URL.createObjectURL(file) : "";
      newItems.push({
        id: `file_${Date.now()}_${Math.random().toString(36).substring(2, 7)}`,
        file,
        previewUrl,
      });
    });

    if (newItems.length > 0) {
      setQueuedFiles((prev) => [...prev, ...newItems]);
      setErrorMsg(null);
    }
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setDragActive(false);
    if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
      handleFilesSelected(e.dataTransfer.files);
    }
  };

  const removeFile = (id: string) => {
    setQueuedFiles((prev) => prev.filter((item) => item.id !== id));
  };

  // Trigger AI Extraction on Uploaded Screenshots
  const handleExtractWithAI = async () => {
    if (queuedFiles.length === 0) {
      setErrorMsg(t("report.no_files_warning", "Please select at least one fraud screenshot to analyze."));
      return;
    }

    stageTimersRef.current.forEach((t) => clearTimeout(t));
    stageTimersRef.current = [];

    setErrorMsg(null);
    setSubmitErrorMsg(null);
    setIsAnalyzing(true);
    setExtractionStage(1);
    setAnalysisProgress(t("report.stage_uploading", "Uploading evidence screenshots to secure processing engine..."));

    stageTimersRef.current.push(
      setTimeout(() => {
        setExtractionStage(2);
        setAnalysisProgress(t("report.stage_processing", "Processing original image with orientation and contrast enhancement..."));
      }, 500)
    );

    stageTimersRef.current.push(
      setTimeout(() => {
        setExtractionStage(3);
        setAnalysisProgress(t("report.stage_ocr", "Extracting text via Windows Native / PaddleOCR engine..."));
      }, 1200)
    );

    stageTimersRef.current.push(
      setTimeout(() => {
        setExtractionStage(4);
        setAnalysisProgress(t("report.stage_claude", "Analysing screenshot context via Claude Vision..."));
      }, 2000)
    );

    stageTimersRef.current.push(
      setTimeout(() => {
        setExtractionStage(5);
        setAnalysisProgress(t("report.stage_validating", "Validating extracted transaction details & sensitive data redactions..."));
      }, 2800)
    );

    try {
      const tExtractStart = performance.now();
      const filesToUpload = queuedFiles.map((q) => q.file);
      const res = await analyzeEvidenceIntake(filesToUpload, token);
      const extractMs = performance.now() - tExtractStart;
      setExtractionDurationMs(extractMs);

      stageTimersRef.current.forEach((t) => clearTimeout(t));
      stageTimersRef.current = [];

      if (!res.success || !res.data) {
        throw new Error(res.error?.message || "Failed to extract incident details from screenshots.");
      }

      setExtractionStage(6);
      setAnalysisProgress(t("report.stage_displaying", "Displaying extraction results."));

      setIntakeResult(res.data);
      setCustomTitle(res.data.incident_title);
      setCustomDescription(res.data.incident_description);
      setSelectedCategory(res.data.scam_category);
      setConfirmedUtr(res.data.transaction_id_utr || "");
      setConfirmedVpa(res.data.beneficiary_upi_id || "");
      setConfirmedDate(res.data.transaction_date || "");
      setConfirmedTime(res.data.transaction_time || "");
      setConfirmedBank(res.data.beneficiary_bank || "");
      setConfirmedLocalTs(parseToLocalInput(res.data.transaction_date, res.data.transaction_time, res.data.transaction_date_time));
      setExtractionConfirmed(false);
      setIsEditingExtracted(Boolean(res.data.requires_manual_verification));
      if (res.data.suggested_amount) {
        setAmountDefrauded(String(res.data.suggested_amount));
      } else {
        setAmountDefrauded("");
      }
    } catch (err: any) {
      stageTimersRef.current.forEach((t) => clearTimeout(t));
      stageTimersRef.current = [];
      setExtractionStage(0);
      setErrorMsg(err.message || "AI extraction failed. Please try again or re-upload clear screenshots.");
    } finally {
      setIsAnalyzing(false);
    }
  };

  // Submit Fraud Case & Automatically Generate Complete 5-Doc Complaint Pack (<60s)
  const handleSubmitCase = async () => {
    setSubmitErrorMsg(null);
    if (!intakeResult) {
      setSubmitErrorMsg("Please upload screenshots and run AI extraction first.");
      return;
    }

    if (!extractionConfirmed) {
      setSubmitErrorMsg("Please confirm the reviewed transaction details checkbox below before generating the complaint pack.");
      return;
    }

    const numAmount = parseFloat(amountDefrauded);
    if (isNaN(numAmount) || numAmount <= 0) {
      setSubmitErrorMsg("Please enter the valid defrauded amount (INR) debited from your account in Step 3.");
      return;
    }

    let resolvedUtcIso: string | undefined = undefined;
    if (confirmedLocalTs) {
      try {
        resolvedUtcIso = localInputToUtcIso(confirmedLocalTs);
      } catch (tsErr: any) {
        setSubmitErrorMsg(tsErr?.message || "Invalid confirmed incident date and time.");
        return;
      }
    }

    setIsSubmitting(true);
    setErrorMsg(null);
    setSubmitErrorMsg(null);
    setGenerationStatusLabel("Saving fraud case and preserved screenshots...");
    const tPackStart = performance.now();

    try {
      const evidenceIds = intakeResult.uploaded_evidence.map((e) => e.evidence_id);
      const rawTitle = (customTitle || intakeResult.incident_title || "UPI Fraud Incident").trim();
      const safeTitle = rawTitle.length >= 3 ? rawTitle : "UPI Fraud Incident";
      const rawDesc = (customDescription || intakeResult.incident_description || "").trim();
      const safeDesc =
        rawDesc.length >= 10
          ? rawDesc
          : "Unauthorized UPI payment incident reported via uploaded screenshot evidence.";

      const payload = {
        title: safeTitle,
        fraud_category: selectedCategory || intakeResult.scam_category,
        fraud_description: safeDesc,
        incident_date: resolvedUtcIso || (confirmedDate && confirmedTime ? `${confirmedDate}, ${confirmedTime}` : intakeResult.transaction_date_time || undefined),
        transaction_date: confirmedDate || undefined,
        transaction_time: confirmedTime || undefined,
        incident_timestamp_utc: resolvedUtcIso,
        incident_timestamp_confirmed: Boolean(resolvedUtcIso),
        extraction_confirmed: extractionConfirmed,
        amount_lost: numAmount,
        transaction_id_utr: confirmedUtr.trim() || undefined,
        beneficiary_upi_id: confirmedVpa.trim() || undefined,
        beneficiary_bank: confirmedBank.trim() || undefined,
        beneficiary_name: intakeResult.beneficiary_name || undefined,
        sender_upi_id: intakeResult.sender_upi_id || undefined,
        app_used: intakeResult.app_used || undefined,
        fraudster_phone: intakeResult.fraudster_phone || undefined,
        preferred_language: user?.preferred_language || "en",
        contact_phone: user?.phone_number || "",
        contact_email: user?.email || "",
        evidence_ids: evidenceIds,
      };

      const res = await createFraudCase(payload, token);
      if (!res.success || !res.data) {
        throw new Error(res.error?.message || "Failed to create fraud case.");
      }

      const newCase = res.data;
      setGenerationStatusLabel("Generating all 5 legal complaint pack documents...");

      const targetLang = (user?.preferred_language as "en" | "te" | "hi") || "en";
      const bundleRes = await generateCaseComplaints(newCase.id, targetLang, true, token);
      if (!bundleRes.success || !bundleRes.data) {
        throw new Error(bundleRes.error?.message || "Failed to generate the 5-document complaint pack.");
      }

      const requiredDocs = [
        "HELPLINE_1930_SCRIPT",
        "CYBERCRIME_PORTAL_DRAFT",
        "BANK_FRAUD_COMPLAINT",
        "BANK_FREEZE_REQUEST",
        "SUPPORTING_EVIDENCE_SUMMARY",
      ];
      const missingDocs = requiredDocs.filter((k) => !bundleRes.data?.documents?.[k]);
      if (missingDocs.length > 0) {
        throw new Error(`Incomplete complaint pack generation (missing: ${missingDocs.join(", ")}).`);
      }

      const packMs = performance.now() - tPackStart;
      const totalSec = Number(((extractionDurationMs + packMs) / 1000).toFixed(2));
      setTotalPipelineSeconds(totalSec);
      setGeneratedBundle(bundleRes.data);
      setCreatedCase(newCase);
    } catch (err: any) {
      setSubmitErrorMsg(err.message || "Failed to create fraud case and complaint pack.");
    } finally {
      setIsSubmitting(false);
      setGenerationStatusLabel("");
    }
  };

  return (
    <div className="space-y-8 max-w-5xl mx-auto animate-fadeIn pb-16">
      {/* Top Banner / Heading */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl sm:text-3xl font-extrabold text-[#172F4D] tracking-tight">
            {t("report.page_title", "Report a Cyber Fraud Incident")}
          </h1>
          <p className="text-xs sm:text-sm text-[#71849A] mt-1">
            {t(
              "report.page_subtitle",
              "Upload screenshots of your UPI receipts, bank debits, or scammer chats. Our AI extracts transaction parameters automatically."
            )}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Badge className="bg-[#E1F1FB] text-[#172F4D] border-[#DCE7F0] px-3 py-1 flex items-center gap-1.5 font-semibold text-xs">
            <Clock className="w-3.5 h-3.5 text-[#172F4D]" />
            {t("cases.golden_hour_active", "Golden Hour Protocol Active")}
          </Badge>
        </div>
      </div>

      {/* Error Message with Retry Action */}
      {errorMsg && (
        <div className="p-4 rounded-xl bg-red-50 border border-red-200 text-red-900 text-xs sm:text-sm flex flex-col sm:flex-row sm:items-center justify-between gap-3 shadow-sm">
          <div className="flex items-start gap-3">
            <AlertCircle className="w-5 h-5 shrink-0 text-red-600 mt-0.5" />
            <div className="space-y-0.5">
              <span className="font-bold text-red-900">Extraction Error</span>
              <p className="text-red-700">{errorMsg}</p>
            </div>
          </div>
          {queuedFiles.length > 0 && !isAnalyzing && (
            <Button
              type="button"
              size="sm"
              onClick={handleExtractWithAI}
              className="bg-red-600 hover:bg-red-700 text-white font-semibold text-xs px-3.5 py-1.5 shrink-0 flex items-center justify-center gap-1.5 rounded-lg shadow-sm"
            >
              <RefreshCw className="w-3.5 h-3.5" />
              {t("common.refresh", "Retry AI Extraction")}
            </Button>
          )}
        </div>
      )}

      {/* Case Created & 5-Document Complaint Pack Ready Card */}
      {createdCase && generatedBundle ? (
        <div className="space-y-6 animate-fadeIn">
          <GoldenHourTimer
            caseNumber={createdCase.case_number}
            incidentTimestampUtc={createdCase.incident_timestamp_utc}
            incidentTimestampConfirmed={createdCase.incident_timestamp_confirmed}
            onConfirmTimestamp={async (utcIso) => {
              const upd = await confirmCaseDetails(
                createdCase.id,
                { incident_timestamp_utc: utcIso, incident_timestamp_confirmed: true },
                token
              );
              if (!upd.success || !upd.data) {
                throw new Error(upd.error?.message || "Failed to update incident timestamp.");
              }
              setCreatedCase(upd.data);
            }}
          />

          <Card className="border-[#DCE7F0] shadow-sm bg-white overflow-hidden">
            <div className="bg-[#E1F1FB] p-6 border-b border-[#DCE7F0]">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                <div className="flex items-center gap-3">
                  <div className="w-12 h-12 rounded-2xl bg-[#172F4D] flex items-center justify-center text-white">
                    <CheckCircle2 className="w-6 h-6 text-emerald-400" />
                  </div>
                  <div>
                    <h3 className="text-lg font-bold text-[#172F4D]">
                      {t("report.case_created_success", "Case Registered & All 5 Complaint Pack Documents Ready")}
                    </h3>
                    <p className="text-xs text-[#71849A]">
                      {t("table.case_id", "Case Reference")}:{" "}
                      <span className="font-semibold text-[#172F4D]">{createdCase.case_number}</span>
                    </p>
                  </div>
                </div>
                <Badge className="bg-emerald-100 text-emerald-900 border-emerald-300 font-mono text-xs px-3 py-1">
                  Generated in {totalPipelineSeconds ?? generatedBundle.generation_duration_seconds?.toFixed(2) ?? "<1"}s (Target &lt; 60s)
                </Badge>
              </div>
            </div>
            <CardContent className="p-6 space-y-6">
              <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-5 gap-3">
                <div className="p-3.5 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0]">
                  <span className="text-[11px] font-medium text-[#71849A] uppercase tracking-wider block">
                    {t("report.amount_label", "Amount Defrauded")}
                  </span>
                  <span className="text-base font-bold text-[#172F4D] mt-1 block">
                    {formatCurrency(createdCase.amount_lost)}
                  </span>
                </div>
                <div className="p-3.5 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0]">
                  <span className="text-[11px] font-medium text-[#71849A] uppercase tracking-wider block">
                    {t("report.extracted_utr", "12-Digit UTR")}
                  </span>
                  <span className="text-sm font-bold text-[#172F4D] mt-1 block font-mono">
                    {createdCase.transaction_id_utr || "Not found in uploaded evidence"}
                  </span>
                </div>
                <div className="p-3.5 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0]">
                  <span className="text-[11px] font-medium text-[#71849A] uppercase tracking-wider block">
                    Date &amp; Time
                  </span>
                  <span className="text-xs font-semibold text-[#172F4D] mt-1 block font-mono">
                    {createdCase.transaction_date || "Not found"} {createdCase.transaction_time ? `• ${createdCase.transaction_time}` : ""}
                  </span>
                </div>
                <div className="p-3.5 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0]">
                  <span className="text-[11px] font-medium text-[#71849A] uppercase tracking-wider block">
                    {t("report.extracted_vpa", "Payee UPI VPA")}
                  </span>
                  <span className="text-xs font-semibold text-[#172F4D] mt-1 block truncate font-mono">
                    {createdCase.beneficiary_upi_id || "Not found in uploaded evidence"}
                  </span>
                </div>
                <div className="p-3.5 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0]">
                  <span className="text-[11px] font-medium text-[#71849A] uppercase tracking-wider block">
                    {t("cases.evidence_items", "Evidence Preserved")}
                  </span>
                  <span className="text-base font-bold text-[#172F4D] mt-1 block">
                    {createdCase.evidence_count} file(s)
                  </span>
                </div>
              </div>

              {/* All 5 Documents Ready for Preview, Edit & PDF Download */}
              <div className="space-y-3">
                <div className="flex items-center justify-between">
                  <h4 className="text-sm font-bold text-[#172F4D]">
                    Documents Ready (5/5 Complete Complaint Pack)
                  </h4>
                  <Link href={`/dashboard/cases/${createdCase.id}/complaints`} className="text-xs font-bold text-[#172F4D] hover:underline">
                    Open Full Complaint Studio &rarr;
                  </Link>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                  {Object.values(generatedBundle.documents).map((doc) => (
                    <div key={doc.doc_type} className="p-4 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] flex flex-col justify-between gap-3">
                      <div>
                        <div className="flex items-center justify-between gap-2">
                          <span className="text-xs font-bold text-[#172F4D]">{doc.title}</span>
                          <Badge variant="success" className="text-[10px]">Ready</Badge>
                        </div>
                        <p className="text-[10px] text-[#71849A] font-mono mt-1">
                          Generated: {formatDateTime(doc.generated_at)}
                        </p>
                      </div>
                      <div className="flex items-center justify-between gap-2 pt-2 border-t border-[#DCE7F0]">
                        <Button
                          type="button"
                          size="sm"
                          variant="outline"
                          onClick={() => setPreviewDoc(doc)}
                          className="text-xs bg-white border-[#DCE7F0] text-[#172F4D]"
                        >
                          <Eye className="w-3.5 h-3.5 mr-1" />
                          Preview
                        </Button>
                        <a
                          href={getComplaintPdfDownloadUrl(createdCase.id, doc.doc_type, generatedBundle.language, token)}
                          target="_blank"
                          rel="noreferrer"
                          download
                        >
                          <Button type="button" size="sm" className="bg-[#172F4D] text-white hover:bg-[#1D3B60] text-xs">
                            <Download className="w-3.5 h-3.5 mr-1" />
                            Download PDF
                          </Button>
                        </a>
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              <div className="p-4 rounded-xl bg-amber-50 border border-amber-200 text-amber-900 text-xs sm:text-sm flex items-start gap-3">
                <AlertTriangle className="w-5 h-5 shrink-0 text-amber-600 mt-0.5" />
                <p className="font-semibold text-amber-900">
                  GoldenHour does not auto-submit complaints to authorities or banks. Please review, download, and submit directly via 1930, cybercrime.gov.in, and your bank.
                </p>
              </div>

              <div className="flex flex-col sm:flex-row gap-3 pt-2">
                <Button
                  onClick={() => router.push(`/dashboard/cases/${createdCase.id}`)}
                  className="w-full sm:w-auto bg-[#172F4D] hover:bg-[#263F61] text-white font-semibold px-6 py-2.5 rounded-xl flex items-center justify-center gap-2 shadow-sm"
                >
                  Open Fraud Case Details &amp; Documents Ready
                  <ArrowRight className="w-4 h-4" />
                </Button>
                <Button
                  variant="outline"
                  onClick={() => router.push("/dashboard/emergency")}
                  className="w-full sm:w-auto border-[#DCE7F0] text-[#172F4D] hover:bg-[#F1F6FB] px-6 py-2.5 rounded-xl font-medium"
                >
                  Open Emergency &amp; Tracking Console
                </Button>
              </div>
            </CardContent>
          </Card>

          {previewDoc && (
            <div className="fixed inset-0 z-50 bg-black/50 backdrop-blur-xs flex items-center justify-center p-4">
              <div className="bg-white rounded-2xl max-w-2xl w-full border border-[#DCE7F0] shadow-xl overflow-hidden flex flex-col max-h-[85vh]">
                <div className="p-4 border-b border-[#DCE7F0] bg-[#F1F6FB] flex items-center justify-between">
                  <h3 className="text-sm font-bold text-[#172F4D]">{previewDoc.title}</h3>
                  <button onClick={() => setPreviewDoc(null)} className="p-1 text-slate-500 hover:text-slate-800">
                    <X className="w-5 h-5" />
                  </button>
                </div>
                <div className="p-5 overflow-y-auto font-mono text-xs text-[#172F4D] whitespace-pre-wrap leading-relaxed">
                  {previewDoc.content}
                </div>
                <div className="p-4 border-t border-[#DCE7F0] flex justify-end gap-2">
                  <Link href={`/dashboard/cases/${createdCase.id}/complaints`}>
                    <Button variant="outline" size="sm" className="text-xs">Edit in Studio</Button>
                  </Link>
                  <Button size="sm" onClick={() => setPreviewDoc(null)} className="bg-[#172F4D] text-white text-xs">Close</Button>
                </div>
              </div>
            </div>
          )}
        </div>
      ) : (
        <>
          {/* STEP 1: SCREENSHOT UPLOAD AS MAIN INPUT */}
          <Card className="border-[#DCE7F0] shadow-sm bg-white overflow-hidden">
            <CardHeader className="bg-[#F1F6FB]/70 border-b border-[#DCE7F0] pb-4">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-3">
                  <div className="w-8 h-8 rounded-xl bg-[#172F4D] text-white flex items-center justify-center font-bold text-sm">
                    1
                  </div>
                  <div>
                    <CardTitle className="text-base sm:text-lg font-bold text-[#172F4D]">
                      {t("report.step1_title", "Upload Fraud Screenshots & Evidence")}
                    </CardTitle>
                    <CardDescription className="text-xs text-[#71849A]">
                      {t("report.step1_desc", "Upload UPI payment receipts, bank debit SMS, or WhatsApp conversations.")}
                    </CardDescription>
                  </div>
                </div>
                <Badge className="bg-white text-[#172F4D] border-[#DCE7F0] text-[11px] font-semibold">
                  {t("common.active", "Primary Input")}
                </Badge>
              </div>
            </CardHeader>

            <CardContent className="p-6 space-y-6">
              {/* Drag and Drop Zone */}
              <div
                onDragEnter={handleDrag}
                onDragOver={handleDrag}
                onDragLeave={handleDrag}
                onDrop={handleDrop}
                onClick={() => fileInputRef.current?.click()}
                className={`border-2 border-dashed rounded-2xl p-8 sm:p-10 text-center cursor-pointer transition-all duration-200 ${
                  dragActive
                    ? "border-[#172F4D] bg-[#E1F1FB]"
                    : "border-[#DCE7F0] hover:border-[#172F4D] bg-[#F1F6FB]/40 hover:bg-[#E1F1FB]/30"
                }`}
              >
                <input
                  ref={fileInputRef}
                  type="file"
                  multiple
                  accept="image/png,image/jpeg,image/jpg,image/webp,application/pdf"
                  className="hidden"
                  onChange={(e) => {
                    if (e.target.files) handleFilesSelected(e.target.files);
                  }}
                />
                <div className="w-14 h-14 rounded-2xl bg-[#E1F1FB] border border-[#DCE7F0] flex items-center justify-center mx-auto mb-4 text-[#172F4D]">
                  <UploadCloud className="w-7 h-7 text-[#172F4D]" />
                </div>
                <h3 className="text-sm sm:text-base font-bold text-[#172F4D]">
                  {t("report.drag_drop_text", "Drop fraud screenshots here, or click to browse")}
                </h3>
                <p className="text-xs text-[#71849A] mt-1 max-w-md mx-auto">
                  {t(
                    "report.file_support",
                    "Supports PhonePe, Google Pay, Paytm, BHIM, bank statements, SMS alerts, and WhatsApp chat screenshots (PNG, JPG, PDF up to 15MB)."
                  )}
                </p>
                <div className="flex items-center justify-center gap-4 mt-4 text-[11px] text-[#71849A]">
                  <span className="flex items-center gap-1">
                    <ShieldCheck className="w-3.5 h-3.5 text-emerald-600" /> End-to-End Encrypted
                  </span>
                  <span>•</span>
                  <span>Zero Credentials Stored</span>
                  <span>•</span>
                  <span>Automatic Redaction</span>
                </div>
              </div>

              {/* Uploaded Files Queue Preview */}
              {queuedFiles.length > 0 && (
                <div className="space-y-3 pt-2">
                  <div className="flex items-center justify-between">
                    <h4 className="text-xs font-bold text-[#172F4D] uppercase tracking-wider">
                      {t("report.queued_files", "Selected Evidence Files")} ({queuedFiles.length})
                    </h4>
                    <button
                      type="button"
                      onClick={() => setQueuedFiles([])}
                      className="text-xs text-red-600 hover:text-red-700 font-medium"
                    >
                      {t("common.delete", "Clear all")}
                    </button>
                  </div>

                  <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-3">
                    {queuedFiles.map((item) => (
                      <div
                        key={item.id}
                        className="p-3 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] flex items-center gap-3 relative group"
                      >
                        {item.previewUrl ? (
                          <div
                            onClick={() => {
                              setPreviewModalUrl(item.previewUrl);
                              setPreviewModalName(item.file.name);
                            }}
                            className="w-12 h-12 rounded-lg bg-white border border-[#DCE7F0] overflow-hidden shrink-0 cursor-pointer relative"
                          >
                            <img
                              src={item.previewUrl}
                              alt={item.file.name}
                              className="w-full h-full object-cover"
                            />
                            <div className="absolute inset-0 bg-black/30 opacity-0 group-hover:opacity-100 flex items-center justify-center transition-opacity">
                              <Eye className="w-3.5 h-3.5 text-white" />
                            </div>
                          </div>
                        ) : (
                          <div className="w-12 h-12 rounded-lg bg-[#E1F1FB] border border-[#DCE7F0] flex items-center justify-center shrink-0 text-[#172F4D]">
                            <FileText className="w-5 h-5 text-[#172F4D]" />
                          </div>
                        )}
                        <div className="flex-1 min-w-0">
                          <p className="text-xs font-semibold text-[#172F4D] truncate">
                            {item.file.name}
                          </p>
                          <p className="text-[11px] text-[#71849A]">
                            {(item.file.size / 1024).toFixed(1)} KB
                          </p>
                        </div>
                        <button
                          type="button"
                          onClick={() => removeFile(item.id)}
                          className="p-1.5 rounded-lg hover:bg-white text-[#71849A] hover:text-red-600 transition-colors"
                          title="Remove file"
                        >
                          <Trash2 className="w-4 h-4" />
                        </button>
                      </div>
                    ))}
                  </div>

                  {/* Extract with AI Action Button */}
                  <div className="pt-3">
                    <Button
                      type="button"
                      disabled={isAnalyzing}
                      onClick={handleExtractWithAI}
                      className="w-full sm:w-auto bg-[#172F4D] hover:bg-[#263F61] text-white font-semibold px-6 py-2.5 rounded-xl flex items-center justify-center gap-2 shadow-sm transition-all"
                    >
                      {isAnalyzing ? (
                        <>
                          <RefreshCw className="w-4 h-4 animate-spin" />
                          {t("report.extracting", "Analyzing Screenshots with AI...")}
                        </>
                      ) : (
                        <>
                          <Sparkles className="w-4 h-4 text-sky-300" />
                          {t("report.extract_button", "Extract Fraud Details with AI")}
                        </>
                      )}
                    </Button>
                  </div>
                </div>
              )}

              {/* Progress Indicator with 6 Sequential Extraction Stages */}
              {isAnalyzing && (
                <div className="p-5 rounded-2xl bg-[#E1F1FB] border border-[#DCE7F0] space-y-4 shadow-sm animate-fadeIn">
                  <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                    <div className="flex items-center gap-2.5">
                      <RefreshCw className="w-5 h-5 text-[#172F4D] animate-spin shrink-0" />
                      <div>
                        <p className="text-sm font-bold text-[#172F4D]">
                          {t("report.step2_title", "AI Evidence Extraction Pipeline Active")}
                        </p>
                        <p className="text-xs text-[#71849A]">
                          {analysisProgress}
                        </p>
                      </div>
                    </div>
                    <span className="text-xs font-semibold text-[#172F4D] bg-white px-3 py-1 rounded-full border border-[#DCE7F0] shrink-0 self-start sm:self-auto shadow-2xs font-mono">
                      {t("common.next", "Stage")} {Math.min(extractionStage || 1, 6)} / 6 • {(elapsedMs / 1000).toFixed(1)}s
                    </span>
                  </div>

                  {/* 6 Stage Steps Grid */}
                  <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-2.5 pt-1">
                    {EXTRACTION_STAGES.map((s) => {
                      const isComplete = extractionStage > s.step;
                      const isCurrent = extractionStage === s.step;
                      return (
                        <div
                          key={s.step}
                          className={`p-2.5 rounded-xl border text-xs flex items-center gap-2.5 transition-all duration-300 ${
                            isComplete
                              ? "bg-white border-emerald-300 text-emerald-800 font-medium"
                              : isCurrent
                              ? "bg-white border-[#172F4D] text-[#172F4D] font-bold shadow-sm ring-1 ring-[#172F4D]/20"
                              : "bg-white/50 border-[#DCE7F0] text-[#71849A]"
                          }`}
                        >
                          {isComplete ? (
                            <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
                          ) : isCurrent ? (
                            <RefreshCw className="w-4 h-4 text-[#172F4D] animate-spin shrink-0" />
                          ) : (
                            <div className="w-4 h-4 rounded-full border border-[#C8D2DE] flex items-center justify-center text-[10px] text-[#71849A] shrink-0 font-medium">
                              {s.step}
                            </div>
                          )}
                          <span className="truncate">{s.step}. {s.label}</span>
                        </div>
                      );
                    })}
                  </div>
                </div>
              )}
            </CardContent>
          </Card>

          {/* STEP 2: EXTRACTED INCIDENT DETAILS (AUTO-FILLED BY AI) */}
          {intakeResult && (
            <div className="space-y-6 animate-fadeIn">
              <div className="p-3.5 rounded-xl bg-white border border-[#DCE7F0] flex flex-wrap items-center justify-between gap-2 shadow-2xs">
                <span className="text-xs font-semibold text-[#172F4D]">
                  {t("tts.listen_extraction", "Listen to Extracted Fraud Summary")}
                </span>
                <VoiceReader
                  compact
                  label={t("tts.play", "Listen")}
                  text={`${intakeResult.incident_title}. ${intakeResult.incident_description}. ${
                    confirmedUtr ? `UTR: ${confirmedUtr}. ` : ""
                  }${confirmedVpa ? `Beneficiary VPA: ${confirmedVpa}.` : ""}`}
                />
              </div>
              {/* Conflict Warnings Banner */}
              {intakeResult.conflict_warnings && intakeResult.conflict_warnings.length > 0 && (
                <div className="p-4 rounded-xl bg-red-50 border border-red-200 text-red-900 text-xs sm:text-sm flex items-start gap-3">
                  <AlertCircle className="w-5 h-5 shrink-0 text-red-600 mt-0.5" />
                  <div className="space-y-1">
                    <p className="font-bold text-red-900">
                      Cross-Evidence Discrepancy Detected
                    </p>
                    {intakeResult.conflict_warnings.map((cw, idx) => (
                      <p key={idx} className="text-red-800 text-xs font-medium">
                        • {cw}
                      </p>
                    ))}
                  </div>
                </div>
              )}

              {/* Quality / Low-Resolution Warnings */}
              {intakeResult.quality_warnings && intakeResult.quality_warnings.length > 0 && (
                <div className="p-4 rounded-xl bg-amber-50 border border-amber-200 text-amber-900 text-xs sm:text-sm flex items-start gap-3">
                  <AlertTriangle className="w-5 h-5 shrink-0 text-amber-600 mt-0.5" />
                  <div className="space-y-1">
                    <p className="font-bold text-amber-900">
                      Evidence Quality Notice
                    </p>
                    {intakeResult.quality_warnings.map((qw, idx) => (
                      <p key={idx} className="text-amber-800 text-xs">
                        • {qw}
                      </p>
                    ))}
                  </div>
                </div>
              )}

              {/* Low Confidence / Manual Verification Banner */}
              {intakeResult.requires_manual_verification && (
                <div className="p-4 rounded-xl bg-amber-50 border border-amber-300 text-amber-950 text-xs sm:text-sm flex items-start gap-3">
                  <AlertTriangle className="w-5 h-5 shrink-0 text-amber-600 mt-0.5" />
                  <div className="space-y-1">
                    <p className="font-bold text-amber-950">
                      Manual User Verification Required (Low Confidence Detected)
                    </p>
                    <p className="text-amber-900 text-xs">
                      One or more extracted transaction fields scored below the confidence threshold and are NOT marked as verified.
                      Please review and confirm or correct the highlighted values below against your bank statement.
                    </p>
                  </div>
                </div>
              )}

              {/* Missing Information Warning Banner */}
              {intakeResult.missing_fields && intakeResult.missing_fields.length > 0 && (
                <div className="p-4 rounded-xl bg-[#E1F1FB] border border-[#BCE1F8] text-[#172F4D] text-xs sm:text-sm flex items-start gap-3">
                  <AlertTriangle className="w-5 h-5 shrink-0 text-[#477DA8] mt-0.5" />
                  <div className="space-y-1">
                    <p className="font-semibold text-[#172F4D]">
                      {t("report.missing_notice", "Missing Evidence Notice")}
                    </p>
                    <p className="text-[#477DA8] text-xs">
                      The following field(s) were not detected in the uploaded evidence:{" "}
                      <span className="font-semibold text-[#172F4D]">{intakeResult.missing_fields.join(", ")}</span>.
                      You may upload additional receipts or proceed with bank verification.
                    </p>
                  </div>
                </div>
              )}

              {/* Extracted Details Card */}
              <Card className="border-[#DCE7F0] shadow-sm bg-white overflow-hidden">
                <CardHeader className="bg-[#F1F6FB]/70 border-b border-[#DCE7F0] pb-4">
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-3">
                      <div className="w-8 h-8 rounded-xl bg-[#172F4D] text-white flex items-center justify-center font-bold text-sm">
                        2
                      </div>
                      <div>
                        <CardTitle className="text-base sm:text-lg font-bold text-[#172F4D]">
                          {t("report.step2_title", "AI-Extracted Incident Details")}
                        </CardTitle>
                        <CardDescription className="text-xs text-[#71849A]">
                          Extracted from {intakeResult.uploaded_evidence.length} evidence file(s). Review parameters below.
                        </CardDescription>
                      </div>
                    </div>
                    {intakeResult.requires_manual_verification || intakeResult.missing_fields?.length ? (
                      <Badge className="bg-amber-50 text-amber-900 border-amber-300 text-[11px] font-semibold flex items-center gap-1">
                        <AlertTriangle className="w-3 h-3 text-amber-600" />
                        {intakeResult.requires_manual_verification
                          ? "Manual Verification Needed"
                          : t("report.extraction_review", "Extraction complete - review missing fields")}
                      </Badge>
                    ) : (
                      <Badge className="bg-emerald-50 text-emerald-800 border-emerald-200 text-[11px] font-semibold flex items-center gap-1">
                        <CheckCircle className="w-3 h-3 text-emerald-600" />
                        {t("report.extraction_success", "AI Extracted")}
                      </Badge>
                    )}
                  </div>
                </CardHeader>

                <CardContent className="p-6 space-y-6">
                  {/* Grid of Key Technical Parameters */}
                  <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-4">
                    {/* 12-Digit UTR */}
                    {(() => {
                      const f = intakeResult.fields?.transaction_id_utr;
                      const confPct = Math.round((f?.confidence ?? (intakeResult.transaction_id_utr ? 0.85 : 0)) * 100);
                      const needsReview = !intakeResult.transaction_id_utr || Boolean(f?.requires_manual_verification) || f?.status === "Needs Review" || confPct < 75;
                      return (
                        <div className={`p-4 rounded-xl border flex flex-col justify-between ${needsReview ? "bg-amber-50/40 border-amber-300" : "bg-[#F1F6FB] border-[#DCE7F0]"}`}>
                          <div>
                            <div className="flex items-center justify-between mb-1 gap-1">
                              <span className="text-[11px] font-bold text-[#71849A] uppercase tracking-wider">
                                {t("report.extracted_utr", "12-Digit UTR")}
                              </span>
                              <span className={`text-[10px] font-semibold px-2 py-0.5 rounded-full ${
                                !needsReview
                                  ? "bg-emerald-100 text-emerald-800 border border-emerald-200"
                                  : "bg-amber-100 text-amber-900 border border-amber-300"
                              }`}>
                                {!needsReview ? `Extracted (${confPct}%)` : (intakeResult.transaction_id_utr ? `Verify Manually (${confPct}%)` : "Needs Review")}
                              </span>
                            </div>
                            {intakeResult.transaction_id_utr ? (
                              <span className="text-sm font-bold text-[#172F4D] mt-1 block font-mono">
                                {intakeResult.transaction_id_utr}
                              </span>
                            ) : (
                              <span className="text-xs text-[#71849A] italic mt-1 block">
                                {t("report.not_found", "Not found in uploaded evidence")}
                              </span>
                            )}
                            {needsReview && f?.verification_note && (
                              <p className="text-[10px] text-amber-800 mt-1">{f.verification_note}</p>
                            )}
                          </div>
                          {f?.source_screenshot && (
                            <span className="text-[10px] text-[#71849A] mt-2 block truncate">
                              Source: {f.source_screenshot}
                            </span>
                          )}
                        </div>
                      );
                    })()}

                    {/* Beneficiary UPI VPA */}
                    {(() => {
                      const f = intakeResult.fields?.beneficiary_upi_id;
                      const confPct = Math.round((f?.confidence ?? (intakeResult.beneficiary_upi_id ? 0.85 : 0)) * 100);
                      const needsReview = !intakeResult.beneficiary_upi_id || Boolean(f?.requires_manual_verification) || f?.status === "Needs Review" || confPct < 75;
                      return (
                        <div className={`p-4 rounded-xl border flex flex-col justify-between ${needsReview ? "bg-amber-50/40 border-amber-300" : "bg-[#F1F6FB] border-[#DCE7F0]"}`}>
                          <div>
                            <div className="flex items-center justify-between mb-1 gap-1">
                              <span className="text-[11px] font-bold text-[#71849A] uppercase tracking-wider">
                                {t("report.extracted_vpa", "Beneficiary UPI VPA")}
                              </span>
                              <span className={`text-[10px] font-semibold px-2 py-0.5 rounded-full ${
                                !needsReview
                                  ? "bg-emerald-100 text-emerald-800 border border-emerald-200"
                                  : "bg-amber-100 text-amber-900 border border-amber-300"
                              }`}>
                                {!needsReview ? `Extracted (${confPct}%)` : (intakeResult.beneficiary_upi_id ? `Verify Manually (${confPct}%)` : "Needs Review")}
                              </span>
                            </div>
                            {intakeResult.beneficiary_upi_id ? (
                              <span className="text-sm font-bold text-[#172F4D] mt-1 block font-mono truncate">
                                {intakeResult.beneficiary_upi_id}
                              </span>
                            ) : (
                              <span className="text-xs text-[#71849A] italic mt-1 block">
                                {t("report.not_found", "Not found in uploaded evidence")}
                              </span>
                            )}
                            {needsReview && f?.verification_note && (
                              <p className="text-[10px] text-amber-800 mt-1">{f.verification_note}</p>
                            )}
                          </div>
                          {f?.source_screenshot && (
                            <span className="text-[10px] text-[#71849A] mt-2 block truncate">
                              Source: {f.source_screenshot}
                            </span>
                          )}
                        </div>
                      );
                    })()}

                    {/* Fraudster Phone Number */}
                    {(() => {
                      const f = intakeResult.fields?.fraudster_phone;
                      const confPct = Math.round((f?.confidence ?? (intakeResult.fraudster_phone ? 0.85 : 0)) * 100);
                      const needsReview = !intakeResult.fraudster_phone || Boolean(f?.requires_manual_verification) || f?.status === "Needs Review";
                      return (
                        <div className="p-4 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] flex flex-col justify-between">
                          <div>
                            <div className="flex items-center justify-between mb-1 gap-1">
                              <span className="text-[11px] font-bold text-[#71849A] uppercase tracking-wider">
                                {t("report.extracted_phone", "Fraudster Phone")}
                              </span>
                              <span className={`text-[10px] font-semibold px-2 py-0.5 rounded-full ${
                                !needsReview
                                  ? "bg-emerald-100 text-emerald-800 border border-emerald-200"
                                  : "bg-amber-100 text-amber-800 border border-amber-200"
                              }`}>
                                {!needsReview ? `Extracted (${confPct}%)` : "Needs Review"}
                              </span>
                            </div>
                            {intakeResult.fraudster_phone ? (
                              <span className="text-sm font-bold text-[#172F4D] mt-1 block font-mono">
                                {intakeResult.fraudster_phone}
                              </span>
                            ) : (
                              <span className="text-xs text-[#71849A] italic mt-1 block">
                                {t("report.not_found", "Not found in uploaded evidence")}
                              </span>
                            )}
                          </div>
                          {f?.source_screenshot && (
                            <span className="text-[10px] text-[#71849A] mt-2 block truncate">
                              Source: {f.source_screenshot}
                            </span>
                          )}
                        </div>
                      );
                    })()}

                    {/* Scam Category */}
                    <div className="p-4 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0]">
                      <span className="text-[11px] font-bold text-[#71849A] uppercase tracking-wider block mb-1.5">
                        {t("report.scam_category_label", "Scam Category")}
                      </span>
                      <select
                        value={selectedCategory || intakeResult.scam_category}
                        onChange={(e) => setSelectedCategory(e.target.value)}
                        className="w-full px-2.5 py-1.5 rounded-lg bg-white border border-[#DCE7F0] text-xs font-semibold text-[#172F4D] focus:outline-none focus:border-[#172F4D]"
                      >
                        <option value="PHISHING_PAYMENT_LINK">Phishing Payment Link</option>
                        <option value="FAKE_QR_SCAM">Fake QR Code Scam</option>
                        <option value="UPI_COLLECT_REQUEST_FRAUD">UPI Collect Request Fraud</option>
                        <option value="IMPERSONATION_SCAM">Bank / Official Impersonation</option>
                        <option value="REMOTE_ACCESS_APP_SCAM">Remote Access App Scam</option>
                        <option value="UNAUTHORIZED_UPI_DEBIT">Unauthorized UPI Debit</option>
                        <option value="NEEDS_CLASSIFICATION">Needs Classification</option>
                      </select>
                    </div>

                    {/* Transaction App / Mode */}
                    {(() => {
                      const f = intakeResult.fields?.app_used;
                      const confPct = Math.round((f?.confidence ?? 0.9) * 100);
                      const needsReview = Boolean(f?.requires_manual_verification) || f?.status === "Needs Review" || confPct < 75;
                      return (
                        <div className={`p-4 rounded-xl border ${needsReview ? "bg-amber-50/40 border-amber-300" : "bg-[#F1F6FB] border-[#DCE7F0]"}`}>
                          <div className="flex items-center justify-between gap-1">
                            <span className="text-[11px] font-bold text-[#71849A] uppercase tracking-wider">
                              Payment App / Channel
                            </span>
                            <span className={`text-[10px] font-semibold px-2 py-0.5 rounded-full ${
                              !needsReview ? "bg-emerald-100 text-emerald-800 border border-emerald-200" : "bg-amber-100 text-amber-900 border border-amber-300"
                            }`}>
                              {!needsReview ? `Extracted (${confPct}%)` : `Verify (${confPct}%)`}
                            </span>
                          </div>
                          <span className="text-xs font-semibold text-[#172F4D] mt-1.5 block">
                            {intakeResult.app_used || "UPI App"}
                          </span>
                          {f?.source_screenshot && (
                            <span className="text-[10px] text-[#71849A] mt-1.5 block truncate">
                              Source: {f.source_screenshot}
                            </span>
                          )}
                        </div>
                      );
                    })()}

                    {/* Transaction Date & Time (Mandatory Fields 3 & 4) */}
                    {(() => {
                      const fd = intakeResult.fields?.transaction_date;
                      const ft = intakeResult.fields?.transaction_time;
                      const confPct = Math.round(Math.min(fd?.confidence ?? 0, ft?.confidence ?? 0) * 100);
                      const needsReview = !confirmedDate || !confirmedTime || Boolean(fd?.requires_manual_verification) || Boolean(ft?.requires_manual_verification) || confPct < 75;
                      return (
                        <div className={`p-4 rounded-xl border ${needsReview ? "bg-amber-50/40 border-amber-300" : "bg-[#F1F6FB] border-[#DCE7F0]"}`}>
                          <div className="flex items-center justify-between gap-1">
                            <span className="text-[11px] font-bold text-[#71849A] uppercase tracking-wider">
                              Transaction Date &amp; Time
                            </span>
                            <span className={`text-[10px] font-semibold px-2 py-0.5 rounded-full ${
                              !needsReview ? "bg-emerald-100 text-emerald-800 border border-emerald-200" : "bg-amber-100 text-amber-900 border border-amber-300"
                            }`}>
                              {!needsReview ? `Extracted (${confPct}%)` : `Verify Manually (${confPct}%)`}
                            </span>
                          </div>
                          <div className="text-xs font-semibold text-[#172F4D] mt-1.5 space-y-0.5 font-mono">
                            <div>Date: {confirmedDate || "Not found in uploaded evidence"}</div>
                            <div>Time: {confirmedTime || "Not found in uploaded evidence"}</div>
                          </div>
                          {intakeResult.fields?.transaction_date_time?.source_screenshot && (
                            <span className="text-[10px] text-[#71849A] mt-1.5 block truncate">
                              Source: {intakeResult.fields.transaction_date_time.source_screenshot}
                            </span>
                          )}
                        </div>
                      );
                    })()}

                    {/* Payer Details */}
                    {(() => {
                      const f = intakeResult.fields?.payer_details;
                      const val = intakeResult.payer_details || intakeResult.sender_upi_id;
                      const confPct = Math.round((f?.confidence ?? (val ? 0.75 : 0)) * 100);
                      const needsReview = !val || Boolean(f?.requires_manual_verification) || f?.status === "Needs Review" || confPct < 75;
                      return (
                        <div className={`p-4 rounded-xl border ${needsReview ? "bg-amber-50/40 border-amber-300" : "bg-[#F1F6FB] border-[#DCE7F0]"}`}>
                          <div className="flex items-center justify-between gap-1 mb-1">
                            <span className="text-[11px] font-bold text-[#71849A] uppercase tracking-wider">
                              Payer Details
                            </span>
                            <span className={`text-[10px] font-semibold px-2 py-0.5 rounded-full ${
                              !needsReview ? "bg-emerald-100 text-emerald-800 border border-emerald-200" : "bg-amber-100 text-amber-900 border border-amber-300"
                            }`}>
                              {!needsReview ? `Extracted (${confPct}%)` : (val ? `Verify (${confPct}%)` : "Needs Review")}
                            </span>
                          </div>
                          <span className="text-xs font-semibold text-[#172F4D] mt-1 block font-mono break-words">
                            {val || "Not found in uploaded evidence"}
                          </span>
                        </div>
                      );
                    })()}

                    {/* Payee Details */}
                    {(() => {
                      const f = intakeResult.fields?.payee_details;
                      const val = intakeResult.payee_details || intakeResult.beneficiary_name;
                      const confPct = Math.round((f?.confidence ?? (val ? 0.75 : 0)) * 100);
                      const needsReview = !val || Boolean(f?.requires_manual_verification) || f?.status === "Needs Review" || confPct < 75;
                      return (
                        <div className={`p-4 rounded-xl border sm:col-span-2 ${needsReview ? "bg-amber-50/40 border-amber-300" : "bg-[#F1F6FB] border-[#DCE7F0]"}`}>
                          <div className="flex items-center justify-between gap-1 mb-1">
                            <span className="text-[11px] font-bold text-[#71849A] uppercase tracking-wider">
                              Payee Details
                            </span>
                            <span className={`text-[10px] font-semibold px-2 py-0.5 rounded-full ${
                              !needsReview ? "bg-emerald-100 text-emerald-800 border border-emerald-200" : "bg-amber-100 text-amber-900 border border-amber-300"
                            }`}>
                              {!needsReview ? `Extracted (${confPct}%)` : (val ? `Verify (${confPct}%)` : "Needs Review")}
                            </span>
                          </div>
                          <span className="text-xs font-semibold text-[#172F4D] mt-1 block font-mono break-words">
                            {val || "Not found in uploaded evidence"}
                          </span>
                        </div>
                      );
                    })()}
                  </div>

                  {/* Review, Correct & Confirm 5 Mandatory Extracted Fields + Golden Hour Timestamp */}
                  <div className="p-4 rounded-xl bg-[#E1F1FB]/50 border border-[#BCE1F8] space-y-4">
                    <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                      <div>
                        <h4 className="text-xs font-bold text-[#172F4D] uppercase tracking-wider">
                          Review &amp; Confirm Extracted Details (5 Mandatory Fields)
                        </h4>
                        <p className="text-[11px] text-[#71849A]">
                          Pre-filled directly from your screenshot. Only edit if OCR missed or misread a value.
                        </p>
                      </div>
                      <Button
                        type="button"
                        variant="outline"
                        size="sm"
                        onClick={() => setIsEditingExtracted((v) => !v)}
                        className="text-xs bg-white border-[#DCE7F0] text-[#172F4D]"
                      >
                        <Edit3 className="w-3.5 h-3.5 mr-1" />
                        {isEditingExtracted ? "Done Editing" : "Correct Extracted Fields"}
                      </Button>
                    </div>

                    {isEditingExtracted && (
                      <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-4 gap-3 pt-1">
                        <div>
                          <label className="block text-[11px] font-semibold text-[#172F4D] mb-1">UTR / Transaction ID</label>
                          <input
                            type="text"
                            value={confirmedUtr}
                            onChange={(e) => setConfirmedUtr(e.target.value)}
                            placeholder="Not found in uploaded evidence"
                            className="w-full px-2.5 py-1.5 rounded-lg bg-white border border-[#DCE7F0] text-xs font-mono text-[#172F4D]"
                          />
                        </div>
                        <div>
                          <label className="block text-[11px] font-semibold text-[#172F4D] mb-1">Payee UPI ID / VPA</label>
                          <input
                            type="text"
                            value={confirmedVpa}
                            onChange={(e) => setConfirmedVpa(e.target.value)}
                            placeholder="Not found in uploaded evidence"
                            className="w-full px-2.5 py-1.5 rounded-lg bg-white border border-[#DCE7F0] text-xs font-mono text-[#172F4D]"
                          />
                          {isCheckingUpi && (
                            <p className="mt-1 text-[10px] text-[#71849A]">Checking prior fraud reports...</p>
                          )}
                          {upiCheckResult && upiCheckResult.match_count > 0 && (
                            <div className="mt-1.5 p-2 rounded-lg bg-red-50 border border-red-200 text-[11px] text-red-900 space-y-1">
                              <div className="flex items-center justify-between font-bold">
                                <span>Prior Fraud Reports: {upiCheckResult.match_count}</span>
                                <span className="font-mono">{upiCheckResult.risk_level}</span>
                              </div>
                              <p className="text-[10px] leading-snug">{upiCheckResult.summary_message}</p>
                              <p className="text-[10px] font-mono text-red-700">
                                Refs: {upiCheckResult.matching_cases.slice(0, 4).map((m) => m.case_number).join(", ")}
                              </p>
                            </div>
                          )}
                        </div>
                        <div>
                          <label className="block text-[11px] font-semibold text-[#172F4D] mb-1">Transaction Date</label>
                          <input
                            type="text"
                            value={confirmedDate}
                            onChange={(e) => {
                              const date = e.target.value;
                              setConfirmedDate(date);
                              updateConfirmedTransactionDateTime(date, confirmedTime);
                            }}
                            placeholder="e.g. 18 Dec 2026"
                            className="w-full px-2.5 py-1.5 rounded-lg bg-white border border-[#DCE7F0] text-xs font-mono text-[#172F4D]"
                          />
                        </div>
                        <div>
                          <label className="block text-[11px] font-semibold text-[#172F4D] mb-1">Transaction Time</label>
                          <input
                            type="text"
                            value={confirmedTime}
                            onChange={(e) => {
                              const time = e.target.value;
                              setConfirmedTime(time);
                              updateConfirmedTransactionDateTime(confirmedDate, time);
                            }}
                            placeholder="e.g. 05:30 PM"
                            className="w-full px-2.5 py-1.5 rounded-lg bg-white border border-[#DCE7F0] text-xs font-mono text-[#172F4D]"
                          />
                        </div>
                      </div>
                    )}

                    <div className="grid grid-cols-1 md:grid-cols-2 gap-4 items-center pt-1">
                      <div>
                        <label className="block text-[11px] font-bold text-[#172F4D] mb-1">
                          Confirmed Incident Timestamp (Local Time for 60-Min Golden Hour Timer)
                        </label>
                        <input
                          type="datetime-local"
                          value={confirmedLocalTs}
                          onChange={(e) => setConfirmedLocalTs(e.target.value)}
                          className="w-full max-w-xs px-3 py-1.5 rounded-lg bg-white border border-[#DCE7F0] text-xs font-mono text-[#172F4D]"
                        />
                        {!confirmedLocalTs && (
                          <p className="text-[11px] text-amber-800 font-medium mt-1">
                            Timestamp unavailable in screenshot — confirm local date/time to start the Golden Hour timer.
                          </p>
                        )}
                      </div>
                      <label className="flex items-start gap-2.5 text-xs text-[#172F4D] cursor-pointer select-none">
                        <input
                          type="checkbox"
                          checked={extractionConfirmed}
                          onChange={(e) => {
                            setExtractionConfirmed(e.target.checked);
                            if (e.target.checked) setSubmitErrorMsg(null);
                          }}
                          className="mt-0.5 rounded border-[#DCE7F0] text-[#172F4D]"
                        />
                        <span className="font-medium">
                          I have reviewed and confirm the extracted transaction details above.
                        </span>
                      </label>
                    </div>
                  </div>

                  {/* Incident Title & Description (Editable) */}
                  <div className="space-y-4 pt-2">
                    <div>
                      <label className="block text-xs font-bold text-[#172F4D] uppercase tracking-wider mb-1.5">
                        {t("report.incident_title_label", "Incident Headline")}
                      </label>
                      <input
                        type="text"
                        value={customTitle}
                        onChange={(e) => setCustomTitle(e.target.value)}
                        className="w-full px-3.5 py-2.5 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] text-sm text-[#172F4D] font-medium focus:outline-none focus:border-[#172F4D] focus:bg-white transition-colors"
                      />
                    </div>

                    <div>
                      <label className="block text-xs font-bold text-[#172F4D] uppercase tracking-wider mb-1.5">
                        {t("report.incident_desc_label", "Detailed Incident Narrative")}
                      </label>
                      <textarea
                        rows={3}
                        value={customDescription}
                        onChange={(e) => setCustomDescription(e.target.value)}
                        className="w-full px-3.5 py-2.5 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] text-sm text-[#172F4D] focus:outline-none focus:border-[#172F4D] focus:bg-white transition-colors"
                      />
                    </div>
                  </div>
                </CardContent>
              </Card>

              {/* Developer / AI Extraction Diagnostics Accordion */}
              <div className="border border-[#DCE7F0] rounded-xl bg-white overflow-hidden shadow-2xs">
                <button
                  type="button"
                  onClick={() => setShowDiagnostics(!showDiagnostics)}
                  className="w-full px-4 py-3 bg-[#F1F6FB] hover:bg-[#E5F0F8] text-xs font-bold text-[#172F4D] flex items-center justify-between transition-colors"
                >
                  <div className="flex items-center gap-2">
                    <Terminal className="w-4 h-4 text-[#172F4D]" />
                    <span>AI Extraction Diagnostics & Pipeline Inspection</span>
                    <Badge className="bg-white text-[#172F4D] border-[#DCE7F0] text-[10px]">Debug View</Badge>
                  </div>
                  {showDiagnostics ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
                </button>

                {showDiagnostics && (
                  <div className="p-4 sm:p-5 space-y-4 bg-white border-t border-[#DCE7F0] text-xs">
                    {/* Pipeline Summary Cards */}
                    <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                      <div className="p-2.5 rounded-lg bg-[#F1F6FB] border border-[#DCE7F0]">
                        <span className="text-[10px] text-[#71849A] block uppercase font-semibold">OCR Engine</span>
                        <span className="text-xs font-mono font-bold text-[#172F4D]">
                          {intakeResult.debug_diagnostics?.engine_used || "windows_native_ocr"}
                        </span>
                      </div>
                      <div className="p-2.5 rounded-lg bg-[#F1F6FB] border border-[#DCE7F0]">
                        <span className="text-[10px] text-[#71849A] block uppercase font-semibold">Claude Vision API</span>
                        <span className="text-xs font-mono font-bold text-[#172F4D]">
                          {intakeResult.debug_diagnostics?.claude_vision_active ? "Live API (Active)" : "Offline (Local OCR)"}
                        </span>
                      </div>
                      <div className="p-2.5 rounded-lg bg-[#F1F6FB] border border-[#DCE7F0]">
                        <span className="text-[10px] text-[#71849A] block uppercase font-semibold">Extracted Parameters</span>
                        <span className="text-xs font-mono font-bold text-[#172F4D]">
                          {intakeResult.debug_diagnostics?.extracted_parameters_count ?? 0} Detected
                        </span>
                      </div>
                      <div className="p-2.5 rounded-lg bg-[#F1F6FB] border border-[#DCE7F0]">
                        <span className="text-[10px] text-[#71849A] block uppercase font-semibold">Evidence Files</span>
                        <span className="text-xs font-mono font-bold text-[#172F4D]">
                          {intakeResult.uploaded_evidence.length} File(s)
                        </span>
                      </div>
                    </div>

                    {/* Raw Sanitized OCR Text Preview */}
                    <div className="space-y-1.5">
                      <span className="text-[11px] font-bold text-[#172F4D] uppercase tracking-wider block">
                        Sanitized OCR Text Preview:
                      </span>
                      <div className="p-3 rounded-lg bg-[#0F172A] text-emerald-400 font-mono text-[11px] max-h-36 overflow-y-auto whitespace-pre-wrap">
                        {intakeResult.debug_diagnostics?.ocr_text_preview || "No text preview available."}
                      </div>
                    </div>

                    {/* Structured Extraction JSON Viewer */}
                    <div className="space-y-1.5">
                      <div className="flex items-center justify-between">
                        <span className="text-[11px] font-bold text-[#172F4D] uppercase tracking-wider">
                          Structured JSON Response:
                        </span>
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() => {
                            navigator.clipboard.writeText(JSON.stringify(intakeResult, null, 2));
                            setCopiedDiagnostics(true);
                            setTimeout(() => setCopiedDiagnostics(false), 2000);
                          }}
                          className="text-[11px] h-7 border-[#DCE7F0] text-[#172F4D] flex items-center gap-1"
                        >
                          <Copy className="w-3.5 h-3.5" />
                          {copiedDiagnostics ? "Copied!" : "Copy JSON"}
                        </Button>
                      </div>
                      <pre className="p-3 rounded-lg bg-[#0F172A] text-sky-300 font-mono text-[11px] max-h-48 overflow-y-auto leading-relaxed">
                        {JSON.stringify(intakeResult, null, 2)}
                      </pre>
                    </div>
                  </div>
                )}
              </div>

              {/* STEP 3: MANUAL AMOUNT DEFRAUDED (THE ONLY FRAUD-SPECIFIC NUMERIC FIELD) */}
              <Card className="border-[#DCE7F0] shadow-sm bg-white overflow-hidden">
                <CardHeader className="bg-[#E1F1FB]/60 border-b border-[#DCE7F0] pb-4">
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-3">
                      <div className="w-8 h-8 rounded-xl bg-[#172F4D] text-white flex items-center justify-center font-bold text-sm">
                        3
                      </div>
                      <div>
                        <CardTitle className="text-base sm:text-lg font-bold text-[#172F4D]">
                          {t("report.step3_title", "Enter Amount Defrauded & Incident Details")}
                        </CardTitle>
                        <CardDescription className="text-xs text-[#71849A]">
                          {t("report.amount_help", "The single required numeric field. Enter or verify the exact amount lost.")}
                        </CardDescription>
                      </div>
                    </div>
                    <Badge className="bg-[#172F4D] text-white text-[11px] font-semibold">
                      {t("common.active", "Manual Input")}
                    </Badge>
                  </div>
                </CardHeader>

                <CardContent className="p-6 space-y-4">
                  <div>
                    <label className="block text-xs font-bold text-[#172F4D] uppercase tracking-wider mb-2">
                      {t("report.amount_label", "Amount Defrauded (INR ₹)")} *
                    </label>
                    <div className="relative max-w-xs">
                      <div className="absolute inset-y-0 left-0 pl-3.5 flex items-center pointer-events-none text-base font-bold text-[#172F4D]">
                        ₹
                      </div>
                      <input
                        type="number"
                        min="1"
                        step="any"
                        required
                        value={amountDefrauded}
                        onChange={(e) => setAmountDefrauded(e.target.value)}
                        placeholder={t("report.amount_placeholder", "e.g. 25000")}
                        className="w-full pl-8 pr-4 py-3 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] text-lg font-bold text-[#172F4D] placeholder-[#8CA0B3] focus:outline-none focus:border-[#172F4D] focus:bg-white transition-colors"
                      />
                    </div>
                    {intakeResult.suggested_amount && (
                      <p className="text-[11px] text-[#71849A] mt-1.5">
                        Suggested from receipt OCR:{" "}
                        <span className="font-semibold text-[#172F4D]">
                          {formatCurrency(intakeResult.suggested_amount)}
                        </span>
                      </p>
                    )}
                  </div>
                </CardContent>
              </Card>

              {/* COMPLAINANT PROFILE VERIFICATION (AUTO-FILLED) */}
              <Card className="border-[#DCE7F0] shadow-sm bg-white overflow-hidden">
                <CardHeader className="bg-[#F1F6FB]/70 border-b border-[#DCE7F0] pb-3">
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-2">
                      <ShieldCheck className="w-4 h-4 text-emerald-600" />
                      <CardTitle className="text-xs sm:text-sm font-bold text-[#172F4D]">
                        {t("cases.victim_info", "Complainant Identity (Auto-filled from Profile)")}
                      </CardTitle>
                    </div>
                    <span className="text-[11px] text-[#71849A]">No manual re-entry required</span>
                  </div>
                </CardHeader>
                <CardContent className="p-4 grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs">
                  <div>
                    <span className="text-[#71849A] block">{t("auth.full_name", "Full Name")}</span>
                    <span className="font-semibold text-[#172F4D]">{user?.full_name || "Citizen Complainant"}</span>
                  </div>
                  <div>
                    <span className="text-[#71849A] block">{t("auth.phone", "Registered Phone")}</span>
                    <span className="font-semibold text-[#172F4D]">{user?.phone_number || "Not specified"}</span>
                  </div>
                  <div>
                    <span className="text-[#71849A] block">{t("auth.email", "Email Address")}</span>
                    <span className="font-semibold text-[#172F4D]">{user?.email || "Not specified"}</span>
                  </div>
                </CardContent>
              </Card>

              {/* STEP 4: CONFIRMATION & AUTOMATIC 5-DOCUMENT COMPLAINT PACK GENERATION */}
              <div className="space-y-4">
                <label
                  className={`flex items-start gap-2.5 p-4 rounded-xl border text-xs cursor-pointer select-none transition-colors ${
                    extractionConfirmed
                      ? "bg-emerald-50/70 border-emerald-300 text-[#172F4D]"
                      : submitErrorMsg && !extractionConfirmed
                      ? "bg-red-50 border-red-300 text-red-900"
                      : "bg-[#E1F1FB]/50 border-[#BCE1F8] text-[#172F4D]"
                  }`}
                >
                  <input
                    type="checkbox"
                    checked={extractionConfirmed}
                    onChange={(e) => {
                      setExtractionConfirmed(e.target.checked);
                      if (e.target.checked) setSubmitErrorMsg(null);
                    }}
                    className="mt-0.5 rounded border-[#DCE7F0] text-[#172F4D]"
                  />
                  <span className="font-medium leading-relaxed">
                    I have reviewed and confirm the extracted transaction details
                    {confirmedLocalTs
                      ? ` and local incident time (${confirmedLocalTs.replace("T", " ")})`
                      : ""}{" "}
                    to lock preserved evidence and generate the 5-document complaint pack.
                  </span>
                </label>

                {submitErrorMsg && (
                  <div className="p-3.5 rounded-xl bg-red-50 border border-red-200 text-red-900 text-xs flex items-start gap-2.5">
                    <AlertCircle className="w-4 h-4 shrink-0 text-red-600 mt-0.5" />
                    <span className="font-semibold">{submitErrorMsg}</span>
                  </div>
                )}

                {isSubmitting && (
                  <div className="p-4 rounded-xl bg-[#E1F1FB] border border-[#BCE1F8] flex items-center justify-between gap-3">
                    <div className="flex items-center gap-2.5">
                      <RefreshCw className="w-4 h-4 text-[#172F4D] animate-spin shrink-0" />
                      <span className="text-xs font-bold text-[#172F4D]">
                        {generationStatusLabel || "Generating complete 5-document complaint pack..."}
                      </span>
                    </div>
                    <span className="text-xs font-mono font-bold text-[#172F4D] bg-white px-2.5 py-1 rounded-full border border-[#DCE7F0]">
                      Elapsed: {(elapsedMs / 1000).toFixed(1)}s
                    </span>
                  </div>
                )}

                <div className="pt-1 flex flex-col sm:flex-row items-center justify-between gap-4">
                  <div className="text-xs text-[#71849A]">
                    Confirms extracted details, locks preserved screenshots, and generates all 5 complaint documents (target &lt; 60s).
                  </div>
                  <Button
                    type="button"
                    onClick={handleSubmitCase}
                    disabled={isSubmitting}
                    className="w-full sm:w-auto bg-[#172F4D] hover:bg-[#263F61] text-white font-bold px-8 py-3 rounded-xl flex items-center justify-center gap-2.5 shadow-sm transition-all"
                  >
                    {isSubmitting ? (
                      <>
                        <RefreshCw className="w-4 h-4 animate-spin" />
                        Generating 5-Doc Pack ({(elapsedMs / 1000).toFixed(1)}s)...
                      </>
                    ) : (
                      <>
                        <ShieldAlert className="w-5 h-5 text-amber-300" />
                        Confirm &amp; Generate Complete Complaint Pack
                      </>
                    )}
                  </Button>
                </div>
              </div>
            </div>
          )}
        </>
      )}

      {/* Full-size Image Preview Modal */}
      {previewModalUrl && (
        <div className="fixed inset-0 z-50 bg-black/60 backdrop-blur-sm flex items-center justify-center p-4 animate-fadeIn">
          <div className="bg-white rounded-2xl max-w-3xl w-full max-h-[90vh] overflow-hidden flex flex-col shadow-2xl border border-[#DCE7F0]">
            <div className="p-4 border-b border-[#DCE7F0] flex items-center justify-between bg-[#F1F6FB]">
              <span className="text-xs sm:text-sm font-bold text-[#172F4D] truncate">
                {previewModalName}
              </span>
              <button
                onClick={() => setPreviewModalUrl(null)}
                className="p-1 rounded-lg hover:bg-white text-[#71849A] hover:text-[#172F4D]"
              >
                <X className="w-5 h-5" />
              </button>
            </div>
            <div className="p-4 overflow-auto flex-1 flex items-center justify-center bg-[#F1F6FB]/30">
              <img
                src={previewModalUrl}
                alt={previewModalName}
                className="max-w-full max-h-[70vh] object-contain rounded-lg border border-[#DCE7F0]"
              />
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
