"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  ShieldAlert,
  UploadCloud,
  CheckCircle2,
  FileText,
  HeartHandshake,
  ChevronLeft,
  ChevronRight,
  X,
  Sparkles,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { VoiceReader } from "@/components/ui/voice-reader";
import { useLanguage } from "@/context/language-context";

interface OnboardingModalProps {
  isOpen: boolean;
  onClose: (markCompleted?: boolean) => void;
}

const STEPS = [
  {
    key: "1",
    titleKey: "onboarding.step1_title",
    defaultTitle: "1. Report Fraud Immediately",
    descKey: "onboarding.step1_desc",
    defaultDesc:
      "Open 'Report a Fraud' as soon as money is debited. GoldenHour starts tracking your critical 120-minute recovery window.",
    icon: ShieldAlert,
    href: "/dashboard/report",
  },
  {
    key: "2",
    titleKey: "onboarding.step2_title",
    defaultTitle: "2. Upload Payment & Chat Evidence",
    descKey: "onboarding.step2_desc",
    defaultDesc:
      "Upload your UPI receipt, bank SMS, or scammer WhatsApp chat. Private Vault keeps files isolated and secure.",
    icon: UploadCloud,
    href: "/dashboard/report",
  },
  {
    key: "3",
    titleKey: "onboarding.step3_title",
    defaultTitle: "3. Verify Extracted Transaction Details",
    descKey: "onboarding.step3_desc",
    defaultDesc:
      "Review AI-extracted 12-digit UTR, amount, payee UPI ID, and exact UTC timestamp—correct any field before generating drafts.",
    icon: CheckCircle2,
    href: "/dashboard/cases",
  },
  {
    key: "4",
    titleKey: "onboarding.step4_title",
    defaultTitle: "4. Generate Complaints & Call 1930",
    descKey: "onboarding.step4_desc",
    defaultDesc:
      "Download ready PDFs in English, Telugu, or Hindi for 1930 Helpline, cybercrime.gov.in, and your bank's nodal freeze desk.",
    icon: FileText,
    href: "/dashboard/emergency",
  },
  {
    key: "5",
    titleKey: "onboarding.step5_title",
    defaultTitle: "5. Get Authorised Helper Assistance",
    descKey: "onboarding.step5_desc",
    defaultDesc:
      "Request guidance from an Admin-approved cyber responder inside your case page and follow the 3-stage emergency checklist.",
    icon: HeartHandshake,
    href: "/dashboard/cases",
  },
];

export function OnboardingModal({ isOpen, onClose }: OnboardingModalProps) {
  const { t } = useLanguage();
  const [stepIdx, setStepIdx] = useState(0);

  useEffect(() => {
    if (!isOpen) return;
    setStepIdx(0);
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose(true);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [isOpen, onClose]);

  if (!isOpen) return null;

  const current = STEPS[stepIdx];
  const Icon = current.icon;
  const titleText = t(current.titleKey, current.defaultTitle);
  const descText = t(current.descKey, current.defaultDesc);

  return (
    <div
      className="fixed inset-0 z-50 bg-[#172F4D]/60 backdrop-blur-sm flex items-center justify-center p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="onboarding-modal-title"
    >
      <div className="w-full max-w-lg rounded-2xl bg-white border border-[#DCE7F0] shadow-2xl overflow-hidden animate-fadeIn">
        {/* Header */}
        <div className="px-5 py-4 bg-[#172F4D] text-white flex items-start justify-between gap-3">
          <div>
            <Badge className="bg-white/15 text-white border-white/25 text-[10px] mb-1.5">
              <Sparkles className="w-3 h-3 mr-1" />
              {t("onboarding.badge", "Quick Start Guide")}
            </Badge>
            <h2 id="onboarding-modal-title" className="text-lg font-extrabold tracking-tight">
              {t("onboarding.title", "Welcome to GoldenHour")}
            </h2>
            <p className="text-xs text-slate-200 mt-0.5">
              {t("onboarding.subtitle", "Act fast in the first 2 hours to maximize fund recovery.")}
            </p>
          </div>
          <button
            type="button"
            onClick={() => onClose(true)}
            aria-label={t("common.close", "Close")}
            className="p-2 rounded-xl text-white/80 hover:text-white hover:bg-white/10 min-h-[38px] min-w-[38px] flex items-center justify-center"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Step Indicators */}
        <div className="px-5 pt-4 flex items-center justify-between gap-2">
          <span className="text-[11px] font-mono font-bold text-[#4E6278]">
            {t("onboarding.step_of", "Step {current} of {total}")
              .replace("{current}", String(stepIdx + 1))
              .replace("{total}", String(STEPS.length))}
          </span>
          <div className="flex items-center gap-1.5">
            {STEPS.map((s, idx) => (
              <button
                key={s.key}
                type="button"
                onClick={() => setStepIdx(idx)}
                aria-label={`Step ${idx + 1}`}
                className={`h-2 rounded-full transition-all ${
                  idx === stepIdx ? "w-6 bg-[#172F4D]" : "w-2 bg-[#DCE7F0] hover:bg-[#477DA8]"
                }`}
              />
            ))}
          </div>
        </div>

        {/* Step Body */}
        <div className="p-5 space-y-4">
          <div className="p-4 rounded-2xl bg-[#F1F6FB] border border-[#DCE7F0] space-y-3">
            <div className="flex items-start gap-3">
              <div className="w-11 h-11 rounded-xl bg-[#172F4D] text-white flex items-center justify-center shrink-0">
                <Icon className="w-5 h-5" aria-hidden="true" />
              </div>
              <div className="min-w-0">
                <h3 className="text-base font-bold text-[#172F4D]">{titleText}</h3>
                <p className="text-xs sm:text-sm text-[#354B63] leading-relaxed mt-1">{descText}</p>
              </div>
            </div>

            <VoiceReader text={`${titleText}. ${descText}`} compact />
          </div>
        </div>

        {/* Footer Controls */}
        <div className="px-5 pb-5 flex flex-wrap items-center justify-between gap-2">
          <button
            type="button"
            onClick={() => onClose(true)}
            className="text-xs font-semibold text-[#4E6278] hover:text-[#172F4D] px-2 py-2 min-h-[38px]"
          >
            {t("onboarding.skip", "Skip Tour")}
          </button>

          <div className="flex items-center gap-2">
            {stepIdx > 0 && (
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => setStepIdx((i) => Math.max(0, i - 1))}
                className="border-[#DCE7F0] text-[#172F4D] min-h-[38px]"
              >
                <ChevronLeft className="w-4 h-4 mr-1" />
                {t("onboarding.prev", "Previous")}
              </Button>
            )}

            {stepIdx < STEPS.length - 1 ? (
              <Button
                type="button"
                variant="primary"
                size="sm"
                onClick={() => setStepIdx((i) => Math.min(STEPS.length - 1, i + 1))}
                className="bg-[#172F4D] hover:bg-[#1D3B60] text-white font-bold min-h-[38px]"
              >
                {t("onboarding.next", "Next Step")}
                <ChevronRight className="w-4 h-4 ml-1" />
              </Button>
            ) : (
              <Link href={current.href} onClick={() => onClose(true)}>
                <Button
                  type="button"
                  variant="primary"
                  size="sm"
                  className="bg-[#172F4D] hover:bg-[#1D3B60] text-white font-bold min-h-[38px]"
                >
                  {t("onboarding.finish", "Get Started")}
                </Button>
              </Link>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
