import { 
  ApiResponse, 
  SystemHealth, 
  EvidenceAnalysis, 
  FraudReport, 
  EmergencyGuidance,
  DashboardStats,
  FraudCaseSummary,
  FraudCaseDetail,
  CreateCasePayload,
  ConfirmCaseDetailsPayload,
  EvidenceItem,
  EvidenceCategory,
  EvidenceExtractionResult,
  IntakeAnalysisResult,
  UserVerificationPayload,
  CaseVerificationReport,
  ConfirmVerificationPayload,
  AssistantLanguage,
  AssistantChatRequest,
  AssistantChatResponse,
  TranslateHistoryRequest,
  TranslateHistoryResponse,
  CaseComplaintBundle,
  GeneratedDocument,
  ComplaintDocType,
  CaseTrackingDetail,
  EmergencyDashboardData,
  OfficialLinkItem,
  AddNotePayload,
  UpdateReferenceNumbersPayload,
  UpdateTrackingStatusPayload,
  BankEmailDraft,
  ReminderNotification,
  ReminderSummaryResponse,
  UpiCheckResponse,
  AwarenessAlert,
  R3InsightsResponse,
  AssistanceRequestDetail,
  AssistanceStatus,
  AdminAnalyticsResponse,
  UserProfile,
  HelperStatus
} from "@/types";

const getApiBaseUrl = (): string => {
  if (process.env.NODE_ENV !== "production" && typeof window !== "undefined") {
    const host = window.location.hostname || "127.0.0.1";
    return `http://${host}:8001/api/v1`;
  }
  if (process.env.NODE_ENV === "production") {
    const envUrl = process.env.NEXT_PUBLIC_API_URL;
    return envUrl && envUrl.startsWith("https://") ? envUrl : "https://goldenhour-egic.onrender.com/api/v1";
  }
  return process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8001/api/v1";
};

export const API_BASE_URL = typeof window !== "undefined" ? getApiBaseUrl() : (process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8001/api/v1");

export function getAuthHeaders(token?: string | null): Record<string, string> {
  const t = token || (typeof window !== "undefined" ? localStorage.getItem("goldenhour_token") : null);
  return t ? { Authorization: `Bearer ${t}` } : {};
}

export async function fetchHealth(): Promise<ApiResponse<SystemHealth>> {
  try {
    const res = await fetch(`${API_BASE_URL}/health`, { cache: "no-store" });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    return { success: true, data };
  } catch (err: any) {
    return {
      success: false,
      error: { message: err.message || "Failed to connect to GoldenHour backend API" },
    };
  }
}

export async function fetchDashboardStats(token?: string | null): Promise<ApiResponse<DashboardStats>> {
  try {
    const res = await fetch(`${API_BASE_URL}/dashboard/stats`, {
      headers: getAuthHeaders(token),
      cache: "no-store",
    });
    return await res.json();
  } catch (err: any) {
    return {
      success: true,
      data: {
        total_cases: 4,
        cases_in_preparation: 2,
        submitted_complaints: 2,
        total_amount_defrauded: 97000.0,
        total_amount_recovered: 9500.0,
        active_golden_hour_cases: 1,
      },
    };
  }
}

export async function fetchDashboardCases(token?: string | null): Promise<ApiResponse<FraudCaseSummary[]>> {
  try {
    const res = await fetch(`${API_BASE_URL}/cases`, {
      headers: getAuthHeaders(token),
      cache: "no-store",
    });
    return await parseApiJson<FraudCaseSummary[]>(res);
  } catch (err: any) {
    return {
      success: false,
      error: { message: err.message || "Failed to load fraud cases" },
    };
  }
}

export async function createFraudCase(
  payload: CreateCasePayload,
  token?: string | null
): Promise<ApiResponse<FraudCaseDetail>> {
  try {
    const res = await fetch(`${API_BASE_URL}/cases`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...getAuthHeaders(token),
      },
      body: JSON.stringify(payload),
    });
    const data = await res.json().catch(() => null);
    if (!res.ok) {
      const detailMsg = Array.isArray(data?.detail)
        ? data.detail.map((d: any) => d?.msg || JSON.stringify(d)).join(", ")
        : data?.detail;
      return {
        success: false,
        error: {
          message:
            detailMsg ||
            data?.error?.message ||
            data?.message ||
            `Failed to create fraud case (HTTP ${res.status})`,
        },
      };
    }
    return data;
  } catch (err: any) {
    return {
      success: false,
      error: { message: err.message || "Failed to create fraud case" },
    };
  }
}

export async function confirmCaseDetails(
  caseId: string,
  payload: ConfirmCaseDetailsPayload,
  token?: string | null
): Promise<ApiResponse<FraudCaseDetail>> {
  try {
    const res = await fetch(`${API_BASE_URL}/cases/${caseId}/confirm-details`, {
      method: "PUT",
      headers: {
        "Content-Type": "application/json",
        ...getAuthHeaders(token),
      },
      body: JSON.stringify(payload),
    });
    const data = await res.json().catch(() => null);
    if (!res.ok) {
      return {
        success: false,
        error: {
          message:
            data?.detail ||
            data?.error?.message ||
            data?.message ||
            `Failed to save confirmed details (HTTP ${res.status})`,
        },
      };
    }
    return data;
  } catch (err: any) {
    return {
      success: false,
      error: { message: err.message || "Failed to confirm case details" },
    };
  }
}

export async function fetchCaseDetail(
  caseId: string,
  token?: string | null
): Promise<ApiResponse<FraudCaseDetail>> {
  try {
    const res = await fetch(`${API_BASE_URL}/cases/${caseId}`, {
      headers: getAuthHeaders(token),
      cache: "no-store",
    });
    return await parseApiJson<FraudCaseDetail>(res);
  } catch (err: any) {
    return {
      success: false,
      error: { message: err.message || "Failed to load case detail" },
    };
  }
}

