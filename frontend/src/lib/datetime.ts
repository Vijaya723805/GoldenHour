/**
 * Unambiguous UTC <-> local datetime conversion and formatting helpers for R1.4.
 * Never defaults missing timestamps to current time and avoids DD/MM vs MM/DD ambiguity.
 */

const MONTH_MAP: Record<string, number> = {
  jan: 0, january: 0,
  feb: 1, february: 1,
  mar: 2, march: 2,
  apr: 3, april: 3,
  may: 4,
  jun: 5, june: 5,
  jul: 6, july: 6,
  aug: 7, august: 7,
  sep: 8, sept: 8, september: 8,
  oct: 9, october: 9,
  nov: 10, november: 10,
  dec: 11, december: 11,
};

/**
 * Converts a stored UTC ISO string to "YYYY-MM-DDTHH:mm" in the browser's current local timezone.
 */
export function toLocalDateTimeInputValue(utcIso?: string | null): string {
  if (!utcIso) return "";
  const ms = Date.parse(utcIso);
  if (Number.isNaN(ms)) return "";
  const dt = new Date(ms);
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${dt.getFullYear()}-${pad(dt.getMonth() + 1)}-${pad(dt.getDate())}T${pad(dt.getHours())}:${pad(dt.getMinutes())}`;
}

/**
 * Explicitly parses a "YYYY-MM-DDTHH:mm" local datetime-local input value in the browser's
 * current local timezone and converts it to a canonical UTC ISO-8601 string ("...Z").
 * Throws if invalid.
 */
export function localInputToUtcIso(localInput: string): string {
  const m = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})(?::(\d{2}))?$/.exec(localInput.trim());
  if (!m) {
    throw new Error("Please enter a valid date and time.");
  }
  const year = Number(m[1]);
  const month = Number(m[2]);
  const day = Number(m[3]);
  const hour = Number(m[4]);
  const minute = Number(m[5]);
  const second = m[6] ? Number(m[6]) : 0;

  if (month < 1 || month > 12 || day < 1 || day > 31 || hour > 23 || minute > 59 || second > 59) {
    throw new Error("Date or time is out of valid range.");
  }

  const localDate = new Date(year, month - 1, day, hour, minute, second, 0);
  if (
    Number.isNaN(localDate.getTime()) ||
    localDate.getFullYear() !== year ||
    localDate.getMonth() !== month - 1 ||
    localDate.getDate() !== day
  ) {
    throw new Error("Invalid calendar date.");
  }

  return localDate.toISOString().replace(/\.\d{3}Z$/, "Z");
}

function parseTimePart(timeRaw?: string | null): { hour: number; minute: number; second: number } | null {
  if (!timeRaw) return null;
  const cleaned = timeRaw.trim().replace(/\s+/g, " ");
  const m12 = /^(\d{1,2}):(\d{2})(?::(\d{2}))?\s*(am|pm)$/i.exec(cleaned);
  if (m12) {
    let hh = Number(m12[1]);
    const mm = Number(m12[2]);
    const ss = m12[3] ? Number(m12[3]) : 0;
    const ampm = m12[4].toLowerCase();
    if (hh < 1 || hh > 12 || mm > 59 || ss > 59) return null;
    if (ampm === "pm" && hh !== 12) hh += 12;
    if (ampm === "am" && hh === 12) hh = 0;
    return { hour: hh, minute: mm, second: ss };
  }
  const m24 = /^(\d{1,2}):(\d{2})(?::(\d{2}))?$/.exec(cleaned);
  if (m24) {
    const hh = Number(m24[1]);
    const mm = Number(m24[2]);
    const ss = m24[3] ? Number(m24[3]) : 0;
    if (hh > 23 || mm > 59 || ss > 59) return null;
    return { hour: hh, minute: mm, second: ss };
  }
  return null;
}

function parseDatePart(dateRaw?: string | null): { year: number; monthIndex: number; day: number } | null {
  if (!dateRaw) return null;
  const s = dateRaw.trim().replace(/\s+/g, " ");

  // 1. YYYY-MM-DD
  const iso = /^(\d{4})-(\d{1,2})-(\d{1,2})$/.exec(s);
  if (iso) {
    return { year: Number(iso[1]), monthIndex: Number(iso[2]) - 1, day: Number(iso[3]) };
  }

  // 2. DD Mon YYYY or DD Month YYYY (e.g., 21 Nov 2026)
  const dmyWord = /^(\d{1,2})\s+([A-Za-z]+)\s+(\d{4})$/.exec(s);
  if (dmyWord) {
    const mIdx = MONTH_MAP[dmyWord[2].toLowerCase()];
    if (mIdx !== undefined) {
      return { year: Number(dmyWord[3]), monthIndex: mIdx, day: Number(dmyWord[1]) };
    }
  }

  // 3. Mon DD, YYYY (e.g., Nov 21, 2026)
  const mdyWord = /^([A-Za-z]+)\s+(\d{1,2}),?\s+(\d{4})$/.exec(s);
  if (mdyWord) {
    const mIdx = MONTH_MAP[mdyWord[1].toLowerCase()];
    if (mIdx !== undefined) {
      return { year: Number(mdyWord[3]), monthIndex: mIdx, day: Number(mdyWord[2]) };
    }
  }

  // 4. DD/MM/YYYY or DD-MM-YYYY (unambiguously day-first for Indian UPI receipts)
  const dmySlash = /^(\d{1,2})[\/\-](\d{1,2})[\/\-](\d{2,4})$/.exec(s);
  if (dmySlash) {
    let year = Number(dmySlash[3]);
    if (year < 100) year += 2000;
    return { year, monthIndex: Number(dmySlash[2]) - 1, day: Number(dmySlash[1]) };
  }

  return null;
}

/**
 * Parses extracted date/time strings into "YYYY-MM-DDTHH:mm" (local time).
 * Returns "" if either date or time cannot be parsed unambiguously. Never invents a timestamp.
 */
export function parseExtractedDateTimeToLocalInput(
  dateStr?: string | null,
  timeStr?: string | null,
  combined?: string | null
): string {
  // Check ISO combined string first
  if (combined && /^\d{4}-\d{2}-\d{2}T/.test(combined.trim())) {
    return toLocalDateTimeInputValue(combined.trim());
  }

  let dStr = dateStr?.trim() || "";
  let tStr = timeStr?.trim() || "";

  if ((!dStr || !tStr) && combined) {
    const norm = combined.trim().replace(/\s+at\s+/i, ", ");
    if (norm.includes(",")) {
      const parts = norm.split(",").map((p) => p.trim());
      if (parts.length >= 2) {
        if (!dStr) dStr = parts.slice(0, parts.length - 1).join(", ");
        if (!tStr) tStr = parts[parts.length - 1];
      }
    }
  }

  const dp = parseDatePart(dStr);
  const tp = parseTimePart(tStr);
  if (!dp || !tp) return "";

  const dt = new Date(dp.year, dp.monthIndex, dp.day, tp.hour, tp.minute, tp.second, 0);
  if (
    Number.isNaN(dt.getTime()) ||
    dt.getFullYear() !== dp.year ||
    dt.getMonth() !== dp.monthIndex ||
    dt.getDate() !== dp.day
  ) {
    return "";
  }

  const pad = (n: number) => String(n).padStart(2, "0");
  return `${dt.getFullYear()}-${pad(dt.getMonth() + 1)}-${pad(dt.getDate())}T${pad(dt.getHours())}:${pad(dt.getMinutes())}`;
}

/**
 * Formats a UTC ISO timestamp in the browser's detected local timezone using
 * an unambiguous DD Mon YYYY, HH:MM AM/PM format (avoids DD/MM vs MM/DD confusion).
 */
export function formatLocalDateTimeWithZone(utcIso?: string | null): string | null {
  if (!utcIso) return null;
  const ms = Date.parse(utcIso);
  if (Number.isNaN(ms)) return null;
  const dt = new Date(ms);
  try {
    const tz = Intl.DateTimeFormat().resolvedOptions().timeZone;
    const formatted = new Intl.DateTimeFormat("en-GB", {
      day: "2-digit",
      month: "short",
      year: "numeric",
      hour: "2-digit",
      minute: "2-digit",
      hour12: true,
    }).format(dt);
    return tz ? `${formatted} (${tz})` : formatted;
  } catch {
    return dt.toLocaleString();
  }
}
