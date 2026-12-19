export interface ApiResponse<T> {
  success: boolean;
  status?: number;
  message?: string;
  data?: T;
  error?: {
    message: string;
    type?: string;
    details?: any;
  };
}

export type Language = "en" | "te" | "hi";

export type UserRole = "VICTIM" | "HELPER" | "ADMIN";
export type HelperStatus = "NONE" | "PENDING" | "APPROVED" | "REJECTED" | "DEACTIVATED";

export interface UserProfile {
  id: string;
  email: string;
  full_name: string;
  phone_number: string;
  bank_name: string;
  preferred_language: Language;
  role: UserRole;
  helper_status: HelperStatus;
  is_active: boolean;
  helper_organization?: string | null;
  helper_specialization?: string | null;
  helper_bio?: string | null;
  approved_at?: string | null;
  created_at: string;
  updated_at: string;
  email_notifications?: boolean;
  sms_notifications?: boolean;
}

export interface UserAuthResponse {
  access_token: string;
  token_type: string;
  user: UserProfile;
}

export type CaseStatus =
  | "DRAFT"
  | "IN_PREPARATION"
  | "REVIEW_PENDING"
  | "APPROVED"
  | "LIEN_REQUESTED"
  | "SUBMITTED_TO_CYBER_CELL"
  | "RECOVERED"
  | "CLOSED";

export type EvidenceCategory =
  | "UPI_RECEIPT"
  | "BANK_STATEMENT"
  | "SMS_ALERT"
  | "WHATSAPP_CHAT"
  | "OTHER";

export interface EvidenceItem {
  id: string;
  case_id: string;
  file_name: string;
  sanitized_file_name: string;
  file_size_bytes: number;
  content_type: string;
  category: EvidenceCategory;
  description?: string;
  storage_location: string;
  storage_path: string;
  created_at: string;
  has_preview?: boolean;
}

export interface FraudCaseSummary {
  id: string;
  case_number: string;
  victim_id: string;
  title: string;
  fraud_category: string;
  transaction_id_utr?: string;
  amount_lost: number;
  beneficiary_upi_id?: string;
  beneficiary_bank?: string;
  transaction_date?: string | null;
  transaction_time?: string | null;
  incident_timestamp_utc?: string | null;
  incident_timestamp_confirmed?: boolean;
  extraction_confirmed?: boolean;
  app_used?: string | null;
  status: CaseStatus;
  created_at: string;
  updated_at: string;
  golden_hour_active: boolean;
  evidence_count: number;
}

export interface FraudCaseDetail extends FraudCaseSummary {
  fraud_description: string;
  incident_date?: string;
  preferred_language?: string;
  contact_phone?: string;
  contact_email?: string;
  fraudster_phone?: string;
  sender_upi_id?: string | null;
  beneficiary_name?: string | null;
  complaint_pack_generation_ms?: number | null;
  complaint_pack_generated_at?: string | null;
  evidence_items: EvidenceItem[];
}

export interface CreateCasePayload {
  title: string;
  fraud_category: string;
  fraud_description: string;
  incident_date?: string;
  transaction_date?: string;
  transaction_time?: string;
  incident_timestamp_utc?: string;
  incident_timestamp_confirmed?: boolean;
  extraction_confirmed?: boolean;
  amount_lost: number;
  transaction_id_utr?: string;
  beneficiary_upi_id?: string;
  beneficiary_bank?: string;
  beneficiary_name?: string;
  sender_upi_id?: string;
  app_used?: string;
  fraudster_phone?: string;
  preferred_language?: string;
  contact_phone?: string;
  contact_email?: string;
  evidence_ids?: string[];
}

export interface ConfirmCaseDetailsPayload {
  transaction_id_utr?: string | null;
  amount_lost?: number | null;
  transaction_date?: string | null;
  transaction_time?: string | null;
  beneficiary_upi_id?: string | null;
  beneficiary_bank?: string | null;
  incident_timestamp_utc?: string | null;
  incident_timestamp_confirmed?: boolean;
  extraction_confirmed?: boolean;
}

