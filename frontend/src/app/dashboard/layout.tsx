"use client";

import React, { useState, useEffect } from "react";
import { useRouter } from "next/navigation";
import { useAuth, getRoleHomeRoute } from "@/context/auth-context";
import { Sidebar } from "@/components/dashboard/sidebar";
import { DashboardNavbar } from "@/components/dashboard/navbar";
import { Shield } from "lucide-react";

export default function DashboardLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const { user, isAuthenticated, isLoading } = useAuth();
  const router = useRouter();
  const [sidebarOpen, setSidebarOpen] = useState(false);

  useEffect(() => {
    if (!isLoading && !isAuthenticated) {
      router.replace("/login");
    } else if (!isLoading && isAuthenticated && user && user.role !== "VICTIM") {
      router.replace(getRoleHomeRoute(user.role));
    }
  }, [isLoading, isAuthenticated, user, router]);

  if (isLoading) {
    return (
      <div className="min-h-screen bg-[#F1F6FB] flex flex-col items-center justify-center space-y-4">
        <div className="w-12 h-12 rounded-2xl bg-[#172F4D] flex items-center justify-center shadow-sm animate-pulse">
          <Shield className="w-7 h-7 text-white" />
        </div>
        <p className="text-sm font-mono text-[#71849A]">
          Securing session & loading cyber defense dashboard...
        </p>
      </div>
    );
  }

  if (!isAuthenticated || (user && user.role !== "VICTIM")) {
    return null;
  }

  return (
    <div className="min-h-screen bg-[#F1F6FB] flex">
      {/* Sidebar Navigation */}
      <Sidebar isOpen={sidebarOpen} onClose={() => setSidebarOpen(false)} />

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col min-w-0 lg:ml-72 bg-[#F1F6FB]">
        <DashboardNavbar onMenuToggle={() => setSidebarOpen(!sidebarOpen)} />
        <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-7xl w-full mx-auto space-y-6">
          {children}
        </main>
      </div>
    </div>
  );
}
