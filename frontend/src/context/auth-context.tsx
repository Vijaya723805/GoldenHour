"use client";

import React, { createContext, useContext, useState, useEffect } from "react";
import { UserProfile, Language, UserRole } from "@/types";
import { supabase, isSupabaseConfigured } from "@/lib/supabase-client";

export function getRoleHomeRoute(role?: UserRole | string | null): string {
  switch (role) {
    case "ADMIN":
      return "/admin";
    case "HELPER":
      return "/helper";
    default:
      return "/dashboard";
  }
}

interface AuthResult {
  success: boolean;
  error?: string;
  code?: "EMAIL_EXISTS" | "RECOVERY_REQUIRED" | "AUTH_ERROR";
  user?: UserProfile;
  pendingApproval?: boolean;
  message?: string;
}

interface AuthContextType {
  user: UserProfile | null;
  token: string | null;
  isLoading: boolean;
  isAuthenticated: boolean;
  login: (email: string, password: string, selectedRole?: UserRole) => Promise<AuthResult>;
  register: (data: {
    email: string;
    password: string;
    full_name: string;
    phone_number: string;
    bank_name: string;
    preferred_language?: Language;
    role?: "VICTIM" | "HELPER";
    helper_organization?: string;
    helper_specialization?: string;
    helper_bio?: string;
  }) => Promise<AuthResult>;
  forgotPassword: (email: string) => Promise<AuthResult>;
  logout: () => Promise<void>;
  updateProfile: (updates: Partial<UserProfile>) => Promise<AuthResult>;
}

const AuthContext = createContext<AuthContextType>({
  user: null,
  token: null,
  isLoading: true,
  isAuthenticated: false,
  login: async () => ({ success: false }),
  register: async () => ({ success: false }),
  forgotPassword: async () => ({ success: false }),
  logout: async () => {},
  updateProfile: async () => ({ success: false }),
});

