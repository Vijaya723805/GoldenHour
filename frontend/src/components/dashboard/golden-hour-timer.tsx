"use client";

import React, { useEffect, useMemo, useState } from "react";
import { Clock, AlertTriangle, AlertOctagon, CheckCircle2, Edit3, ShieldAlert } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import {
  toLocalDateTimeInputValue,
  localInputToUtcIso,
  formatLocalDateTimeWithZone,
} from "@/lib/datetime";

interface CaseSwitcherOption {
  id: string;
  case_number: string;
  title: string;
}

interface GoldenHourTimerProps {
  caseNumber?: string;
  incidentTimestampUtc?: string | null;
  incidentTimestampConfirmed?: boolean;
  onConfirmTimestamp?: (utcIso: string) => Promise<void>;
  compact?: boolean;
  cases?: CaseSwitcherOption[];
  selectedCaseId?: string;
  onSelectCase?: (caseId: string) => void;
}

const GOLDEN_HOUR_SECONDS = 60 * 60; // 60 minutes

export function GoldenHourTimer({
  caseNumber,
  incidentTimestampUtc,
  incidentTimestampConfirmed = false,
  onConfirmTimestamp,
  compact = false,
  cases,
  selectedCaseId,
  onSelectCase,
}: GoldenHourTimerProps) {
  const [nowMs, setNowMs] = useState<number>(() => Date.now());
  const [isEditing, setIsEditing] = useState(false);
  const [localInput, setLocalInput] = useState<string>(() => toLocalDateTimeInputValue(incidentTimestampUtc));
  const [isSaving, setIsSaving] = useState(false);
  const [errorText, setErrorText] = useState<string | null>(null);

  useEffect(() => {
    setLocalInput(toLocalDateTimeInputValue(incidentTimestampUtc));
    setIsEditing(false);
    setErrorText(null);
  }, [incidentTimestampUtc, selectedCaseId, caseNumber]);

  useEffect(() => {
    const timer = setInterval(() => {
      setNowMs(Date.now());
    }, 1000);
    return () => clearInterval(timer);
  }, []);

  const parsedIncidentMs = useMemo(() => {
    if (!incidentTimestampUtc) return null;
    const ms = Date.parse(incidentTimestampUtc);
    return Number.isNaN(ms) ? null : ms;
  }, [incidentTimestampUtc]);

  const hasConfirmedTimestamp = Boolean(parsedIncidentMs !== null && incidentTimestampConfirmed);

  const remainingSeconds = useMemo(() => {
    if (!hasConfirmedTimestamp || parsedIncidentMs === null) return null;
    const elapsedSeconds = Math.floor((nowMs - parsedIncidentMs) / 1000);
    return Math.max(0, GOLDEN_HOUR_SECONDS - elapsedSeconds);
  }, [hasConfirmedTimestamp, parsedIncidentMs, nowMs]);

  const formattedCountdown = useMemo(() => {
    if (remainingSeconds === null) return "--:--";
    const mins = Math.floor(remainingSeconds / 60);
    const secs = remainingSeconds % 60;
    return `${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
  }, [remainingSeconds]);

  const visualState = useMemo(() => {
    if (!hasConfirmedTimestamp || remainingSeconds === null) {
      return {
        key: "UNCONFIRMED",
        label: "Timestamp Confirmation Needed",
        containerClass: "bg-[#F1F6FB] border-[#DCE7F0] text-[#172F4D]",
        timerClass: "text-[#172F4D]",
        badgeVariant: "outline" as const,
        iconBg: "bg-white border-[#DCE7F0] text-[#477DA8]",
      };
    }
    if (remainingSeconds <= 0) {
      return {
        key: "EXPIRED",
        label: "Golden Hour Expired",
        containerClass: "bg-slate-50 border-slate-300 text-slate-800",
        timerClass: "text-slate-600",
        badgeVariant: "outline" as const,
        iconBg: "bg-slate-200 border-slate-300 text-slate-700",
      };
    }
    if (remainingSeconds < 10 * 60) {
      return {
        key: "URGENT",
        label: "Urgent (< 10 Min)",
        containerClass: "bg-red-50 border-red-300 text-red-950",
        timerClass: "text-red-600 animate-pulse",
        badgeVariant: "crimson" as const,
        iconBg: "bg-red-600 border-red-700 text-white",
      };
    }
    if (remainingSeconds <= 30 * 60) {
      return {
        key: "WARNING",
        label: "Warning (10–30 Min)",
        containerClass: "bg-amber-50 border-amber-300 text-amber-950",
        timerClass: "text-amber-700",
        badgeVariant: "gold" as const,
        iconBg: "bg-amber-500 border-amber-600 text-white",
      };
    }
    return {
      key: "NORMAL",
      label: "Active (> 30 Min)",
      containerClass: "bg-[#E1F1FB] border-[#BCE1F8] text-[#172F4D]",
      timerClass: "text-[#172F4D]",
      badgeVariant: "success" as const,
      iconBg: "bg-[#172F4D] border-[#172F4D] text-white",
    };
  }, [hasConfirmedTimestamp, remainingSeconds]);

  const localDisplayTime = useMemo(() => {
    if (!parsedIncidentMs || !incidentTimestampUtc) return null;
    return formatLocalDateTimeWithZone(incidentTimestampUtc);
  }, [parsedIncidentMs, incidentTimestampUtc]);

  const handleToggleEdit = () => {
    setErrorText(null);
    if (!isEditing) {
      setLocalInput(toLocalDateTimeInputValue(incidentTimestampUtc));
    }
    setIsEditing((v) => !v);
  };

  const handleCancelEdit = () => {
    setErrorText(null);
    setLocalInput(toLocalDateTimeInputValue(incidentTimestampUtc));
    setIsEditing(false);
  };

  const handleSaveTimestamp = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!onConfirmTimestamp) return;
    setErrorText(null);
    if (!localInput) {
      setErrorText("Please select the incident date and time.");
      return;
    }

    let utcIso: string;
    try {
      utcIso = localInputToUtcIso(localInput);
    } catch (parseErr: any) {
      setErrorText(parseErr?.message || "Invalid date/time format.");
      return;
    }

    setIsSaving(true);
    try {
      await onConfirmTimestamp(utcIso);
      setIsEditing(false);
    } catch (err: any) {
      setErrorText(err?.message || "Failed to save timestamp.");
    } finally {
      setIsSaving(false);
    }
  };

  return (
    <div className={`rounded-2xl border p-4 sm:p-5 shadow-card transition-colors ${visualState.containerClass}`}>
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div className="flex items-start gap-3.5">
          <div className={`w-11 h-11 rounded-xl border flex items-center justify-center shrink-0 shadow-xs ${visualState.iconBg}`}>
            {visualState.key === "URGENT" ? (
              <AlertOctagon className="w-5 h-5" />
            ) : visualState.key === "WARNING" ? (
              <AlertTriangle className="w-5 h-5" />
            ) : (
              <Clock className="w-5 h-5" />
            )}
          </div>
          <div className="space-y-1">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-[11px] font-extrabold uppercase tracking-wider">
                GOLDEN HOUR REMAINING {caseNumber ? `• ${caseNumber}` : ""}
              </span>
              <Badge variant={visualState.badgeVariant} className="text-[10px]">
                {visualState.label}
              </Badge>
              {cases && cases.length > 1 && onSelectCase && (
                <select
                  aria-label="Select fraud case for Golden Hour countdown"
                  value={selectedCaseId || ""}
                  onChange={(e) => onSelectCase(e.target.value)}
                  className="bg-white/90 border border-[#DCE7F0] rounded-lg px-2 py-0.5 text-[11px] font-semibold text-[#172F4D] focus:outline-none focus:border-[#172F4D]"
                >
                  {cases.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.case_number} — {c.title.slice(0, 28)}
                    </option>
                  ))}
                </select>
              )}
            </div>

            {hasConfirmedTimestamp ? (
              <div className="space-y-0.5">
                <p className="text-xs opacity-90">
                  Incident Time (Local): <span className="font-semibold font-mono">{localDisplayTime}</span>
                </p>
                {!compact && (
                  <p className="text-[11px] opacity-75">
                    Stored in UTC (<span className="font-mono">{incidentTimestampUtc}</span>) • Persists across refresh.
                  </p>
                )}
              </div>
            ) : parsedIncidentMs !== null ? (
              <p className="text-xs font-medium">
                Extracted timestamp detected (<span className="font-mono">{localDisplayTime}</span>) — please confirm or correct it below to start the 60-minute countdown.
              </p>
            ) : (
              <p className="text-xs font-medium">
                Incident timestamp is unavailable or unconfirmed. Please confirm the actual transaction time to start the 60-minute urgency countdown.
              </p>
            )}
          </div>
        </div>

        <div className="flex items-center gap-4 shrink-0">
          {hasConfirmedTimestamp ? (
            <div className="text-right">
              {remainingSeconds === 0 ? (
                <div className="space-y-0.5">
                  <div className={`text-2xl sm:text-3xl font-mono font-black tracking-tight ${visualState.timerClass}`}>
                    00:00
                  </div>
                  <span className="text-[11px] font-bold uppercase tracking-wider text-slate-600 block">
                    Golden Hour Expired
                  </span>
                </div>
              ) : (
                <div className="space-y-0.5">
                  <div className={`text-3xl sm:text-4xl font-mono font-black tracking-tight ${visualState.timerClass}`}>
                    {formattedCountdown}
                  </div>
                  <span className="text-[10px] font-semibold uppercase tracking-wider opacity-75 block">
                    MM:SS (60-Min Window)
                  </span>
                </div>
              )}
            </div>
          ) : null}

          {onConfirmTimestamp && (
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={handleToggleEdit}
              className="text-xs bg-white/90 hover:bg-white border-[#DCE7F0] text-[#172F4D] gap-1.5"
            >
              <Edit3 className="w-3.5 h-3.5" />
              {hasConfirmedTimestamp ? "Correct Time" : "Confirm Timestamp"}
            </Button>
          )}
        </div>
      </div>

      {/* Inline Timestamp Confirmation / Correction Form */}
      {(isEditing || (!hasConfirmedTimestamp && onConfirmTimestamp)) && onConfirmTimestamp && (
        <form
          onSubmit={handleSaveTimestamp}
          className="mt-4 pt-3.5 border-t border-black/10 flex flex-col sm:flex-row sm:items-end gap-3"
        >
          <div className="flex-1 max-w-xs">
            <label className="block text-[11px] font-bold uppercase tracking-wider mb-1">
              Confirm Incident Date &amp; Time (Your Local Time)
            </label>
            <input
              type="datetime-local"
              value={localInput}
              onChange={(e) => setLocalInput(e.target.value)}
              className="w-full px-3 py-1.5 rounded-lg bg-white border border-[#DCE7F0] text-xs font-mono text-[#172F4D]"
              required
            />
          </div>
          <div className="flex items-center gap-2">
            <Button
              type="submit"
              size="sm"
              isLoading={isSaving}
              className="bg-[#172F4D] hover:bg-[#1D3B60] text-white text-xs font-bold gap-1.5"
            >
              <CheckCircle2 className="w-3.5 h-3.5" />
              Save Confirmed Timestamp
            </Button>
            {isEditing && hasConfirmedTimestamp && (
              <Button
                type="button"
                variant="ghost"
                size="sm"
                onClick={handleCancelEdit}
                className="text-xs"
              >
                Cancel
              </Button>
            )}
          </div>
          {errorText && <p className="text-xs text-red-700 font-semibold">{errorText}</p>}
        </form>
      )}

      {/* Mandatory R1.4 Compliance Notice */}
      <div className="mt-3 pt-2.5 border-t border-black/10 flex items-center gap-1.5 text-[11px] opacity-80">
        <ShieldAlert className="w-3.5 h-3.5 shrink-0" />
        <span>
          Urgency indicator only (first 60 minutes from incident). Acting quickly improves coordination, though fund recovery is never guaranteed.
        </span>
      </div>
    </div>
  );
}
