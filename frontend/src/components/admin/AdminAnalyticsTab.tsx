"use client";

import React from "react";
import { Calendar, Filter, BarChart3, AlertCircle } from "lucide-react";
import {
  ResponsiveContainer,
  LineChart,
  Line,
  BarChart,
  Bar,
  PieChart,
  Pie,
  Cell,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
} from "recharts";
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { AdminAnalyticsResponse } from "@/types";

const CHART_COLORS = ["#172F4D", "#477DA8", "#2563EB", "#F59E0B", "#10B981", "#EF4444", "#6366F1"];

interface AdminAnalyticsTabProps {
  analytics: AdminAnalyticsResponse | null;
  isLoading: boolean;
  trendMode: "daily" | "weekly" | "monthly";
  setTrendMode: (mode: "daily" | "weekly" | "monthly") => void;
  rangePreset: "all" | "7" | "14" | "30" | "custom";
  setRangePreset: (preset: "all" | "7" | "14" | "30" | "custom") => void;
  startDate: string;
  setStartDate: (val: string) => void;
  endDate: string;
  setEndDate: (val: string) => void;
  datasetFilter: "all" | "real" | "sample";
  setDatasetFilter: (val: "all" | "real" | "sample") => void;
  onResetFilters: () => void;
  formatCurrency: (amount: number) => string;
}

function ChartEmptyState({ message }: { message: string }) {
  return (
    <div className="h-full flex flex-col items-center justify-center text-center px-4 text-[#71849A]">
      <BarChart3 className="w-8 h-8 text-[#DCE7F0] mb-2" />
      <p className="text-xs font-semibold text-[#172F4D]">Insufficient Data</p>
      <p className="text-[11px] mt-1 max-w-xs">{message}</p>
    </div>
  );
}

