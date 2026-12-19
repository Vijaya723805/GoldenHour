"use client";

import React, { useEffect } from "react";
import { useRouter } from "next/navigation";
import { Shield } from "lucide-react";
import { useAuth, getRoleHomeRoute } from "@/context/auth-context";

export default function HelperLayout({ children }: { children: React.ReactNode }) {
  const { user, isAuthenticated, isLoading } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (!isLoading && !isAuthenticated) {
      router.replace("/login");
    } else if (!isLoading && isAuthenticated && user) {
      if (user.role !== "HELPER" || user.helper_status !== "APPROVED") {
        router.replace(user.role === "HELPER" ? "/login" : getRoleHomeRoute(user.role));
      }
    }
  }, [isLoading, isAuthenticated, user, router]);

  if (isLoading || !isAuthenticated || !user || user.role !== "HELPER" || user.helper_status !== "APPROVED") {
    return (
      <div className="min-h-screen bg-[#F1F6FB] flex flex-col items-center justify-center space-y-4">
        <div className="w-12 h-12 rounded-2xl bg-[#172F4D] flex items-center justify-center shadow-sm animate-pulse">
          <Shield className="w-7 h-7 text-white" />
        </div>
        <p className="text-sm font-mono text-[#71849A]">Verifying approved Helper session...</p>
      </div>
    );
  }

  return <div className="min-h-screen bg-[#F1F6FB]">{children}</div>;
}
