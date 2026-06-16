"use client";

import { useState } from "react";
import { Activity, BarChart3, Eye, EyeOff, Lock, Network, Shield, User } from "lucide-react";
import { useAuth } from "@/components/AuthWrapper";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { apiPost } from "@/lib/api";

type AuthMode = "login" | "register";
type AuthResponse = {
  token: string;
  username: string;
  role: string;
};

const capabilities = [
  { icon: BarChart3, label: "Crime trends", value: "District view" },
  { icon: Network, label: "Network map", value: "Linked entities" },
  { icon: Activity, label: "Forecasting", value: "Early warning" },
];

function AuthFields({
  mode,
  username,
  password,
  role,
  showPassword,
  loading,
  error,
  onUsername,
  onPassword,
  onRole,
  onShowPassword,
  onSubmit,
}: {
  mode: AuthMode;
  username: string;
  password: string;
  role: string;
  showPassword: boolean;
  loading: boolean;
  error: string | null;
  onUsername: (value: string) => void;
  onPassword: (value: string) => void;
  onRole: (value: string) => void;
  onShowPassword: () => void;
  onSubmit: () => void;
}) {
  return (
    <div className="space-y-4">
      {error ? (
        <div className="rounded-md border border-[#f7b6b2] bg-[var(--error-container)] px-3 py-2 text-sm text-[var(--error)]">
          {error}
        </div>
      ) : null}

      <div className="space-y-2">
        <Label htmlFor={`${mode}-username`}>Officer username</Label>
        <div className="relative">
          <User className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[var(--outline)]" />
          <Input
            id={`${mode}-username`}
            value={username}
            onChange={(event) => onUsername(event.target.value)}
            className="pl-9"
            placeholder="inspector_ksp"
          />
        </div>
      </div>

      <div className="space-y-2">
        <Label htmlFor={`${mode}-password`}>Passcode</Label>
        <div className="relative">
          <Lock className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[var(--outline)]" />
          <Input
            id={`${mode}-password`}
            type={showPassword ? "text" : "password"}
            value={password}
            onChange={(event) => onPassword(event.target.value)}
            className="pl-9 pr-10"
            placeholder="Enter passcode"
          />
          <button
            type="button"
            onClick={onShowPassword}
            className="absolute right-3 top-1/2 -translate-y-1/2 text-[var(--outline)] hover:text-[var(--on-surface)]"
            aria-label={showPassword ? "Hide password" : "Show password"}
          >
            {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
          </button>
        </div>
      </div>

      {mode === "register" ? (
        <div className="space-y-2">
          <Label htmlFor="role">Role</Label>
          <Select value={role} onValueChange={onRole}>
            <SelectTrigger id="role">
              <SelectValue placeholder="Select role" />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="investigator">Investigator</SelectItem>
              <SelectItem value="analyst">Analyst</SelectItem>
              <SelectItem value="supervisor">Supervisor</SelectItem>
              <SelectItem value="admin">Administrator</SelectItem>
              <SelectItem value="policymaker">Policymaker</SelectItem>
            </SelectContent>
          </Select>
        </div>
      ) : null}

      <Button onClick={onSubmit} disabled={loading} className="w-full" variant="ksp">
        {loading ? "Verifying..." : mode === "login" ? "Enter workspace" : "Create account"}
      </Button>
    </div>
  );
}

export default function LoginPage() {
  const { login } = useAuth();
  const [mode, setMode] = useState<AuthMode>("login");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState("investigator");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const submit = async () => {
    setError(null);
    if (!username.trim() || !password.trim()) {
      setError("Username and passcode are required.");
      return;
    }

    setLoading(true);
    try {
      const response = await apiPost<Record<string, string>, AuthResponse>(
        mode === "login" ? "/api/auth/login" : "/api/auth/register",
        mode === "login" ? { username, password } : { username, password, role }
      );
      login(response);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Authentication failed.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="grid min-h-screen grid-cols-1 bg-[var(--surface)] lg:grid-cols-[1.05fr_0.95fr]">
      <section className="hidden border-r border-[var(--outline-variant)] bg-[var(--surface-container-low)] p-10 lg:flex lg:flex-col lg:justify-between">
        <div>
          <div className="flex items-center gap-3">
            <div className="flex h-12 w-12 items-center justify-center rounded-lg bg-[var(--primary)] text-[var(--on-primary)]">
              <Shield size={24} />
            </div>
            <div>
              <h1 className="text-xl font-bold text-[var(--on-surface)]">KSP Intelligence</h1>
              <p className="text-sm text-[var(--on-surface-variant)]">Crime analytics operations desk</p>
            </div>
          </div>

          <div className="mt-16 max-w-xl">
            <Badge variant="medium">Secure workspace</Badge>
            <h2 className="mt-5 text-4xl font-extrabold leading-tight text-[var(--on-surface)]">
              One desk for cases, patterns, profiles, and field decisions.
            </h2>
            <p className="mt-5 text-base leading-7 text-[var(--on-surface-variant)]">
              Designed for repeated operational use: fast scanning, clear evidence paths, and role-aware access to sensitive intelligence.
            </p>
          </div>
        </div>

        <div className="grid grid-cols-3 gap-3">
          {capabilities.map(({ icon: Icon, label, value }) => (
            <div key={label} className="rounded-lg border border-[var(--outline-variant)] bg-[var(--muted)] p-4">
              <Icon className="h-5 w-5 text-[var(--primary)]" />
              <div className="mt-3 text-sm font-semibold text-[var(--on-surface)]">{label}</div>
              <div className="mt-1 text-xs text-[var(--on-surface-variant)]">{value}</div>
            </div>
          ))}
        </div>
      </section>

      <main className="flex items-center justify-center p-6">
        <Card className="w-full max-w-md">
          <CardHeader>
            <div className="mb-4 flex h-11 w-11 items-center justify-center rounded-lg bg-[var(--primary-container)] text-[var(--primary)] lg:hidden">
              <Shield size={22} />
            </div>
            <CardTitle className="text-2xl">Workspace access</CardTitle>
            <p className="text-sm leading-6 text-[var(--on-surface-variant)]">
              Authenticate to open the KSP intelligence workspace.
            </p>
          </CardHeader>
          <CardContent>
            <Tabs value={mode} onValueChange={(value) => setMode(value as AuthMode)}>
              <TabsList className="mb-5 grid w-full grid-cols-2">
                <TabsTrigger value="login">Login</TabsTrigger>
                <TabsTrigger value="register">Register</TabsTrigger>
              </TabsList>
              <TabsContent value="login">
                <AuthFields
                  mode="login"
                  username={username}
                  password={password}
                  role={role}
                  showPassword={showPassword}
                  loading={loading}
                  error={error}
                  onUsername={setUsername}
                  onPassword={setPassword}
                  onRole={setRole}
                  onShowPassword={() => setShowPassword((value) => !value)}
                  onSubmit={submit}
                />
              </TabsContent>
              <TabsContent value="register">
                <AuthFields
                  mode="register"
                  username={username}
                  password={password}
                  role={role}
                  showPassword={showPassword}
                  loading={loading}
                  error={error}
                  onUsername={setUsername}
                  onPassword={setPassword}
                  onRole={setRole}
                  onShowPassword={() => setShowPassword((value) => !value)}
                  onSubmit={submit}
                />
              </TabsContent>
            </Tabs>
          </CardContent>
        </Card>
      </main>
    </div>
  );
}