export function AdminAnalyticsTab({
  analytics,
  isLoading,
  trendMode,
  setTrendMode,
  rangePreset,
  setRangePreset,
  startDate,
  setStartDate,
  endDate,
  setEndDate,
  datasetFilter,
  setDatasetFilter,
  onResetFilters,
  formatCurrency,
}: AdminAnalyticsTabProps) {
  if (isLoading && !analytics) {
    return (
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {[1, 2, 3, 4, 5, 6].map((i) => (
          <Card key={i} className="border-[#DCE7F0] bg-white shadow-card">
            <CardContent className="p-6 h-72 flex items-center justify-center">
              <div className="w-full h-full rounded-xl bg-[#F1F6FB] animate-pulse" />
            </CardContent>
          </Card>
        ))}
      </div>
    );
  }

  if (!analytics) {
    return (
      <Card className="border-[#DCE7F0] bg-white shadow-card">
        <CardContent className="p-10 text-center space-y-2">
          <AlertCircle className="w-8 h-8 text-red-500 mx-auto" />
          <p className="text-sm font-bold text-[#172F4D]">Analytics Unavailable</p>
          <p className="text-xs text-[#71849A]">
            Could not load analytics from the backend. Click Refresh above to retry.
          </p>
        </CardContent>
      </Card>
    );
  }

  const trendData =
    trendMode === "daily"
      ? analytics.daily_trends.map((d) => ({ label: d.date, cases: d.cases, amount: d.amount }))
      : trendMode === "weekly"
      ? analytics.weekly_trends.map((w) => ({ label: w.week, cases: w.cases, amount: w.amount }))
      : (analytics.monthly_trends || []).map((m) => ({ label: m.month, cases: m.cases, amount: m.amount }));

  const assistanceChartData = [
    { name: "Pending", count: analytics.assistance_stats.pending_requests ?? 0 },
    { name: "Active", count: analytics.assistance_stats.accepted_or_in_progress ?? 0 },
    { name: "Completed", count: analytics.assistance_stats.completed_requests ?? 0 },
    { name: "Rejected", count: analytics.assistance_stats.rejected_requests ?? 0 },
  ];

  const hasAssistanceActivity = assistanceChartData.some((d) => d.count > 0);
  const patternPieData =
    analytics.category_breakdown && analytics.category_breakdown.length > 0
      ? analytics.category_breakdown.map((c) => ({
          name: c.category.replace(/_/g, " "),
          value: c.cases,
          amount: c.amount,
        }))
      : [];

  return (
    <div className="space-y-6">
      {/* Filter Bar */}
      <Card className="border-[#DCE7F0] bg-white shadow-card">
        <CardContent className="p-4 flex flex-col lg:flex-row lg:items-center justify-between gap-4">
          <div className="flex flex-wrap items-center gap-2">
            <span className="inline-flex items-center gap-1.5 text-xs font-bold text-[#172F4D] mr-1">
              <Calendar className="w-3.5 h-3.5 text-[#477DA8]" />
              Date Range:
            </span>
            {[
              { id: "all", label: "All Time" },
              { id: "7", label: "Last 7 Days" },
              { id: "14", label: "Last 14 Days" },
              { id: "30", label: "Last 30 Days" },
              { id: "custom", label: "Custom" },
            ].map((p) => (
              <button
                key={p.id}
                onClick={() => setRangePreset(p.id as any)}
                className={`px-2.5 py-1 rounded-lg text-[11px] font-semibold transition-colors ${
                  rangePreset === p.id
                    ? "bg-[#172F4D] text-white"
                    : "bg-[#F1F6FB] text-[#172F4D] hover:bg-[#E1F1FB]"
                }`}
              >
                {p.label}
              </button>
            ))}
            {rangePreset === "custom" && (
              <div className="flex flex-wrap items-center gap-2 ml-1">
                <input
                  type="date"
                  value={startDate}
                  onChange={(e) => setStartDate(e.target.value)}
                  className="px-2 py-1 rounded-lg bg-[#F1F6FB] border border-[#DCE7F0] text-[11px] text-[#172F4D]"
                  aria-label="Start date"
                />
                <span className="text-[11px] text-[#71849A]">to</span>
                <input
                  type="date"
                  value={endDate}
                  onChange={(e) => setEndDate(e.target.value)}
                  className="px-2 py-1 rounded-lg bg-[#F1F6FB] border border-[#DCE7F0] text-[11px] text-[#172F4D]"
                  aria-label="End date"
                />
              </div>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <span className="inline-flex items-center gap-1.5 text-xs font-bold text-[#172F4D]">
              <Filter className="w-3.5 h-3.5 text-[#477DA8]" />
              Dataset:
            </span>
            <select
              value={datasetFilter}
              onChange={(e) => setDatasetFilter(e.target.value as any)}
              className="px-2.5 py-1 rounded-lg bg-[#F1F6FB] border border-[#DCE7F0] text-[11px] font-semibold text-[#172F4D]"
            >
              <option value="all">All Cases ({analytics.total_cases})</option>
              <option value="real">Real Victim Reports ({analytics.real_case_count})</option>
              <option value="sample">Sample R3 Demo ({analytics.sample_case_count})</option>
            </select>
            <Button
              variant="outline"
              size="sm"
              onClick={onResetFilters}
              className="h-7 text-[11px] border-[#DCE7F0] text-[#172F4D]"
            >
              Reset
            </Button>
            <span className="text-[11px] text-[#71849A] ml-1">
              Showing <strong className="text-[#172F4D]">{analytics.filtered_cases}</strong> cases (
              <strong className="text-[#172F4D]">{formatCurrency(analytics.filtered_amount)}</strong>)
            </span>
          </div>
        </CardContent>
      </Card>

      {/* Charts Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* 1. Daily / Weekly / Monthly Fraud Case Count (Line Chart) */}
        <Card className="border-[#DCE7F0] bg-white shadow-card">
          <CardHeader className="pb-2 flex flex-col sm:flex-row sm:items-center justify-between gap-2">
            <div>
              <CardTitle className="text-sm font-bold text-[#172F4D]">
                {trendMode === "daily"
                  ? "Daily Fraud Case Count"
                  : trendMode === "weekly"
                  ? "Weekly Fraud Trends"
                  : "Monthly Fraud Trends"}
              </CardTitle>
              <CardDescription className="text-[11px] text-[#71849A]">
                Case volume across incident timestamps
              </CardDescription>
            </div>
            <div className="flex gap-1 shrink-0">
              {(["daily", "weekly", "monthly"] as const).map((m) => (
                <button
                  key={m}
                  onClick={() => setTrendMode(m)}
                  className={`px-2.5 py-1 rounded-lg text-[11px] font-bold capitalize ${
                    trendMode === m ? "bg-[#172F4D] text-white" : "bg-[#F1F6FB] text-[#71849A] hover:text-[#172F4D]"
                  }`}
                >
                  {m}
                </button>
              ))}
            </div>
          </CardHeader>
          <CardContent className="h-72">
            {trendData.length === 0 ? (
              <ChartEmptyState message="No fraud cases match the selected date range or dataset filter." />
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={trendData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                  <XAxis dataKey="label" tick={{ fontSize: 10, fill: "#71849A" }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 10, fill: "#71849A" }} />
                  <Tooltip />
                  <Legend wrapperStyle={{ fontSize: 11 }} />
                  <Line
                    type="monotone"
                    dataKey="cases"
                    name="Fraud Cases"
                    stroke="#172F4D"
                    strokeWidth={2.5}
                    dot={{ r: 3.5, fill: "#477DA8" }}
                  />
                </LineChart>
              </ResponsiveContainer>
            )}
          </CardContent>
        </Card>

        {/* 2. Daily Fraud Amount (Bar Chart) */}
        <Card className="border-[#DCE7F0] bg-white shadow-card">
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-bold text-[#172F4D]">Daily Fraud Amount (₹)</CardTitle>
            <CardDescription className="text-[11px] text-[#71849A]">
              Reported financial loss per day in the selected range
            </CardDescription>
          </CardHeader>
          <CardContent className="h-72">
            {analytics.daily_trends.length === 0 ? (
              <ChartEmptyState message="No financial loss records found for the active filter." />
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={analytics.daily_trends}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                  <XAxis dataKey="date" tick={{ fontSize: 10, fill: "#71849A" }} />
                  <YAxis tick={{ fontSize: 10, fill: "#71849A" }} />
                  <Tooltip formatter={(v: any) => formatCurrency(Number(v))} />
                  <Bar dataKey="amount" name="Reported Loss (₹)" fill="#EF4444" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            )}
          </CardContent>
        </Card>

        {/* 3. Fraud Cases by UPI Application */}
        <Card className="border-[#DCE7F0] bg-white shadow-card">
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-bold text-[#172F4D]">Fraud Cases by UPI Application</CardTitle>
            <CardDescription className="text-[11px] text-[#71849A]">
              Breakdown by recorded UPI app or explicit app reference in case report
            </CardDescription>
          </CardHeader>
          <CardContent className="h-72">
            {!analytics.upi_app_breakdown || analytics.upi_app_breakdown.length === 0 ? (
              <ChartEmptyState message="No UPI application data available for the selected filter." />
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={analytics.upi_app_breakdown}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                  <XAxis dataKey="app_name" tick={{ fontSize: 10, fill: "#71849A" }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 10, fill: "#71849A" }} />
                  <Tooltip />
                  <Legend wrapperStyle={{ fontSize: 11 }} />
                  <Bar dataKey="cases" name="Fraud Cases" fill="#477DA8" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            )}
          </CardContent>
        </Card>

        {/* 4. Fraud Pattern Distribution (Pie/Donut Chart) */}
        <Card className="border-[#DCE7F0] bg-white shadow-card">
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-bold text-[#172F4D]">Fraud Pattern Distribution</CardTitle>
            <CardDescription className="text-[11px] text-[#71849A]">
              Share of reported cases by fraud category
            </CardDescription>
          </CardHeader>
          <CardContent className="h-72">
            {patternPieData.length === 0 ? (
              <ChartEmptyState message="No category distribution data available for the selected filter." />
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={patternPieData}
                    dataKey="value"
                    nameKey="name"
                    cx="50%"
                    cy="50%"
                    innerRadius={48}
                    outerRadius={82}
                    paddingAngle={2}
                  >
                    {patternPieData.map((_, idx) => (
                      <Cell key={idx} fill={CHART_COLORS[idx % CHART_COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip />
                  <Legend wrapperStyle={{ fontSize: 10 }} />
                </PieChart>
              </ResponsiveContainer>
            )}
          </CardContent>
        </Card>

        {/* 5. Top Repeatedly Reported Payee UPI IDs (Ranked Bar Chart) */}
        <Card className="border-[#DCE7F0] bg-white shadow-card">
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-bold text-[#172F4D]">
              Top Repeatedly Reported Payee UPI IDs
            </CardTitle>
            <CardDescription className="text-[11px] text-[#71849A]">
              Payee VPAs ranked by number of matching reports
            </CardDescription>
          </CardHeader>
          <CardContent className="h-72">
            {analytics.top_reported_upis.length === 0 ? (
              <ChartEmptyState message="No payee UPI IDs recorded in the selected filter." />
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={analytics.top_reported_upis.slice(0, 7)} layout="vertical" margin={{ left: 20, right: 16 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                  <XAxis type="number" allowDecimals={false} tick={{ fontSize: 10, fill: "#71849A" }} />
                  <YAxis dataKey="upi_id" type="category" width={145} tick={{ fontSize: 10, fill: "#172F4D" }} />
                  <Tooltip />
                  <Bar dataKey="report_count" name="Reports" fill="#172F4D" radius={[0, 6, 6, 0]} />
                </BarChart>
              </ResponsiveContainer>
            )}
          </CardContent>
        </Card>

        {/* 6. R3 Cluster Sizes & Assistance Pipeline */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          <Card className="border-[#DCE7F0] bg-white shadow-card">
            <CardHeader className="pb-2">
              <CardTitle className="text-sm font-bold text-[#172F4D]">R3 Cluster Breakdown</CardTitle>
              <CardDescription className="text-[11px] text-[#71849A]">
                Grouped cases by detected pattern cluster
              </CardDescription>
            </CardHeader>
            <CardContent className="h-64">
              {analytics.clusters.length === 0 ? (
                <ChartEmptyState message="Run R3 Clustering or seed sample cases to view clusters." />
              ) : (
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={analytics.clusters}
                      dataKey="cluster_size"
                      nameKey="pattern_type"
                      cx="50%"
                      cy="50%"
                      innerRadius={38}
                      outerRadius={68}
                      paddingAngle={3}
                    >
                      {analytics.clusters.map((_, idx) => (
                        <Cell key={idx} fill={CHART_COLORS[idx % CHART_COLORS.length]} />
                      ))}
                    </Pie>
                    <Tooltip />
                    <Legend wrapperStyle={{ fontSize: 10 }} />
                  </PieChart>
                </ResponsiveContainer>
              )}
            </CardContent>
          </Card>

          <Card className="border-[#DCE7F0] bg-white shadow-card">
            <CardHeader className="pb-2">
              <CardTitle className="text-sm font-bold text-[#172F4D]">Assistance Pipeline</CardTitle>
              <CardDescription className="text-[11px] text-[#71849A]">
                Live victim-helper request status counts
              </CardDescription>
            </CardHeader>
            <CardContent className="h-64">
              {!hasAssistanceActivity ? (
                <ChartEmptyState
                  message={
                    analytics.assistance_stats.assistance_schema_ready === false
                      ? "Apply docs/SUPABASE_SCHEMA.sql to enable assistance request tracking."
                      : "No victim assistance requests submitted yet."
                  }
                />
              ) : (
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={assistanceChartData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                    <XAxis dataKey="name" tick={{ fontSize: 10, fill: "#71849A" }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 10, fill: "#71849A" }} />
                    <Tooltip />
                    <Bar dataKey="count" name="Requests" fill="#10B981" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              )}
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}
