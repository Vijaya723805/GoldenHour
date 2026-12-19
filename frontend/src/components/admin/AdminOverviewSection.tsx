"use client";

import React from "react";
import {
  ShieldAlert,
  Bell,
  Users,
  FolderLock,
  ArrowRight,
  CheckCircle2,
  XCircle,
  Sparkles,
  Database,
} from "lucide-react";
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { AdminAnalyticsResponse, HelperStatus, R3InsightsResponse, UserProfile } from "@/types";

export type AdminSection =
  | "dashboard"
  | "analytics"
  | "clusters"
  | "alerts"
  | "cases"
  | "helpers"
  | "assistance"
  | "audit"
  | "settings";

interface AdminOverviewSectionProps {
  analytics: AdminAnalyticsResponse | null;
  insights: R3InsightsResponse | null;
  helpers: UserProfile[];
  recentCases: any[];
  busyHelperId: string | null;
  isBusy: boolean;
  onNavigate: (section: AdminSection) => void;
  onUpdateHelperStatus: (helperId: string, newStatus: HelperStatus) => Promise<void>;
  onRunClustering: () => Promise<void>;
  onSeedSampleCases: () => Promise<void>;
  formatCurrency: (amount: number) => string;
  formatDateTime: (iso: string) => string;
}

export function AdminOverviewSection({
  analytics,
  insights,
  helpers,
  recentCases,
  busyHelperId,
  isBusy,
  onNavigate,
  onUpdateHelperStatus,
  onRunClustering,
  onSeedSampleCases,
  formatCurrency,
  formatDateTime,
}: AdminOverviewSectionProps) {
  const pendingHelpers = helpers.filter((h) => h.helper_status === "PENDING");
  const activeAlerts = (insights?.alerts || []).filter((a) => a.is_active);
  const topClusters = (insights?.clusters || []).slice(0, 3);

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Pending Helper Approvals Queue */}
        <Card className="border-[#DCE7F0] bg-white shadow-card">
          <CardHeader className="pb-3 flex flex-row items-center justify-between gap-2">
            <div>
              <CardTitle className="text-sm font-bold text-[#172F4D] flex items-center gap-2">
                <Users className="w-4 h-4 text-[#477DA8]" />
                Pending Helper Approvals ({pendingHelpers.length})
              </CardTitle>
              <CardDescription className="text-[11px] text-[#71849A]">
                Helpers awaiting Admin verification before accessing the Helper Dashboard
              </CardDescription>
            </div>
            <Button
              variant="outline"
              size="sm"
              onClick={() => onNavigate("helpers")}
              className="h-7 text-[11px] border-[#DCE7F0] text-[#172F4D]"
            >
              Manage All
              <ArrowRight className="w-3 h-3 ml-1" />
            </Button>
          </CardHeader>
          <CardContent className="space-y-2.5">
            {pendingHelpers.length === 0 ? (
              <div className="p-6 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] text-center">
                <CheckCircle2 className="w-6 h-6 text-emerald-600 mx-auto mb-1.5" />
                <p className="text-xs font-semibold text-[#172F4D]">All Helper Applications Reviewed</p>
                <p className="text-[11px] text-[#71849A] mt-0.5">
                  {helpers.filter((h) => h.helper_status === "APPROVED").length} approved helper(s) active in the network.
                </p>
              </div>
            ) : (
              pendingHelpers.slice(0, 4).map((h) => (
                <div
                  key={h.id}
                  className="p-3 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] flex flex-col sm:flex-row sm:items-center justify-between gap-3"
                >
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <span className="text-xs font-bold text-[#172F4D] truncate">{h.full_name}</span>
                      <Badge variant="gold" className="text-[9px]">
                        PENDING
                      </Badge>
                    </div>
                    <p className="text-[11px] text-[#71849A] truncate">
                      {h.email} • {h.helper_organization || "Independent"}
                    </p>
                  </div>
                  <div className="flex items-center gap-1.5 shrink-0">
                    <Button
                      variant="primary"
                      size="sm"
                      disabled={busyHelperId !== null}
                      isLoading={busyHelperId === h.id}
                      onClick={() => onUpdateHelperStatus(h.id, "APPROVED")}
                      className="h-7 text-[11px] bg-emerald-600 hover:bg-emerald-700 text-white"
                    >
                      <CheckCircle2 className="w-3 h-3 mr-1" />
                      Approve
                    </Button>
                    <Button
                      variant="outline"
                      size="sm"
                      disabled={busyHelperId !== null}
                      isLoading={busyHelperId === h.id}
                      onClick={() => onUpdateHelperStatus(h.id, "REJECTED")}
                      className="h-7 text-[11px] border-red-200 bg-white text-red-700 hover:bg-red-50"
                    >
                      <XCircle className="w-3 h-3 mr-1" />
                      Reject
                    </Button>
                  </div>
                </div>
              ))
            )}
          </CardContent>
        </Card>

        {/* R3 Fraud Intelligence Summary */}
        <Card className="border-[#DCE7F0] bg-white shadow-card">
          <CardHeader className="pb-3 flex flex-row items-center justify-between gap-2">
            <div>
              <CardTitle className="text-sm font-bold text-[#172F4D] flex items-center gap-2">
                <ShieldAlert className="w-4 h-4 text-[#477DA8]" />
                R3 Fraud Clusters &amp; Intelligence
              </CardTitle>
              <CardDescription className="text-[11px] text-[#71849A]">
                Top detected modus operandi rings across {analytics?.total_cases ?? 0} total cases
              </CardDescription>
            </div>
            <Button
              variant="outline"
              size="sm"
              onClick={() => onNavigate("clusters")}
              className="h-7 text-[11px] border-[#DCE7F0] text-[#172F4D]"
            >
              View Clusters
              <ArrowRight className="w-3 h-3 ml-1" />
            </Button>
          </CardHeader>
          <CardContent className="space-y-2.5">
            {topClusters.length === 0 ? (
              <div className="p-6 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] text-center space-y-2">
                <p className="text-xs font-semibold text-[#172F4D]">No Clusters Detected Yet</p>
                <div className="flex flex-wrap justify-center gap-2">
                  <Button variant="outline" size="sm" onClick={onRunClustering} isLoading={isBusy} className="h-7 text-[11px]">
                    <Sparkles className="w-3 h-3 mr-1" />
                    Run R3 Clustering
                  </Button>
                  <Button variant="primary" size="sm" onClick={onSeedSampleCases} isLoading={isBusy} className="h-7 text-[11px]">
                    <Database className="w-3 h-3 mr-1" />
                    Seed 30 Sample Cases
                  </Button>
                </div>
              </div>
            ) : (
              topClusters.map((cl) => (
                <div key={cl.id} className="p-3 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] flex items-center justify-between gap-3">
                  <div className="min-w-0">
                    <p className="text-xs font-bold text-[#172F4D] truncate">{cl.cluster_name}</p>
                    <p className="text-[10px] font-mono text-[#477DA8] truncate">{cl.upi_ids.join(", ")}</p>
                  </div>
                  <div className="text-right shrink-0">
                    <Badge variant="default" className="text-[10px] bg-[#172F4D] text-white">
                      {cl.cluster_size} cases
                    </Badge>
                    <p className="text-[10px] font-semibold text-[#172F4D] mt-0.5">
                      {formatCurrency(cl.total_amount)}
                    </p>
                  </div>
                </div>
              ))
            )}
          </CardContent>
        </Card>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Active Awareness Alerts */}
        <Card className="border-[#DCE7F0] bg-white shadow-card">
          <CardHeader className="pb-3 flex flex-row items-center justify-between gap-2">
            <div>
              <CardTitle className="text-sm font-bold text-[#172F4D] flex items-center gap-2">
                <Bell className="w-4 h-4 text-amber-600" />
                Active Awareness Alerts ({activeAlerts.length})
              </CardTitle>
              <CardDescription className="text-[11px] text-[#71849A]">
                Live public warnings published to Victim Dashboards
              </CardDescription>
            </div>
            <Button
              variant="outline"
              size="sm"
              onClick={() => onNavigate("alerts")}
              className="h-7 text-[11px] border-[#DCE7F0] text-[#172F4D]"
            >
              Manage Alerts
              <ArrowRight className="w-3 h-3 ml-1" />
            </Button>
          </CardHeader>
          <CardContent className="space-y-2.5">
            {activeAlerts.length === 0 ? (
              <p className="text-xs text-[#71849A] py-4 text-center">No active awareness alerts.</p>
            ) : (
              activeAlerts.slice(0, 4).map((al) => (
                <div key={al.id} className="p-3 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] space-y-1">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-bold text-[#172F4D] truncate">{al.title}</span>
                    <Badge variant={al.severity === "CRITICAL" ? "crimson" : "gold"} className="text-[9px] shrink-0">
                      {al.severity}
                    </Badge>
                  </div>
                  <p className="text-[11px] text-[#71849A] line-clamp-2">{al.summary}</p>
                </div>
              ))
            )}
          </CardContent>
        </Card>

        {/* Recent Reported Cases */}
        <Card className="border-[#DCE7F0] bg-white shadow-card">
          <CardHeader className="pb-3 flex flex-row items-center justify-between gap-2">
            <div>
              <CardTitle className="text-sm font-bold text-[#172F4D] flex items-center gap-2">
                <FolderLock className="w-4 h-4 text-[#477DA8]" />
                Recent Fraud Cases ({analytics?.total_cases ?? recentCases.length})
              </CardTitle>
              <CardDescription className="text-[11px] text-[#71849A]">
                Latest reports from Supabase (demo cases clearly tagged)
              </CardDescription>
            </div>
            <Button
              variant="outline"
              size="sm"
              onClick={() => onNavigate("cases")}
              className="h-7 text-[11px] border-[#DCE7F0] text-[#172F4D]"
            >
              Open Case Table
              <ArrowRight className="w-3 h-3 ml-1" />
            </Button>
          </CardHeader>
          <CardContent className="space-y-2.5">
            {recentCases.length === 0 ? (
              <p className="text-xs text-[#71849A] py-4 text-center">No fraud cases recorded yet.</p>
            ) : (
              recentCases.slice(0, 4).map((c) => (
                <div key={c.id} className="p-3 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] flex items-center justify-between gap-3">
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <span className="text-[11px] font-mono font-bold text-[#477DA8]">{c.case_number}</span>
                      {c.is_sample_data && (
                        <Badge variant="gold" className="text-[9px]">
                          SAMPLE
                        </Badge>
                      )}
                    </div>
                    <p className="text-xs font-bold text-[#172F4D] truncate">{c.title}</p>
                    <p className="text-[10px] text-[#71849A]">
                      {c.victim_name || "Citizen"} • {formatDateTime(c.incident_date || c.created_at)}
                    </p>
                  </div>
                  <div className="text-right shrink-0">
                    <p className="text-xs font-mono font-bold text-[#172F4D]">{formatCurrency(c.amount_lost)}</p>
                    <Badge variant="outline" className="text-[9px] bg-white mt-0.5">
                      {c.status}
                    </Badge>
                  </div>
                </div>
              ))
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
