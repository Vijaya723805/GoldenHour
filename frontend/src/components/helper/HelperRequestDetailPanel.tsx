"use client";

import React, { useState } from "react";
import {
  CheckCircle2,
  XCircle,
  FileText,
  ClipboardList,
  MessageSquare,
  Send,
  ExternalLink,
  Clock,
  Paperclip,
} from "lucide-react";
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { AssistanceRequestDetail, AssistanceStatus } from "@/types";
import { getHelperEvidencePreviewUrl } from "@/lib/api-client";

interface HelperRequestDetailPanelProps {
  selectedReq: AssistanceRequestDetail | null;
  currentHelperId?: string;
  token: string | null;
  isActionLoading: boolean;
  proposedActions: string;
  setProposedActions: (v: string) => void;
  guidanceNotes: string;
  setGuidanceNotes: (v: string) => void;
  estimatedTimeline: string;
  setEstimatedTimeline: (v: string) => void;
  progressStatus: AssistanceStatus;
  setProgressStatus: (v: AssistanceStatus) => void;
  progressSummary: string;
  setProgressSummary: (v: string) => void;
  supportNote: string;
  setSupportNote: (v: string) => void;
  chatMessage: string;
  setChatMessage: (v: string) => void;
  onAccept: (requestId: string) => Promise<void>;
  onReject: (requestId: string, reason: string) => Promise<void>;
  onSubmitProposal: (e: React.FormEvent) => Promise<void>;
  onUpdateProgress: (e: React.FormEvent) => Promise<void>;
  onSendMessage: () => Promise<void>;
  formatCurrency: (amount: number) => string;
  formatDateTime: (iso: string) => string;
}

export function statusBadge(st: AssistanceStatus) {
  switch (st) {
    case "PENDING":
      return <Badge variant="gold">PENDING</Badge>;
    case "ACCEPTED":
      return <Badge variant="success">ACCEPTED</Badge>;
    case "IN_PROGRESS":
      return <Badge variant="default">IN PROGRESS</Badge>;
    case "COMPLETED":
      return <Badge variant="success">COMPLETED</Badge>;
    case "REJECTED":
      return <Badge variant="crimson">REJECTED</Badge>;
  }
}

