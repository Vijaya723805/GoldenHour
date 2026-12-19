"use client";

import React, { useEffect } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Shield, HeartHandshake, LogOut } from "lucide-react";
import { useAuth, getRoleHomeRoute } from "@/context/auth-context";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";

export default function HelperLayout({ children }: { children: React.ReactNode }) {
  const { user, isAuthenticated, isLoading, logout } = useAuth();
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

  return (
    <div className="min-h-screen bg-[#F1F6FB] flex flex-col">
      <header className="h-16 bg-white border-b border-[#DCE7F0] px-4 sm:px-8 flex items-center justify-between sticky top-0 z-30 shadow-sm">
        <div className="flex items-center gap-3">
          <Link href="/helper" className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-xl bg-[#172F4D] flex items-center justify-center">
              <HeartHandshake className="w-5 h-5 text-white" />
            </div>
            <div>
              <span className="text-base font-bold text-[#172F4D] tracking-tight">
                Golden<span className="text-[#477DA8]">Hour</span> Helper
              </span>
              <span className="block text-[10px] font-mono text-[#71849A]">
                Certified Responder Workspace
              </span>
            </div>
          </Link>
          <Badge variant="success" className="hidden sm:inline-flex text-[10px]">
            APPROVED HELPER
          </Badge>
        </div>

        <div className="flex items-center gap-3">
          <div className="text-right hidden sm:block">
            <p className="text-xs font-bold text-[#172F4D]">{user.full_name}</p>
            <p className="text-[10px] text-[#71849A]">
              {user.helper_organization || "Verified Responder"}
            </p>
          </div>
          <Button
            variant="outline"
            size="sm"
            onClick={async () => {
              await logout();
              router.replace("/login");
            }}
            className="text-xs border-[#DCE7F0] text-[#172F4D] hover:bg-red-50 hover:text-red-700"
          >
            <LogOut className="w-3.5 h-3.5 mr-1.5" />
            Sign Out
          </Button>
        </div>
      </header>

      <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-7xl w-full mx-auto space-y-6">
        {children}
      </main>
    </div>
  );
}
