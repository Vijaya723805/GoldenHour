"use client";

import React from "react";
import {
  Search,
  ChevronLeft,
  ChevronRight,
  Eye,
  FileText,
  Download,
  X,
  ShieldCheck,
  ExternalLink,
  Paperclip,
} from "lucide-react";
import { Card, CardHeader, CardTitle, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { AdminCaseDetail } from "@/types";
import { getAdminEvidencePreviewUrl, getAdminComplaintPdfUrl } from "@/lib/api-client";

interface AdminCasesTabProps {
  token: string | null;
  casesData: {
    items: any[];
    total: number;
    page: number;
    total_pages: number;
    categories?: string[];
  };
  isLoading: boolean;
  caseSearch: string;
  setCaseSearch: (v: string) => void;
  caseCategory: string;
  setCaseCategory: (v: string) => void;
  caseStatusFilter: string;
  setCaseStatusFilter: (v: string) => void;
  caseDatasetFilter: "all" | "real" | "sample";
  setCaseDatasetFilter: (v: "all" | "real" | "sample") => void;
  caseSortBy: string;
  setCaseSortBy: (v: string) => void;
  caseSortDir: string;
  setCaseSortDir: (v: string) => void;
  casePage: number;
  setCasePage: React.Dispatch<React.SetStateAction<number>>;
  onCaseStatusChange: (caseId: string, newStatus: string) => Promise<void>;
  selectedCaseDetail: AdminCaseDetail | null;
  isLoadingDetail: boolean;
  onSelectCase: (caseId: string) => Promise<void>;
  onCloseCaseDetail: () => void;
  formatCurrency: (amount: number) => string;
  formatDateTime: (iso: string) => string;
}

export function AdminCasesTab({
  token,
  casesData,
  isLoading,
  caseSearch,
  setCaseSearch,
  caseCategory,
  setCaseCategory,
  caseStatusFilter,
  setCaseStatusFilter,
  caseDatasetFilter,
  setCaseDatasetFilter,
  caseSortBy,
  setCaseSortBy,
  caseSortDir,
  setCaseSortDir,
  casePage,
  setCasePage,
  onCaseStatusChange,
  selectedCaseDetail,
  isLoadingDetail,
  onSelectCase,
  onCloseCaseDetail,
  formatCurrency,
  formatDateTime,
}: AdminCasesTabProps) {
  const categories = casesData.categories || [];

  return (
    <div className="space-y-6">
      <Card className="border-[#DCE7F0] bg-white shadow-card">
        <CardHeader className="border-b border-[#DCE7F0] space-y-3">
          <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3">
            <div>
              <CardTitle className="text-base font-bold text-[#172F4D]">
                Fraud Case Management ({casesData.total})
              </CardTitle>
              <p className="text-[11px] text-[#71849A] mt-0.5">
                Sensitive victim contact details are masked for privacy. Select any case to inspect authorised evidence and reports.
              </p>
            </div>
            <div className="flex flex-wrap gap-2">
              <div className="relative">
                <Search className="w-3.5 h-3.5 absolute left-2.5 top-2.5 text-[#71849A]" />
                <input
                  type="text"
                  value={caseSearch}
                  onChange={(e) => {
                    setCaseSearch(e.target.value);
                    setCasePage(1);
                  }}
                  placeholder="Search case, UPI, UTR, victim..."
                  className="pl-8 pr-3 py-1.5 rounded-lg bg-[#F1F6FB] border border-[#DCE7F0] text-xs text-[#172F4D] w-52"
                />
              </div>
              <select
                value={caseDatasetFilter}
                onChange={(e) => {
                  setCaseDatasetFilter(e.target.value as any);
                  setCasePage(1);
                }}
                className="px-2.5 py-1.5 rounded-lg bg-[#F1F6FB] border border-[#DCE7F0] text-xs text-[#172F4D]"
              >
                <option value="all">All Sources</option>
                <option value="real">Real Reports Only</option>
                <option value="sample">Sample Demo Only</option>
              </select>
              <select
                value={caseCategory}
                onChange={(e) => {
                  setCaseCategory(e.target.value);
                  setCasePage(1);
                }}
                className="px-2.5 py-1.5 rounded-lg bg-[#F1F6FB] border border-[#DCE7F0] text-xs text-[#172F4D]"
              >
                <option value="ALL">All Categories</option>
                {categories.map((cat) => (
                  <option key={cat} value={cat}>
                    {cat}
                  </option>
                ))}
              </select>
              <select
                value={caseStatusFilter}
                onChange={(e) => {
                  setCaseStatusFilter(e.target.value);
                  setCasePage(1);
                }}
                className="px-2.5 py-1.5 rounded-lg bg-[#F1F6FB] border border-[#DCE7F0] text-xs text-[#172F4D]"
              >
                <option value="ALL">All Statuses</option>
                <option value="REVIEW_PENDING">REVIEW_PENDING</option>
                <option value="APPROVED">APPROVED</option>
                <option value="LIEN_REQUESTED">LIEN_REQUESTED</option>
                <option value="SUBMITTED_TO_CYBER_CELL">SUBMITTED_TO_CYBER_CELL</option>
                <option value="RECOVERED">RECOVERED</option>
                <option value="CLOSED">CLOSED</option>
              </select>
              <select
                value={`${caseSortBy}:${caseSortDir}`}
                onChange={(e) => {
                  const [sb, sd] = e.target.value.split(":");
                  setCaseSortBy(sb);
                  setCaseSortDir(sd);
                }}
                className="px-2.5 py-1.5 rounded-lg bg-[#F1F6FB] border border-[#DCE7F0] text-xs text-[#172F4D]"
              >
                <option value="created_at:desc">Newest First</option>
                <option value="created_at:asc">Oldest First</option>
                <option value="incident_date:desc">Incident Date (Newest)</option>
                <option value="amount_lost:desc">Highest Amount</option>
                <option value="amount_lost:asc">Lowest Amount</option>
                <option value="case_number:asc">Case Number (A-Z)</option>
              </select>
            </div>
          </div>
        </CardHeader>

        <CardContent className="p-0 overflow-x-auto">
          {isLoading && casesData.items.length === 0 ? (
            <div className="p-8 text-center text-xs text-[#71849A]">Loading cases...</div>
          ) : casesData.items.length === 0 ? (
            <div className="p-10 text-center space-y-1">
              <p className="text-sm font-bold text-[#172F4D]">No Cases Match Your Filters</p>
              <p className="text-xs text-[#71849A]">Try clearing the search box or switching status/category filters.</p>
            </div>
          ) : (
            <table className="w-full text-left border-collapse text-xs">
              <thead>
                <tr className="bg-[#F1F6FB] border-b border-[#DCE7F0] text-[11px] text-[#71849A] uppercase">
                  <th className="p-3">Case ID</th>
                  <th className="p-3">Victim (Masked)</th>
                  <th className="p-3">Title &amp; Category</th>
                  <th className="p-3">Payee UPI ID</th>
                  <th className="p-3">Amount</th>
                  <th className="p-3">Incident Date</th>
                  <th className="p-3">Status</th>
                  <th className="p-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#DCE7F0]">
                {casesData.items.map((c) => (
                  <tr key={c.id} className="hover:bg-[#F1F6FB]/60 transition-colors">
                    <td className="p-3 font-mono font-bold text-[#477DA8] whitespace-nowrap">
                      {c.case_number}
                      {c.is_sample_data && (
                        <span className="block text-[9px] text-amber-700 font-sans font-semibold">SAMPLE</span>
                      )}
                    </td>
                    <td className="p-3">
                      <p className="font-semibold text-[#172F4D]">{c.victim_name || "Citizen Complainant"}</p>
                      {(c.victim_email_masked || c.victim_phone_masked) && (
                        <p className="text-[10px] font-mono text-[#71849A]">
                          {[c.victim_email_masked, c.victim_phone_masked].filter(Boolean).join(" • ")}
                        </p>
                      )}
                    </td>
                    <td className="p-3 max-w-xs">
                      <p className="font-bold text-[#172F4D] truncate">{c.title}</p>
                      <p className="text-[10px] text-[#71849A]">
                        {c.fraud_category} {c.upi_app && c.upi_app !== "Unspecified" ? `• ${c.upi_app}` : ""}
                      </p>
                    </td>
                    <td className="p-3 font-mono text-[#172F4D]">{c.beneficiary_upi_id || "—"}</td>
                    <td className="p-3 font-mono font-bold text-[#172F4D] whitespace-nowrap">
                      {formatCurrency(c.amount_lost)}
                    </td>
                    <td className="p-3 text-[11px] text-[#71849A] whitespace-nowrap">
                      {c.incident_date ? formatDateTime(c.incident_date) : formatDateTime(c.created_at)}
                    </td>
                    <td className="p-3">
                      <select
                        value={c.status}
                        onChange={(e) => onCaseStatusChange(c.id, e.target.value)}
                        className="px-2 py-1 rounded-lg bg-[#F1F6FB] border border-[#DCE7F0] text-[11px] font-semibold text-[#172F4D]"
                      >
                        <option value="REVIEW_PENDING">REVIEW_PENDING</option>
                        <option value="APPROVED">APPROVED</option>
                        <option value="LIEN_REQUESTED">LIEN_REQUESTED</option>
                        <option value="SUBMITTED_TO_CYBER_CELL">SUBMITTED_TO_CYBER_CELL</option>
                        <option value="RECOVERED">RECOVERED</option>
                        <option value="CLOSED">CLOSED</option>
                      </select>
                    </td>
                    <td className="p-3 text-right whitespace-nowrap">
                      <Button
                        variant="outline"
                        size="sm"
                        onClick={() => onSelectCase(c.id)}
                        className="h-7 text-[11px] border-[#DCE7F0] text-[#172F4D]"
                      >
                        <Eye className="w-3 h-3 mr-1" />
                        Details
                      </Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}

          <div className="p-3 border-t border-[#DCE7F0] flex items-center justify-between text-xs text-[#71849A]">
            <span>
              Page {casesData.page} of {casesData.total_pages} ({casesData.total} cases)
            </span>
            <div className="flex gap-2">
              <Button
                variant="outline"
                size="sm"
                disabled={casePage <= 1}
                onClick={() => setCasePage((p) => Math.max(1, p - 1))}
                className="h-7 text-xs"
              >
                <ChevronLeft className="w-3.5 h-3.5" />
              </Button>
              <Button
                variant="outline"
                size="sm"
                disabled={casePage >= casesData.total_pages}
                onClick={() => setCasePage((p) => p + 1)}
                className="h-7 text-xs"
              >
                <ChevronRight className="w-3.5 h-3.5" />
              </Button>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Case Details & Authorised Evidence / Reports Panel */}
      {(isLoadingDetail || selectedCaseDetail) && (
        <Card className="border-[#172F4D]/30 bg-white shadow-card">
          <CardHeader className="border-b border-[#DCE7F0] flex flex-row items-start justify-between gap-4">
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <CardTitle className="text-base font-bold text-[#172F4D]">
                  {selectedCaseDetail ? `${selectedCaseDetail.case_number} — ${selectedCaseDetail.title}` : "Loading case details..."}
                </CardTitle>
                {selectedCaseDetail?.is_sample_data && (
                  <Badge variant="gold" className="text-[10px]">
                    SAMPLE DEMO DATA
                  </Badge>
                )}
              </div>
              {selectedCaseDetail && (
                <p className="text-xs text-[#71849A] mt-1">
                  Internal ID: <span className="font-mono">{selectedCaseDetail.id}</span> • Category: {selectedCaseDetail.fraud_category}
                </p>
              )}
            </div>
            <Button variant="outline" size="sm" onClick={onCloseCaseDetail} className="h-8 text-xs border-[#DCE7F0]">
              <X className="w-3.5 h-3.5 mr-1" />
              Close
            </Button>
          </CardHeader>

          <CardContent className="p-5">
            {isLoadingDetail ? (
              <div className="py-8 text-center text-xs text-[#71849A]">Loading authorised case details...</div>
            ) : selectedCaseDetail ? (
              <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
                {/* Column 1: Incident & Privacy-Protected Victim Summary */}
                <div className="space-y-4">
                  <div className="p-4 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] space-y-2">
                    <h4 className="text-xs font-bold text-[#172F4D] flex items-center gap-1.5">
                      <ShieldCheck className="w-4 h-4 text-[#477DA8]" />
                      Protected Victim Summary
                    </h4>
                    <div className="text-xs space-y-1">
                      <p>
                        <span className="text-[#71849A]">Name:</span>{" "}
                        <strong className="text-[#172F4D]">{selectedCaseDetail.victim_summary.full_name}</strong>
                      </p>
                      <p>
                        <span className="text-[#71849A]">Email (Masked):</span>{" "}
                        <span className="font-mono text-[#172F4D]">
                          {selectedCaseDetail.victim_summary.email_masked || "Protected / Not shown"}
                        </span>
                      </p>
                      <p>
                        <span className="text-[#71849A]">Phone (Masked):</span>{" "}
                        <span className="font-mono text-[#172F4D]">
                          {selectedCaseDetail.victim_summary.phone_masked || "Protected / Not shown"}
                        </span>
                      </p>
                      {selectedCaseDetail.victim_summary.bank_name && (
                        <p>
                          <span className="text-[#71849A]">Issuing Bank:</span>{" "}
                          <span className="text-[#172F4D]">{selectedCaseDetail.victim_summary.bank_name}</span>
                        </p>
                      )}
                    </div>
                  </div>

                  <div className="p-4 rounded-xl bg-white border border-[#DCE7F0] space-y-1.5 text-xs">
                    <h4 className="font-bold text-[#172F4D] mb-2">Transaction Parameters</h4>
                    <p>
                      <span className="text-[#71849A]">Amount Lost:</span>{" "}
                      <strong className="text-red-600">{formatCurrency(selectedCaseDetail.amount_lost)}</strong>
                    </p>
                    <p>
                      <span className="text-[#71849A]">Payee UPI ID:</span>{" "}
                      <span className="font-mono text-[#172F4D]">{selectedCaseDetail.beneficiary_upi_id || "—"}</span>
                    </p>
                    <p>
                      <span className="text-[#71849A]">UTR Reference:</span>{" "}
                      <span className="font-mono text-[#172F4D]">{selectedCaseDetail.transaction_id_utr || "—"}</span>
                    </p>
                    <p>
                      <span className="text-[#71849A]">UPI App:</span>{" "}
                      <span className="text-[#172F4D]">{selectedCaseDetail.upi_app}</span>
                    </p>
                    <p>
                      <span className="text-[#71849A]">Incident Date:</span>{" "}
                      <span className="text-[#172F4D]">
                        {selectedCaseDetail.incident_date
                          ? formatDateTime(selectedCaseDetail.incident_date)
                          : formatDateTime(selectedCaseDetail.created_at)}
                      </span>
                    </p>
                    {selectedCaseDetail.fraud_description && (
                      <div className="pt-2 border-t border-[#DCE7F0] mt-2">
                        <p className="text-[11px] font-semibold text-[#71849A]">Summary</p>
                        <p className="text-[11px] text-[#172F4D] mt-0.5">{selectedCaseDetail.fraud_description}</p>
                      </div>
                    )}
                  </div>
                </div>

                {/* Column 2: Authorised Digital Evidence */}
                <div className="p-4 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] space-y-3">
                  <h4 className="text-xs font-bold text-[#172F4D] flex items-center gap-1.5">
                    <Paperclip className="w-4 h-4 text-[#477DA8]" />
                    Authorised Evidence ({selectedCaseDetail.evidence_items.length})
                  </h4>
                  {selectedCaseDetail.evidence_items.length === 0 ? (
                    <p className="text-xs text-[#71849A]">No evidence files attached to this case.</p>
                  ) : (
                    <div className="space-y-2.5">
                      {selectedCaseDetail.evidence_items.map((ev) => (
                        <div key={ev.id} className="p-3 rounded-lg bg-white border border-[#DCE7F0] space-y-1.5">
                          <div className="flex items-center justify-between gap-2">
                            <span className="text-xs font-bold text-[#172F4D] truncate">{ev.file_name}</span>
                            <Badge variant="outline" className="text-[9px] shrink-0">
                              {ev.category}
                            </Badge>
                          </div>
                          {ev.description && <p className="text-[11px] text-[#71849A]">{ev.description}</p>}
                          <div className="flex items-center justify-between pt-1">
                            <span className="text-[10px] font-mono text-[#71849A]">
                              {(ev.file_size_bytes / 1024).toFixed(1)} KB
                            </span>
                            <a
                              href={getAdminEvidencePreviewUrl(selectedCaseDetail.id, ev.id, token)}
                              target="_blank"
                              rel="noopener noreferrer"
                              className="inline-flex items-center gap-1 text-[11px] font-semibold text-[#477DA8] hover:text-[#172F4D]"
                            >
                              <ExternalLink className="w-3 h-3" />
                              Open Preview
                            </a>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                {/* Column 3: Authorised Complaint Reports (PDF) */}
                <div className="p-4 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] space-y-3">
                  <h4 className="text-xs font-bold text-[#172F4D] flex items-center gap-1.5">
                    <FileText className="w-4 h-4 text-[#477DA8]" />
                    Authorised Complaint Reports (PDF)
                  </h4>
                  <p className="text-[11px] text-[#71849A]">
                    Download formal complaint drafts generated from verified case parameters.
                  </p>
                  <div className="space-y-2">
                    {selectedCaseDetail.available_reports.map((rep) => (
                      <a
                        key={rep.doc_type}
                        href={getAdminComplaintPdfUrl(selectedCaseDetail.id, rep.doc_type, token, "en")}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="flex items-center justify-between gap-2 p-2.5 rounded-lg bg-white border border-[#DCE7F0] hover:border-[#477DA8] text-xs font-semibold text-[#172F4D] transition-colors"
                      >
                        <span className="truncate">{rep.label}</span>
                        <Download className="w-3.5 h-3.5 text-[#477DA8] shrink-0" />
                      </a>
                    ))}
                  </div>
                </div>
              </div>
            ) : null}
          </CardContent>
        </Card>
      )}
    </div>
  );
}
