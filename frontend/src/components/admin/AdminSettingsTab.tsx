"use client";

import React from "react";
import { ShieldCheck, Database, Server, Sparkles, Lock, CheckCircle2, AlertTriangle } from "lucide-react";
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { AdminAnalyticsResponse, SystemHealth, UserProfile } from "@/types";

interface AdminSettingsTabProps {
  adminUser: UserProfile | null;
  health: SystemHealth | null;
  analytics: AdminAnalyticsResponse | null;
  isBusy: boolean;
  onRunClustering: () => Promise<void>;
  onSeedSampleCases: () => Promise<void>;
}

export function AdminSettingsTab({
  adminUser,
  health,
  analytics,
  isBusy,
  onRunClustering,
  onSeedSampleCases,
}: AdminSettingsTabProps) {
  const schemaReady = analytics?.assistance_stats?.assistance_schema_ready !== false;

  return (
    <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
      {/* System & Database Health */}
      <Card className="border-[#DCE7F0] bg-white shadow-card">
        <CardHeader>
          <CardTitle className="text-base font-bold text-[#172F4D] flex items-center gap-2">
            <Server className="w-4 h-4 text-[#477DA8]" />
            System &amp; Database Status
          </CardTitle>
          <CardDescription className="text-xs text-[#71849A]">
            Live configuration reported by the GoldenHour backend API
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-3 text-xs">
          <div className="p-3.5 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] flex items-center justify-between">
            <span className="font-semibold text-[#172F4D]">Backend API Status</span>
            <Badge variant={health?.status === "operational" ? "success" : "gold"} className="text-[10px]">
              {health?.status?.toUpperCase() || "CHECKING"}
            </Badge>
          </div>
          <div className="p-3.5 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] flex items-center justify-between">
            <span className="font-semibold text-[#172F4D]">Supabase Connection</span>
            <Badge variant={health?.database?.connected ? "success" : "crimson"} className="text-[10px]">
              {health?.database?.connected ? `CONNECTED (${health.database.mode})` : "LOCAL FALLBACK"}
            </Badge>
          </div>
          <div className="p-3.5 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] flex items-center justify-between">
            <span className="font-semibold text-[#172F4D]">OCR &amp; Vision Engine</span>
            <span className="font-mono text-[11px] text-[#477DA8]">
              {health?.ai_services ? `${health.ai_services.ocr_engine} • ${health.ai_services.claude_vision}` : "—"}
            </span>
          </div>
          <div className="p-3.5 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] flex items-start justify-between gap-3">
            <div>
              <span className="font-semibold text-[#172F4D] block">Assistance Schema Status</span>
              <span className="text-[11px] text-[#71849A]">
                {schemaReady
                  ? "public.assistance_requests & proposal tables verified."
                  : "Apply docs/SUPABASE_SCHEMA.sql in Supabase SQL Editor to enable assistance_requests."}
              </span>
            </div>
            {schemaReady ? (
              <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0 mt-0.5" />
            ) : (
              <AlertTriangle className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
            )}
          </div>
        </CardContent>
      </Card>

      {/* Admin Governance & R3 Dataset Controls */}
      <div className="space-y-6">
        <Card className="border-[#DCE7F0] bg-white shadow-card">
          <CardHeader>
            <CardTitle className="text-base font-bold text-[#172F4D] flex items-center gap-2">
              <ShieldCheck className="w-4 h-4 text-[#477DA8]" />
              Administrator Account &amp; RBAC
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-2.5 text-xs">
            <div className="p-3.5 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] space-y-1">
              <p>
                <span className="text-[#71849A]">Signed in as:</span>{" "}
                <strong className="text-[#172F4D]">{adminUser?.full_name}</strong>
              </p>
              <p>
                <span className="text-[#71849A]">Email:</span>{" "}
                <span className="font-mono text-[#172F4D]">{adminUser?.email}</span>
              </p>
              <p>
                <span className="text-[#71849A]">Role:</span>{" "}
                <Badge variant="default" className="text-[10px] bg-[#172F4D] text-white">
                  {adminUser?.role}
                </Badge>
              </p>
            </div>
            <div className="p-3.5 rounded-xl bg-white border border-[#DCE7F0] flex items-start gap-2.5">
              <Lock className="w-4 h-4 text-[#477DA8] shrink-0 mt-0.5" />
              <p className="text-[11px] text-[#71849A]">
                Admin self-registration is disabled. Helper registrations start as <strong className="text-[#172F4D]">PENDING</strong> and require explicit Admin approval before Helper Dashboard access is permitted.
              </p>
            </div>
          </CardContent>
        </Card>

        <Card className="border-[#DCE7F0] bg-white shadow-card">
          <CardHeader>
            <CardTitle className="text-base font-bold text-[#172F4D] flex items-center gap-2">
              <Database className="w-4 h-4 text-[#477DA8]" />
              R3 Dataset &amp; Clustering Controls
            </CardTitle>
            <CardDescription className="text-xs text-[#71849A]">
              Real victim cases ({analytics?.real_case_count ?? 0}) are tracked separately from tagged sample cases ({analytics?.sample_case_count ?? 0}).
            </CardDescription>
          </CardHeader>
          <CardContent className="flex flex-wrap gap-2.5">
            <Button
              variant="outline"
              size="sm"
              onClick={onRunClustering}
              isLoading={isBusy}
              className="text-xs border-[#DCE7F0] text-[#172F4D]"
            >
              <Sparkles className="w-3.5 h-3.5 mr-1.5 text-[#477DA8]" />
              Run R3 Clustering
            </Button>
            <Button
              variant="primary"
              size="sm"
              onClick={onSeedSampleCases}
              isLoading={isBusy}
              className="text-xs font-bold bg-[#172F4D] hover:bg-[#1D3B60] text-white"
            >
              <Database className="w-3.5 h-3.5 mr-1.5" />
              Seed 30 R3 Sample Cases
            </Button>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
