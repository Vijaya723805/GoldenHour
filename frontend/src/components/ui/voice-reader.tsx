"use client";

import React from "react";
import { Volume2, Pause, Play, Square, AlertCircle } from "lucide-react";
import { useLanguage } from "@/context/language-context";
import { useSpeech } from "@/hooks/use-speech";
import { cn } from "@/lib/utils";

interface VoiceReaderProps {
  text: string;
  label?: string;
  className?: string;
  compact?: boolean;
}

export function VoiceReader({ text, label, className, compact = false }: VoiceReaderProps) {
  const { language, t } = useLanguage();
  const { status, isSupported, notice, play, pause, resume, stop } = useSpeech(language);

  if (!text || !text.trim()) return null;

  return (
    <div className={cn("flex flex-wrap items-center gap-2", className)}>
      {status === "idle" && (
        <button
          type="button"
          onClick={() => play(text)}
          disabled={!isSupported}
          aria-label={label || t("tts.play", "Listen")}
          className={cn(
            "inline-flex items-center gap-1.5 rounded-xl border border-[#DCE7F0] bg-[#F1F6FB] hover:bg-[#E1F1FB] text-[#172F4D] font-semibold transition-colors disabled:opacity-50 disabled:cursor-not-allowed",
            compact ? "px-2.5 py-1 text-[11px] min-h-[34px]" : "px-3 py-1.5 text-xs min-h-[38px]"
          )}
        >
          <Volume2 className="w-3.5 h-3.5 text-[#477DA8] shrink-0" aria-hidden="true" />
          <span>{label || t("tts.play", "Listen")}</span>
        </button>
      )}

      {status === "speaking" && (
        <div className="inline-flex flex-wrap items-center gap-1.5" role="group" aria-label="Voice playback controls">
          <button
            type="button"
            onClick={pause}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-[#477DA8] bg-[#E1F1FB] text-[#172F4D] text-xs font-bold min-h-[38px]"
          >
            <Pause className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
            <span>{t("tts.pause", "Pause")}</span>
          </button>
          <button
            type="button"
            onClick={stop}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-red-200 bg-red-50 hover:bg-red-100 text-red-700 text-xs font-bold min-h-[38px]"
          >
            <Square className="w-3 h-3 fill-current shrink-0" aria-hidden="true" />
            <span>{t("tts.stop", "Stop")}</span>
          </button>
          <span className="text-[11px] font-mono text-[#4E6278] px-1" aria-live="polite">
            {t("tts.speaking", "Reading aloud")}...
          </span>
        </div>
      )}

      {status === "paused" && (
        <div className="inline-flex flex-wrap items-center gap-1.5" role="group" aria-label="Voice playback controls">
          <button
            type="button"
            onClick={resume}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-[#172F4D] bg-[#172F4D] text-white text-xs font-bold min-h-[38px]"
          >
            <Play className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
            <span>{t("tts.resume", "Resume")}</span>
          </button>
          <button
            type="button"
            onClick={stop}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-red-200 bg-red-50 hover:bg-red-100 text-red-700 text-xs font-bold min-h-[38px]"
          >
            <Square className="w-3 h-3 fill-current shrink-0" aria-hidden="true" />
            <span>{t("tts.stop", "Stop")}</span>
          </button>
          <span className="text-[11px] font-mono text-[#4E6278] px-1" aria-live="polite">
            {t("tts.paused", "Paused")}
          </span>
        </div>
      )}

      {!isSupported && (
        <span className="text-[11px] text-amber-800 inline-flex items-center gap-1">
          <AlertCircle className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
          {t("tts.unsupported", "Voice output is unavailable on this browser.")}
        </span>
      )}

      {isSupported && notice && (
        <span className="text-[11px] text-[#4E6278]">{notice}</span>
      )}
    </div>
  );
}