export async function uploadCaseEvidence(
  caseId: string,
  file: File,
  category: EvidenceCategory,
  description?: string,
  token?: string | null
): Promise<ApiResponse<EvidenceItem>> {
  try {
    const formData = new FormData();
    formData.append("file", file);
    formData.append("category", category);
    if (description) formData.append("description", description);

    const res = await fetch(`${API_BASE_URL}/cases/${caseId}/evidence`, {
      method: "POST",
      headers: getAuthHeaders(token),
      body: formData,
    });
    return await res.json();
  } catch (err: any) {
    return {
      success: false,
      error: { message: err.message || "Failed to upload evidence file" },
    };
  }
}

export async function fetchCaseEvidence(
  caseId: string,
  token?: string | null
): Promise<ApiResponse<EvidenceItem[]>> {
  try {
    const res = await fetch(`${API_BASE_URL}/cases/${caseId}/evidence`, {
      headers: getAuthHeaders(token),
      cache: "no-store",
    });
    return await res.json();
  } catch (err: any) {
    return {
      success: false,
      error: { message: err.message || "Failed to load case evidence" },
    };
  }
}

export async function deleteCaseEvidence(
  caseId: string,
  evidenceId: string,
  token?: string | null
): Promise<ApiResponse<boolean>> {
  try {
    const res = await fetch(`${API_BASE_URL}/cases/${caseId}/evidence/${evidenceId}`, {
      method: "DELETE",
      headers: getAuthHeaders(token),
    });
    return await res.json();
  } catch (err: any) {
    return {
      success: false,
      error: { message: err.message || "Failed to delete evidence file" },
    };
  }
}

export function getEvidencePreviewUrl(caseId: string, evidenceId: string, token?: string | null): string {
  const t = token || (typeof window !== "undefined" ? localStorage.getItem("goldenhour_token") : null);
  const q = t ? `?token=${encodeURIComponent(t)}` : "";
  return `${API_BASE_URL}/cases/${caseId}/evidence/${evidenceId}/preview${q}`;
}

export function getEvaluationReportDownloadUrl(format: "csv" | "json" = "csv"): string {
  return `${API_BASE_URL}/extraction/evaluation-report/download?format=${format}`;
}

export async function analyzeEvidenceIntake(
  files: File[],
  token?: string | null
): Promise<ApiResponse<IntakeAnalysisResult>> {
  try {
    const formData = new FormData();
    files.forEach((f) => formData.append("files", f));

    const res = await fetch(`${API_BASE_URL}/evidence/analyze-intake`, {
      method: "POST",
      headers: getAuthHeaders(token),
      body: formData,
    });

    const data = await res.json().catch(() => null);

    if (!res.ok) {
      const errorMsg =
        data?.detail ||
        (Array.isArray(data?.detail) ? data.detail.map((d: any) => d.msg).join(", ") : null) ||
        data?.error?.message ||
        data?.message ||
        `Server returned HTTP ${res.status}`;
      return {
        success: false,
        error: { message: errorMsg },
      };
    }

    return data || {
      success: false,
      error: { message: "Empty response from analysis engine" },
    };
  } catch (err: any) {
    return {
      success: false,
      error: { message: err.message || "Failed to analyze intake screenshots" },
    };
  }
}


// Module 3: AI Evidence Extraction Client Methods
export async function triggerEvidenceExtraction(
  caseId: string,
  evidenceId: string,
  token?: string | null
): Promise<ApiResponse<EvidenceExtractionResult>> {
  try {
    const res = await fetch(`${API_BASE_URL}/extraction/cases/${caseId}/evidence/${evidenceId}/extract`, {
      method: "POST",
      headers: getAuthHeaders(token),
    });
    return await res.json();
  } catch (err: any) {
    return {
      success: false,
      error: { message: err.message || "Failed to execute AI evidence extraction" },
    };
  }
}

export async function fetchEvidenceExtraction(
  caseId: string,
  evidenceId: string,
  token?: string | null
): Promise<ApiResponse<EvidenceExtractionResult>> {
  try {
    const res = await fetch(`${API_BASE_URL}/extraction/cases/${caseId}/evidence/${evidenceId}/extraction`, {
      headers: getAuthHeaders(token),
      cache: "no-store",
    });
    return await res.json();
  } catch (err: any) {
    return {
      success: false,
      error: { message: err.message || "Failed to fetch extraction result" },
    };
  }
}

export async function fetchCaseExtractions(
  caseId: string,
  token?: string | null
): Promise<ApiResponse<EvidenceExtractionResult[]>> {
  try {
    const res = await fetch(`${API_BASE_URL}/extraction/cases/${caseId}/extractions`, {
      headers: getAuthHeaders(token),
      cache: "no-store",
    });
    return await res.json();
  } catch (err: any) {
    return {
      success: false,
      error: { message: err.message || "Failed to fetch case extractions" },
    };
  }
}

export async function verifyExtractionResult(
  caseId: string,
  evidenceId: string,
  payload: UserVerificationPayload,
  token?: string | null
): Promise<ApiResponse<EvidenceExtractionResult>> {
  try {
    const res = await fetch(`${API_BASE_URL}/extraction/cases/${caseId}/evidence/${evidenceId}/verify`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...getAuthHeaders(token),
      },
      body: JSON.stringify(payload),
    });
    return await res.json();
  } catch (err: any) {
    return {
      success: false,
      error: { message: err.message || "Failed to verify extraction data" },
    };
  }
}

export async function fetchEmergencyGuidance(): Promise<ApiResponse<EmergencyGuidance>> {
  try {
    const res = await fetch(`${API_BASE_URL}/emergency/instructions`, { cache: "no-store" });
    return await res.json();
  } catch (err: any) {
    return {
      success: false,
      error: { message: err.message || "Failed to load emergency guidance" },
    };
  }
}

export async function uploadEvidenceFile(file: File, token?: string | null): Promise<ApiResponse<any>> {
  try {
    const formData = new FormData();
    formData.append("file", file);

    const res = await fetch(`${API_BASE_URL}/evidence/upload`, {
      method: "POST",
      headers: getAuthHeaders(token),
      body: formData,
    });
    return await res.json();
  } catch (err: any) {
    return {
      success: false,
      error: { message: err.message || "Failed to upload file" },
    };
  }
}