export function HelperRequestDetailPanel({
  selectedReq,
  currentHelperId,
  token,
  isActionLoading,
  proposedActions,
  setProposedActions,
  guidanceNotes,
  setGuidanceNotes,
  estimatedTimeline,
  setEstimatedTimeline,
  progressStatus,
  setProgressStatus,
  progressSummary,
  setProgressSummary,
  supportNote,
  setSupportNote,
  chatMessage,
  setChatMessage,
  onAccept,
  onReject,
  onSubmitProposal,
  onUpdateProgress,
  onSendMessage,
  formatCurrency,
  formatDateTime,
}: HelperRequestDetailPanelProps) {
  const [rejectReason, setRejectReason] = useState("");
  const [showRejectBox, setShowRejectBox] = useState(false);

  if (!selectedReq) {
    return (
      <Card className="border-[#DCE7F0] bg-white shadow-card">
        <CardContent className="p-12 text-center text-xs text-[#71849A]">
          Select an assistance request from the queue to inspect authorised case details and respond.
        </CardContent>
      </Card>
    );
  }

  const isAssignedToMe = selectedReq.assigned_helper_id === currentHelperId;

  return (
    <div className="space-y-5">
      {/* Authorised Case Details & Accept/Reject */}
      <Card className="border-[#DCE7F0] bg-white shadow-card">
        <CardHeader className="border-b border-[#DCE7F0] pb-4">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-xs font-mono font-bold text-[#477DA8]">{selectedReq.case_number}</span>
                {statusBadge(selectedReq.status)}
                <Badge variant="outline" className="text-[10px]">
                  Urgency: {selectedReq.urgency_level}
                </Badge>
              </div>
              <CardTitle className="text-lg font-bold text-[#172F4D] mt-1">{selectedReq.case_title}</CardTitle>
              <CardDescription className="text-xs text-[#71849A]">
                Victim: {selectedReq.victim_name} • Requested {formatDateTime(selectedReq.created_at)}
                {selectedReq.accepted_at ? ` • Accepted ${formatDateTime(selectedReq.accepted_at)}` : ""}
                {selectedReq.completed_at ? ` • Completed ${formatDateTime(selectedReq.completed_at)}` : ""}
              </CardDescription>
            </div>

            {selectedReq.status === "PENDING" && (
              <div className="flex flex-wrap gap-2">
                <Button
                  variant="primary"
                  size="sm"
                  isLoading={isActionLoading}
                  onClick={() => onAccept(selectedReq.id)}
                  className="bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-bold"
                >
                  <CheckCircle2 className="w-3.5 h-3.5 mr-1" />
                  Accept Request
                </Button>
                <Button
                  variant="outline"
                  size="sm"
                  disabled={isActionLoading}
                  onClick={() => setShowRejectBox((v) => !v)}
                  className="border-red-200 text-red-700 hover:bg-red-50 text-xs font-bold"
                >
                  <XCircle className="w-3.5 h-3.5 mr-1" />
                  Reject
                </Button>
              </div>
            )}
          </div>

          {showRejectBox && selectedReq.status === "PENDING" && (
            <div className="mt-3 p-3 rounded-xl bg-red-50 border border-red-200 space-y-2">
              <label className="block text-[11px] font-semibold text-red-900">
                Reason for declining (shared with victim)
              </label>
              <div className="flex flex-col sm:flex-row gap-2">
                <input
                  type="text"
                  value={rejectReason}
                  onChange={(e) => setRejectReason(e.target.value)}
                  placeholder="Optional reason (e.g., outside specialization or unavailable)..."
                  className="flex-1 px-3 py-1.5 rounded-lg bg-white border border-red-200 text-xs text-[#172F4D]"
                />
                <Button
                  variant="primary"
                  size="sm"
                  isLoading={isActionLoading}
                  onClick={async () => {
                    await onReject(selectedReq.id, rejectReason);
                    setRejectReason("");
                    setShowRejectBox(false);
                  }}
                  className="bg-red-600 hover:bg-red-700 text-white text-xs font-bold"
                >
                  Confirm Reject
                </Button>
              </div>
            </div>
          )}
        </CardHeader>

        <CardContent className="p-5 space-y-4">
          <div className="p-3.5 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] text-xs text-[#172F4D]">
            <span className="text-[10px] font-bold uppercase text-[#71849A] block mb-1">
              Victim Assistance Request
            </span>
            {selectedReq.victim_message}
          </div>

          {selectedReq.progress_summary && (
            <div className="p-3 rounded-xl bg-emerald-50/60 border border-emerald-200 text-xs text-emerald-950">
              <span className="text-[10px] font-bold uppercase text-emerald-800 block mb-0.5">
                Current Progress Summary
              </span>
              {selectedReq.progress_summary}
            </div>
          )}

          {selectedReq.authorised_case && (
            <div className="space-y-3">
              <p className="text-xs font-bold text-[#172F4D] flex items-center gap-1.5">
                <FileText className="w-4 h-4 text-[#477DA8]" />
                Authorised Case &amp; Evidence Details
              </p>
              <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 text-xs">
                <div className="p-2.5 rounded-lg bg-[#F1F6FB] border border-[#DCE7F0]">
                  <span className="text-[10px] text-[#71849A] block">Amount Lost</span>
                  <span className="font-mono font-bold text-[#172F4D]">
                    {formatCurrency(selectedReq.authorised_case.amount_lost)}
                  </span>
                </div>
                <div className="p-2.5 rounded-lg bg-[#F1F6FB] border border-[#DCE7F0]">
                  <span className="text-[10px] text-[#71849A] block">Payee UPI ID</span>
                  <span className="font-mono font-bold text-[#172F4D] break-all">
                    {selectedReq.authorised_case.beneficiary_upi_id || "N/A"}
                  </span>
                </div>
                <div className="p-2.5 rounded-lg bg-[#F1F6FB] border border-[#DCE7F0]">
                  <span className="text-[10px] text-[#71849A] block">UTR / Reference</span>
                  <span className="font-mono font-bold text-[#172F4D] break-all">
                    {selectedReq.authorised_case.transaction_id_utr || "Pending"}
                  </span>
                </div>
                <div className="p-2.5 rounded-lg bg-[#F1F6FB] border border-[#DCE7F0]">
                  <span className="text-[10px] text-[#71849A] block">Category</span>
                  <span className="font-semibold text-[#172F4D]">
                    {selectedReq.authorised_case.fraud_category}
                  </span>
                </div>
                <div className="p-2.5 rounded-lg bg-[#F1F6FB] border border-[#DCE7F0]">
                  <span className="text-[10px] text-[#71849A] block">App / Bank</span>
                  <span className="font-semibold text-[#172F4D]">
                    {selectedReq.authorised_case.app_used || "UPI"} /{" "}
                    {selectedReq.authorised_case.beneficiary_bank || "N/A"}
                  </span>
                </div>
                <div className="p-2.5 rounded-lg bg-[#F1F6FB] border border-[#DCE7F0]">
                  <span className="text-[10px] text-[#71849A] block">Evidence Files</span>
                  <span className="font-bold text-[#172F4D]">
                    {selectedReq.authorised_case.evidence_count} item(s)
                  </span>
                </div>
              </div>

              {selectedReq.authorised_case.fraud_description && (
                <p className="text-xs text-[#71849A] leading-relaxed">
                  <strong className="text-[#172F4D]">Incident Summary:</strong>{" "}
                  {selectedReq.authorised_case.fraud_description}
                </p>
              )}

              {selectedReq.authorised_case.evidence_items.length > 0 && (
                <div className="space-y-1.5">
                  <p className="text-[11px] font-bold text-[#172F4D] flex items-center gap-1">
                    <Paperclip className="w-3.5 h-3.5 text-[#477DA8]" />
                    Authorised Evidence Attachments
                  </p>
                  <div className="flex flex-wrap gap-2">
                    {selectedReq.authorised_case.evidence_items.map((ev) => (
                      <a
                        key={ev.id}
                        href={getHelperEvidencePreviewUrl(selectedReq.id, ev.id, token)}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg bg-[#E1F1FB] hover:bg-[#d2e9f9] border border-[#DCE7F0] text-[11px] font-mono text-[#172F4D]"
                      >
                        <span>
                          {ev.category}: {ev.file_name}
                        </span>
                        <ExternalLink className="w-3 h-3 text-[#477DA8]" />
                      </a>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}
        </CardContent>
      </Card>

      {/* Assigned Helper Actions */}
      {isAssignedToMe && (
        <>
          {/* Action Proposal */}
          <Card className="border-[#DCE7F0] bg-white shadow-card">
            <CardHeader className="pb-3">
              <CardTitle className="text-sm font-bold text-[#172F4D] flex items-center gap-1.5">
                <ClipboardList className="w-4 h-4 text-[#477DA8]" />
                Action Proposal
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              {selectedReq.status !== "COMPLETED" && (
                <form onSubmit={onSubmitProposal} className="space-y-3">
                  <div>
                    <label className="block text-[11px] font-semibold text-[#172F4D] mb-1">
                      Proposed Actions &amp; Escalation Plan
                    </label>
                    <textarea
                      rows={3}
                      required
                      value={proposedActions}
                      onChange={(e) => setProposedActions(e.target.value)}
                      placeholder="Explain concrete steps, bank nodal escalation, and 1930 follow-up you will guide..."
                      className="w-full px-3 py-2 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] text-xs text-[#172F4D]"
                    />
                  </div>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                    <div>
                      <label className="block text-[11px] font-semibold text-[#172F4D] mb-1">
                        Guidance Notes for Victim
                      </label>
                      <input
                        type="text"
                        value={guidanceNotes}
                        onChange={(e) => setGuidanceNotes(e.target.value)}
                        placeholder="e.g. Keep UTR and 1930 token ready"
                        className="w-full px-3 py-2 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] text-xs text-[#172F4D]"
                      />
                    </div>
                    <div>
                      <label className="block text-[11px] font-semibold text-[#172F4D] mb-1">
                        Estimated Timeline
                      </label>
                      <input
                        type="text"
                        value={estimatedTimeline}
                        onChange={(e) => setEstimatedTimeline(e.target.value)}
                        className="w-full px-3 py-2 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] text-xs text-[#172F4D]"
                      />
                    </div>
                  </div>
                  <Button
                    type="submit"
                    variant="primary"
                    size="sm"
                    isLoading={isActionLoading}
                    className="bg-[#172F4D] hover:bg-[#1D3B60] text-white text-xs font-bold"
                  >
                    Submit Proposal
                  </Button>
                </form>
              )}

              {selectedReq.proposals.length > 0 && (
                <div className="pt-2 border-t border-[#DCE7F0] space-y-2">
                  <p className="text-[11px] font-bold text-[#71849A]">Submitted Proposals ({selectedReq.proposals.length})</p>
                  {selectedReq.proposals.map((p) => (
                    <div key={p.id} className="p-3 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] text-xs space-y-1">
                      <div className="flex flex-wrap items-center justify-between gap-2 text-[10px] font-mono text-[#477DA8]">
                        <span>Timeline: {p.estimated_timeline}</span>
                        <div className="flex items-center gap-2">
                          <Badge variant="outline" className="text-[9px] bg-white">
                            {p.status}
                          </Badge>
                          <span>{formatDateTime(p.created_at)}</span>
                        </div>
                      </div>
                      <p className="text-[#172F4D] whitespace-pre-line">{p.proposed_actions}</p>
                      {p.guidance_notes && <p className="text-[11px] text-[#71849A]">Guidance: {p.guidance_notes}</p>}
                    </div>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>

          {/* Update Progress & Support Notes */}
          <Card className="border-[#DCE7F0] bg-white shadow-card">
            <CardHeader className="pb-3">
              <CardTitle className="text-sm font-bold text-[#172F4D] flex items-center gap-1.5">
                <Clock className="w-4 h-4 text-[#477DA8]" />
                Progress Tracking &amp; Support Notes
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <form onSubmit={onUpdateProgress} className="space-y-3">
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <div>
                    <label className="block text-[11px] font-semibold text-[#172F4D] mb-1">Status</label>
                    <select
                      value={progressStatus}
                      onChange={(e) => setProgressStatus(e.target.value as AssistanceStatus)}
                      className="w-full px-3 py-2 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] text-xs text-[#172F4D]"
                    >
                      <option value="ACCEPTED">ACCEPTED</option>
                      <option value="IN_PROGRESS">IN_PROGRESS</option>
                      <option value="COMPLETED">COMPLETED</option>
                    </select>
                  </div>
                  <div>
                    <label className="block text-[11px] font-semibold text-[#172F4D] mb-1">Progress Summary</label>
                    <input
                      type="text"
                      value={progressSummary}
                      onChange={(e) => setProgressSummary(e.target.value)}
                      placeholder="e.g. Nodal officer email drafted & lien escalated"
                      className="w-full px-3 py-2 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] text-xs text-[#172F4D]"
                    />
                  </div>
                </div>
                <div>
                  <label className="block text-[11px] font-semibold text-[#172F4D] mb-1">
                    Add Support Note (Notifies Victim)
                  </label>
                  <textarea
                    rows={2}
                    value={supportNote}
                    onChange={(e) => setSupportNote(e.target.value)}
                    placeholder="Record actionable support notes visible to the victim..."
                    className="w-full px-3 py-2 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] text-xs text-[#172F4D]"
                  />
                </div>
                <Button
                  type="submit"
                  variant="primary"
                  size="sm"
                  isLoading={isActionLoading}
                  className="bg-[#172F4D] hover:bg-[#1D3B60] text-white text-xs font-bold"
                >
                  Save Progress Update
                </Button>
              </form>

              {selectedReq.support_notes && selectedReq.support_notes.length > 0 && (
                <div className="pt-2 border-t border-[#DCE7F0] space-y-2">
                  <p className="text-[11px] font-bold text-[#71849A]">Support Notes &amp; History ({selectedReq.support_notes.length})</p>
                  <div className="space-y-1.5 max-h-48 overflow-y-auto">
                    {selectedReq.support_notes.map((n) => (
                      <div key={n.id} className="p-2.5 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] text-xs">
                        <div className="flex justify-between text-[10px] text-[#71849A] mb-0.5">
                          <strong className="text-[#172F4D]">{n.author_name}</strong>
                          <span className="font-mono">{formatDateTime(n.created_at)}</span>
                        </div>
                        <p className="text-[#172F4D]">{n.note_text}</p>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </CardContent>
          </Card>

          {/* Victim Communication */}
          <Card className="border-[#DCE7F0] bg-white shadow-card">
            <CardHeader className="pb-3">
              <CardTitle className="text-sm font-bold text-[#172F4D] flex items-center gap-1.5">
                <MessageSquare className="w-4 h-4 text-[#477DA8]" />
                Victim Communication ({selectedReq.messages.length})
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              <div className="space-y-2 max-h-56 overflow-y-auto">
                {selectedReq.messages.length === 0 ? (
                  <p className="text-xs text-[#71849A]">No messages exchanged yet.</p>
                ) : (
                  selectedReq.messages.map((m) => (
                    <div
                      key={m.id}
                      className={`p-2.5 rounded-xl text-xs ${
                        m.sender_role === "HELPER"
                          ? "bg-[#172F4D] text-white ml-8"
                          : "bg-[#F1F6FB] text-[#172F4D] mr-8 border border-[#DCE7F0]"
                      }`}
                    >
                      <div className="flex justify-between text-[10px] opacity-80 mb-0.5">
                        <span className="font-bold">
                          {m.sender_name} ({m.sender_role})
                        </span>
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
                  value={chatMessage}
                  onChange={(e) => setChatMessage(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter") {
                      e.preventDefault();
                      onSendMessage();
                    }
                  }}
                  placeholder="Reply to victim..."
                  className="flex-1 px-3 py-2 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] text-xs text-[#172F4D]"
                />
                <Button
                  type="button"
                  variant="primary"
                  size="sm"
                  isLoading={isActionLoading}
                  onClick={onSendMessage}
                  className="bg-[#172F4D] hover:bg-[#1D3B60] text-white text-xs font-bold"
                >
                  <Send className="w-3.5 h-3.5 mr-1" />
                  Send
                </Button>
              </div>
            </CardContent>
          </Card>
        </>
      )}
    </div>
  );
}
