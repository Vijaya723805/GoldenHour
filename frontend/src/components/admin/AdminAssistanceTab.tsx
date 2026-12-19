"use client";

import React, { useState } from "react";
import { HeartHandshake, Clock, UserCheck, MessageSquareText, FileCheck2, AlertTriangle } from "lucide-react";
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { AssistanceRequestDetail, AssistanceStatus } from "@/types";

interface AdminAssistanceTabProps {
  assistanceList: AssistanceRequestDetail[];
  isLoading: boolean;
  schemaReady: boolean;
  schemaNotice?: string | null;
  formatCurrency: (amount: number) => string;
  formatDateTime: (iso: string) => string;
}

export function AdminAssistanceTab({
  assistanceList,
  isLoading,
  schemaReady,
  schemaNotice,
  formatCurrency,
  formatDateTime,
}: AdminAssistanceTabProps) {
  const [statusFilter, setStatusFilter] = useState<"ALL" | AssistanceStatus>("ALL");

  const filtered =
    statusFilter === "ALL"
      ? assistanceList
      : assistanceList.filter((req) => req.status === statusFilter);

  const counts = {
    ALL: assistanceList.length,
    PENDING: assistanceList.filter((r) => r.status === "PENDING").length,
    ACCEPTED: assistanceList.filter((r) => r.status === "ACCEPTED").length,
    IN_PROGRESS: assistanceList.filter((r) => r.status === "IN_PROGRESS").length,
    COMPLETED: assistanceList.filter((r) => r.status === "COMPLETED").length,
    REJECTED: assistanceList.filter((r) => r.status === "REJECTED").length,
  };

  return (
    <Card className="border-[#DCE7F0] bg-white shadow-card">
      <CardHeader className="border-b border-[#DCE7F0] space-y-3">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
          <div>
            <CardTitle className="text-base font-bold text-[#172F4D]">
              Assistance Workflow Monitor ({assistanceList.length})
            </CardTitle>
            <CardDescription className="text-xs text-[#71849A]">
              Monitor victim assistance requests, assigned helpers, submitted proposals, progress notes, and lifecycle timestamps.
            </CardDescription>
          </div>
          <div className="flex flex-wrap gap-1.5">
            {(["ALL", "PENDING", "ACCEPTED", "IN_PROGRESS", "COMPLETED", "REJECTED"] as const).map((st) => (
              <button
                key={st}
                onClick={() => setStatusFilter(st)}
                className={`px-2.5 py-1 rounded-lg text-[11px] font-bold transition-colors ${
                  statusFilter === st
                    ? "bg-[#172F4D] text-white"
                    : "bg-[#F1F6FB] text-[#172F4D] hover:bg-[#E1F1FB]"
                }`}
              >
                {st} ({counts[st]})
              </button>
            ))}
          </div>
        </div>
      </CardHeader>

      <CardContent className="p-5 space-y-4">
        {!schemaReady && (
          <div className="p-3.5 rounded-xl bg-amber-50 border border-amber-200 text-amber-900 text-xs flex items-start gap-2.5">
            <AlertTriangle className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
            <div>
              <p className="font-bold">Supabase Assistance Tables Not Migrated Yet</p>
              <p className="mt-0.5">
                {schemaNotice ||
                  "Apply docs/SUPABASE_SCHEMA.sql in the Supabase SQL Editor to enable assistance_requests, assistance_proposals, and assistance_messages."}
              </p>
            </div>
          </div>
        )}

        {isLoading && assistanceList.length === 0 ? (
          <div className="py-8 text-center text-xs text-[#71849A]">Loading assistance requests...</div>
        ) : filtered.length === 0 ? (
          <div className="py-10 text-center space-y-1.5">
            <HeartHandshake className="w-8 h-8 text-[#DCE7F0] mx-auto" />
            <p className="text-sm font-bold text-[#172F4D]">No Assistance Requests Found</p>
            <p className="text-xs text-[#71849A]">
              {statusFilter === "ALL"
                ? "No victim assistance requests have been submitted yet."
                : `No requests currently in "${statusFilter}" state.`}
            </p>
          </div>
        ) : (
          filtered.map((req) => (
            <div key={req.id} className="p-4 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] space-y-3">
              {/* Top Header */}
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-xs font-mono font-bold text-[#477DA8]">{req.case_number}</span>
                  <span className="text-sm font-bold text-[#172F4D]">{req.case_title}</span>
                  <Badge variant="outline" className="text-[10px] bg-white">
                    {formatCurrency(req.amount_lost)}
                  </Badge>
                </div>
                <div className="flex items-center gap-1.5">
                  <Badge
                    variant={req.urgency_level === "CRITICAL" ? "crimson" : "gold"}
                    className="text-[10px]"
                  >
                    {req.urgency_level}
                  </Badge>
                  <Badge
                    variant={
                      req.status === "COMPLETED"
                        ? "success"
                        : req.status === "REJECTED"
                        ? "crimson"
                        : req.status === "PENDING"
                        ? "gold"
                        : "default"
                    }
                    className="text-[10px]"
                  >
                    {req.status}
                  </Badge>
                </div>
              </div>

              {/* Victim & Assigned Helper */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
                <div className="p-3 rounded-lg bg-white border border-[#DCE7F0] space-y-1">
                  <p className="text-[11px] font-bold text-[#71849A]">Victim Request</p>
                  <p className="font-semibold text-[#172F4D]">{req.victim_name}</p>
                  <p className="text-[11px] text-[#172F4D]">{req.victim_message}</p>
                </div>
                <div className="p-3 rounded-lg bg-white border border-[#DCE7F0] space-y-1">
                  <p className="text-[11px] font-bold text-[#71849A] flex items-center gap-1">
                    <UserCheck className="w-3.5 h-3.5 text-[#477DA8]" />
                    Assigned Helper
                  </p>
                  {req.assigned_helper ? (
                    <>
                      <p className="font-semibold text-[#172F4D]">{req.assigned_helper.full_name}</p>
                      <p className="text-[11px] text-[#71849A]">
                        {req.assigned_helper.email}
                        {req.assigned_helper.helper_organization
                          ? ` • ${req.assigned_helper.helper_organization}`
                          : ""}
                      </p>
                      {req.assigned_helper.helper_specialization && (
                        <p className="text-[10px] text-[#477DA8]">
                          Specialization: {req.assigned_helper.helper_specialization}
                        </p>
                      )}
                    </>
                  ) : (
                    <p className="text-[11px] text-[#71849A]">Awaiting helper acceptance</p>
                  )}
                </div>
              </div>

              {/* Timestamps */}
              <div className="flex flex-wrap gap-x-4 gap-y-1 text-[10px] font-mono text-[#71849A]">
                <span className="inline-flex items-center gap-1">
                  <Clock className="w-3 h-3" />
                  Requested: {formatDateTime(req.created_at)}
                </span>
                {req.accepted_at && <span>Assigned: {formatDateTime(req.accepted_at)}</span>}
                {req.completed_at && <span>Completed: {formatDateTime(req.completed_at)}</span>}
                <span>Updated: {formatDateTime(req.updated_at)}</span>
              </div>

              {/* Progress Summary */}
              {req.progress_summary && (
                <div className="p-3 rounded-lg bg-white border border-[#DCE7F0] text-xs">
                  <p className="text-[10px] font-bold text-[#71849A] uppercase mb-0.5">Progress Update</p>
                  <p className="text-[#172F4D]">{req.progress_summary}</p>
                </div>
              )}

              {/* Helper Proposals */}
              {req.proposals && req.proposals.length > 0 && (
                <div className="space-y-2">
                  <p className="text-[11px] font-bold text-[#172F4D] flex items-center gap-1">
                    <FileCheck2 className="w-3.5 h-3.5 text-[#477DA8]" />
                    Helper Proposals ({req.proposals.length})
                  </p>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
                    {req.proposals.map((prop) => (
                      <div key={prop.id} className="p-3 rounded-lg bg-white border border-[#DCE7F0] text-xs space-y-1">
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-bold text-[#172F4D]">{prop.helper_name}</span>
                          <Badge variant="outline" className="text-[9px]">
                            {prop.estimated_timeline}
                          </Badge>
                        </div>
                        <p className="text-[11px] text-[#172F4D] whitespace-pre-line">{prop.proposed_actions}</p>
                        {prop.guidance_notes && (
                          <p className="text-[10px] text-[#71849A]">Guidance: {prop.guidance_notes}</p>
                        )}
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* Support Notes */}
              {req.support_notes && req.support_notes.length > 0 && (
                <div className="space-y-1.5">
                  <p className="text-[11px] font-bold text-[#172F4D] flex items-center gap-1">
                    <MessageSquareText className="w-3.5 h-3.5 text-[#477DA8]" />
                    Support Notes ({req.support_notes.length})
                  </p>
                  <div className="space-y-1">
                    {req.support_notes.map((note) => (
                      <div key={note.id} className="p-2.5 rounded-lg bg-white border border-[#DCE7F0] text-[11px]">
                        <div className="flex items-center justify-between text-[10px] text-[#71849A] mb-0.5">
                          <strong className="text-[#172F4D]">{note.author_name}</strong>
                          <span className="font-mono">{formatDateTime(note.created_at)}</span>
                        </div>
                        <p className="text-[#172F4D]">{note.note_text}</p>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          ))
        )}
      </CardContent>
    </Card>
  );
}