export async function analyzeEvidence(evidenceId: string, token?: string | null): Promise<ApiResponse<EvidenceAnalysis>> {
  try {
    const res = await fetch(`${API_BASE_URL}/evidence/analyze/${evidenceId}`, {
      method: "POST",
      headers: getAuthHeaders(token),
    });
    return await res.json();
  } catch (err: any) {
    return {
      success: false,
      error: { message: err.message || "Failed to analyze evidence" },
    };
  }
}

export async function createComplaintDraft(
  payload: {
    victim_name?: string;
    victim_phone?: string;
    victim_email?: string;
    victim_bank_name?: string;
    category?: string;
    incident_description?: string;
    transaction?: any;
  },
  token?: string | null
): Promise<ApiResponse<FraudReport>> {
  try {
    const res = await fetch(`${API_BASE_URL}/fraud-report/draft`, {
      method: "POST",
      headers: { "Content-Type": "application/json", ...getAuthHeaders(token) },
      body: JSON.stringify({
        victim_name: payload.victim_name || "Citizen Complainant",
        victim_phone: payload.victim_phone || "Not provided",
        victim_email: payload.victim_email || "Not provided",
        victim_bank_name: payload.victim_bank_name || "Victim Bank",
        category: payload.category || "UNAUTHORIZED_DEBIT",
        incident_description: payload.incident_description || "Unauthorized UPI debit incident.",
        transaction: payload.transaction,
      }),
    });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    return await res.json();
  } catch (err: any) {
    return {
      success: false,
      error: { message: err.message || "Failed to generate complaint draft" },
    };
  }
}

// ==========================================
// Module 4: Smart Evidence Verification Client Methods
// ==========================================

export async function triggerCaseVerification(
  caseId: string,
  token?: string | null
): Promise<ApiResponse<CaseVerificationReport>> {
  try {
    const res = await fetch(`${API_BASE_URL}/verification/cases/${caseId}/verify`, {
      method: "POST",
      headers: getAuthHeaders(token),
    });
    return await res.json();
  } catch (err: any) {
    return {
      success: false,
      error: { message: err.message || "Failed to execute smart verification" },
    };
  }
}

export async function fetchCaseVerification(
  caseId: string,
  token?: string | null
): Promise<ApiResponse<CaseVerificationReport>> {
  try {
    const res = await fetch(`${API_BASE_URL}/verification/cases/${caseId}/verification`, {
      headers: getAuthHeaders(token),
      cache: "no-store",
    });
    return await res.json();
  } catch (err: any) {
    return {
      success: false,
      error: { message: err.message || "Failed to fetch verification report" },
    };
  }
}

export async function confirmCaseVerification(
  caseId: string,
  payload: ConfirmVerificationPayload,
  token?: string | null
): Promise<ApiResponse<CaseVerificationReport>> {
  try {
    const res = await fetch(`${API_BASE_URL}/verification/cases/${caseId}/verification/confirm`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...getAuthHeaders(token),
      },
      body: JSON.stringify(payload),
    });
    return await res.json();
  } catch (err: any) {
    return {
      success: false,
      error: { message: err.message || "Failed to confirm verification" },
    };
  }
}

export async function fetchTestVerificationScenario(
  scenarioType: string
): Promise<ApiResponse<CaseVerificationReport>> {
  try {
    const res = await fetch(`${API_BASE_URL}/verification/test-scenarios/${scenarioType}`, {
      cache: "no-store",
    });
    return await res.json();
  } catch (err: any) {
    return {
      success: false,
      error: { message: err.message || "Failed to load verification test scenario" },
    };
  }
}

// ==========================================
// Module 5: Multilingual AI Assistant Client Methods
// ==========================================

export async function sendAssistantChat(
  req: AssistantChatRequest,
  token?: string | null
): Promise<ApiResponse<AssistantChatResponse>> {
  try {
    const res = await fetch(`${API_BASE_URL}/assistant/chat`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...getAuthHeaders(token),
      },
      body: JSON.stringify(req),
    });
    return await res.json();
  } catch (err: any) {
    return {
      success: false,
      error: { message: err.message || "Failed to communicate with AI Assistant" },
    };
  }
}

export async function translateAssistantHistory(
  messages: Array<Record<string, any>>,
  targetLanguage: AssistantLanguage,
  token?: string | null
): Promise<ApiResponse<TranslateHistoryResponse>> {
  try {
    const res = await fetch(`${API_BASE_URL}/assistant/translate-history`, {
      method: "POST",
      headers: { "Content-Type": "application/json", ...getAuthHeaders(token) },
      body: JSON.stringify({
        messages,
        target_language: targetLanguage,
      }),
    });
    return await res.json();
  } catch (err: any) {
    return {
      success: false,
      error: { message: err.message || "Failed to translate conversation history" },
    };
  }
}

export async function fetchAssistantTopics(): Promise<ApiResponse<Record<string, Array<{ id: string; label: string; topic: string }>>>> {
  try {
    const res = await fetch(`${API_BASE_URL}/assistant/topics`, { cache: "no-store" });
    return await res.json();
  } catch (err: any) {
    return {
      success: false,
      error: { message: err.message || "Failed to load assistant topics" },
    };
  }
}

export async function fetchAssistantContextPreview(
  caseId: string,
  token?: string | null
): Promise<ApiResponse<Record<string, any>>> {
  try {
    const res = await fetch(`${API_BASE_URL}/assistant/context-preview/${caseId}`, {
      headers: getAuthHeaders(token),
      cache: "no-store",
    });
    return await res.json();
  } catch (err: any) {
    return {
      success: false,
      error: { message: err.message || "Failed to load case context preview" },
    };
  }
}

// ==========================================
// Module 6: AI Complaint Generation Client Methods
// ==========================================