function getApiBaseUrl(): string {
  if (process.env.NODE_ENV !== "production" && typeof window !== "undefined") {
    const host = window.location.hostname || "127.0.0.1";
    return `http://${host}:8001/api/v1`;
  }
  if (process.env.NODE_ENV === "production") {
    const envUrl = process.env.NEXT_PUBLIC_API_URL;
    return envUrl && envUrl.startsWith("https://") ? envUrl : "https://goldenhour-egic.onrender.com/api/v1";
  }
  return process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8001/api/v1";
}

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<UserProfile | null>(null);
  const [token, setToken] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(true);

  // Restore and verify session on mount
  useEffect(() => {
    const initializeAuth = async () => {
      const apiBase = getApiBaseUrl();
      try {
        let candidateToken: string | null = null;

        if (isSupabaseConfigured && supabase) {
          const { data } = await supabase.auth.getSession();
          if (data.session?.access_token) {
            candidateToken = data.session.access_token;
          }
        }

        if (!candidateToken) {
          candidateToken = localStorage.getItem("goldenhour_token");
        }

        if (candidateToken) {
          const profileRes = await fetch(`${apiBase}/auth/me`, {
            headers: { Authorization: `Bearer ${candidateToken}` },
            cache: "no-store",
          });
          if (profileRes.ok) {
            const resJson = await profileRes.json();
            if (resJson.data) {
              setToken(candidateToken);
              setUser(resJson.data);
              localStorage.setItem("goldenhour_token", candidateToken);
              localStorage.setItem("goldenhour_user", JSON.stringify(resJson.data));
              return;
            }
          }
          // Token invalid or expired -> clear stale session
          localStorage.removeItem("goldenhour_token");
          localStorage.removeItem("goldenhour_user");
          setToken(null);
          setUser(null);
        }
      } catch (err) {
        console.error("Auth restore error:", err);
      } finally {
        setIsLoading(false);
      }
    };

    initializeAuth();
  }, []);

  const login = async (email: string, password: string, selectedRole?: UserRole): Promise<AuthResult> => {
    setIsLoading(true);
    const apiBase = getApiBaseUrl();
    try {
      const normalizedEmail = email.trim().toLowerCase();

      const res = await fetch(`${apiBase}/auth/login`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          email: normalizedEmail,
          password,
          ...(selectedRole ? { selected_role: selectedRole } : {}),
        }),
      });

      const resData = await res.json();
      if (!res.ok || !resData.success) {
        const detail = resData.detail || resData.error?.message || "Invalid email or password.";
        const code = res.status === 403 ? "RECOVERY_REQUIRED" : "AUTH_ERROR";
        return { success: false, error: detail, code };
      }

      const loggedUser: UserProfile = resData.data.user;
      const accessToken = resData.data.access_token;
      const refreshToken = resData.data.refresh_token;

      if (isSupabaseConfigured && supabase && accessToken && refreshToken) {
        try {
          await supabase.auth.setSession({
            access_token: accessToken,
            refresh_token: refreshToken,
          });
        } catch (e) {
          // Non-fatal: backend token is already valid
        }
      }

      setUser(loggedUser);
      setToken(accessToken);
      localStorage.setItem("goldenhour_token", accessToken);
      localStorage.setItem("goldenhour_user", JSON.stringify(loggedUser));

      // Preserve explicitly selected UI language; only adopt profile language when none is set
      if (typeof window !== "undefined" && !localStorage.getItem("goldenhour_lang")) {
        const pref = loggedUser.preferred_language;
        if (pref === "en" || pref === "te" || pref === "hi") {
          localStorage.setItem("goldenhour_lang", pref);
          document.documentElement.lang = pref;
          window.dispatchEvent(new CustomEvent("goldenhour_lang_change", { detail: pref }));
        }
      }

      return { success: true, user: loggedUser };
    } catch (err: any) {
      return { success: false, error: err.message || "Failed to sign in.", code: "AUTH_ERROR" };
    } finally {
      setIsLoading(false);
    }
  };

  const register = async (data: {
    email: string;
    password: string;
    full_name: string;
    phone_number: string;
    bank_name: string;
    preferred_language?: Language;
    role?: "VICTIM" | "HELPER";
    helper_organization?: string;
    helper_specialization?: string;
    helper_bio?: string;
  }): Promise<AuthResult> => {
    setIsLoading(true);
    const apiBase = getApiBaseUrl();
    try {
      const res = await fetch(`${apiBase}/auth/register`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          email: data.email.trim().toLowerCase(),
          password: data.password,
          full_name: data.full_name,
          phone_number: data.phone_number,
          bank_name: data.bank_name,
          preferred_language: data.preferred_language || "en",
          role: data.role || "VICTIM",
          helper_organization: data.helper_organization || undefined,
          helper_specialization: data.helper_specialization || undefined,
          helper_bio: data.helper_bio || undefined,
        }),
      });

      const resData = await res.json();
      if (!res.ok || !resData.success) {
        const detail = resData.detail || resData.error?.message || "Registration failed.";
        const code = res.status === 409 ? "EMAIL_EXISTS" : "AUTH_ERROR";
        return { success: false, error: detail, code };
      }

      if (data.role === "HELPER") {
        return {
          success: true,
          pendingApproval: true,
          message:
            resData.message ||
            "Helper account created! An Admin must approve your account before you can sign in.",
        };
      }

      // Auto login via Supabase Auth after successful Victim registration
      return await login(data.email, data.password, "VICTIM");
    } catch (err: any) {
      return { success: false, error: err.message || "Registration error.", code: "AUTH_ERROR" };
    } finally {
      setIsLoading(false);
    }
  };

  const forgotPassword = async (email: string): Promise<AuthResult> => {
    const apiBase = getApiBaseUrl();
    try {
      const redirectTo =
        typeof window !== "undefined" ? `${window.location.origin}/login` : undefined;
      const res = await fetch(`${apiBase}/auth/forgot-password`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          email: email.trim().toLowerCase(),
          redirect_to: redirectTo,
        }),
      });
      const resData = await res.json();
      if (!res.ok || !resData.success) {
        return {
          success: false,
          error: resData.detail || resData.error?.message || "Could not send password reset email.",
        };
      }
      return { success: true };
    } catch (err: any) {
      return { success: false, error: err.message || "Password reset error." };
    }
  };

  const logout = async () => {
    setIsLoading(true);
    const apiBase = getApiBaseUrl();
    try {
      if (token) {
        try {
          await fetch(`${apiBase}/auth/logout`, {
            method: "POST",
            headers: { Authorization: `Bearer ${token}` },
          });
        } catch (e) {}
      }
      if (isSupabaseConfigured && supabase) {
        await supabase.auth.signOut();
      }
      setUser(null);
      setToken(null);
      localStorage.removeItem("goldenhour_token");
      localStorage.removeItem("goldenhour_user");
    } finally {
      setIsLoading(false);
    }
  };

  const updateProfile = async (updates: Partial<UserProfile>): Promise<AuthResult> => {
    const apiBase = getApiBaseUrl();
    try {
      const headers: Record<string, string> = {
        "Content-Type": "application/json",
      };
      if (token) {
        headers["Authorization"] = `Bearer ${token}`;
      }

      const res = await fetch(`${apiBase}/auth/profile`, {
        method: "PUT",
        headers,
        body: JSON.stringify(updates),
      });

      const resData = await res.json();
      if (!res.ok || !resData.success) {
        throw new Error(resData.detail || "Failed to update profile.");
      }

      const updatedUser = resData.data;
      setUser(updatedUser);
      localStorage.setItem("goldenhour_user", JSON.stringify(updatedUser));
      return { success: true };
    } catch (err: any) {
      return { success: false, error: err.message || "Profile update error" };
    }
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        token,
        isLoading,
        isAuthenticated: Boolean(user),
        login,
        register,
        forgotPassword,
        logout,
        updateProfile,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  return useContext(AuthContext);
}
