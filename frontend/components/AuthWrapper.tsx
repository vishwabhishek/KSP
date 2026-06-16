"use client";

import { useEffect, useState, createContext, useContext } from "react";
import { usePathname, useRouter } from "next/navigation";
import Sidebar from "./Sidebar";
import { Skeleton } from "@/components/ui/skeleton";
import { Shield } from "lucide-react";

import { Button } from "@/components/ui/button";

interface AuthUser {
  username: string;
  role: string;
  token: string;
}

interface AuthContextType {
  user: AuthUser | null;
  login: (userData: AuthUser) => void;
  logout: () => void;
  changeRole: (role: string) => void;
  loading: boolean;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

function BootScreen({ message }: { message: string }) {
  return (
    <div className="flex items-center justify-center h-screen w-screen bg-[var(--surface)]">
      <div className="text-center space-y-4 rounded-lg border border-[var(--outline-variant)] bg-[var(--surface-container)] p-8 shadow-sm">
        <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-lg bg-[var(--primary)] text-[var(--on-primary)]">
          <Shield size={24} />
        </div>
        <div className="space-y-2">
          <Skeleton className="h-2 w-48 mx-auto bg-[var(--surface-container-high)]" />
          <p className="text-[var(--on-surface-variant)] text-xs">{message}</p>
        </div>
      </div>
    </div>
  );
}

function AccessRestrictedScreen({ message }: { message: string }) {
  return (
    <div className="flex flex-col items-center justify-center h-full w-full bg-[var(--surface)] p-8">
      <div className="max-w-md text-center space-y-5 rounded-lg border border-[var(--outline-variant)] bg-[var(--surface-container)] p-8 shadow-sm">
        <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-full bg-[var(--error-container)] text-[var(--error)] animate-pulse">
          <Shield size={28} />
        </div>
        <div className="space-y-2">
          <h2 className="text-lg font-bold text-[var(--on-surface)]">Access Restricted</h2>
          <p className="text-[var(--on-surface-variant)] text-xs leading-relaxed">{message}</p>
        </div>
        <div className="pt-2">
          <Button variant="outline" size="sm" onClick={() => window.location.href = "/"} className="font-mono text-xs uppercase font-bold tracking-wider">
            Return to Overview
          </Button>
        </div>
      </div>
    </div>
  );
}

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [loading, setLoading] = useState(true);
  const router = useRouter();
  const pathname = usePathname();

  useEffect(() => {
    const token = localStorage.getItem("token");
    const username = localStorage.getItem("username");
    const role = localStorage.getItem("role");

    if (token && username && role) {
      setUser({ token, username, role });
    } else if (pathname !== "/login") {
      router.push("/login");
    }
    setLoading(false);
  }, [pathname, router]);

  const login = (userData: AuthUser) => {
    localStorage.setItem("token", userData.token);
    localStorage.setItem("username", userData.username);
    localStorage.setItem("role", userData.role);
    setUser(userData);
    router.push("/");
  };

  const logout = () => {
    localStorage.removeItem("token");
    localStorage.removeItem("username");
    localStorage.removeItem("role");
    setUser(null);
    router.push("/login");
  };

  const changeRole = (role: string) => {
    if (user) {
      localStorage.setItem("role", role);
      setUser({ ...user, role });
    }
  };

  const isLoginPage = pathname === "/login";

  if (loading) return <BootScreen message="Securing terminal connection..." />;
  if (!user && !isLoginPage) return <BootScreen message="Authenticating session..." />;

  // Enforce page-level restrictions based on role
  let isPathRestricted = false;
  let restrictedMsg = "";

  if (user && !isLoginPage) {
    if (user.role === "investigator" && pathname.startsWith("/forecast")) {
      isPathRestricted = true;
      restrictedMsg = "Forecast module requires analyst or supervisor access.";
    } else if (user.role === "policymaker") {
      const allowedPaths = ["/", "/analytics", "/forecast"];
      const exactMatch = allowedPaths.includes(pathname);
      const subpathMatch = allowedPaths.some(p => p !== "/" && pathname.startsWith(p));
      if (!exactMatch && !subpathMatch) {
        isPathRestricted = true;
        restrictedMsg = "Access restricted under DPDP Act / Law Enforcement Governance (non-operational role).";
      }
    }
  }

  return (
    <AuthContext.Provider value={{ user, login, logout, changeRole, loading }}>
      {isLoginPage ? (
        <main className="w-full h-full bg-[var(--surface)]">{children}</main>
      ) : (
        <div style={{ display: "flex", height: "100vh", overflow: "hidden", background: "var(--surface)", width: "100%" }}>
          <Sidebar />
          <main style={{ flex: 1, overflowY: "auto", overflowX: "hidden", background: "var(--surface)" }}>
            {isPathRestricted ? <AccessRestrictedScreen message={restrictedMsg} /> : children}
          </main>
        </div>
      )}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (context === undefined) throw new Error("useAuth must be used within an AuthProvider");
  return context;
}