export interface IntakeScreenshotItem {
  evidence_id: string;
  file_name: string;
  file_size: number;
  content_type: string;
  category: EvidenceCategory;
  storage_path: string;
  extracted_text_summary: string;
  transaction_id_utr?: string;
  amount?: number;
  timestamp?: string;
  sender_upi_id?: string;
  beneficiary_upi_id?: string;
  fraudster_phone?: string;
  beneficiary_bank?: string;
  app_used?: string;
  detected_category?: string;
  is_blurry?: boolean;
  quality_warning?: string | null;
}

export interface ExtractedFieldItem {
  value: any;
  source_screenshot?: string | null;
  confidence: number;
  status: "Extracted" | "Needs Review";
  requires_manual_verification?: boolean;
  verification_note?: string;
}

export interface IntakeAnalysisResult {
  incident_title: string;
  scam_category: string;
  incident_description: string;
  transaction_date_time?: string | null;
  transaction_date?: string | null;
  transaction_time?: string | null;
  transaction_id_utr?: string | null;
  beneficiary_upi_id?: string | null;
  fraudster_phone?: string | null;
  suggested_amount?: number | null;
  app_used?: string | null;
  beneficiary_bank?: string | null;
  sender_upi_id?: string | null;
  sender_name?: string | null;
  sender_bank?: string | null;
  beneficiary_name?: string | null;
  payer_details?: string | null;
  payee_details?: string | null;
  missing_fields: string[];
  low_confidence_fields?: string[];
  requires_manual_verification?: boolean;
  conflict_warnings?: string[];
  quality_warnings?: string[];
  fields?: Record<string, ExtractedFieldItem>;
  debug_diagnostics?: Record<string, any>;
  uploaded_evidence: IntakeScreenshotItem[];
}


export interface DashboardStats {
  total_cases: number;
  cases_in_preparation: number;
  submitted_complaints: number;
  total_amount_defrauded: number;
  total_amount_recovered: number;
  active_golden_hour_cases: number;
}

// Module 3: AI-Powered Evidence Extraction Types
export type ConfidenceLevel = "HIGH" | "MEDIUM" | "LOW" | "NOT_FOUND";

export interface ExtractedField<T> {
  value: T | null;
  confidence: number;
  confidence_level: ConfidenceLevel;
  source: string;
  raw_match?: string | null;
  uncertainty_note?: string | null;
  requires_manual_verification?: boolean;
}

export interface ExtractedTransactionDetails {
  transaction_id_utr: ExtractedField<string>;
  amount: ExtractedField<number>;
  transaction_date: ExtractedField<string>;
  transaction_time: ExtractedField<string>;
  sender_upi_id: ExtractedField<string>;
  sender_name: ExtractedField<string>;
  sender_bank: ExtractedField<string>;
  beneficiary_upi_id: ExtractedField<string>;
  beneficiary_name: ExtractedField<string>;
  beneficiary_bank: ExtractedField<string>;
  beneficiary_account: ExtractedField<string>;
  app_used: ExtractedField<string>;
}

export interface ExtractedCommunicationDetails {
  sender_phone_number: ExtractedField<string>;
  sender_display_name: ExtractedField<string>;
  is_sender_spoofed: ExtractedField<boolean>;
  whatsapp_contact_info: ExtractedField<string>;
  conversation_timestamps: string[];
  suspicious_payment_instructions: string[];
  raw_message_transcript?: string | null;
}

export interface ConflictItem {
  field_name: string;
  conflicting_values: Array<{
    source: string;
    value: any;
    confidence: number;
  }>;
  explanation: string;
  recommended_action: string;
}

export interface EvidenceExtractionResult {
  id: string;
  case_id: string;
  evidence_id: string;
  evidence_file_name: string;
  evidence_category: string;
  transaction_info: ExtractedTransactionDetails;
  communication_info: ExtractedCommunicationDetails;
  raw_ocr_text: string;
  visual_analysis_summary: string;
  conflicts_detected: ConflictItem[];
  overall_confidence: number;
  low_confidence_fields?: string[];
  requires_manual_verification?: boolean;
  zero_credential_sanitized: boolean;
  user_verified: boolean;
  user_corrections: Record<string, any>;
  extracted_at: string;
  ocr_engine_used: string;
  vision_engine_used: string;
}

