"use client";

import React, { useCallback, useEffect, useState } from "react";
import { ShieldCheck, Search, RefreshCw, ChevronLeft, ChevronRight, Lock } from "lucide-react";
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { fetchAdminAuditLogs } from "@/lib/api-client";
import { AuditLogListResponse } from "@/types";

interface AdminAuditTabProps {
  token: string | null;
  formatDateTime: (iso: string) => string;
}

export function AdminAuditTab({ token, formatDateTime }: AdminAuditTabProps) {
  const [data, setData] = useState<AuditLogListResponse | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [resultFilter, setResultFilter] = useState("ALL");
  const [roleFilter, setRoleFilter] = useState("ALL");
  const [page, setPage] = useState(1);

  const loadLogs = useCallback(async () => {
    setIsLoading(true);
    setErrorMsg(null);
    try {
      const res = await fetchAdminAuditLogs(
        {
          result: resultFilter,
          actor_role: roleFilter,
          search,
          page,
          page_size: 20,
        },
        token
      );
      if (res.success && res.data) {
        setData(res.data);
      } else {
        setErrorMsg(res.error?.message || "Failed to retrieve audit history.");
      }
    } finally {
      setIsLoading(false);
    }
  }, [token, resultFilter, roleFilter, search, page]);

  useEffect(() => {
    loadLogs();
  }, [loadLogs]);

  const badgeVariant = (res: string): "success" | "crimson" | "gold" | "outline" => {
    if (res === "SUCCESS") return "success";
    if (res === "DENIED" || res === "RATE_LIMITED") return "crimson";
    if (res === "FAILED" || res === "ERROR") return "gold";
    return "outline";
  };

  return (
    <Card className="border-[#DCE7F0] bg-white shadow-card">
      <CardHeader className="pb-4 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <CardTitle className="text-base font-bold text-[#172F4D] flex items-center gap-2">
            <ShieldCheck className="w-4 h-4 text-[#477DA8]" />
            R4 Immutable Security &amp; Governance Audit Trail
          </CardTitle>
          <CardDescription className="text-xs text-[#71849A]">
            Admin-only append-only record of logins, RBAC denials, rate-limit events, case updates, and helper approvals
          </CardDescription>
        </div>
        <div className="flex items-center gap-2">
          <Badge variant="outline" className="text-[10px] border-[#DCE7F0] text-[#477DA8]">
            <Lock className="w-3 h-3 mr-1" />
            Read-Only • {data?.storage_mode || "checking"}
          </Badge>
          <Button
            variant="outline"
            size="sm"
            onClick={loadLogs}
            disabled={isLoading}
            className="h-8 text-xs border-[#DCE7F0] text-[#172F4D]"
          >
            <RefreshCw className={`w-3.5 h-3.5 mr-1.5 ${isLoading ? "animate-spin" : ""}`} />
            Refresh
          </Button>
        </div>
      </CardHeader>

      <CardContent className="space-y-4">
        <div className="flex flex-col sm:flex-row gap-2.5">
          <div className="relative flex-1">
            <Search className="w-3.5 h-3.5 text-[#71849A] absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={search}
              onChange={(e) => {
                setSearch(e.target.value);
                setPage(1);
              }}
              placeholder="Search action, actor ID, resource..."
              className="w-full h-9 pl-8 pr-3 rounded-lg border border-[#DCE7F0] bg-[#F1F6FB] text-xs text-[#172F4D] focus:outline-none focus:border-[#477DA8]"
            />
          </div>
          <select
            value={roleFilter}
            onChange={(e) => {
              setRoleFilter(e.target.value);
              setPage(1);
            }}
            className="h-9 px-3 rounded-lg border border-[#DCE7F0] bg-[#F1F6FB] text-xs text-[#172F4D]"
          >
            <option value="ALL">All Roles</option>
            <option value="ADMIN">ADMIN</option>
            <option value="HELPER">HELPER</option>
            <option value="VICTIM">VICTIM</option>
            <option value="ANONYMOUS">ANONYMOUS</option>
          </select>
          <select
            value={resultFilter}
            onChange={(e) => {
              setResultFilter(e.target.value);
              setPage(1);
            }}
            className="h-9 px-3 rounded-lg border border-[#DCE7F0] bg-[#F1F6FB] text-xs text-[#172F4D]"
          >
            <option value="ALL">All Outcomes</option>
            <option value="SUCCESS">SUCCESS</option>
            <option value="DENIED">DENIED (401/403)</option>
            <option value="RATE_LIMITED">RATE_LIMITED (429)</option>
            <option value="FAILED">FAILED</option>
          </select>
        </div>

        {errorMsg && (
          <div className="p-3 rounded-lg bg-red-50 border border-red-200 text-xs text-red-700">
            {errorMsg}
          </div>
        )}

        <div className="overflow-x-auto rounded-xl border border-[#DCE7F0]">
          <table className="w-full text-left border-collapse text-xs">
            <thead>
              <tr className="bg-[#F1F6FB] text-[#71849A] border-b border-[#DCE7F0]">
                <th className="py-2.5 px-3 font-semibold">Timestamp (UTC/Local)</th>
                <th className="py-2.5 px-3 font-semibold">Actor</th>
                <th className="py-2.5 px-3 font-semibold">Action</th>
                <th className="py-2.5 px-3 font-semibold">Target</th>
                <th className="py-2.5 px-3 font-semibold">Result</th>
                <th className="py-2.5 px-3 font-semibold">Metadata</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#DCE7F0]">
              {(!data || data.items.length === 0) ? (
                <tr>
                  <td colSpan={6} className="py-8 text-center text-[#71849A]">
                    {isLoading ? "Loading audit trail..." : "No matching audit entries recorded yet."}
                  </td>
                </tr>
              ) : (
                data.items.map((item) => (
                  <tr key={item.id} className="hover:bg-[#F8FBFE]">
                    <td className="py-2.5 px-3 font-mono text-[11px] text-[#71849A] whitespace-nowrap">
                      {formatDateTime(item.created_at)}
                    </td>
                    <td className="py-2.5 px-3">
                      <div className="flex items-center gap-1.5">
                        <Badge variant="outline" className="text-[9px] border-[#DCE7F0] text-[#172F4D]">
                          {item.actor_role}
                        </Badge>
                        <span className="font-mono text-[11px] text-[#172F4D] truncate max-w-[140px]">
                          {item.actor_user_id}
                        </span>
                      </div>
                    </td>
                    <td className="py-2.5 px-3 font-semibold text-[#172F4D]">{item.action}</td>
                    <td className="py-2.5 px-3 font-mono text-[11px] text-[#477DA8]">
                      {item.resource_type}
                      {item.resource_id ? `:${item.resource_id}` : ""}
                    </td>
                    <td className="py-2.5 px-3">
                      <Badge variant={badgeVariant(item.result)} className="text-[9px]">
                        {item.result}
                      </Badge>
                    </td>
                    <td className="py-2.5 px-3 text-[11px] text-[#71849A] max-w-[260px] truncate font-mono">
                      {Object.keys(item.metadata || {}).length > 0 ? JSON.stringify(item.metadata) : "—"}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        {data && data.total_pages > 1 && (
          <div className="flex items-center justify-between pt-1 text-xs text-[#71849A]">
            <span>
              Page {data.page} of {data.total_pages} ({data.total} entries)
            </span>
            <div className="flex items-center gap-1.5">
              <Button
                variant="outline"
                size="sm"
                disabled={page <= 1 || isLoading}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                className="h-7 px-2 border-[#DCE7F0]"
              >
                <ChevronLeft className="w-3.5 h-3.5" />
              </Button>
              <Button
                variant="outline"
                size="sm"
                disabled={page >= data.total_pages || isLoading}
                onClick={() => setPage((p) => Math.min(data.total_pages, p + 1))}
                className="h-7 px-2 border-[#DCE7F0]"
              >
                <ChevronRight className="w-3.5 h-3.5" />
              </Button>
            </div>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
