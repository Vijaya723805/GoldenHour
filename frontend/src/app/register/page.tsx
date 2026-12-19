"use client";

import React, { useState, useEffect } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Shield, Lock, Mail, User, Phone, Building, Globe, ArrowRight, AlertCircle, PhoneCall, HeartHandshake, CheckCircle2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { LanguageSelector } from "@/components/ui/language-selector";
import { useAuth, getRoleHomeRoute } from "@/context/auth-context";
import { useLanguage } from "@/context/language-context";
import { Language } from "@/types";

export default function RegisterPage() {
  const router = useRouter();
  const { user, register, isAuthenticated } = useAuth();
  const { language, setLanguage, t } = useLanguage();

  const [accountRole, setAccountRole] = useState<"VICTIM" | "HELPER">("VICTIM");
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [phoneNumber, setPhoneNumber] = useState("");
  const [bankName, setBankName] = useState("State Bank of India (SBI)");
  const [selectedLanguage, setSelectedLanguage] = useState<Language>(language);
  const [helperOrg, setHelperOrg] = useState("");
  const [helperSpec, setHelperSpec] = useState("");
  const [helperBio, setHelperBio] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);
  const [errorCode, setErrorCode] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  useEffect(() => {
    setSelectedLanguage(language);
  }, [language]);

  useEffect(() => {
    if (isAuthenticated && user) {
      router.replace(getRoleHomeRoute(user.role));
    }
  }, [isAuthenticated, user, router]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);
    setSuccessMsg(null);
    setErrorCode(null);

    if (password !== confirmPassword) {
      setErrorMsg("Passwords do not match.");
      return;
    }

    if (password.length < 8) {
      setErrorMsg("Password must be at least 8 characters.");
      return;
    }

    setIsSubmitting(true);
    try {
      const res = await register({
        email,
        password,
        full_name: fullName,
        phone_number: phoneNumber,
        bank_name: bankName,
        preferred_language: selectedLanguage,
        role: accountRole,
        helper_organization: accountRole === "HELPER" ? helperOrg : undefined,
        helper_specialization: accountRole === "HELPER" ? helperSpec : undefined,
        helper_bio: accountRole === "HELPER" ? helperBio : undefined,
      });

      if (res.success) {
        setLanguage(selectedLanguage);
        if (res.pendingApproval) {
          setSuccessMsg(
            res.message ||
              "Helper account registered! An Admin must approve your account before you can access the Helper Dashboard."
          );
        } else {
          router.replace("/dashboard");
        }
      } else {
        setErrorMsg(res.error || "Failed to create account.");
        setErrorCode(res.code || null);
      }
    } catch (err: any) {
      setErrorMsg(err.message || "An unexpected error occurred.");
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <main className="min-h-screen bg-[#F1F6FB] flex flex-col justify-center py-8 sm:py-12 px-2 sm:px-6 lg:px-8 relative overflow-hidden">
      <div className="absolute top-1/4 left-1/2 -translate-x-1/2 w-96 h-96 bg-[#E1F1FB] rounded-full blur-3xl pointer-events-none opacity-70" />
      <div className="absolute bottom-10 left-10 w-80 h-80 bg-[#E5F0F8] rounded-full blur-3xl pointer-events-none" />

      <div className="sm:mx-auto sm:w-full sm:max-w-lg px-4 mb-3 flex justify-end relative z-10">
        <LanguageSelector />
      </div>

      {/* Brand header */}
      <div className="sm:mx-auto sm:w-full sm:max-w-lg text-center space-y-2 mb-6 relative z-10">
        <Link href="/" className="inline-flex items-center gap-3 group">
          <div className="w-12 h-12 rounded-2xl bg-[#172F4D] flex items-center justify-center shadow-sm group-hover:bg-[#1D3B60] transition-colors">
            <Shield className="w-6 h-6 text-white" />
          </div>
          <span className="text-2xl font-bold tracking-tight text-[#172F4D]">
            Golden<span className="text-[#477DA8]">Hour</span>
          </span>
        </Link>
        <h1 className="text-xl font-bold text-[#172F4D]">
          {t("auth.register_title", "Create Citizen Account")}
        </h1>
        <p className="text-xs text-[#71849A]">
          {t("auth.register_subtitle", "Join India's AI-Powered UPI Fraud Defense Network")}
        </p>
      </div>

      <div className="sm:mx-auto sm:w-full sm:max-w-lg px-4 relative z-10">
        <Card className="border-[#DCE7F0] shadow-card bg-white">
          <CardContent className="p-6 sm:p-8 space-y-5">
            {/* Role Toggle (Victim vs Helper - Admin self-registration disallowed) */}
            <div>
              <label className="block text-xs font-semibold text-[#172F4D] mb-2">
                Register As
              </label>
              <div className="grid grid-cols-2 gap-2.5">
                <button
                  type="button"
                  onClick={() => setAccountRole("VICTIM")}
                  className={`p-3 rounded-xl border text-left transition-all flex items-center gap-2.5 ${
                    accountRole === "VICTIM"
                      ? "bg-[#172F4D] border-[#172F4D] text-white shadow-sm"
                      : "bg-[#F1F6FB] border-[#DCE7F0] text-[#172F4D] hover:border-[#477DA8]"
                  }`}
                >
                  <User className={`w-4 h-4 shrink-0 ${accountRole === "VICTIM" ? "text-[#93C5FD]" : "text-[#477DA8]"}`} />
                  <div>
                    <div className="text-xs font-bold">Victim / Citizen</div>
                    <div className={`text-[10px] ${accountRole === "VICTIM" ? "text-slate-200" : "text-[#71849A]"}`}>
                      Report & recover fraud
                    </div>
                  </div>
                </button>
                <button
                  type="button"
                  onClick={() => setAccountRole("HELPER")}
                  className={`p-3 rounded-xl border text-left transition-all flex items-center gap-2.5 ${
                    accountRole === "HELPER"
                      ? "bg-[#172F4D] border-[#172F4D] text-white shadow-sm"
                      : "bg-[#F1F6FB] border-[#DCE7F0] text-[#172F4D] hover:border-[#477DA8]"
                  }`}
                >
                  <HeartHandshake className={`w-4 h-4 shrink-0 ${accountRole === "HELPER" ? "text-[#93C5FD]" : "text-[#477DA8]"}`} />
                  <div>
                    <div className="text-xs font-bold">Helper / Responder</div>
                    <div className={`text-[10px] ${accountRole === "HELPER" ? "text-slate-200" : "text-[#71849A]"}`}>
                      Requires Admin approval
                    </div>
                  </div>
                </button>
              </div>
            </div>

            {successMsg && (
              <div className="p-4 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-900 text-xs space-y-2">
                <div className="flex items-center gap-2 font-bold">
                  <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
                  <span>{successMsg}</span>
                </div>
                <Link href="/login" className="inline-block font-bold text-[#172F4D] underline pl-6">
                  Go to Sign In
                </Link>
              </div>
            )}

            {errorMsg && (
              <div className="p-3.5 rounded-xl bg-red-50 border border-red-200 text-red-900 text-xs space-y-2">
                <div className="flex items-center gap-2.5">
                  <AlertCircle className="w-4 h-4 shrink-0 text-red-600" />
                  <span className="font-medium">{errorMsg}</span>
                </div>
                {errorCode === "EMAIL_EXISTS" && (
                  <div className="flex flex-wrap items-center gap-3 pl-6">
                    <Link href="/login" className="font-bold text-[#172F4D] underline">
                      Sign in here
                    </Link>
                    <Link href="/login" className="font-semibold text-[#477DA8] underline">
                      Forgot password?
                    </Link>
                  </div>
                )}
              </div>
            )}

            <form onSubmit={handleSubmit} className="space-y-4">
              {/* Full Name */}
              <div>
                <label className="block text-xs font-semibold text-[#172F4D] mb-1.5">
                  {t("auth.full_name", "Full Legal Name")}
                </label>
                <div className="relative">
                  <div className="absolute inset-y-0 left-0 pl-3 flex items-center pointer-events-none text-[#71849A]">
                    <User className="w-4 h-4" />
                  </div>
                  <input
                    type="text"
                    required
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    placeholder="e.g. Ramesh Kumar"
                    className="w-full pl-9 pr-3 py-2.5 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] text-sm text-[#172F4D] placeholder-[#8CA0B3] focus:outline-none focus:border-[#172F4D] focus:bg-white transition-colors"
                  />
                </div>
              </div>

              {/* Email & Phone */}
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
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
                      placeholder="citizen@example.com"
                      className="w-full pl-9 pr-3 py-2.5 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] text-sm text-[#172F4D] placeholder-[#8CA0B3] focus:outline-none focus:border-[#172F4D] focus:bg-white transition-colors"
                    />
                  </div>
                </div>

                <div>
                  <label className="block text-xs font-semibold text-[#172F4D] mb-1.5">
                    {t("auth.phone", "Mobile Number")}
                  </label>
                  <div className="relative">
                    <div className="absolute inset-y-0 left-0 pl-3 flex items-center pointer-events-none text-[#71849A]">
                      <Phone className="w-4 h-4" />
                    </div>
                    <input
                      type="tel"
                      required
                      value={phoneNumber}
                      onChange={(e) => setPhoneNumber(e.target.value)}
                      placeholder="+919876543210"
                      className="w-full pl-9 pr-3 py-2.5 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] text-sm text-[#172F4D] placeholder-[#8CA0B3] focus:outline-none focus:border-[#172F4D] focus:bg-white transition-colors font-mono"
                    />
                  </div>
                </div>
              </div>

              {/* Bank & Language */}
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label htmlFor="register-bank-select" className="block text-xs font-semibold text-[#172F4D] mb-1.5">
                    {t("auth.bank", "Primary Bank")}
                  </label>
                  <div className="relative">
                    <div className="absolute inset-y-0 left-0 pl-3 flex items-center pointer-events-none text-[#71849A]">
                      <Building className="w-4 h-4" />
                    </div>
                    <select
                      id="register-bank-select"
                      aria-label={t("auth.bank", "Primary Bank")}
                      value={bankName}
                      onChange={(e) => setBankName(e.target.value)}
                      className="w-full pl-9 pr-3 py-2.5 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] text-sm text-[#172F4D] focus:outline-none focus:border-[#172F4D] focus:bg-white transition-colors"
                    >
                      <option value="State Bank of India (SBI)">State Bank of India (SBI)</option>
                      <option value="HDFC Bank">HDFC Bank</option>
                      <option value="ICICI Bank">ICICI Bank</option>
                      <option value="Axis Bank">Axis Bank</option>
                      <option value="Punjab National Bank (PNB)">Punjab National Bank (PNB)</option>
                      <option value="Bank of Baroda">Bank of Baroda</option>
                      <option value="Kotak Mahindra Bank">Kotak Mahindra Bank</option>
                      <option value="Other">Other Bank</option>
                    </select>
                  </div>
                </div>

                <div>
                  <label htmlFor="register-lang-select" className="block text-xs font-semibold text-[#172F4D] mb-1.5">
                    {t("auth.language", "Preferred Language")}
                  </label>
                  <div className="relative">
                    <div className="absolute inset-y-0 left-0 pl-3 flex items-center pointer-events-none text-[#71849A]">
                      <Globe className="w-4 h-4" />
                    </div>
                    <select
                      id="register-lang-select"
                      aria-label={t("auth.language", "Preferred Language")}
                      value={selectedLanguage}
                      onChange={(e) => setSelectedLanguage(e.target.value as Language)}
                      className="w-full pl-9 pr-3 py-2.5 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] text-sm text-[#172F4D] focus:outline-none focus:border-[#172F4D] focus:bg-white transition-colors"
                    >
                      <option value="en">English</option>
                      <option value="te">తెలుగు (Telugu)</option>
                      <option value="hi">हिन्दी (Hindi)</option>
                    </select>
                  </div>
                </div>
              </div>

              {accountRole === "HELPER" && (
                <div className="p-4 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] space-y-3">
                  <p className="text-xs font-bold text-[#172F4D]">Helper Verification Details</p>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                    <div>
                      <label className="block text-[11px] font-semibold text-[#172F4D] mb-1">
                        Organization / NGO / Cell
                      </label>
                      <input
                        type="text"
                        required
                        value={helperOrg}
                        onChange={(e) => setHelperOrg(e.target.value)}
                        placeholder="e.g. CyberSahayak Aid"
                        className="w-full px-3 py-2 rounded-lg bg-white border border-[#DCE7F0] text-xs text-[#172F4D] focus:outline-none focus:border-[#172F4D]"
                      />
                    </div>
                    <div>
                      <label className="block text-[11px] font-semibold text-[#172F4D] mb-1">
                        Specialization
                      </label>
                      <input
                        type="text"
                        required
                        value={helperSpec}
                        onChange={(e) => setHelperSpec(e.target.value)}
                        placeholder="e.g. UPI Lien & 1930 Escalation"
                        className="w-full px-3 py-2 rounded-lg bg-white border border-[#DCE7F0] text-xs text-[#172F4D] focus:outline-none focus:border-[#172F4D]"
                      />
                    </div>
                  </div>
                  <div>
                    <label className="block text-[11px] font-semibold text-[#172F4D] mb-1">
                      Brief Bio / Experience
                    </label>
                    <textarea
                      rows={2}
                      value={helperBio}
                      onChange={(e) => setHelperBio(e.target.value)}
                      placeholder="Describe how you assist fraud victims..."
                      className="w-full px-3 py-2 rounded-lg bg-white border border-[#DCE7F0] text-xs text-[#172F4D] focus:outline-none focus:border-[#172F4D]"
                    />
                  </div>
                </div>
              )}

              {/* Password & Confirm */}
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-semibold text-[#172F4D] mb-1.5">
                    {t("auth.password", "Password")}
                  </label>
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

                <div>
                  <label className="block text-xs font-semibold text-[#172F4D] mb-1.5">
                    {t("auth.confirm_password", "Confirm Password")}
                  </label>
                  <div className="relative">
                    <div className="absolute inset-y-0 left-0 pl-3 flex items-center pointer-events-none text-[#71849A]">
                      <Lock className="w-4 h-4" />
                    </div>
                    <input
                      type="password"
                      required
                      value={confirmPassword}
                      onChange={(e) => setConfirmPassword(e.target.value)}
                      placeholder="••••••••••••"
                      className="w-full pl-9 pr-3 py-2.5 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] text-sm text-[#172F4D] placeholder-[#8CA0B3] focus:outline-none focus:border-[#172F4D] focus:bg-white transition-colors"
                    />
                  </div>
                </div>
              </div>

              <Button
                type="submit"
                variant="primary"
                size="md"
                isLoading={isSubmitting}
                className="w-full font-bold gap-2 text-white bg-[#172F4D] hover:bg-[#1D3B60] shadow-sm"
              >
                <span>{t("auth.register_btn", "Create Account")}</span>
                <ArrowRight className="w-4 h-4" />
              </Button>
            </form>

            <div className="pt-2 text-center text-xs text-[#71849A]">
              {t("auth.already_have_account", "Already registered?")}{" "}
              <Link href="/login" className="text-[#172F4D] hover:underline font-bold">
                {t("auth.sign_in_link", "Sign in here")}
              </Link>
            </div>
          </CardContent>
        </Card>

        {/* Emergency disclaimer */}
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