export interface UserVerificationPayload {
  user_verified: boolean;
  corrections: Record<string, any>;
  feedback_notes?: string;
}

export interface SystemHealth {
  status: string;
  service: string;
  version: string;
  environment: string;
  database: {
    provider: string;
    connected: boolean;
    mode: string;
  };
  ai_services: {
    claude_vision: string;
    ocr_engine: string;
  };
}

export interface ExtractedTransaction {
  transaction_id_utr?: string;
  amount?: number;
  timestamp?: string;
  sender_upi_id?: string;
  beneficiary_upi_id?: string;
  beneficiary_account?: string;
  beneficiary_bank?: string;
  app_used?: string;
  confidence_score?: number;
}

export interface EvidenceAnalysis {
  evidence_id: string;
  transaction: ExtractedTransaction;
  detected_category: string;
  raw_text_summary: string;
  redacted_sensitive_data: boolean;
  security_flags: string[];
}

export interface ComplaintDraft {
  format_type: string;
  title: string;
  body_text: string;
  action_items_for_victim: string[];
  critical_disclaimer: string;
}

export interface FraudReport {
  report_id: string;
  status: "DRAFT" | "REVIEW_PENDING" | "APPROVED_BY_USER" | "ARCHIVED";
  created_at: string;
  updated_at: string;
  victim_name: string;
  victim_phone: string;
  category: string;
  transaction?: ExtractedTransaction;
  complaint_drafts: ComplaintDraft[];
  user_approved: boolean;
  approval_timestamp?: string;
}

export interface EmergencyActionStep {
  step_number: number;
  title: string;
  urgency: "CRITICAL" | "HIGH" | "MEDIUM";
  description: string;
  action_url_or_number?: string;
  tips: string[];
}

export interface BankEmergencyContact {
  bank_name: string;
  short_code: string;
  toll_free_number: string;
  emergency_fraud_sms?: string;
  email?: string;
  portal_url?: string;
  freeze_account_sms_format?: string;
}

export interface EmergencyGuidance {
  golden_hour_window_hours: number;
  toll_free_cyber_helpline: string;
  national_portal_url: string;
  immediate_steps: EmergencyActionStep[];
  bank_contacts: BankEmergencyContact[];
  safety_advisory: string;
}

// ==========================================
// Module 4: Smart Evidence Verification Types
// ==========================================

export type VerificationStatus = 
  | "UNVERIFIED"
  | "IN_REVIEW"
  | "ACTION_REQUIRED"
  | "HIGH_DISCREPANCY"
  | "VERIFIED";

export type SeverityLevel = "CRITICAL" | "WARNING" | "INFO";

export type QualityIssueType = 
  | "BLURRY_IMAGE"
  | "UNREADABLE_TEXT"
  | "INCOMPLETE_RECEIPT"
  | "DUPLICATE_FILE"
  | "LOW_RESOLUTION"
  | "MISSING_PAYMENT_PROOF";

export interface MissingFieldItem {
  field_key: string;
  label: string;
  severity: SeverityLevel;
  reason: string;
  requires_user_action: boolean;
  prompt_question: string;
}

export interface InconsistentFieldItem {
  field_key: string;
  label: string;
  evidence_sources: Array<{
    evidence_id: string;
    file_name: string;
    category?: string;
    value: any;
    confidence: number;
  }>;
  discrepancy_description: string;
  severity: SeverityLevel;
  suggested_resolution?: string | null;
}

export interface EvidenceQualityIssue {
  evidence_id: string;
  file_name: string;
  issue_type: QualityIssueType;
  severity: SeverityLevel;
  message: string;
  metric?: string | null;
  is_blocking: boolean;
}