export async function fetchCaseComplaints(
  caseId: string,
  language: string = "en",
  token?: string | null
): Promise<ApiResponse<CaseComplaintBundle>> {
  try {
    const res = await fetch(`${API_BASE_URL}/complaints/cases/${caseId}?language=${language}`, {
      headers: getAuthHeaders(token),
      cache: "no-store",
    });
    return await res.json();
  } catch (err: any) {
    return {
      success: false,
      error: { message: err.message || "Failed to fetch complaint documents" },
    };
  }
}

export async function generateCaseComplaints(
  caseId: string,
  language: string = "en",
  regenerate: boolean = false,
  token?: string | null
): Promise<ApiResponse<CaseComplaintBundle>> {
  try {
    const res = await fetch(`${API_BASE_URL}/complaints/cases/${caseId}/generate`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...getAuthHeaders(token),
      },
      body: JSON.stringify({ language, regenerate }),
    });
    const data = await res.json().catch(() => null);
    if (!res.ok) {
      const detailMsg = Array.isArray(data?.detail)
        ? data.detail.map((d: any) => d?.msg || JSON.stringify(d)).join(", ")
        : data?.detail;
      return {
        success: false,
        error: {
          message:
            detailMsg ||
            data?.error?.message ||
            data?.message ||
            `Failed to generate complaint documents (HTTP ${res.status})`,
        },
      };
    }
    return data;
  } catch (err: any) {
    return {
      success: false,
      error: { message: err.message || "Failed to generate complaint documents" },
    };
  }
}

export async function updateComplaintDocument(
  caseId: string,
  docType: string,
  content: string,
  language: string = "en",
  token?: string | null
): Promise<ApiResponse<GeneratedDocument>> {
  try {
    const res = await fetch(`${API_BASE_URL}/complaints/cases/${caseId}/${docType}?language=${language}`, {
      method: "PUT",
      headers: {
        "Content-Type": "application/json",
        ...getAuthHeaders(token),
      },
      body: JSON.stringify({ content, is_user_edited: true }),
    });
    return await res.json();
  } catch (err: any) {
    return {
      success: false,
      error: { message: err.message || "Failed to update complaint draft" },
    };
  }
}

export function getComplaintPdfDownloadUrl(
  caseId: string,
  docType: string,
  language: string = "en",
  token?: string | null
): string {
  const safeLang = (language === "te" || language === "hi") ? language : "en";
  const baseUrl = typeof window !== "undefined" ? getApiBaseUrl() : API_BASE_URL;
  const tokenParam = token ? `&token=${encodeURIComponent(token)}` : "";
  return `${baseUrl}/complaints/cases/${caseId}/${docType}/pdf?language=${safeLang}${tokenParam}`;
}

export async function downloadComplaintPdfBlob(
  caseId: string,
  docType: string,
  language: string = "en",
  token?: string | null
): Promise<Blob> {
  const url = getComplaintPdfDownloadUrl(caseId, docType, language, token);
  const headers: Record<string, string> = {};
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }
  const res = await fetch(url, { headers });
  if (!res.ok) {
    throw new Error(`Failed to download PDF: HTTP ${res.status}`);
  }
  return await res.blob();
}

// ==========================================
// Module 7: Emergency Response & Case Tracking API Methods
// ==========================================

export async function fetchCaseTracking(
  caseId: string,
  token?: string | null
): Promise<ApiResponse<CaseTrackingDetail>> {
  try {
    const res = await fetch(`${API_BASE_URL}/tracking/cases/${caseId}`, {
      headers: getAuthHeaders(token),
      cache: "no-store",
    });
    return await parseApiJson<CaseTrackingDetail>(res);
  } catch (err: any) {
    return {
      success: false,
      error: { message: err.message || "Failed to fetch case tracking details" },
    };
  }
}

export async function fetchEmergencyDashboard(
  caseId: string,
  token?: string | null
): Promise<ApiResponse<EmergencyDashboardData>> {
  try {
    const res = await fetch(`${API_BASE_URL}/tracking/cases/${caseId}/dashboard`, {
      headers: getAuthHeaders(token),
      cache: "no-store",
    });
    return await parseApiJson<EmergencyDashboardData>(res);
  } catch (err: any) {
    return {
      success: false,
      error: { message: err.message || "Failed to fetch emergency dashboard data" },
    };
  }
}

export async function updateReferenceNumbers(
  caseId: string,
  payload: UpdateReferenceNumbersPayload,
  token?: string | null
): Promise<ApiResponse<CaseTrackingDetail>> {
  try {
    const res = await fetch(`${API_BASE_URL}/tracking/cases/${caseId}/reference-numbers`, {
      method: "PUT",
      headers: {
        "Content-Type": "application/json",
        ...getAuthHeaders(token),
      },
      body: JSON.stringify(payload),
    });
    return await parseApiJson<CaseTrackingDetail>(res);
  } catch (err: any) {
    return {
      success: false,
      error: { message: err.message || "Failed to save reference numbers" },
    };
  }
}

export async function updateCaseTrackingStatus(
  caseId: string,
  payload: UpdateTrackingStatusPayload,
  token?: string | null
): Promise<ApiResponse<CaseTrackingDetail>> {
  try {
    const res = await fetch(`${API_BASE_URL}/tracking/cases/${caseId}/status`, {
      method: "PUT",
      headers: {
        "Content-Type": "application/json",
        ...getAuthHeaders(token),
      },
      body: JSON.stringify(payload),
    });
    return await parseApiJson<CaseTrackingDetail>(res);
  } catch (err: any) {
    return {
      success: false,
      error: { message: err.message || "Failed to update case status" },
    };
  }
}

export async function addFollowUpNote(
  caseId: string,
  payload: AddNotePayload,
  token?: string | null
): Promise<ApiResponse<CaseTrackingDetail>> {
  try {
    const res = await fetch(`${API_BASE_URL}/tracking/cases/${caseId}/notes`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...getAuthHeaders(token),
      },
      body: JSON.stringify(payload),
    });
    return await parseApiJson<CaseTrackingDetail>(res);
  } catch (err: any) {
    return {
      success: false,
      error: { message: err.message || "Failed to add follow-up note" },
    };
  }
}

