"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { Language } from "@/types";
import { useSeniorMode } from "@/context/senior-mode-context";

export type SpeechStatus = "idle" | "speaking" | "paused";

const LANG_TO_BCP47: Record<Language, string> = {
  en: "en-IN",
  te: "te-IN",
  hi: "hi-IN",
};

export function useSpeech(language: Language) {
  const { seniorMode } = useSeniorMode();
  const [status, setStatus] = useState<SpeechStatus>("idle");
  const [isSupported, setIsSupported] = useState<boolean>(false);
  const [voices, setVoices] = useState<SpeechSynthesisVoice[]>([]);
  const [notice, setNotice] = useState<string | null>(null);
  const activeUtteranceRef = useRef<SpeechSynthesisUtterance | null>(null);

  useEffect(() => {
    if (typeof window === "undefined" || !("speechSynthesis" in window)) {
      setIsSupported(false);
      return;
    }

    setIsSupported(true);
    const loadVoices = () => {
      try {
        const list = window.speechSynthesis.getVoices() || [];
        setVoices(list);
      } catch {
        setVoices([]);
      }
    };

    loadVoices();
    window.speechSynthesis.addEventListener?.("voiceschanged", loadVoices);
    return () => {
      window.speechSynthesis.removeEventListener?.("voiceschanged", loadVoices);
      try {
        window.speechSynthesis.cancel();
      } catch {}
    };
  }, []);

  // Stop speech gracefully when selected language changes
  useEffect(() => {
    if (typeof window !== "undefined" && "speechSynthesis" in window) {
      try {
        window.speechSynthesis.cancel();
      } catch {}
    }
    setStatus("idle");
    setNotice(null);
  }, [language]);

  const pickVoice = useCallback(
    (targetLang: Language): SpeechSynthesisVoice | null => {
      if (!voices.length) return null;
      const bcp = LANG_TO_BCP47[targetLang].toLowerCase();
      const short = targetLang.toLowerCase();
      return (
        voices.find((v) => v.lang.toLowerCase() === bcp) ||
        voices.find((v) => v.lang.toLowerCase().startsWith(`${short}-`)) ||
        voices.find((v) => v.lang.toLowerCase() === short) ||
        null
      );
    },
    [voices]
  );

  const play = useCallback(
    (text: string) => {
      const clean = (text || "").trim();
      if (!clean) return;
      if (typeof window === "undefined" || !("speechSynthesis" in window)) {
        setNotice("Speech synthesis is not supported on this browser.");
        return;
      }

      try {
        window.speechSynthesis.cancel();
        const utterance = new SpeechSynthesisUtterance(clean);
        utterance.lang = LANG_TO_BCP47[language] || "en-IN";
        utterance.rate = seniorMode ? 0.88 : 1.0;

        const matchedVoice = pickVoice(language);
        if (matchedVoice) {
          utterance.voice = matchedVoice;
          setNotice(null);
        } else if (voices.length > 0 && language !== "en") {
          setNotice("Native voice pack not installed on this device; using system speech fallback.");
        } else {
          setNotice(null);
        }

        utterance.onstart = () => setStatus("speaking");
        utterance.onpause = () => setStatus("paused");
        utterance.onresume = () => setStatus("speaking");
        utterance.onend = () => {
          setStatus("idle");
          activeUtteranceRef.current = null;
        };
        utterance.onerror = () => {
          setStatus("idle");
          activeUtteranceRef.current = null;
          setNotice("Unable to play audio on this device/browser.");
        };

        activeUtteranceRef.current = utterance;
        setStatus("speaking");
        window.speechSynthesis.speak(utterance);
      } catch {
        setStatus("idle");
        setNotice("Voice output is unavailable on this device.");
      }
    },
    [language, pickVoice, seniorMode, voices.length]
  );

  const pause = useCallback(() => {
    if (typeof window === "undefined" || !("speechSynthesis" in window)) return;
    try {
      if (window.speechSynthesis.speaking && !window.speechSynthesis.paused) {
        window.speechSynthesis.pause();
        setStatus("paused");
      }
    } catch {}
  }, []);

  const resume = useCallback(() => {
    if (typeof window === "undefined" || !("speechSynthesis" in window)) return;
    try {
      if (window.speechSynthesis.paused) {
        window.speechSynthesis.resume();
        setStatus("speaking");
      }
    } catch {}
  }, []);

  const stop = useCallback(() => {
    if (typeof window === "undefined" || !("speechSynthesis" in window)) return;
    try {
      window.speechSynthesis.cancel();
    } catch {}
    activeUtteranceRef.current = null;
    setStatus("idle");
  }, []);

  const hasExactVoice = Boolean(pickVoice(language));

  return {
    status,
    isSupported,
    hasExactVoice,
    notice,
    play,
    pause,
    resume,
    stop,
  };
}