export interface DuplicateTransactionItem {
  transaction_id_utr?: string | null;
  amount?: number | null;
  evidence_ids: string[];
  file_names: string[];
  explanation: string;
  is_identical_file: boolean;
}

export interface VerifiedFieldItem {
  field_key: string;
  label: string;
  value: any;
  confidence: number;
  confidence_level: string;
  source_evidence_ids: string[];
  source_file_names: string[];
  is_cross_verified: boolean;
  user_confirmed: boolean;
}

export interface ConfirmationNeededItem {
  field_key: string;
  label: string;
  current_value: any;
  confidence: number;
  reason: string;
  suggested_value?: any;
}

export interface CaseVerificationReport {
  id: string;
  case_id: string;
  case_number: string;
  verification_status: VerificationStatus;
  completeness_score: number;
  consistency_score: number;
  quality_score: number;
  overall_score: number;
  verified_fields: VerifiedFieldItem[];
  missing_fields: MissingFieldItem[];
  inconsistencies: InconsistentFieldItem[];
  quality_issues: EvidenceQualityIssue[];
  duplicate_transactions: DuplicateTransactionItem[];
  confirmation_needed: ConfirmationNeededItem[];
  evidence_count: number;
  is_citizen_verified: boolean;
  verified_by_user?: string | null;
  verified_at?: string | null;
  user_corrections: Record<string, any>;
  citizen_notes?: string | null;
  disclaimer: string;
  created_at: string;
  updated_at: string;
}

export interface ConfirmVerificationPayload {
  is_confirmed: boolean;
  user_corrections: Record<string, any>;
  citizen_notes?: string | null;
}

// ==========================================
// Module 5: Multilingual AI Emergency Assistant
// ==========================================

export type AssistantLanguage = "en" | "te" | "hi";

export type AssistantTopic = 
  | "HELPLINE_1930"
  | "CYBERCRIME_PORTAL"
  | "EVIDENCE_PRESERVATION"
  | "BANK_DISPUTE_VS_FREEZE"
  | "SENIOR_CITIZEN_GUIDANCE"
  | "RBI_ZERO_LIABILITY"
  | "GENERAL";

export interface QuickAction {
  label: string;
  action_type: string;
  action_target: string;
  description?: string;
}

export interface AssistantChatRequest {
  message: string;
  language: AssistantLanguage;
  case_id?: string;
  use_case_context?: boolean;
  senior_citizen_mode?: boolean;
  conversation_history?: Array<{ role: string; content: string }>;
}

export interface AssistantChatResponse {
  reply: string;
  language: AssistantLanguage;
  detected_topic: AssistantTopic;
  suggested_quick_actions: QuickAction[];
  follow_up_questions: string[];
  senior_citizen_mode: boolean;
  zero_credential_sanitized: boolean;
  context_used?: Record<string, any> | null;
  disclaimer: string;
}

export interface TranslateHistoryRequest {
  messages: Array<Record<string, any>>;
  target_language: AssistantLanguage;
}

export interface TranslateHistoryResponse {
  translated_messages: Array<Record<string, any>>;
  target_language: AssistantLanguage;
}

// ==========================================
// Module 6: AI Complaint Generation Types
// ==========================================

export type ComplaintDocType = 
  | "HELPLINE_1930_SCRIPT"
  | "CYBERCRIME_PORTAL_DRAFT"
  | "BANK_FRAUD_COMPLAINT"
  | "BANK_FREEZE_REQUEST"
  | "SUPPORTING_EVIDENCE_SUMMARY";

export interface GeneratedDocument {
  doc_type: ComplaintDocType;
  title: string;
  language: string;
  content: string;
  structured_fields: Record<string, any>;
  missing_fields: string[];
  action_items: string[];
  disclaimer: string;
  is_user_edited: boolean;
  generated_at: string;
  updated_at: string;
}

export interface CaseComplaintBundle {
  case_id: string;
  case_number: string;
  language: string;
  documents: Record<string, GeneratedDocument>;
  missing_information_summary: string[];
  overall_verified_score: number;
  citizen_approved: boolean;
  citizen_approval_timestamp?: string | null;
  generation_duration_ms?: number;
  generation_duration_seconds?: number;
  created_at: string;
  updated_at: string;
}