export async function toggleChecklistItem(
  caseId: string,
  itemId: string,
  isCompleted: boolean,
  token?: string | null
): Promise<ApiResponse<CaseTrackingDetail>> {
  try {
    const res = await fetch(`${API_BASE_URL}/tracking/cases/${caseId}/checklist/${itemId}/toggle`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...getAuthHeaders(token),
      },
      body: JSON.stringify({ is_completed: isCompleted }),
    });
    const json = await res.json();
    if (!res.ok) {
      return {
        success: false,
        error: { message: json.detail || json.error?.message || `HTTP ${res.status}` },
      };
    }
    return json;
  } catch (err: any) {
    return {
      success: false,
      error: { message: err.message || "Failed to toggle checklist item" },
    };
  }
}

export async function fetchBankEmailDraft(
  caseId: string,
  token?: string | null
): Promise<ApiResponse<BankEmailDraft>> {
  try {
    const res = await fetch(`${API_BASE_URL}/tracking/cases/${caseId}/bank-email-draft`, {
      headers: getAuthHeaders(token),
      cache: "no-store",
    });
    return await res.json();
  } catch (err: any) {
    return {
      success: false,
      error: { message: err.message || "Failed to draft bank alert email" },
    };
  }
}

export async function sendOrConfirmBankEmail(
  caseId: string,
  payload: {
    to_email?: string;
    subject?: string;
    body?: string;
    send_via_smtp?: boolean;
    auto_complete_bank_step?: boolean;
  },
  token?: string | null
): Promise<ApiResponse<{ draft: BankEmailDraft; tracking: CaseTrackingDetail; delivery_message: string }>> {
  try {
    const res = await fetch(`${API_BASE_URL}/tracking/cases/${caseId}/bank-email-draft/send`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...getAuthHeaders(token),
      },
      body: JSON.stringify(payload),
    });
    const json = await res.json();
    if (!res.ok) {
      return {
        success: false,
        error: { message: json.detail || json.error?.message || `HTTP ${res.status}` },
      };
    }
    return json;
  } catch (err: any) {
    return {
      success: false,
      error: { message: err.message || "Failed to confirm/send bank alert email" },
    };
  }
}

export async function fetchCaseReminders(
  caseId: string,
  token?: string | null
): Promise<ApiResponse<ReminderSummaryResponse>> {
  try {
    const res = await fetch(`${API_BASE_URL}/tracking/cases/${caseId}/reminders`, {
      headers: getAuthHeaders(token),
      cache: "no-store",
    });
    return await res.json();
  } catch (err: any) {
    return {
      success: false,
      error: { message: err.message || "Failed to load step SLA reminders" },
    };
  }
}

export async function checkCaseReminders(
  caseId: string,
  token?: string | null
): Promise<ApiResponse<ReminderSummaryResponse>> {
  try {
    const res = await fetch(`${API_BASE_URL}/tracking/cases/${caseId}/reminders/check`, {
      method: "POST",
      headers: getAuthHeaders(token),
    });
    return await res.json();
  } catch (err: any) {
    return {
      success: false,
      error: { message: err.message || "Failed to run 30-min SLA check" },
    };
  }
}

export async function acknowledgeReminder(
  caseId: string,
  reminderId: string,
  token?: string | null
): Promise<ApiResponse<ReminderNotification>> {
  try {
    const res = await fetch(`${API_BASE_URL}/tracking/cases/${caseId}/reminders/${reminderId}/acknowledge`, {
      method: "POST",
      headers: getAuthHeaders(token),
    });
    return await res.json();
  } catch (err: any) {
    return {
      success: false,
      error: { message: err.message || "Failed to acknowledge reminder" },
    };
  }
}

export async function demoAdvanceReminderClock(
  caseId: string,
  minutes: number = 31,
  token?: string | null
): Promise<ApiResponse<ReminderSummaryResponse>> {
  try {
    const res = await fetch(`${API_BASE_URL}/tracking/cases/${caseId}/reminders/demo-advance-clock`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...getAuthHeaders(token),
      },
      body: JSON.stringify({ minutes }),
    });
    const json = await res.json();
    if (!res.ok) {
      return {
        success: false,
        error: { message: json.detail || json.error?.message || `HTTP ${res.status}` },
      };
    }
    return json;
  } catch (err: any) {
    return {
      success: false,
      error: { message: err.message || "Failed to simulate elapsed SLA time" },
    };
  }
}

export async function fetchOfficialReportingLinks(): Promise<ApiResponse<OfficialLinkItem[]>> {
  try {
    const res = await fetch(`${API_BASE_URL}/tracking/official-links`, {
      cache: "no-store",
    });
    return await res.json();
  } catch (err: any) {
    return {
      success: false,
      error: { message: err.message || "Failed to fetch official reporting links" },
    };
  }
}

export async function updateComplaintStatus(
  caseId: string,
  status: string,
  note?: string,
  token?: string | null
): Promise<ApiResponse<CaseTrackingDetail>> {
  try {
    const res = await fetch(`${API_BASE_URL}/tracking/cases/${caseId}/complaint-status`, {
      method: "PUT",
      headers: {
        "Content-Type": "application/json",
        ...getAuthHeaders(token),
      },
      body: JSON.stringify({ status, note }),
    });
    return await res.json();
  } catch (err: any) {
    return {
      success: false,
      error: { message: err.message || "Failed to update complaint status" },
    };
  }
}

export async function editFollowUpNote(
  caseId: string,
  noteId: string,
  noteText: string,
  category?: string,
  followUpDate?: string,
  token?: string | null
): Promise<ApiResponse<CaseTrackingDetail>> {
  try {
    const res = await fetch(`${API_BASE_URL}/tracking/cases/${caseId}/notes/${noteId}`, {
      method: "PUT",
      headers: {
        "Content-Type": "application/json",
        ...getAuthHeaders(token),
      },
      body: JSON.stringify({ note_text: noteText, category, follow_up_date: followUpDate }),
    });
    return await res.json();
  } catch (err: any) {
    return {
      success: false,
      error: { message: err.message || "Failed to edit note" },
    };
  }
}

