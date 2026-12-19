"use client";

import React, { useState } from "react";
import { ShieldCheck, User, Building2, Briefcase, Save } from "lucide-react";
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Language, UserProfile } from "@/types";
import { useAuth } from "@/context/auth-context";

interface HelperProfileSettingsProps {
  user: UserProfile | null;
  onNotify: (type: "success" | "error", text: string) => void;
  formatDateTime: (iso: string) => string;
}

export function HelperProfileSettings({
  user,
  onNotify,
  formatDateTime,
}: HelperProfileSettingsProps) {
  const { updateProfile } = useAuth();
  const [fullName, setFullName] = useState(user?.full_name || "");
  const [phoneNumber, setPhoneNumber] = useState(user?.phone_number || "");
  const [bankName, setBankName] = useState(user?.bank_name || "");
  const [preferredLanguage, setPreferredLanguage] = useState<Language>(user?.preferred_language || "en");
  const [emailNotifications, setEmailNotifications] = useState<boolean>(user?.email_notifications ?? true);
  const [smsNotifications, setSmsNotifications] = useState<boolean>(user?.sms_notifications ?? true);
  const [isSaving, setIsSaving] = useState(false);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsSaving(true);
    try {
      const res = await updateProfile({
        full_name: fullName,
        phone_number: phoneNumber,
        bank_name: bankName,
        preferred_language: preferredLanguage,
        email_notifications: emailNotifications,
        sms_notifications: smsNotifications,
      });
      if (res.success) {
        onNotify("success", "Helper profile and notification preferences updated.");
      } else {
        onNotify("error", res.error || "Failed to update profile.");
      }
    } finally {
      setIsSaving(false);
    }
  };

  return (
    <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
      <Card className="border-[#DCE7F0] bg-white shadow-card">
        <CardHeader>
          <CardTitle className="text-base font-bold text-[#172F4D] flex items-center gap-2">
            <ShieldCheck className="w-4 h-4 text-emerald-600" />
            Approved Helper Credentials
          </CardTitle>
          <CardDescription className="text-xs text-[#71849A]">
            Verified responder details and access scope enforced by RBAC &amp; Supabase RLS.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-3 text-xs">
          <div className="p-4 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] space-y-2">
            <div className="flex items-center justify-between gap-2">
              <span className="text-sm font-bold text-[#172F4D]">{user?.full_name}</span>
              <Badge variant="success" className="text-[10px]">
                {user?.helper_status}
              </Badge>
            </div>
            <p className="font-mono text-[#71849A]">{user?.email}</p>
            <div className="pt-2 space-y-1 text-[#172F4D]">
              <p className="flex items-center gap-1.5">
                <Building2 className="w-3.5 h-3.5 text-[#477DA8]" />
                <strong>Organization:</strong> {user?.helper_organization || "Independent Responder"}
              </p>
              <p className="flex items-center gap-1.5">
                <Briefcase className="w-3.5 h-3.5 text-[#477DA8]" />
                <strong>Specialization:</strong> {user?.helper_specialization || "UPI Fraud & 1930 Guidance"}
              </p>
              {user?.approved_at && (
                <p className="text-[11px] text-emerald-700 pt-1">
                  Approved on {formatDateTime(user.approved_at)}
                </p>
              )}
            </div>
            {user?.helper_bio && (
              <p className="text-[11px] text-[#71849A] bg-white p-2.5 rounded-lg border border-[#DCE7F0] mt-2">
                {user.helper_bio}
              </p>
            )}
          </div>
          <div className="p-3.5 rounded-xl bg-white border border-[#DCE7F0] text-[11px] text-[#71849A]">
            Access is restricted strictly to incoming <strong className="text-[#172F4D]">PENDING</strong> assistance requests and cases assigned to your account. Unrelated victim records are inaccessible.
          </div>
        </CardContent>
      </Card>

      <Card className="border-[#DCE7F0] bg-white shadow-card">
        <CardHeader>
          <CardTitle className="text-base font-bold text-[#172F4D] flex items-center gap-2">
            <User className="w-4 h-4 text-[#477DA8]" />
            Profile &amp; Notification Settings
          </CardTitle>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleSave} className="space-y-3 text-xs">
            <div>
              <label className="block font-semibold text-[#172F4D] mb-1">Full Name</label>
              <input
                type="text"
                required
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                className="w-full px-3 py-2 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] text-[#172F4D]"
              />
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label className="block font-semibold text-[#172F4D] mb-1">Phone Number</label>
                <input
                  type="text"
                  required
                  value={phoneNumber}
                  onChange={(e) => setPhoneNumber(e.target.value)}
                  className="w-full px-3 py-2 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] text-[#172F4D]"
                />
              </div>
              <div>
                <label className="block font-semibold text-[#172F4D] mb-1">Bank / Affiliation</label>
                <input
                  type="text"
                  required
                  value={bankName}
                  onChange={(e) => setBankName(e.target.value)}
                  className="w-full px-3 py-2 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] text-[#172F4D]"
                />
              </div>
            </div>
            <div>
              <label className="block font-semibold text-[#172F4D] mb-1">Preferred Language</label>
              <select
                value={preferredLanguage}
                onChange={(e) => setPreferredLanguage(e.target.value as Language)}
                className="w-full px-3 py-2 rounded-xl bg-[#F1F6FB] border border-[#DCE7F0] text-[#172F4D]"
              >
                <option value="en">English (en)</option>
                <option value="te">Telugu (te)</option>
                <option value="hi">Hindi (hi)</option>
              </select>
            </div>
            <div className="flex flex-wrap gap-4 pt-1">
              <label className="inline-flex items-center gap-2 text-[#172F4D] cursor-pointer">
                <input
                  type="checkbox"
                  checked={emailNotifications}
                  onChange={(e) => setEmailNotifications(e.target.checked)}
                />
                <span>Email Alerts</span>
              </label>
              <label className="inline-flex items-center gap-2 text-[#172F4D] cursor-pointer">
                <input
                  type="checkbox"
                  checked={smsNotifications}
                  onChange={(e) => setSmsNotifications(e.target.checked)}
                />
                <span>SMS Alerts</span>
              </label>
            </div>
            <Button
              type="submit"
              variant="primary"
              size="sm"
              isLoading={isSaving}
              className="bg-[#172F4D] hover:bg-[#1D3B60] text-white font-bold"
            >
              <Save className="w-3.5 h-3.5 mr-1.5" />
              Save Settings
            </Button>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}