export interface UpdateComplaintDraftPayload {
  content: string;
  is_user_edited?: boolean;
}

export interface GenerateComplaintsPayload {
  language: string;
  regenerate?: boolean;
}

// ==========================================
// Module 7: Emergency Response and Case Tracking Types
// ==========================================

export type ActionStage = 
  | "WITHIN_10_MINUTES" 
  | "WITHIN_1_HOUR" 
  | "WITHIN_24_HOURS";

export type TrackingStatus =
  | "CASE_INITIALIZED"
  | "EVIDENCE_VERIFIED"
  | "REPORTED_TO_1930"
  | "BANK_DISPUTE_SUBMITTED"
  | "PORTAL_COMPLAINT_FILED"
  | "UNDER_BANK_INVESTIGATION"
  | "LIEN_INQUIRY_ACTIVE"
  | "FOLLOW_UP_COMPLETED"
  | "RESOLVED"
  | "CLOSED";

export type ComplaintStatus =
  | "NOT_SUBMITTED"
  | "SUBMITTED"
  | "UNDER_REVIEW"
  | "ACTION_TAKEN"
  | "RESOLVED"
  | "REJECTED_CLOSED";

export interface StatusHistoryItem {
  status: ComplaintStatus;
  changed_at: string;
  note?: string;
  changed_by?: string;
}

export interface EmergencyChecklistItem {
  id: string;
  step_order: number;
  stage: ActionStage;
  title: string;
  description: string;
  is_completed: boolean;
  started_at?: string | null;
  due_at?: string | null;
  completed_at?: string | null;
  elapsed_seconds?: number | null;
  completion_source?: "AUTOMATIC" | "MANUAL";
  is_auto_completable?: boolean;
  is_locked?: boolean;
  is_overdue?: boolean;
  reminder_sent?: boolean;
  reminder_sent_at?: string | null;
  core_action_key?: string | null;
  action_url?: string | null;
  action_label?: string | null;
  category?: string | null;
}

export interface BankEmailDraft {
  case_id: string;
  case_number: string;
  to_email: string;
  cc_emails: string[];
  subject: string;
  body: string;
  mailto_url: string;
  victim_bank: string;
  beneficiary_bank?: string | null;
  transaction_details: Record<string, any>;
  included_fields: string[];
  missing_fields: string[];
  email_sent_confirmed: boolean;
  email_sent_at?: string | null;
  smtp_configured: boolean;
  delivery_method?: string | null;
  generated_at: string;
}

export interface ReminderNotification {
  id: string;
  case_id: string;
  case_number: string;
  step_id: string;
  step_order: number;
  step_title: string;
  recipient_email: string;
  recipient_phone?: string | null;
  channel: string;
  status: string;
  due_at: string;
  sent_at: string;
  minutes_overdue: number;
  message: string;
  acknowledged: boolean;
  acknowledged_at?: string | null;
}

export interface ActiveStepSlaStatus {
  active_step_id?: string | null;
  active_step_order?: number | null;
  active_step_title?: string | null;
  core_action_key?: string | null;
  started_at?: string | null;
  due_at?: string | null;
  seconds_remaining?: number | null;
  minutes_overdue: number;
  is_overdue: boolean;
  sla_minutes: number;
  all_completed: boolean;
}

export interface ReminderSummaryResponse {
  case_id: string;
  active_step_sla: ActiveStepSlaStatus;
  reminders: ReminderNotification[];
  newly_dispatched_count: number;
  unacknowledged_count: number;
  checked_at: string;
}

export interface TimelineEvent {
  id: string;
  title: string;
  description: string;
  event_type: string;
  timestamp: string;
  reference_id?: string | null;
  badge_variant?: "default" | "gold" | "crimson" | "emerald" | "outline";
}