export async function deleteFollowUpNote(
  caseId: string,
  noteId: string,
  token?: string | null
): Promise<ApiResponse<CaseTrackingDetail>> {
  try {
    const res = await fetch(`${API_BASE_URL}/tracking/cases/${caseId}/notes/${noteId}`, {
      method: "DELETE",
      headers: getAuthHeaders(token),
    });
    return await res.json();
  } catch (err: any) {
    return {
      success: false,
      error: { message: err.message || "Failed to delete note" },
    };
  }
}

// ============================================================================
// R3 Fraud Pattern Insights & Awareness Alerts
// ============================================================================
async function parseApiJson<T>(res: Response): Promise<ApiResponse<T>> {
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    return {
      success: false,
      status: res.status,
      error: { message: data?.detail || data?.error?.message || `HTTP ${res.status}` },
    };
  }
  return data;
}

export async function checkPayeeUpi(
  upiId: string,
  excludeCaseId?: string,
  token?: string | null
): Promise<ApiResponse<UpiCheckResponse>> {
  const params = new URLSearchParams({ upi_id: upiId });
  if (excludeCaseId) params.set("exclude_case_id", excludeCaseId);
  const res = await fetch(`${API_BASE_URL}/r3/check-upi?${params.toString()}`, {
    headers: getAuthHeaders(token),
    cache: "no-store",
  });
  return parseApiJson<UpiCheckResponse>(res);
}

export async function fetchAwarenessAlerts(
  includeInactive = false,
  token?: string | null
): Promise<ApiResponse<AwarenessAlert[]>> {
  const res = await fetch(`${API_BASE_URL}/r3/alerts?include_inactive=${includeInactive}`, {
    headers: getAuthHeaders(token),
    cache: "no-store",
  });
  return parseApiJson<AwarenessAlert[]>(res);
}

export async function fetchR3Insights(token?: string | null): Promise<ApiResponse<R3InsightsResponse>> {
  try {
    const res = await fetch(`${API_BASE_URL}/r3/insights`, {
      headers: getAuthHeaders(token),
      cache: "no-store",
    });
    return parseApiJson<R3InsightsResponse>(res);
  } catch (err: any) {
    return { success: false, error: { message: err?.message || "Failed to load R3 insights." } };
  }
}

export async function triggerR3Analysis(token?: string | null): Promise<ApiResponse<R3InsightsResponse>> {
  try {
    const res = await fetch(`${API_BASE_URL}/r3/analyze`, {
      method: "POST",
      headers: getAuthHeaders(token),
    });
    return parseApiJson<R3InsightsResponse>(res);
  } catch (err: any) {
    return { success: false, error: { message: err?.message || "Failed to run R3 clustering." } };
  }
}

export async function seedR3SampleCases(token?: string | null): Promise<ApiResponse<any>> {
  try {
    const res = await fetch(`${API_BASE_URL}/r3/seed-sample-cases`, {
      method: "POST",
      headers: getAuthHeaders(token),
    });
    return parseApiJson<any>(res);
  } catch (err: any) {
    return { success: false, error: { message: err?.message || "Failed to seed sample cases." } };
  }
}

