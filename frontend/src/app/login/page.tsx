"use client";

import React, { useState, useEffect } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Shield, Lock, Mail, ArrowRight, AlertCircle, PhoneCall, User, HeartHandshake, ShieldCheck } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { LanguageSelector } from "@/components/ui/language-selector";
import { useAuth, getRoleHomeRoute } from "@/context/auth-context";
import { useLanguage } from "@/context/language-context";
import { UserRole } from "@/types";

const ROLE_OPTIONS: Array<{
  role: UserRole;
  labelKey: string;
  defaultLabel: string;
  subKey: string;
  defaultSub: string;
  icon: React.ComponentType<{ className?: string }>;
}> = [
  {
    role: "VICTIM",
    labelKey: "auth.role_victim",
    defaultLabel: "Victim",
    subKey: "auth.role_victim_sub",
    defaultSub: "Report & track fraud",
    icon: User,
  },
  {
    role: "HELPER",
    labelKey: "auth.role_helper",
    defaultLabel: "Helper",
    subKey: "auth.role_helper_sub",
    defaultSub: "Approved responder",
    icon: HeartHandshake,
  },
  {
    role: "ADMIN",
    labelKey: "auth.role_admin",
    defaultLabel: "Admin",
    subKey: "auth.role_admin_sub",
    defaultSub: "Command & R3 analytics",
    icon: ShieldCheck,
  },
];

