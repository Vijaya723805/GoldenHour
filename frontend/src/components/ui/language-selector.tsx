"use client";

import React from "react";
import { Globe } from "lucide-react";
import { useLanguage } from "@/context/language-context";
import { Language } from "@/types";
import { cn } from "@/lib/utils";

interface LanguageSelectorProps {
  className?: string;
  compact?: boolean;
}

export function LanguageSelector({ className, compact = false }: LanguageSelectorProps) {
  const { language, setLanguage } = useLanguage();

  return (
    <div
      className={cn(
        "flex items-center gap-1.5 bg-[#F1F6FB] border border-[#DCE7F0] rounded-xl px-2.5 py-1.5 text-xs text-[#172F4D] min-h-[38px]",
        className
      )}
    >
      <Globe className="w-4 h-4 text-[#172F4D] shrink-0" aria-hidden="true" />
      <select
        value={language}
        onChange={(e) => setLanguage(e.target.value as Language)}
        aria-label="Select language"
        className="bg-transparent text-[#172F4D] text-xs focus:outline-none cursor-pointer font-semibold max-w-[115px]"
      >
        <option value="en">{compact ? "EN" : "English"}</option>
        <option value="te">{compact ? "తెలుగు" : "తెలుగు (Telugu)"}</option>
        <option value="hi">{compact ? "हिन्दी" : "हिन्दी (Hindi)"}</option>
      </select>
    </div>
  );
}
