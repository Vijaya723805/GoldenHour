"use client";

import React from "react";
import { Bell, ShieldAlert, Sparkles, ShieldCheck } from "lucide-react";
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { R3InsightsResponse } from "@/types";

interface AdminR3TabProps {
  insights: R3InsightsResponse | null;
  isLoading: boolean;
  isBusy: boolean;
  view?: "clusters" | "alerts" | "all";
  onToggleAlert: (alertId: string, isActive: boolean) => Promise<void>;
  onRunClustering: () => Promise<void>;
  formatCurrency: (amount: number) => string;
  formatDateTime: (iso: string) => string;
}

export function AdminR3Tab({
  insights,
  isLoading,
  isBusy,
  view = "all",
  onToggleAlert,
  onRunClustering,
  formatCurrency,
  formatDateTime,
}: AdminR3TabProps) {
  if (isLoading && !insights) {
    return (
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {[1, 2].map((i) => (
          <Card key={i} className="border-[#DCE7F0] bg-white shadow-card">
            <CardContent className="p-6 h-80 flex items-center justify-center">
              <div className="w-full h-full rounded-xl bg-[#F1F6FB] animate-pulse" />
            </CardContent>
          </Card>
        ))}
      </div>
    );
  }

  if (!insights) {
    return (
      <Card className="border-[#DCE7F0] bg-white shadow-card">
        <CardContent className="p-10 text-center space-y-3">
          <ShieldAlert className="w-8 h-8 text-[#477DA8] mx-auto" />
          <p className="text-sm font-bold text-[#172F4D]">No R3 Clustering Insights Loaded</p>
          <p className="text-xs text-[#71849A]">
            Run R3 Clustering to analyze reported fraud cases and detect repeated UPI rings.
          </p>
          <Button variant="primary" size="sm" onClick={onRunClustering} isLoading={isBusy}>
            <Sparkles className="w-3.5 h-3.5 mr-1.5" />
            Run R3 Clustering
          </Button>
        </CardContent>
      </Card>
    );
  }

  const showClusters = view === "all" || view === "clusters";
  const showAlerts = view === "all" || view === "alerts";

  return (
    <div className="space-y-6">
      {/* Newly Detected Fraud Patterns Highlight */}
      {showClusters && insights.newly_detected_patterns && insights.newly_detected_patterns.length > 0 && (
        <Card className="border-amber-200 bg-amber-50/70 shadow-card">
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-bold text-amber-950 flex items-center gap-2">
              <Sparkles className="w-4 h-4 text-amber-600" />
              Newly Detected Fraud Patterns ({insights.newly_detected_patterns.length})
            </CardTitle>
            <CardDescription className="text-xs text-amber-900">
              Patterns newly identified or expanded during the latest R3 clustering run across {insights.total_cases_analyzed} cases.
            </CardDescription>
          </CardHeader>
          <CardContent className="grid grid-cols-1 md:grid-cols-3 gap-3">
            {insights.newly_detected_patterns.map((np) => (
              <div key={np.id} className="p-3 rounded-xl bg-white border border-amber-200 space-y-1">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-bold text-[#172F4D]">{np.cluster_name}</span>
                  <Badge variant="crimson" className="text-[10px]">
                    {np.severity}
                  </Badge>
                </div>
                <p className="text-[11px] text-[#71849A]">
                  {np.cluster_size} cases • {formatCurrency(np.total_amount)}
                </p>
                <p className="text-[10px] font-mono text-[#477DA8] truncate">
                  {np.upi_ids.join(", ")}
                </p>
              </div>
            ))}
          </CardContent>
        </Card>
      )}

      <div className={`grid grid-cols-1 ${view === "all" ? "lg:grid-cols-2" : ""} gap-6`}>
        {/* Fraud Pattern Clusters */}
        {showClusters && (
          <Card className="border-[#DCE7F0] bg-white shadow-card">
          <CardHeader>
            <CardTitle className="text-base font-bold text-[#172F4D]">
              Detected Fraud Pattern Clusters ({insights.clusters.length})
            </CardTitle>
            <CardDescription className="text-xs text-[#71849A]">
              Cases grouped strictly by shared modus operandi, category, and repeated payee UPI handles.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {insights.clusters.length === 0 ? (
              <div className="p-6 text-center rounded-xl bg-[#F1F6FB] border border-[#DCE7F0]">
                <p className="text-xs font-semibold text-[#172F4D]">No Pattern Clusters Detected Yet</p>
                <p className="text-[11px] text-[#71849A] mt-1">
                  Seed the 30 sample cases or wait for additional matching fraud reports.
                </p>
              </div>
            ) : (
              insights.clusters.map((cl) => (
                <div key={cl.id} className="p-4 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] space-y-2">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="text-sm font-bold text-[#172F4D]">{cl.cluster_name}</span>
                    <div className="flex items-center gap-1.5">
                      {cl.is_new_pattern && (
                        <Badge variant="crimson" className="text-[10px]">
                          NEW
                        </Badge>
                      )}
                      <Badge variant="default" className="text-[10px] bg-[#172F4D] text-white">
                        {cl.cluster_size} cases • {formatCurrency(cl.total_amount)}
                      </Badge>
                    </div>
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    <Badge variant="outline" className="text-[10px] bg-white">
                      {cl.pattern_type}
                    </Badge>
                    <Badge variant={cl.severity === "CRITICAL" ? "crimson" : "gold"} className="text-[10px]">
                      {cl.severity}
                    </Badge>
                  </div>
                  <ul className="list-disc pl-4 text-[11px] text-[#172F4D] space-y-0.5">
                    {cl.shared_characteristics.map((ch, i) => (
                      <li key={i}>{ch}</li>
                    ))}
                  </ul>
                  <div className="pt-1 space-y-1">
                    <p className="text-[10px] font-mono text-[#477DA8] break-all">
                      <strong>Repeated Payee UPI IDs:</strong> {cl.upi_ids.join(", ") || "—"}
                    </p>
                    <p className="text-[10px] font-mono text-[#71849A] break-all">
                      <strong>Related Cases:</strong> {cl.case_numbers.join(", ")}
                    </p>
                  </div>
                </div>
              ))
            )}
          </CardContent>
        </Card>
        )}

        {/* Awareness Alerts & History */}
        {showAlerts && (
        <Card className="border-[#DCE7F0] bg-white shadow-card">
          <CardHeader>
            <CardTitle className="text-base font-bold text-[#172F4D] flex items-center gap-1.5">
              <Bell className="w-4 h-4 text-amber-600" />
              Awareness Alerts &amp; History ({insights.alerts.length})
            </CardTitle>
            <CardDescription className="text-xs text-[#71849A]">
              Deduplicated by pattern signature. Active alerts are surfaced on Victim Dashboards.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3 max-h-[640px] overflow-y-auto">
            {insights.alerts.length === 0 ? (
              <div className="p-6 text-center rounded-xl bg-[#F1F6FB] border border-[#DCE7F0]">
                <p className="text-xs text-[#71849A]">No awareness alerts generated yet.</p>
              </div>
            ) : (
              insights.alerts.map((al) => (
                <div key={al.id} className="p-4 rounded-xl bg-white border border-[#DCE7F0] space-y-2">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-1.5">
                      <Badge variant={al.severity === "CRITICAL" ? "crimson" : "gold"} className="text-[10px]">
                        {al.severity}
                      </Badge>
                      <Badge variant={al.is_active ? "success" : "outline"} className="text-[10px]">
                        {al.is_active ? "ACTIVE" : "ARCHIVED"}
                      </Badge>
                    </div>
                    <Button
                      variant="outline"
                      size="sm"
                      disabled={isBusy}
                      onClick={() => onToggleAlert(al.id, !al.is_active)}
                      className="h-7 text-[10px] border-[#DCE7F0]"
                    >
                      {al.is_active ? "Archive Alert" : "Reactivate"}
                    </Button>
                  </div>
                  <p className="text-xs font-bold text-[#172F4D]">{al.title}</p>
                  <p className="text-[11px] text-[#71849A]">{al.summary}</p>
                  <div className="p-2.5 rounded-lg bg-[#F1F6FB] border border-[#DCE7F0] flex items-start gap-2">
                    <ShieldCheck className="w-3.5 h-3.5 text-[#172F4D] shrink-0 mt-0.5" />
                    <p className="text-[11px] text-[#172F4D]">
                      <strong>Safety Recommendation:</strong> {al.recommended_action}
                    </p>
                  </div>
                  <div className="flex flex-wrap items-center justify-between gap-2 text-[10px] font-mono text-[#71849A] pt-1">
                    <span>Reports: {al.related_case_count}</span>
                    <span>Created: {formatDateTime(al.created_at)}</span>
                  </div>
                </div>
              ))
            )}
          </CardContent>
        </Card>
        )}
      </div>

      {/* Unclustered Cases */}
      {showClusters && (
      <Card className="border-[#DCE7F0] bg-white shadow-card">
        <CardHeader>
          <CardTitle className="text-sm font-bold text-[#172F4D]">
            Unclustered / Isolated Cases ({insights.unclustered_count})
          </CardTitle>
          <CardDescription className="text-xs text-[#71849A]">
            Cases without sufficient shared traits to form a reliable pattern cluster are kept separate.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {insights.unclustered_cases.length === 0 ? (
            <p className="text-xs text-[#71849A]">All analyzed cases currently belong to a detected cluster.</p>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
              {insights.unclustered_cases.map((uc) => (
                <div key={uc.case_id} className="p-3 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] text-xs space-y-1">
                  <div className="flex justify-between font-mono text-[10px] text-[#477DA8]">
                    <span>{uc.case_number}</span>
                    <span>{formatCurrency(uc.amount_lost)}</span>
                  </div>
                  <p className="font-bold text-[#172F4D]">{uc.title}</p>
                  {uc.beneficiary_upi_id && (
                    <p className="text-[10px] font-mono text-[#172F4D]">UPI: {uc.beneficiary_upi_id}</p>
                  )}
                  <p className="text-[10px] text-[#71849A]">{uc.reason}</p>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>
      )}
    </div>
  );
}
