"use client";

import React, { useState, useEffect } from "react";
import {
  Clock,
  CheckCircle2,
  FileText,
  Send,
  RefreshCw,
  AlertCircle,
  ShieldCheck,
  XCircle,
  MessageSquare,
  ClipboardList,
} from "lucide-react";
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { useAuth } from "@/context/auth-context";
import { useLanguage } from "@/context/language-context";
import {
  fetchHelperOverview,
  fetchHelperRequests,
  fetchHelperRequestDetail,
  acceptAssistanceRequest,
  rejectAssistanceRequest,
  submitHelperProposal,
  updateAssistanceProgress,
  sendAssistanceMessage,
} from "@/lib/api-client";
import { AssistanceRequestDetail, AssistanceStatus } from "@/types";

export default function HelperDashboardPage() {
  const { user, token } = useAuth();
  const { formatCurrency, formatDateTime } = useLanguage();

  const [overview, setOverview] = useState<{
    pending_requests: number;
    accepted_requests: number;
    completed_cases: number;
    total_visible: number;
  }>({ pending_requests: 0, accepted_requests: 0, completed_cases: 0, total_visible: 0 });
  const [requests, setRequests] = useState<AssistanceRequestDetail[]>([]);
  const [selectedReq, setSelectedReq] = useState<AssistanceRequestDetail | null>(null);
  const [filterTab, setFilterTab] = useState<"ALL" | "PENDING" | "ASSIGNED" | "COMPLETED">("ALL");
  const [isLoading, setIsLoading] = useState(true);
  const [isActionLoading, setIsActionLoading] = useState(false);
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
    setTimeout(() => setFeedback(null), 5000);
  };

  const loadData = async (preserveSelectedId?: string) => {
    setIsLoading(true);
    try {
      const [ovRes, reqRes] = await Promise.all([
        fetchHelperOverview(token),
        fetchHelperRequests(token),
      ]);
      if (ovRes.success && ovRes.data) setOverview(ovRes.data);
      if (reqRes.success && reqRes.data) {
        setRequests(reqRes.data);
        const targetId = preserveSelectedId || selectedReq?.id || reqRes.data[0]?.id;
        if (targetId) {
          const detRes = await fetchHelperRequestDetail(targetId, token);
          if (detRes.success && detRes.data) {
            setSelectedReq(detRes.data);
            setProgressStatus(detRes.data.status);
          }
        } else {
          setSelectedReq(null);
        }
      }
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, [token]);

  const handleSelectRequest = async (reqId: string) => {
    const detRes = await fetchHelperRequestDetail(reqId, token);
    if (detRes.success && detRes.data) {
      setSelectedReq(detRes.data);
      setProgressStatus(detRes.data.status);
    } else {
      notify("error", detRes.error?.message || "Could not load case details.");
    }
  };

  const handleAccept = async (reqId: string) => {
    setIsActionLoading(true);
    try {
      const res = await acceptAssistanceRequest(reqId, token);
      if (res.success && res.data) {
        notify("success", "Request accepted and atomically assigned to you.");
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

  const handleReject = async (reqId: string) => {
    setIsActionLoading(true);
    try {
      const res = await rejectAssistanceRequest(reqId, "Declined by responder", token);
      if (res.success) {
        notify("success", "Request declined.");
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
        notify("success", `Progress updated to ${res.data.status}.`);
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
        setSelectedReq((prev) => (prev ? { ...prev, ...res.data!, authorised_case: prev.authorised_case } : res.data!));
        setChatMessage("");
      } else {
        notify("error", res.error?.message || "Failed to send message.");
      }
    } finally {
      setIsActionLoading(false);
    }
  };

  const filteredRequests = requests.filter((r) => {
    if (filterTab === "PENDING") return r.status === "PENDING";
    if (filterTab === "ASSIGNED") return r.assigned_helper_id === user?.id && r.status !== "COMPLETED";
    if (filterTab === "COMPLETED") return r.assigned_helper_id === user?.id && r.status === "COMPLETED";
    return true;
  });

  const statusBadge = (st: AssistanceStatus) => {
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
  };

  return (
    <div className="space-y-6 animate-fadeIn pb-12">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-extrabold text-[#172F4D] tracking-tight">
            Helper Assistance Dashboard
          </h1>
          <p className="text-xs text-[#71849A] mt-1">
            Review incoming victim requests, accept cases atomically, submit action proposals, and track recovery progress.
          </p>
        </div>
        <Button
          variant="outline"
          size="sm"
          onClick={() => loadData()}
          isLoading={isLoading}
          className="text-xs border-[#DCE7F0] bg-white text-[#172F4D]"
        >
          <RefreshCw className="w-3.5 h-3.5 mr-1.5" />
          Refresh Queue
        </Button>
      </div>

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

      {/* Overview KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <Card className="border-[#DCE7F0] bg-white shadow-card">
          <CardContent className="p-5 flex items-center justify-between">
            <div>
              <p className="text-xs font-semibold text-[#71849A]">Pending Requests</p>
              <p className="text-2xl font-extrabold text-[#172F4D] mt-1">{overview.pending_requests}</p>
            </div>
            <div className="w-10 h-10 rounded-xl bg-amber-50 border border-amber-200 flex items-center justify-center text-amber-700">
              <Clock className="w-5 h-5" />
            </div>
          </CardContent>
        </Card>
        <Card className="border-[#DCE7F0] bg-white shadow-card">
          <CardContent className="p-5 flex items-center justify-between">
            <div>
              <p className="text-xs font-semibold text-[#71849A]">My Accepted / Active</p>
              <p className="text-2xl font-extrabold text-[#172F4D] mt-1">{overview.accepted_requests}</p>
            </div>
            <div className="w-10 h-10 rounded-xl bg-[#E1F1FB] border border-[#DCE7F0] flex items-center justify-center text-[#172F4D]">
              <ShieldCheck className="w-5 h-5" />
            </div>
          </CardContent>
        </Card>
        <Card className="border-[#DCE7F0] bg-white shadow-card">
          <CardContent className="p-5 flex items-center justify-between">
            <div>
              <p className="text-xs font-semibold text-[#71849A]">Completed Cases</p>
              <p className="text-2xl font-extrabold text-emerald-700 mt-1">{overview.completed_cases}</p>
            </div>
            <div className="w-10 h-10 rounded-xl bg-emerald-50 border border-emerald-200 flex items-center justify-center text-emerald-700">
              <CheckCircle2 className="w-5 h-5" />
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Main Split Workspace */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Left: Request Queue */}
        <div className="lg:col-span-5 space-y-4">
          <Card className="border-[#DCE7F0] bg-white shadow-card">
            <CardHeader className="pb-3 border-b border-[#DCE7F0]">
              <CardTitle className="text-sm font-bold text-[#172F4D]">
                Authorised Assistance Requests
              </CardTitle>
              <div className="flex flex-wrap gap-1.5 pt-2">
                {(["ALL", "PENDING", "ASSIGNED", "COMPLETED"] as const).map((tab) => (
                  <button
                    key={tab}
                    onClick={() => setFilterTab(tab)}
                    className={`px-2.5 py-1 rounded-lg text-[11px] font-bold transition-colors ${
                      filterTab === tab
                        ? "bg-[#172F4D] text-white"
                        : "bg-[#F1F6FB] text-[#71849A] hover:text-[#172F4D]"
                    }`}
                  >
                    {tab}
                  </button>
                ))}
              </div>
            </CardHeader>
            <CardContent className="p-3 space-y-2.5 max-h-[650px] overflow-y-auto">
              {filteredRequests.length === 0 ? (
                <p className="p-6 text-center text-xs text-[#71849A]">
                  No assistance requests in this view.
                </p>
              ) : (
                filteredRequests.map((req) => {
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
                        <span className="text-xs font-mono font-bold text-[#477DA8]">
                          {req.case_number}
                        </span>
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

        {/* Right: Selected Case Details, Proposal, Progress & Chat */}
        <div className="lg:col-span-7 space-y-5">
          {!selectedReq ? (
            <Card className="border-[#DCE7F0] bg-white shadow-card">
              <CardContent className="p-12 text-center text-xs text-[#71849A]">
                Select an assistance request from the left queue to inspect authorised case details and respond.
              </CardContent>
            </Card>
          ) : (
            <>
              {/* Authorised Case Details & Accept/Reject */}
              <Card className="border-[#DCE7F0] bg-white shadow-card">
                <CardHeader className="border-b border-[#DCE7F0] pb-4">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="text-xs font-mono font-bold text-[#477DA8]">
                          {selectedReq.case_number}
                        </span>
                        {statusBadge(selectedReq.status)}
                        <Badge variant="outline" className="text-[10px]">
                          Urgency: {selectedReq.urgency_level}
                        </Badge>
                      </div>
                      <CardTitle className="text-lg font-bold text-[#172F4D] mt-1">
                        {selectedReq.case_title}
                      </CardTitle>
                      <CardDescription className="text-xs text-[#71849A]">
                        Victim: {selectedReq.victim_name} • Requested {formatDateTime(selectedReq.created_at)}
                      </CardDescription>
                    </div>

                    {selectedReq.status === "PENDING" && (
                      <div className="flex gap-2">
                        <Button
                          variant="primary"
                          size="sm"
                          isLoading={isActionLoading}
                          onClick={() => handleAccept(selectedReq.id)}
                          className="bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-bold"
                        >
                          <CheckCircle2 className="w-3.5 h-3.5 mr-1" />
                          Accept Request
                        </Button>
                        <Button
                          variant="outline"
                          size="sm"
                          isLoading={isActionLoading}
                          onClick={() => handleReject(selectedReq.id)}
                          className="border-red-200 text-red-700 hover:bg-red-50 text-xs font-bold"
                        >
                          <XCircle className="w-3.5 h-3.5 mr-1" />
                          Reject
                        </Button>
                      </div>
                    )}
                  </div>
                </CardHeader>

                <CardContent className="p-5 space-y-4">
                  <div className="p-3.5 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] text-xs text-[#172F4D]">
                    <span className="text-[10px] font-bold uppercase text-[#71849A] block mb-1">
                      Victim Assistance Request
                    </span>
                    {selectedReq.victim_message}
                  </div>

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
                        <div className="flex flex-wrap gap-2">
                          {selectedReq.authorised_case.evidence_items.map((ev) => (
                            <span
                              key={ev.id}
                              className="px-2.5 py-1 rounded-lg bg-[#E1F1FB] border border-[#DCE7F0] text-[11px] font-mono text-[#172F4D]"
                            >
                              {ev.category}: {ev.file_name}
                            </span>
                          ))}
                        </div>
                      )}
                    </div>
                  )}
                </CardContent>
              </Card>

              {/* Assigned Helper Actions: Proposal, Progress Update & Victim Chat */}
              {selectedReq.assigned_helper_id === user?.id && (
                <>
                  {/* Submit Proposal */}
                  <Card className="border-[#DCE7F0] bg-white shadow-card">
                    <CardHeader className="pb-3">
                      <CardTitle className="text-sm font-bold text-[#172F4D] flex items-center gap-1.5">
                        <ClipboardList className="w-4 h-4 text-[#477DA8]" />
                        Submit Action Proposal to Victim
                      </CardTitle>
                    </CardHeader>
                    <CardContent className="space-y-4">
                      <form onSubmit={handleSubmitProposal} className="space-y-3">
                        <div>
                          <label className="block text-[11px] font-semibold text-[#172F4D] mb-1">
                            Proposed Actions &amp; Escalation Plan
                          </label>
                          <textarea
                            rows={3}
                            required
                            value={proposedActions}
                            onChange={(e) => setProposedActions(e.target.value)}
                            placeholder="Explain the concrete steps, bank nodal escalation, and 1930 follow-up you will guide..."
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

                      {selectedReq.proposals.length > 0 && (
                        <div className="pt-3 border-t border-[#DCE7F0] space-y-2">
                          <p className="text-[11px] font-bold text-[#71849A]">Submitted Proposals</p>
                          {selectedReq.proposals.map((p) => (
                            <div key={p.id} className="p-3 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] text-xs space-y-1">
                              <div className="flex justify-between text-[10px] text-[#477DA8] font-mono">
                                <span>Timeline: {p.estimated_timeline}</span>
                                <span>{formatDateTime(p.created_at)}</span>
                              </div>
                              <p className="text-[#172F4D]">{p.proposed_actions}</p>
                            </div>
                          ))}
                        </div>
                      )}
                    </CardContent>
                  </Card>

                  {/* Update Progress & Support Notes */}
                  <Card className="border-[#DCE7F0] bg-white shadow-card">
                    <CardHeader className="pb-3">
                      <CardTitle className="text-sm font-bold text-[#172F4D]">
                        Update Assistance Progress &amp; Support Notes
                      </CardTitle>
                    </CardHeader>
                    <CardContent>
                      <form onSubmit={handleUpdateProgress} className="space-y-3">
                        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                          <div>
                            <label className="block text-[11px] font-semibold text-[#172F4D] mb-1">
                              Status
                            </label>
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
                            <label className="block text-[11px] font-semibold text-[#172F4D] mb-1">
                              Progress Summary
                            </label>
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
                            Add Support Note (Optional)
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
                    </CardContent>
                  </Card>

                  {/* Victim Communication */}
                  <Card className="border-[#DCE7F0] bg-white shadow-card">
                    <CardHeader className="pb-3">
                      <CardTitle className="text-sm font-bold text-[#172F4D] flex items-center gap-1.5">
                        <MessageSquare className="w-4 h-4 text-[#477DA8]" />
                        Victim Communication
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
                          value={chatMessage}
                          onChange={(e) => setChatMessage(e.target.value)}
                          placeholder="Reply to victim..."
                          className="flex-1 px-3 py-2 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] text-xs text-[#172F4D]"
                        />
                        <Button
                          type="button"
                          variant="primary"
                          size="sm"
                          isLoading={isActionLoading}
                          onClick={handleSendMessage}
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
            </>
          )}
        </div>
      </div>
    </div>
  );
}