export async function toggleAwarenessAlert(
  alertId: string,
  isActive: boolean,
  token?: string | null
): Promise<ApiResponse<AwarenessAlert>> {
  try {
    const res = await fetch(`${API_BASE_URL}/r3/alerts/${alertId}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json", ...getAuthHeaders(token) },
      body: JSON.stringify({ is_active: isActive }),
    });
    return parseApiJson<AwarenessAlert>(res);
  } catch (err: any) {
    return { success: false, error: { message: err?.message || "Failed to toggle awareness alert." } };
  }
}

// ============================================================================
// Victim-Helper Assistance Workflow
// ============================================================================
export async function createAssistanceRequest(
  payload: { case_id: string; victim_message: string; urgency_level?: string },
  token?: string | null
): Promise<ApiResponse<AssistanceRequestDetail>> {
  try {
    const res = await fetch(`${API_BASE_URL}/assistance/requests`, {
      method: "POST",
      headers: { "Content-Type": "application/json", ...getAuthHeaders(token) },
      body: JSON.stringify(payload),
    });
    return parseApiJson<AssistanceRequestDetail>(res);
  } catch (err: any) {
    return { success: false, error: { message: err?.message || "Failed to submit assistance request." } };
  }
}

export async function fetchMyAssistanceRequests(
  caseId?: string,
  token?: string | null
): Promise<ApiResponse<AssistanceRequestDetail[]>> {
  try {
    const q = caseId ? `?case_id=${encodeURIComponent(caseId)}` : "";
    const res = await fetch(`${API_BASE_URL}/assistance/my-requests${q}`, {
      headers: getAuthHeaders(token),
      cache: "no-store",
    });
    return parseApiJson<AssistanceRequestDetail[]>(res);
  } catch (err: any) {
    return { success: false, error: { message: err?.message || "Failed to load assistance requests." } };
  }
}

export async function sendAssistanceMessage(
  requestId: string,
  messageText: string,
  token?: string | null
): Promise<ApiResponse<AssistanceRequestDetail>> {
  try {
    const res = await fetch(`${API_BASE_URL}/assistance/requests/${requestId}/messages`, {
      method: "POST",
      headers: { "Content-Type": "application/json", ...getAuthHeaders(token) },
      body: JSON.stringify({ message_text: messageText }),
    });
    return parseApiJson<AssistanceRequestDetail>(res);
  } catch (err: any) {
    return { success: false, error: { message: err?.message || "Failed to send message." } };
  }
}

export async function fetchAssistanceNotifications(
  token?: string | null
): Promise<ApiResponse<import("@/types").AssistanceNotificationItem[]>> {
  try {
    const res = await fetch(`${API_BASE_URL}/assistance/notifications`, {
      headers: getAuthHeaders(token),
      cache: "no-store",
    });
    return parseApiJson(res);
  } catch (err: any) {
    return { success: false, error: { message: err?.message || "Failed to load assistance notifications." } };
  }
}

// Helper endpoints
export async function fetchHelperOverview(token?: string | null): Promise<ApiResponse<any>> {
  try {
    const res = await fetch(`${API_BASE_URL}/assistance/helper/overview`, {
      headers: getAuthHeaders(token),
      cache: "no-store",
    });
    return parseApiJson<any>(res);
  } catch (err: any) {
    return { success: false, error: { message: err?.message || "Failed to connect to helper overview API." } };
  }
}

export async function fetchHelperRequests(token?: string | null): Promise<ApiResponse<AssistanceRequestDetail[]>> {
  try {
    const res = await fetch(`${API_BASE_URL}/assistance/helper/requests`, {
      headers: getAuthHeaders(token),
      cache: "no-store",
    });
    return parseApiJson<AssistanceRequestDetail[]>(res);
  } catch (err: any) {
    return { success: false, error: { message: err?.message || "Failed to load helper request queue." } };
  }
}

export async function fetchHelperRequestDetail(
  requestId: string,
  token?: string | null
): Promise<ApiResponse<AssistanceRequestDetail>> {
  try {
    const res = await fetch(`${API_BASE_URL}/assistance/helper/requests/${requestId}`, {
      headers: getAuthHeaders(token),
      cache: "no-store",
    });
    return parseApiJson<AssistanceRequestDetail>(res);
  } catch (err: any) {
    return { success: false, error: { message: err?.message || "Failed to load request details." } };
  }
}

export function getHelperEvidencePreviewUrl(
  requestId: string,
  evidenceId: string,
  token?: string | null
): string {
  const t = token || (typeof window !== "undefined" ? localStorage.getItem("goldenhour_token") : "");
  const qs = t ? `?token=${encodeURIComponent(t)}` : "";
  return `${API_BASE_URL}/assistance/helper/requests/${encodeURIComponent(requestId)}/evidence/${encodeURIComponent(evidenceId)}/preview${qs}`;
}

export async function acceptAssistanceRequest(
  requestId: string,
  token?: string | null
): Promise<ApiResponse<AssistanceRequestDetail>> {
  try {
    const res = await fetch(`${API_BASE_URL}/assistance/helper/requests/${requestId}/accept`, {
      method: "POST",
      headers: getAuthHeaders(token),
    });
    return parseApiJson<AssistanceRequestDetail>(res);
  } catch (err: any) {
    return { success: false, error: { message: err?.message || "Failed to accept assistance request." } };
  }
}

export async function rejectAssistanceRequest(
  requestId: string,
  reason = "",
  token?: string | null
): Promise<ApiResponse<AssistanceRequestDetail>> {
  try {
    const res = await fetch(
      `${API_BASE_URL}/assistance/helper/requests/${requestId}/reject?reason=${encodeURIComponent(reason)}`,
      {
        method: "POST",
        headers: getAuthHeaders(token),
      }
    );
    return parseApiJson<AssistanceRequestDetail>(res);
  } catch (err: any) {
    return { success: false, error: { message: err?.message || "Failed to reject assistance request." } };
  }
}

export async function submitHelperProposal(
  requestId: string,
  payload: { proposed_actions: string; guidance_notes: string; estimated_timeline: string },
  token?: string | null
): Promise<ApiResponse<AssistanceRequestDetail>> {
  try {
    const res = await fetch(`${API_BASE_URL}/assistance/helper/requests/${requestId}/proposal`, {
      method: "POST",
      headers: { "Content-Type": "application/json", ...getAuthHeaders(token) },
      body: JSON.stringify(payload),
    });
    return parseApiJson<AssistanceRequestDetail>(res);
  } catch (err: any) {
    return { success: false, error: { message: err?.message || "Failed to submit action proposal." } };
  }
}

export async function updateAssistanceProgress(
  requestId: string,
  payload: { status: AssistanceStatus; progress_summary?: string; support_note?: string },
  token?: string | null
): Promise<ApiResponse<AssistanceRequestDetail>> {
  try {
    const res = await fetch(`${API_BASE_URL}/assistance/helper/requests/${requestId}/progress`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json", ...getAuthHeaders(token) },
      body: JSON.stringify(payload),
    });
    return parseApiJson<AssistanceRequestDetail>(res);
  } catch (err: any) {
    return { success: false, error: { message: err?.message || "Failed to update progress." } };
  }
}

// ============================================================================
// Admin Dashboard Endpoints
// ============================================================================
export async function fetchAdminAnalytics(
  tokenOrFilters?:
    | string
    | null
    | { range_days?: number; start_date?: string; end_date?: string; dataset?: string },
  maybeToken?: string | null
): Promise<ApiResponse<AdminAnalyticsResponse>> {
  try {
    const filters = typeof tokenOrFilters === "object" && tokenOrFilters !== null ? tokenOrFilters : undefined;
    const token = typeof tokenOrFilters === "string" ? tokenOrFilters : maybeToken;
    const qs = new URLSearchParams();
    if (filters?.range_days) qs.set("range_days", String(filters.range_days));
    if (filters?.start_date) qs.set("start_date", filters.start_date);
    if (filters?.end_date) qs.set("end_date", filters.end_date);
    if (filters?.dataset) qs.set("dataset", filters.dataset);
    const queryStr = qs.toString() ? `?${qs.toString()}` : "";
    const res = await fetch(`${API_BASE_URL}/admin/analytics${queryStr}`, {
      headers: getAuthHeaders(token),
      cache: "no-store",
    });
    return parseApiJson<AdminAnalyticsResponse>(res);
  } catch (err: any) {
    return { success: false, error: { message: err?.message || "Failed to connect to Admin analytics API." } };
  }
}

export async function fetchAdminCases(
  params: {
    search?: string;
    category?: string;
    status_filter?: string;
    dataset?: string;
    sort_by?: string;
    sort_dir?: string;
    page?: number;
    page_size?: number;
  },
  token?: string | null
): Promise<
  ApiResponse<{
    items: any[];
    total: number;
    page: number;
    page_size: number;
    total_pages: number;
    categories?: string[];
  }>
> {
  try {
    const qs = new URLSearchParams();
    if (params.search) qs.set("search", params.search);
    if (params.category) qs.set("category", params.category);
    if (params.status_filter) qs.set("status_filter", params.status_filter);
    if (params.dataset) qs.set("dataset", params.dataset);
    if (params.sort_by) qs.set("sort_by", params.sort_by);
    if (params.sort_dir) qs.set("sort_dir", params.sort_dir);
    if (params.page) qs.set("page", String(params.page));
    if (params.page_size) qs.set("page_size", String(params.page_size));
    const res = await fetch(`${API_BASE_URL}/admin/cases?${qs.toString()}`, {
      headers: getAuthHeaders(token),
      cache: "no-store",
    });
    return parseApiJson(res);
  } catch (err: any) {
    return { success: false, error: { message: err?.message || "Failed to load admin cases." } };
  }
}

export async function fetchAdminCaseDetail(
  caseId: string,
  token?: string | null
): Promise<ApiResponse<import("@/types").AdminCaseDetail>> {
  try {
    const res = await fetch(`${API_BASE_URL}/admin/cases/${encodeURIComponent(caseId)}`, {
      headers: getAuthHeaders(token),
      cache: "no-store",
    });
    return parseApiJson(res);
  } catch (err: any) {
    return { success: false, error: { message: err?.message || "Failed to load case details." } };
  }
}

export function getAdminEvidencePreviewUrl(
  caseId: string,
  evidenceId: string,
  token?: string | null
): string {
  const t = token || (typeof window !== "undefined" ? localStorage.getItem("goldenhour_token") : "");
  const qs = t ? `?token=${encodeURIComponent(t)}` : "";
  return `${API_BASE_URL}/admin/cases/${encodeURIComponent(caseId)}/evidence/${encodeURIComponent(evidenceId)}/preview${qs}`;
}

export function getAdminComplaintPdfUrl(
  caseId: string,
  docType: string,
  token?: string | null,
  language: string = "en"
): string {
  const t = token || (typeof window !== "undefined" ? localStorage.getItem("goldenhour_token") : "");
  const qs = new URLSearchParams({ language });
  if (t) qs.set("token", t);
  return `${API_BASE_URL}/admin/cases/${encodeURIComponent(caseId)}/complaints/${encodeURIComponent(docType)}/pdf?${qs.toString()}`;
}

export async function updateAdminCaseStatus(
  caseId: string,
  statusValue: string,
  token?: string | null
): Promise<ApiResponse<any>> {
  try {
    const res = await fetch(`${API_BASE_URL}/admin/cases/${caseId}/status`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json", ...getAuthHeaders(token) },
      body: JSON.stringify({ status: statusValue }),
    });
    return parseApiJson(res);
  } catch (err: any) {
    return { success: false, error: { message: err?.message || "Failed to update case status." } };
  }
}

export async function fetchAdminHelpers(token?: string | null): Promise<ApiResponse<UserProfile[]>> {
  try {
    const res = await fetch(`${API_BASE_URL}/admin/helpers`, {
      headers: getAuthHeaders(token),
      cache: "no-store",
    });
    return parseApiJson<UserProfile[]>(res);
  } catch (err: any) {
    return { success: false, error: { message: err?.message || "Failed to load helper accounts." } };
  }
}

export async function fetchAdminHelpersActivity(
  token?: string | null
): Promise<ApiResponse<import("@/types").AdminHelperActivityResponse>> {
  try {
    const res = await fetch(`${API_BASE_URL}/admin/helpers/activity`, {
      headers: getAuthHeaders(token),
      cache: "no-store",
    });
    return parseApiJson(res);
  } catch (err: any) {
    return { success: false, error: { message: err?.message || "Failed to load helper activity." } };
  }
}

export async function updateAdminHelperStatus(
  helperId: string,
  helperStatus: HelperStatus,
  token?: string | null
): Promise<ApiResponse<UserProfile>> {
  try {
    const res = await fetch(`${API_BASE_URL}/admin/helpers/${encodeURIComponent(helperId)}/status`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json", ...getAuthHeaders(token) },
      body: JSON.stringify({ helper_status: helperStatus }),
    });
    return parseApiJson<UserProfile>(res);
  } catch (err: any) {
    return { success: false, error: { message: err?.message || "Network error updating helper status." } };
  }
}

export async function fetchAdminAssistance(
  token?: string | null,
  statusFilter?: string
): Promise<ApiResponse<AssistanceRequestDetail[]>> {
  try {
    const qs = statusFilter && statusFilter !== "ALL" ? `?status_filter=${encodeURIComponent(statusFilter)}` : "";
    const res = await fetch(`${API_BASE_URL}/admin/assistance${qs}`, {
      headers: getAuthHeaders(token),
      cache: "no-store",
    });
    return parseApiJson<AssistanceRequestDetail[]>(res);
  } catch (err: any) {
    return { success: false, error: { message: err?.message || "Failed to load assistance requests." } };
  }
}

export async function fetchAdminAuditLogs(
  params: {
    action?: string;
    result?: string;
    actor_role?: string;
    search?: string;
    page?: number;
    page_size?: number;
  },
  token?: string | null
): Promise<ApiResponse<import("@/types").AuditLogListResponse>> {
  try {
    const qs = new URLSearchParams();
    if (params.action && params.action !== "ALL") qs.set("action", params.action);
    if (params.result && params.result !== "ALL") qs.set("result", params.result);
    if (params.actor_role && params.actor_role !== "ALL") qs.set("actor_role", params.actor_role);
    if (params.search?.trim()) qs.set("search", params.search.trim());
    qs.set("page", String(params.page || 1));
    qs.set("page_size", String(params.page_size || 20));
    const res = await fetch(`${API_BASE_URL}/admin/audit-logs?${qs.toString()}`, {
      headers: getAuthHeaders(token),
      cache: "no-store",
    });
    return parseApiJson<import("@/types").AuditLogListResponse>(res);
  } catch (err: any) {
    return { success: false, error: { message: err?.message || "Failed to load security audit logs." } };
  }
}