export default function LoginPage() {
  const router = useRouter();
  const { user, login, forgotPassword, isAuthenticated } = useAuth();
  const { t } = useLanguage();

  const [selectedRole, setSelectedRole] = useState<UserRole>("VICTIM");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [infoMsg, setInfoMsg] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [showForgotMode, setShowForgotMode] = useState(false);

  useEffect(() => {
    if (isAuthenticated && user) {
      router.replace(getRoleHomeRoute(user.role));
    }
  }, [isAuthenticated, user, router]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);
    setInfoMsg(null);
    setIsSubmitting(true);

    try {
      if (showForgotMode) {
        const res = await forgotPassword(email);
        if (res.success) {
          setInfoMsg("Password reset instructions sent! Check your email inbox.");
          setShowForgotMode(false);
        } else {
          setErrorMsg(res.error || "Could not send password reset email.");
        }
        return;
      }

      const res = await login(email, password, selectedRole);
      if (res.success && res.user) {
        router.replace(getRoleHomeRoute(res.user.role));
      } else {
        setErrorMsg(res.error || "Invalid email or password.");
        if (res.code === "RECOVERY_REQUIRED" && res.error?.toLowerCase().includes("forgot password")) {
          setShowForgotMode(true);
        }
      }
    } catch (err: any) {
      setErrorMsg(err.message || "Failed to sign in.");
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <main className="min-h-screen bg-[#F1F6FB] flex flex-col justify-center py-8 sm:py-12 px-2 sm:px-6 lg:px-8 relative overflow-hidden">
      {/* Background Soft Accent Elements */}
      <div className="absolute top-1/4 left-1/2 -translate-x-1/2 w-96 h-96 bg-[#E1F1FB] rounded-full blur-3xl pointer-events-none opacity-70" />
      <div className="absolute bottom-10 right-10 w-80 h-80 bg-[#E5F0F8] rounded-full blur-3xl pointer-events-none" />

      {/* Top Language Bar */}
      <div className="sm:mx-auto sm:w-full sm:max-w-md px-4 mb-3 flex justify-end relative z-10">
        <LanguageSelector />
      </div>

      {/* Top Brand Header */}
      <div className="sm:mx-auto sm:w-full sm:max-w-md text-center space-y-2 mb-6 relative z-10">
        <Link href="/" className="inline-flex items-center gap-3 group">
          <div className="w-12 h-12 rounded-2xl bg-[#172F4D] flex items-center justify-center shadow-sm group-hover:bg-[#1D3B60] transition-colors">
            <Shield className="w-6 h-6 text-white" />
          </div>
          <span className="text-2xl font-bold tracking-tight text-[#172F4D]">
            Golden<span className="text-[#477DA8]">Hour</span>
          </span>
        </Link>
        <h1 className="text-xl font-bold text-[#172F4D]">
          {t("auth.login_title", "Sign In to GoldenHour")}
        </h1>
        <p className="text-xs text-[#71849A]">
          {t("auth.login_subtitle", "Access your rapid fraud reporting & cyber defense dashboard")}
        </p>
      </div>

      <div className="sm:mx-auto sm:w-full sm:max-w-md px-4 relative z-10">
        <Card className="border-[#DCE7F0] shadow-card bg-white">
          <CardContent className="p-6 sm:p-8 space-y-6">
            {/* Three-Role Portal Selector */}
            <div>
              <label className="block text-xs font-semibold text-[#172F4D] mb-2">
                {t("auth.select_role", "Select Account Role")}
              </label>
              <div className="grid grid-cols-3 gap-2">
                {ROLE_OPTIONS.map((opt) => {
                  const Icon = opt.icon;
                  const active = selectedRole === opt.role;
                  return (
                    <button
                      key={opt.role}
                      type="button"
                      onClick={() => {
                        setSelectedRole(opt.role);
                        setErrorMsg(null);
                      }}
                      className={`p-2.5 sm:p-3 rounded-xl border text-left transition-all flex flex-col gap-1 min-w-0 ${
                        active
                          ? "bg-[#172F4D] border-[#172F4D] text-white shadow-sm"
                          : "bg-[#F1F6FB] border-[#DCE7F0] text-[#172F4D] hover:border-[#477DA8]"
                      }`}
                    >
                      <Icon className={`w-4 h-4 ${active ? "text-[#93C5FD]" : "text-[#477DA8]"}`} />
                      <span className="text-xs font-bold leading-tight truncate">{t(opt.labelKey, opt.defaultLabel)}</span>
                      <span className={`text-[10px] leading-tight line-clamp-2 ${active ? "text-slate-200" : "text-[#4E6278]"}`}>
                        {t(opt.subKey, opt.defaultSub)}
                      </span>
                    </button>
                  );
                })}
              </div>
              {selectedRole === "HELPER" && (
                <p className="mt-2 text-[11px] text-[#477DA8] font-medium">
                  {t("auth.helper_pending_note", "Helper accounts require Admin approval before accessing the Helper Dashboard.")}
                </p>
              )}
              {selectedRole === "ADMIN" && (
                <p className="mt-2 text-[11px] text-[#71849A]">
                  Admin access is restricted to pre-authorised command accounts verified by the backend.
                </p>
              )}
            </div>

            {errorMsg && (
              <div className="p-3.5 rounded-xl bg-red-50 border border-red-200 text-red-900 text-xs flex items-center gap-2.5">
                <AlertCircle className="w-4 h-4 shrink-0 text-red-600" />
                <span className="font-medium">{errorMsg}</span>
              </div>
            )}

            {infoMsg && (
              <div className="p-3.5 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-900 text-xs font-medium">
                {infoMsg}
              </div>
            )}

            <form onSubmit={handleSubmit} className="space-y-4">
              <div>
                <label className="block text-xs font-semibold text-[#172F4D] mb-1.5">
                  {t("auth.email", "Email Address")}
                </label>
                <div className="relative">
                  <div className="absolute inset-y-0 left-0 pl-3 flex items-center pointer-events-none text-[#71849A]">
                    <Mail className="w-4 h-4" />
                  </div>
                  <input
                    type="email"
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="citizen@example.in"
                    className="w-full pl-9 pr-3 py-2.5 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] text-sm text-[#172F4D] placeholder-[#8CA0B3] focus:outline-none focus:border-[#172F4D] focus:bg-white transition-colors"
                  />
                </div>
              </div>

              {!showForgotMode && (
                <div>
                  <div className="flex items-center justify-between mb-1.5">
                    <label className="block text-xs font-semibold text-[#172F4D]">
                      {t("auth.password", "Password")}
                    </label>
                    <button
                      type="button"
                      onClick={() => {
                        setShowForgotMode(true);
                        setErrorMsg(null);
                      }}
                      className="text-[11px] font-semibold text-[#477DA8] hover:text-[#172F4D] hover:underline"
                    >
                      {t("auth.forgot_password", "Forgot password?")}
                    </button>
                  </div>
                  <div className="relative">
                    <div className="absolute inset-y-0 left-0 pl-3 flex items-center pointer-events-none text-[#71849A]">
                      <Lock className="w-4 h-4" />
                    </div>
                    <input
                      type="password"
                      required
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      placeholder="••••••••••••"
                      className="w-full pl-9 pr-3 py-2.5 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] text-sm text-[#172F4D] placeholder-[#8CA0B3] focus:outline-none focus:border-[#172F4D] focus:bg-white transition-colors"
                    />
                  </div>
                </div>
              )}

              <Button
                type="submit"
                variant="primary"
                size="md"
                isLoading={isSubmitting}
                className="w-full font-bold gap-2 text-white bg-[#172F4D] hover:bg-[#1D3B60] shadow-sm"
              >
                <span>{showForgotMode ? "Send Password Reset Link" : t("auth.sign_in", "Sign In")}</span>
                <ArrowRight className="w-4 h-4" />
              </Button>

              {showForgotMode && (
                <button
                  type="button"
                  onClick={() => setShowForgotMode(false)}
                  className="w-full text-center text-xs text-[#4E6278] hover:text-[#172F4D] font-semibold"
                >
                  {t("auth.back_to_signin", "Back to Sign In")}
                </button>
              )}
            </form>

            <div className="pt-2 text-center text-xs text-[#71849A]">
              {t("auth.dont_have_account", "Don't have an account?")}{" "}
              <Link href="/register" className="text-[#172F4D] hover:underline font-bold">
                {t("auth.sign_up", "Register here")}
              </Link>
            </div>
          </CardContent>
        </Card>

        {/* Emergency footer disclaimer */}
        <div className="mt-6 text-center text-xs text-[#4E6278]">
          <p className="flex items-center justify-center gap-1.5 text-red-700 font-semibold">
            <PhoneCall className="w-3.5 h-3.5 text-red-700" /> Dial 1930 for immediate cyber fraud emergency
          </p>
          <p className="mt-1 text-[11px] text-[#4E6278]">
            GoldenHour never asks for or stores UPI PINs, OTPs, or CVVs.
          </p>
        </div>
      </div>
    </main>
  );
}
