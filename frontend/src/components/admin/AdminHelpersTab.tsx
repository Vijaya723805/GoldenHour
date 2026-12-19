"use client";

import React, { useState } from "react";
import { CheckCircle2, XCircle, Building2, Briefcase, Clock, History, ShieldCheck } from "lucide-react";
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { AdminHelperActivityResponse, HelperStatus, UserProfile } from "@/types";

interface AdminHelpersTabProps {
  helpers: UserProfile[];
  helperActivity: AdminHelperActivityResponse | null;
  isLoading: boolean;
  busyHelperId: string | null;
  onUpdateStatus: (helperId: string, newStatus: HelperStatus) => Promise<void>;
  formatDateTime: (iso: string) => string;
}

export function AdminHelpersTab({
  helpers,
  helperActivity,
  isLoading,
  busyHelperId,
  onUpdateStatus,
  formatDateTime,
}: AdminHelpersTabProps) {
  const [statusFilter, setStatusFilter] = useState<"ALL" | HelperStatus>("ALL");
  const [expandedHelperId, setExpandedHelperId] = useState<string | null>(null);

  const filteredHelpers =
    statusFilter === "ALL" ? helpers : helpers.filter((h) => h.helper_status === statusFilter);

  const counts = {
    ALL: helpers.length,
    PENDING: helpers.filter((h) => h.helper_status === "PENDING").length,
    APPROVED: helpers.filter((h) => h.helper_status === "APPROVED").length,
    REJECTED: helpers.filter((h) => h.helper_status === "REJECTED").length,
    DEACTIVATED: helpers.filter((h) => h.helper_status === "DEACTIVATED").length,
  };

  return (
    <Card className="border-[#DCE7F0] bg-white shadow-card">
      <CardHeader className="border-b border-[#DCE7F0] space-y-3">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
          <div>
            <CardTitle className="text-base font-bold text-[#172F4D]">
              Helper Account Governance ({helpers.length})
            </CardTitle>
            <CardDescription className="text-xs text-[#71849A]">
              Review helper registrations, approve or reject applicants, activate/deactivate accounts, and inspect assistance activity. Only approved helpers can access the Helper Dashboard.
            </CardDescription>
          </div>
          <div className="flex flex-wrap gap-1.5">
            {(["ALL", "PENDING", "APPROVED", "REJECTED", "DEACTIVATED"] as const).map((st) => (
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

      <CardContent className="p-5 space-y-3">
        {isLoading && helpers.length === 0 ? (
          <div className="py-8 text-center text-xs text-[#71849A]">Loading helper accounts...</div>
        ) : filteredHelpers.length === 0 ? (
          <div className="py-8 text-center space-y-1">
            <p className="text-sm font-bold text-[#172F4D]">No Helper Accounts Found</p>
            <p className="text-xs text-[#71849A]">
              No helper registrations match the "{statusFilter}" filter.
            </p>
          </div>
        ) : (
          filteredHelpers.map((h) => {
            const act = helperActivity?.by_helper?.[h.id];
            const isExpanded = expandedHelperId === h.id;
            return (
              <div
                key={h.id}
                className="p-4 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] space-y-3"
              >
                <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
                  <div className="space-y-1.5">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-sm font-bold text-[#172F4D]">{h.full_name}</span>
                      <Badge
                        variant={
                          h.helper_status === "APPROVED"
                            ? "success"
                            : h.helper_status === "PENDING"
                            ? "gold"
                            : "crimson"
                        }
                        className="text-[10px]"
                      >
                        {h.helper_status}
                      </Badge>
                      {!h.is_active && (
                        <Badge variant="outline" className="text-[10px] border-red-200 text-red-700 bg-white">
                          INACTIVE
                        </Badge>
                      )}
                    </div>

                    <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-[#71849A]">
                      <span className="font-mono">{h.email}</span>
                      <span>Phone: {h.phone_number}</span>
                      <span className="inline-flex items-center gap-1">
                        <Building2 className="w-3 h-3 text-[#477DA8]" />
                        {h.helper_organization || "Independent Responder"}
                      </span>
                      <span className="inline-flex items-center gap-1">
                        <Briefcase className="w-3 h-3 text-[#477DA8]" />
                        {h.helper_specialization || "Cyber Fraud Support"}
                      </span>
                    </div>

                    {h.helper_bio && (
                      <p className="text-[11px] text-[#172F4D] bg-white/80 p-2.5 rounded-lg border border-[#DCE7F0]">
                        {h.helper_bio}
                      </p>
                    )}

                    <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-[10px] font-mono text-[#71849A]">
                      <span className="inline-flex items-center gap-1">
                        <Clock className="w-3 h-3" />
                        Registered: {formatDateTime(h.created_at)}
                      </span>
                      {h.approved_at && (
                        <span className="inline-flex items-center gap-1 text-emerald-700">
                          <ShieldCheck className="w-3 h-3" />
                          Approved: {formatDateTime(h.approved_at)}
                        </span>
                      )}
                      {act && (
                        <span>
                          Activity: <strong>{act.assigned_total}</strong> assigned •{" "}
                          <strong>{act.active_count}</strong> active •{" "}
                          <strong>{act.completed_count}</strong> completed •{" "}
                          <strong>{act.proposals_submitted}</strong> proposals
                        </span>
                      )}
                    </div>
                  </div>

                  <div className="flex flex-wrap gap-2 shrink-0">
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => setExpandedHelperId(isExpanded ? null : h.id)}
                      className="bg-white border-[#DCE7F0] text-[#172F4D] text-xs"
                    >
                      <History className="w-3.5 h-3.5 mr-1" />
                      {isExpanded ? "Hide History" : "Activity"}
                    </Button>

                    {h.helper_status !== "APPROVED" && (
                      <Button
                        variant="primary"
                        size="sm"
                        disabled={busyHelperId !== null}
                        isLoading={busyHelperId === h.id}
                        onClick={() => onUpdateStatus(h.id, "APPROVED")}
                        className="bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-bold"
                      >
                        <CheckCircle2 className="w-3.5 h-3.5 mr-1" />
                        {h.helper_status === "DEACTIVATED" ? "Activate" : "Approve"}
                      </Button>
                    )}

                    {h.helper_status === "PENDING" && (
                      <Button
                        variant="outline"
                        size="sm"
                        disabled={busyHelperId !== null}
                        isLoading={busyHelperId === h.id}
                        onClick={() => onUpdateStatus(h.id, "REJECTED")}
                        className="border-red-200 bg-white text-red-700 hover:bg-red-50 text-xs font-bold"
                      >
                        <XCircle className="w-3.5 h-3.5 mr-1" />
                        Reject
                      </Button>
                    )}

                    {h.helper_status === "APPROVED" && (
                      <Button
                        variant="outline"
                        size="sm"
                        disabled={busyHelperId !== null}
                        isLoading={busyHelperId === h.id}
                        onClick={() => onUpdateStatus(h.id, "DEACTIVATED")}
                        className="border-red-200 bg-white text-red-700 hover:bg-red-50 text-xs font-bold"
                      >
                        Deactivate
                      </Button>
                    )}
                  </div>
                </div>

                {isExpanded && (
                  <div className="p-3.5 rounded-xl bg-white border border-[#DCE7F0] space-y-2">
                    <p className="text-xs font-bold text-[#172F4D]">Assistance History &amp; Workload</p>
                    {helperActivity && helperActivity.assistance_schema_ready === false ? (
                      <p className="text-[11px] text-amber-800">
                        Assistance history table (`public.assistance_requests`) is not yet applied in Supabase. Apply{" "}
                        <code className="font-mono">docs/SUPABASE_SCHEMA.sql</code> to track live case assignments.
                      </p>
                    ) : !act || act.recent_history.length === 0 ? (
                      <p className="text-[11px] text-[#71849A]">No assistance assignments recorded for this helper yet.</p>
                    ) : (
                      <div className="space-y-1.5">
                        {act.recent_history.map((item) => (
                          <div
                            key={item.request_id}
                            className="flex flex-wrap items-center justify-between gap-2 text-xs p-2 rounded-lg bg-[#F1F6FB]"
                          >
                            <div>
                              <span className="font-mono font-bold text-[#477DA8] mr-2">{item.case_number}</span>
                              <span className="font-semibold text-[#172F4D]">{item.case_title}</span>
                            </div>
                            <div className="flex items-center gap-2">
                              <Badge variant="outline" className="text-[10px]">
                                {item.status}
                              </Badge>
                              <span className="text-[10px] font-mono text-[#71849A]">
                                {formatDateTime(item.updated_at)}
                              </span>
                            </div>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                )}
              </div>
            );
          })
        )}
      </CardContent>
    </Card>
  );
}