export interface FollowUpNote {
  id: string;
  note_text: string;
  author: string;
  category: string;
  follow_up_date?: string | null;
  created_at: string;
  updated_at?: string | null;
}

export interface OfficialLinkItem {
  name: string;
  url: string;
  category: string;
  description: string;
  verified: boolean;
  helpline_number?: string | null;
  badge_text: string;
}

export interface ReadyDocumentItem {
  doc_type: string;
  title: string;
  description: string;
  pdf_url: string;
  view_url: string;
  is_ready: boolean;
  recommended_stage: string;
  status?: string;
  generated_at?: string | null;
}

export interface FollowUpInfo {
  primary_bank_name: string;
  primary_bank_helpline: string;
  bank_fraud_email: string;
  cybercrime_helpline: string;
  cybercrime_portal_url: string;
  next_follow_up_target?: string | null;
  recommended_action: string;
  bank_nodal_advisory: string;
}

export interface CaseTrackingDetail {
  case_id: string;
  case_number: string;
  victim_id: string;
  title: string;
  amount_lost: number;
  transaction_id_utr?: string | null;
  beneficiary_upi_id?: string | null;
  beneficiary_bank?: string | null;
  current_status: TrackingStatus;
  complaint_status?: ComplaintStatus;
  complaint_status_updated_at?: string | null;
  status_history?: StatusHistoryItem[];
  created_at: string;
  updated_at: string;
  golden_hour_active: boolean;
  incident_timestamp_utc?: string | null;
  incident_timestamp_confirmed?: boolean;
  transaction_date?: string | null;
  transaction_time?: string | null;
  complaint_pack_generation_ms?: number | null;
  complaint_pack_generated_at?: string | null;

  ncrp_acknowledgement_token?: string | null;
  ncrp_submission_confirmed: boolean;
  bank_dispute_sr_number?: string | null;
  bank_submission_confirmed: boolean;
  police_station_ref?: string | null;
  submission_confirmed_at?: string | null;

  bank_email_sent?: boolean;
  bank_email_sent_at?: string | null;
  bank_email_to?: string | null;
  active_step_sla?: ActiveStepSlaStatus | null;
  reminders?: ReminderNotification[];

  checklist_items: EmergencyChecklistItem[];
  timeline: TimelineEvent[];
  follow_up_notes: FollowUpNote[];
  ready_documents: ReadyDocumentItem[];
  follow_up_info?: FollowUpInfo | null;
  important_next_actions: string[];
  disclaimer: string;
}

export interface EmergencyDashboardData {
  case_id: string;
  case_number: string;
  current_status: TrackingStatus;
  complaint_status?: ComplaintStatus;
  complaint_status_updated_at?: string | null;
  status_history?: StatusHistoryItem[];
  case_created_at: string;
  golden_hour_active: boolean;
  incident_timestamp_utc?: string | null;
  incident_timestamp_confirmed?: boolean;
  transaction_date?: string | null;
  transaction_time?: string | null;
  complaint_pack_generation_ms?: number | null;
  complaint_pack_generated_at?: string | null;
  amount_lost: number;
  transaction_id_utr?: string | null;
  beneficiary_upi_id?: string | null;
  important_next_actions: string[];
  pending_checklist_items: EmergencyChecklistItem[];
  completed_checklist_count: number;
  total_checklist_count: number;
  completion_percentage: number;
  active_step_sla?: ActiveStepSlaStatus | null;
  ready_documents: ReadyDocumentItem[];
  follow_up_info: FollowUpInfo;
  reference_numbers: Record<string, string | null>;
  official_links: OfficialLinkItem[];
  disclaimer: string;
}

export interface AddNotePayload {
  note_text: string;
  category?: string;
}

export interface UpdateReferenceNumbersPayload {
  ncrp_token?: string;
  bank_sr_number?: string;
  police_ref?: string;
  confirm_ncrp_submitted?: boolean;
  confirm_bank_submitted?: boolean;
}

export interface UpdateTrackingStatusPayload {
  status: TrackingStatus;
  status_change_note?: string;
}

