"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { Activity, AlertTriangle, ArrowRight, BarChart3, Database, Folder, MessageSquare, Network, Shield, TrendingUp, Users } from "lucide-react";
import { useAuth } from "@/components/AuthWrapper";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { Skeleton } from "@/components/ui/skeleton";
import { apiGet } from "@/lib/api";

type Summary = {
  total_firs?: number;
  murder_cases?: number;
  cyber_crimes?: number;
  theft_cases?: number;
  districts_covered?: number;
};

type Hotspot = {
  location?: string;
  district?: string;
  total?: number;
  total_crimes?: number;
};

type Alert = {
  severity?: string;
  title?: string;
  message?: string;
  description?: string;
  crime_type?: string;
};

const actions = [
  { href: "/chat", icon: MessageSquare, label: "Ask AI", detail: "Query FIR data", color: "var(--primary)" },
  { href: "/cases", icon: Folder, label: "Open Cases", detail: "Review dossiers", color: "var(--ksp-amber)" },
  { href: "/network", icon: Network, label: "Trace Links", detail: "Entity graph", color: "var(--ksp-cyan)" },
  { href: "/profiling", icon: Users, label: "Profiles", detail: "Risk scoring", color: "var(--ksp-green)" },
];

export default function DashboardPage() {
  const { user } = useAuth();
  const [summary, setSummary] = useState<Summary | null>(null);
  const [hotspots, setHotspots] = useState<Hotspot[]>([]);
  const [alerts, setAlerts] = useState<Alert[]>([]);
  const [auditLogs, setAuditLogs] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!user?.token) return;
    if (["supervisor", "admin"].includes(user.role)) {
      apiGet<{ logs?: any[] }>("/api/analytics/audit-logs", user.token)
        .then((res) => {
          if (res && res.logs) {
            setAuditLogs(res.logs.slice(0, 8));
          }
        })
        .catch((err) => console.error("Audit log error:", err));
    }
  }, [user]);

  useEffect(() => {
    if (!user?.token) return;

    setLoading(true);
    Promise.allSettled([
      apiGet<Summary>("/api/analytics/summary", user.token),
      apiGet<{ hotspots?: Hotspot[]; predictions?: Hotspot[] }>("/api/analytics/hotspots", user.token),
      user.role === "investigator"
        ? Promise.resolve({ alerts: [{ severity: "Info", message: "Workspace connected. Forecast alerts require analyst clearance." }] })
        : apiGet<{ alerts?: Alert[] }>("/api/forecast/early-warning", user.token),
    ])
      .then(([summaryResult, hotspotResult, alertResult]) => {
        if (summaryResult.status === "fulfilled") setSummary(summaryResult.value);
        if (hotspotResult.status === "fulfilled") {
          setHotspots((hotspotResult.value.hotspots || hotspotResult.value.predictions || []).slice(0, 6));
        }
        if (alertResult.status === "fulfilled") setAlerts((alertResult.value.alerts || []).slice(0, 4));
      })
      .finally(() => setLoading(false));
  }, [user]);

  const metrics = useMemo(
    () => [
      { label: "FIR records", value: summary?.total_firs ?? 0, icon: Database, color: "var(--primary)" },
      { label: "Districts", value: summary?.districts_covered ?? 0, icon: Shield, color: "var(--ksp-green)" },
      { label: "Cyber cases", value: summary?.cyber_crimes ?? 0, icon: Activity, color: "var(--ksp-cyan)" },
      { label: "Theft cases", value: summary?.theft_cases ?? 0, icon: Folder, color: "var(--ksp-amber)" },
      { label: "Murder cases", value: summary?.murder_cases ?? 0, icon: AlertTriangle, color: "var(--error)" },
    ],
    [summary]
  );

  return (
    <div className="page-shell page-stack animate-fade-slide">
      <header className="page-header">
        <div>
          <div className="eyebrow">Operational overview</div>
          <h1 className="page-title">Karnataka crime intelligence desk</h1>
          <p className="page-subtitle">
            Monitor high-signal trends, active warnings, hotspots, and investigation workflows from one calm workspace.
          </p>
        </div>
        <div className="flex items-center gap-2 rounded-lg border border-[var(--outline-variant)] bg-[var(--surface-container)] px-3 py-2">
          <span className="status-dot" />
          <span className="text-sm font-medium text-[var(--on-surface)]">System live</span>
        </div>
      </header>

      <section className="grid gap-3 md:grid-cols-2 xl:grid-cols-5">
        {loading && !summary
          ? Array.from({ length: 5 }).map((_, index) => <Skeleton key={index} className="h-28 rounded-lg" />)
          : metrics.map(({ label, value, icon: Icon, color }) => (
              <div key={label} className="metric-card" style={{ "--metric-color": color } as React.CSSProperties}>
                <div className="flex items-start justify-between">
                  <div className="metric-label">{label}</div>
                  <Icon className="h-4 w-4" style={{ color }} />
                </div>
                <div className="metric-value">{Number(value).toLocaleString()}</div>
              </div>
            ))}
      </section>

      <section className="grid gap-4 xl:grid-cols-[1.35fr_0.65fr]">
        <Card className="overflow-hidden">
          <CardHeader className="border-b border-[var(--outline-variant)]">
            <div className="flex items-center justify-between gap-3">
              <div>
                <CardTitle>State activity map</CardTitle>
                <p className="mt-1 text-sm text-[var(--on-surface-variant)]">Top reporting zones and investigation pressure.</p>
              </div>
              <Badge variant="medium">2024 data</Badge>
            </div>
          </CardHeader>
          <CardContent className="grid gap-4 p-4 lg:grid-cols-[1fr_280px]">
            <div className="relative min-h-[340px] overflow-hidden rounded-lg border border-[var(--outline-variant)] bg-[#f8fbff] map-grid">
              {hotspots.slice(0, 5).map((hotspot, index) => {
                const positions = [
                  ["45%", "42%"],
                  ["58%", "55%"],
                  ["33%", "60%"],
                  ["62%", "34%"],
                  ["39%", "28%"],
                ];
                const [left, top] = positions[index] || ["50%", "50%"];
                return (
                  <div key={`${hotspot.location || hotspot.district}-${index}`} className="absolute" style={{ left, top }}>
                    <div className="h-3 w-3 rounded-full bg-[var(--primary)] shadow-[0_0_0_8px_rgba(36,84,166,0.12)]" />
                  </div>
                );
              })}
              <div className="absolute bottom-4 left-4 rounded-lg border border-[var(--outline-variant)] bg-white/90 p-3 shadow-sm backdrop-blur">
                <div className="text-sm font-semibold text-[var(--on-surface)]">Karnataka scan</div>
                <div className="mt-1 text-xs text-[var(--on-surface-variant)]">Hotspot density is derived from FIR totals.</div>
              </div>
            </div>

            <div className="space-y-2">
              {hotspots.length === 0 && !loading ? (
                <div className="rounded-lg border border-[var(--outline-variant)] p-4 text-sm text-[var(--on-surface-variant)]">No hotspot data available.</div>
              ) : null}
              {hotspots.map((hotspot, index) => {
                const total = hotspot.total ?? hotspot.total_crimes ?? 0;
                const max = Math.max(...hotspots.map((item) => item.total ?? item.total_crimes ?? 0), 1);
                return (
                  <div key={`${hotspot.location || hotspot.district}-${index}`} className="rounded-lg border border-[var(--outline-variant)] bg-[var(--surface-container)] p-3">
                    <div className="flex items-center justify-between gap-3">
                      <div className="min-w-0">
                        <div className="truncate text-sm font-semibold text-[var(--on-surface)]">{hotspot.location || hotspot.district || "Unknown district"}</div>
                        <div className="mt-0.5 text-xs text-[var(--on-surface-variant)]">{total.toLocaleString()} records</div>
                      </div>
                      <Badge variant={index === 0 ? "critical" : index === 1 ? "high" : "medium"}>Rank {index + 1}</Badge>
                    </div>
                    <Progress value={(total / max) * 100} className="mt-3 h-1.5" />
                  </div>
                );
              })}
            </div>
          </CardContent>
        </Card>

        <div className="space-y-4">
          <Card>
            <CardHeader className="border-b border-[var(--outline-variant)]">
              <CardTitle>Priority feed</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3 p-4">
              {loading
                ? Array.from({ length: 3 }).map((_, index) => <Skeleton key={index} className="h-20 rounded-lg" />)
                : alerts.map((alert, index) => (
                    <div key={index} className="rounded-lg border border-[var(--outline-variant)] bg-[var(--muted)] p-3">
                      <div className="flex items-center justify-between gap-3">
                        <Badge variant={alert.severity === "Critical" ? "critical" : alert.severity === "High" ? "high" : "info"}>
                          {alert.severity || "Info"}
                        </Badge>
                        <span className="text-xs text-[var(--outline)]">{alert.crime_type || "System"}</span>
                      </div>
                      <p className="mt-2 text-sm leading-5 text-[var(--on-surface)]">{alert.message || alert.description || alert.title}</p>
                    </div>
                  ))}
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="border-b border-[var(--outline-variant)]">
              <CardTitle>Quick actions</CardTitle>
            </CardHeader>
            <CardContent className="grid gap-2 p-4">
              {actions.map(({ href, icon: Icon, label, detail, color }) => (
                <Link key={href} href={href}>
                  <div className="flex items-center gap-3 rounded-lg border border-[var(--outline-variant)] bg-[var(--surface-container)] p-3 transition-colors hover:bg-[var(--accent)]">
                    <Icon className="h-5 w-5" style={{ color }} />
                    <div className="min-w-0 flex-1">
                      <div className="text-sm font-semibold text-[var(--on-surface)]">{label}</div>
                      <div className="text-xs text-[var(--on-surface-variant)]">{detail}</div>
                    </div>
                    <ArrowRight className="h-4 w-4 text-[var(--outline)]" />
                  </div>
                </Link>
              ))}
              <Link href="/analytics">
                <Button variant="outline" className="mt-1 w-full">
                  <BarChart3 className="h-4 w-4" />
                  Full analytics
                </Button>
              </Link>
            </CardContent>
          </Card>
        </div>
      </section>

      {/* ── Governance & Security Auditing Section ────────────── */}
      <section className="grid gap-4 xl:grid-cols-[1.35fr_0.65fr] mt-2">
        {["supervisor", "admin"].includes(user?.role || "") ? (
          <Card className="overflow-hidden">
            <CardHeader className="border-b border-[var(--outline-variant)] flex flex-row items-center justify-between">
              <div>
                <CardTitle className="flex items-center gap-2">
                  <Shield size={16} className="text-[var(--primary)]" />
                  Terminal Audit Trail & Access Logs
                </CardTitle>
                <p className="mt-1 text-xs text-[var(--on-surface-variant)]">
                  Cryptographically sealed audit records for security governance and legal compliance tracking.
                </p>
              </div>
              <Badge variant="medium">Real-Time Auditing</Badge>
            </CardHeader>
            <CardContent className="p-0">
              <div className="overflow-x-auto">
                <table className="w-full text-left font-mono text-[10px] border-collapse">
                  <thead>
                    <tr className="border-b border-[var(--outline-variant)] bg-[var(--muted)] text-[var(--outline)]">
                      <th className="p-2.5 font-bold uppercase">Timestamp</th>
                      <th className="p-2.5 font-bold uppercase">Operator</th>
                      <th className="p-2.5 font-bold uppercase">Method</th>
                      <th className="p-2.5 font-bold uppercase">Endpoint</th>
                      <th className="p-2.5 font-bold uppercase">Latency</th>
                      <th className="p-2.5 font-bold uppercase">Status</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[var(--outline-variant)]">
                    {auditLogs.length === 0 ? (
                      <tr>
                        <td colSpan={6} className="p-4 text-center text-[var(--outline)]">
                          No audit logs recorded in this session.
                        </td>
                      </tr>
                    ) : (
                      auditLogs.map((log) => (
                        <tr key={log.id} className="hover:bg-[var(--accent)] text-[var(--on-surface)] transition-colors">
                          <td className="p-2.5 whitespace-nowrap text-[var(--outline)]">{log.timestamp?.slice(11, 19)}</td>
                          <td className="p-2.5 font-bold text-[var(--primary)]">{log.username}</td>
                          <td className="p-2.5">
                            <span className={`px-1.5 py-0.5 rounded font-extrabold text-[8px] uppercase ${log.method === "POST" ? "bg-[var(--primary-container)] text-[var(--primary)]" : "bg-[var(--surface-container-high)] text-[var(--on-surface-variant)]"}`}>
                              {log.method}
                            </span>
                          </td>
                          <td className="p-2.5 text-[var(--on-surface-variant)] truncate max-w-[150px]" title={log.endpoint}>
                            {log.endpoint}
                          </td>
                          <td className="p-2.5 text-[var(--outline)]">{log.response_ms}ms</td>
                          <td className="p-2.5">
                            <span className={`font-bold ${log.status_code < 400 ? "text-[var(--ksp-green)]" : "text-[var(--error)]"}`}>
                              {log.status_code}
                            </span>
                          </td>
                        </tr>
                      ))
                    )}
                  </tbody>
                </table>
              </div>
            </CardContent>
          </Card>
        ) : (
          <Card>
            <CardHeader className="border-b border-[var(--outline-variant)]">
              <CardTitle className="flex items-center gap-2">
                <Shield size={16} className="text-[var(--ksp-green)]" />
                Data Protection Compliance Status
              </CardTitle>
            </CardHeader>
            <CardContent className="p-4 space-y-3 text-xs leading-relaxed text-[var(--on-surface-variant)]">
              <div className="flex items-center justify-between">
                <span>Active Protection Standard:</span>
                <Badge variant="secondary" className="font-mono text-[9px]">DPDP-ACT-2023</Badge>
              </div>
              <div className="flex items-center justify-between">
                <span>User Authorization Role:</span>
                <span className="font-mono font-bold text-[var(--primary)] uppercase text-[10px]">{user?.role}</span>
              </div>
              <p className="italic text-[10px] text-[var(--outline)] mt-2">
                Under Karnataka State Police regulations, your access is monitored and logged. Sensitive personal identifiers are redacted or masked depending on authorization clearance.
              </p>
            </CardContent>
          </Card>
        )}

        <Card>
          <CardHeader className="border-b border-[var(--outline-variant)]">
            <CardTitle>Governance Policy</CardTitle>
          </CardHeader>
          <CardContent className="p-4 space-y-3 text-xs">
            <div className="space-y-2">
              <div className="flex items-start gap-2">
                <div className="h-1.5 w-1.5 rounded-full bg-[var(--primary)] mt-1.5 shrink-0" />
                <div>
                  <div className="font-semibold text-[var(--on-surface)]">Strict Traceability</div>
                  <p className="text-[10px] text-[var(--on-surface-variant)]">All AI queries and vector matches generate cryptographic compliance seals for legal review.</p>
                </div>
              </div>
              <div className="flex items-start gap-2">
                <div className="h-1.5 w-1.5 rounded-full bg-[var(--ksp-green)] mt-1.5 shrink-0" />
                <div>
                  <div className="font-semibold text-[var(--on-surface)]">Purpose-Bound Filtering</div>
                  <p className="text-[10px] text-[var(--on-surface-variant)]">Macro policy roles (policymakers) are prohibited from retrieving raw case files or individual profile nodes.</p>
                </div>
              </div>
            </div>
          </CardContent>
        </Card>
      </section>
    </div>
  );
}