// ============================================================================
// R3 Fraud Pattern Insights & Awareness Alerts
// ============================================================================
export interface UpiMatchCaseRef {
  case_id: string;
  case_number: string;
  title: string;
  fraud_category: string;
  amount_lost: number;
  status: string;
  incident_date?: string | null;
  is_sample_data?: boolean;
}

export interface UpiCheckResponse {
  upi_id: string;
  match_count: number;
  total_amount_reported: number;
  risk_level: "CLEAR" | "WARNING" | "HIGH" | "CRITICAL";
  summary_message: string;
  matching_cases: UpiMatchCaseRef[];
}

export interface PatternCluster {
  id: string;
  cluster_name: string;
  pattern_type: string;
  shared_characteristics: string[];
  upi_ids: string[];
  case_ids: string[];
  case_numbers: string[];
  cluster_size: number;
  total_amount: number;
  severity: string;
  is_new_pattern: boolean;
  detected_at: string;
  updated_at: string;
}

export interface UnclusteredCaseSummary {
  case_id: string;
  case_number: string;
  title: string;
  fraud_category: string;
  beneficiary_upi_id?: string | null;
  amount_lost: number;
  reason: string;
}

export interface AwarenessAlert {
  id: string;
  pattern_signature: string;
  title: string;
  summary: string;
  recommended_action: string;
  severity: "LOW" | "MEDIUM" | "HIGH" | "CRITICAL";
  cluster_id?: string | null;
  related_upi_ids: string[];
  related_case_count: number;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface R3InsightsResponse {
  total_cases_analyzed: number;
  sample_case_count: number;
  has_sample_data: boolean;
  clusters: PatternCluster[];
  unclustered_cases: UnclusteredCaseSummary[];
  unclustered_count: number;
  newly_detected_patterns: PatternCluster[];
  alerts: AwarenessAlert[];
}

// ============================================================================
// Victim-Helper Assistance Workflow & Admin Analytics
// ============================================================================
export type AssistanceStatus = "PENDING" | "ACCEPTED" | "REJECTED" | "IN_PROGRESS" | "COMPLETED";

export interface SupportNoteItem {
  id: string;
  author_id: string;
  author_name: string;
  note_text: string;
  created_at: string;
}

export interface AssignedHelperSummary {
  id: string;
  full_name: string;
  email: string;
  helper_organization?: string | null;
  helper_specialization?: string | null;
}

export interface AssistanceProposal {
  id: string;
  request_id: string;
  case_id: string;
  helper_id: string;
  helper_name: string;
  proposed_actions: string;
  guidance_notes: string;
  estimated_timeline: string;
  status: string;
  created_at: string;
  updated_at: string;
}

export interface AssistanceMessage {
  id: string;
  request_id: string;
  sender_id: string;
  sender_role: string;
  sender_name: string;
  message_text: string;
  created_at: string;
}

export interface AuthorisedCaseView {
  id: string;
  case_number: string;
  title: string;
  fraud_category: string;
  fraud_description: string;
  amount_lost: number;
  transaction_id_utr?: string | null;
  beneficiary_upi_id?: string | null;
  beneficiary_bank?: string | null;
  app_used?: string | null;
  incident_date?: string | null;
  status: string;
  golden_hour_active: boolean;
  evidence_count: number;
  evidence_items: Array<{
    id: string;
    file_name: string;
    category: string;
    description?: string | null;
    file_size_bytes: number;
    created_at?: string | null;
  }>;
}

export interface AssistanceRequestDetail {
  id: string;
  case_id: string;
  case_number: string;
  case_title: string;
  amount_lost: number;
  fraud_category: string;
  victim_id: string;
  victim_name: string;
  assigned_helper_id?: string | null;
  assigned_helper?: AssignedHelperSummary | null;
  status: AssistanceStatus;
  victim_message: string;
  urgency_level: string;
  progress_summary?: string | null;
  support_notes: SupportNoteItem[];
  proposals: AssistanceProposal[];
  messages: AssistanceMessage[];
  accepted_at?: string | null;
  completed_at?: string | null;
  created_at: string;
  updated_at: string;
  authorised_case?: AuthorisedCaseView | null;
}

export interface AdminAnalyticsResponse {
  total_cases: number;
  total_amount: number;
  new_cases_today: number;
  fraud_amount_today: number;
  sample_case_count: number;
  real_case_count: number;
  has_sample_data: boolean;
  filtered_cases: number;
  filtered_amount: number;
  applied_filters?: {
    dataset?: string;
    range_days?: number | null;
    start_date?: string | null;
    end_date?: string | null;
  };
  daily_trends: Array<{ date: string; cases: number; amount: number }>;
  weekly_trends: Array<{ week: string; cases: number; amount: number }>;
  monthly_trends: Array<{ month: string; cases: number; amount: number }>;
  top_reported_upis: Array<{
    upi_id: string;
    report_count: number;
    total_amount: number;
    case_numbers: string[];
  }>;
  category_breakdown: Array<{ category: string; cases: number; amount: number }>;
  upi_app_breakdown: Array<{ app_name: string; cases: number; amount: number }>;
  clusters: PatternCluster[];
  unclustered_count: number;
  newly_detected_patterns: PatternCluster[];
  alerts_total: number;
  alerts_active: number;
  assistance_stats: {
    total_requests: number;
    pending_requests: number;
    accepted_or_in_progress: number;
    completed_requests: number;
    rejected_requests: number;
    total_proposals: number;
    total_helpers: number;
    approved_helpers: number;
    pending_helpers: number;
    rejected_helpers?: number;
    deactivated_helpers?: number;
    assistance_schema_ready?: boolean;
    schema_notice?: string | null;
  };
}

export interface AdminCaseDetail {
  id: string;
  case_number: string;
  title: string;
  fraud_category: string;
  fraud_description: string;
  incident_date?: string | null;
  incident_timestamp_utc?: string | null;
  transaction_id_utr?: string | null;
  amount_lost: number;
  beneficiary_upi_id?: string | null;
  beneficiary_bank?: string | null;
  beneficiary_name?: string | null;
  sender_upi_id_masked?: string | null;
  upi_app: string;
  status: string;
  golden_hour_active: boolean;
  is_sample_data: boolean;
  created_at: string;
  updated_at: string;
  victim_summary: {
    victim_id: string;
    full_name: string;
    email_masked?: string | null;
    phone_masked?: string | null;
    bank_name?: string | null;
  };
  evidence_items: Array<{
    id: string;
    file_name: string;
    category: string;
    description?: string | null;
    content_type?: string | null;
    file_size_bytes: number;
    storage_location?: string | null;
    created_at?: string | null;
    has_preview: boolean;
  }>;
  available_reports: Array<{
    doc_type: string;
    label: string;
  }>;
}

export interface AdminHelperActivity {
  helper_id: string;
  assigned_total: number;
  active_count: number;
  completed_count: number;
  rejected_count: number;
  proposals_submitted: number;
  recent_history: Array<{
    request_id: string;
    case_number: string;
    case_title: string;
    status: string;
    updated_at: string;
  }>;
}

export interface AdminHelperActivityResponse {
  assistance_schema_ready: boolean;
  schema_notice?: string | null;
  by_helper: Record<string, AdminHelperActivity>;
}

export interface AssistanceNotificationItem {
  id: string;
  request_id: string;
  case_id: string;
  case_number: string;
  type: string;
  severity: "INFO" | "HIGH" | "SUCCESS" | "WARNING";
  title: string;
  message: string;
  created_at: string;
}

export interface AuditLogEntry {
  id: string;
  actor_user_id: string;
  actor_role: string;
  action: string;
  resource_type: string;
  resource_id?: string | null;
  result: "SUCCESS" | "DENIED" | "RATE_LIMITED" | "FAILED" | "ERROR" | string;
  metadata: Record<string, any>;
  created_at: string;
}

export interface AuditLogListResponse {
  items: AuditLogEntry[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  storage_mode: string;
}




