"use client";

import { useEffect, useState } from "react";
import { Users, AlertTriangle, Shield, Clock, MapPin, Tag } from "lucide-react";
import { useAuth } from "@/components/AuthWrapper";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Progress } from "@/components/ui/progress";
import { Skeleton } from "@/components/ui/skeleton";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Separator } from "@/components/ui/separator";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";

const BACKEND = process.env.NEXT_PUBLIC_BACKEND_URL || "http://localhost:8000";

interface Offender {
  name: string; age: number; gender: string; occupation: string;
  prior_cases: number; gang_name: string; case_count: number;
  fir_list: string[]; crime_types: string; locations: string;
  last_seen: string; risk_score: number; risk_category: string;
  risk_color: string; risk_factors: string[]; behavioral_tags: string[];
  socio_economic_status: string; education: string;
}

const riskVariant: Record<string, any> = {
  "Critical Risk": "critical", "High Risk": "high", "Medium Risk": "medium", "Low Risk": "low",
};

export default function ProfilingPage() {
  const { user } = useAuth();
  const [offenders, setOffenders] = useState<Offender[]>([]);
  const [selected, setSelected] = useState<Offender | null>(null);
  const [loading, setLoading] = useState(true);
  const [minCases, setMinCases] = useState("2");

  useEffect(() => {
    if (!user?.token) return;
    setLoading(true);
    fetch(`${BACKEND}/api/profiling/repeat-offenders?min_cases=${minCases}`, {
      headers: { Authorization: `Bearer ${user.token}` },
    }).then(r => r.json()).then(d => setOffenders(d.offenders || [])).catch(console.error).finally(() => setLoading(false));
  }, [minCases, user]);

  return (
    <div className="p-5 space-y-5 animate-fade-slide">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-bold text-[var(--on-surface)]">Offender <span className="gradient-text">Profiling</span></h1>
          <p className="text-xs text-[var(--on-surface-variant)] mt-0.5">Risk scoring · Behavioral analysis · Criminal history</p>
        </div>
        <div className="flex items-center gap-2">
          <span className="text-xs text-[var(--on-surface-variant)]">Min prior cases:</span>
          <Select value={minCases} onValueChange={setMinCases}>
            <SelectTrigger className="w-20 h-8 text-xs">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              {["1", "2", "3", "4", "5"].map(n => <SelectItem key={n} value={n}>{n}+</SelectItem>)}
            </SelectContent>
          </Select>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-4 h-[calc(100vh-160px)]">
        {/* Offender List */}
        <Card className="flex flex-col overflow-hidden">
          <CardHeader className="py-3 border-b border-[rgba(255,255,255,0.05)] flex-row items-center gap-2 space-y-0">
            <Users size={13} className="text-[var(--primary)]" />
            <CardTitle className="text-[11px] font-mono uppercase tracking-wider">
              {loading ? "Loading..." : `${offenders.length} Repeat Offenders`}
            </CardTitle>
          </CardHeader>
          <ScrollArea className="flex-1">
            <div className="p-2 space-y-1.5">
              {loading ? Array.from({ length: 6 }).map((_, i) => <Skeleton key={i} className="h-20 rounded-lg" />) : (
                offenders.map((o, i) => (
                  <div key={i} onClick={() => setSelected(o)} className={`p-3 rounded-lg border cursor-pointer transition-all ${
                    selected?.name === o.name
                      ? "border-[rgba(173,198,255,0.4)] bg-[rgba(173,198,255,0.08)]"
                      : "border-[rgba(255,255,255,0.04)] hover:border-[rgba(255,255,255,0.1)] bg-[var(--surface-container-high)]"
                  }`}>
                    <div className="flex items-start justify-between">
                      <div className="flex-1 min-w-0">
                        <div className="flex items-center gap-1.5 mb-0.5">
                          <span className="text-[13px] font-semibold text-[var(--on-surface)] truncate">{o.name}</span>
                          {o.gang_name && <Badge variant="high" className="text-[8px]">Gang</Badge>}
                        </div>
                        <div className="text-[10px] text-[var(--outline)] mb-1.5">{o.occupation} · {o.age}y · {o.gender}</div>
                        <div className="flex gap-2 text-[10px]">
                          <span className="text-[var(--error)]">{o.prior_cases} prior</span>
                          <span className="text-[var(--outline)]">·</span>
                          <span className="text-[var(--on-surface-variant)]">{o.case_count} in DB</span>
                        </div>
                      </div>
                      <div className="text-right shrink-0 ml-2">
                        <div className="text-xl font-black font-mono" style={{ color: o.risk_color }}>{o.risk_score}</div>
                        <Badge variant={riskVariant[o.risk_category] || "low"} className="text-[8px] mt-0.5">{o.risk_category.split(" ")[0]}</Badge>
                      </div>
                    </div>
                    <div className="flex flex-wrap gap-1 mt-1.5">
                      {o.fir_list.slice(0, 3).map(fir => <span key={fir} className="fir-chip">{fir}</span>)}
                      {o.fir_list.length > 3 && <span className="text-[10px] text-[var(--outline)]">+{o.fir_list.length - 3} more</span>}
                    </div>
                  </div>
                ))
              )}
            </div>
          </ScrollArea>
        </Card>

        {/* Profile Detail */}
        {selected ? (
          <Card className="flex flex-col overflow-hidden animate-fade-slide">
            <ScrollArea className="flex-1">
              <div className="p-5 space-y-5">
                {/* Risk Score Header */}
                <div className="flex items-start justify-between pb-4 border-b border-[rgba(255,255,255,0.05)]">
                  <div>
                    <h2 className="text-lg font-bold text-[var(--on-surface)]">{selected.name}</h2>
                    <p className="text-xs text-[var(--on-surface-variant)] mt-0.5">{selected.occupation} · {selected.gender} · Age {selected.age}</p>
                    {selected.gang_name && (
                      <div className="flex items-center gap-1.5 mt-2 px-2 py-1 rounded bg-[rgba(255,217,102,0.1)] border border-[rgba(255,217,102,0.3)]">
                        <Shield size={11} className="text-[var(--ksp-amber)]" />
                        <span className="text-[11px] text-[var(--ksp-amber)]">Gang: {selected.gang_name}</span>
                      </div>
                    )}
                  </div>
                  <div className="text-center">
                    <div className="text-4xl font-black font-mono" style={{ color: selected.risk_color }}>{selected.risk_score}</div>
                    <div className="text-[9px] font-mono text-[var(--outline)] mt-0.5">RISK SCORE</div>
                    <Badge variant={riskVariant[selected.risk_category] || "low"} className="text-[8px] mt-1">{selected.risk_category}</Badge>
                  </div>
                </div>

                {/* Risk Score bar */}
                <div>
                  <div className="flex justify-between text-[10px] text-[var(--on-surface-variant)] mb-1.5">
                    <span>Risk Level</span><span className="font-mono">{selected.risk_score}/100</span>
                  </div>
                  <Progress value={selected.risk_score} className="h-2" />
                </div>

                {/* Stats */}
                <div className="grid grid-cols-3 gap-2">
                  {[
                    { label: "Prior Cases", value: String(selected.prior_cases), color: "text-[var(--error)]" },
                    { label: "DB Records",  value: String(selected.case_count),  color: "text-[var(--primary)]" },
                    { label: "Last Active", value: selected.last_seen?.slice(0, 10) || "Unknown", color: "text-[var(--ksp-amber)]", small: true },
                  ].map(({ label, value, color, small }) => (
                    <div key={label} className="bg-[var(--surface-container-high)] rounded-lg p-2.5">
                      <div className="text-[9px] text-[var(--outline)] mb-1">{label}</div>
                      <div className={`font-mono font-bold ${small ? "text-xs" : "text-xl"} ${color}`}>{value}</div>
                    </div>
                  ))}
                </div>

                <Separator />

                {/* Risk Factors */}
                <div>
                  <div className="flex items-center gap-1.5 mb-2">
                    <AlertTriangle size={13} className="text-[var(--ksp-amber)]" />
                    <span className="text-xs font-semibold text-[var(--on-surface)]">Risk Factors</span>
                  </div>
                  <div className="space-y-1">
                    {selected.risk_factors.map((f, i) => (
                      <div key={i} className="flex items-center gap-2 text-[11px] text-[var(--on-surface-variant)]">
                        <div className="w-1 h-1 rounded-full bg-[var(--ksp-amber)] shrink-0" />
                        {f}
                      </div>
                    ))}
                  </div>
                </div>

                {/* Behavioral Tags */}
                <div>
                  <div className="flex items-center gap-1.5 mb-2">
                    <Tag size={13} className="text-purple-400" />
                    <span className="text-xs font-semibold text-[var(--on-surface)]">Behavioral Tags</span>
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    {selected.behavioral_tags.map(tag => (
                      <span key={tag} className="text-[10px] px-2 py-0.5 rounded-full bg-purple-500/15 border border-purple-500/30 text-purple-300">{tag}</span>
                    ))}
                  </div>
                </div>

                {/* Background */}
                <div className="grid grid-cols-2 gap-2 text-[11px]">
                  <div className="flex flex-col gap-0.5">
                    <span className="text-[var(--outline)] text-[9px] uppercase font-mono">Socio-Economic</span>
                    <span className="text-[var(--on-surface)]">{selected.socio_economic_status}</span>
                  </div>
                  <div className="flex flex-col gap-0.5">
                    <span className="text-[var(--outline)] text-[9px] uppercase font-mono">Education</span>
                    <span className="text-[var(--on-surface)]">{selected.education}</span>
                  </div>
                </div>

                <Separator />

                {/* All FIRs */}
                <div>
                  <div className="flex items-center gap-1.5 mb-2">
                    <MapPin size={13} className="text-[var(--ksp-green)]" />
                    <span className="text-xs font-semibold text-[var(--on-surface)]">Linked FIRs ({selected.fir_list.length})</span>
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    {selected.fir_list.map(fir => <span key={fir} className="fir-chip">{fir}</span>)}
                  </div>
                </div>
              </div>
            </ScrollArea>
          </Card>
        ) : (
          <Card className="flex items-center justify-center">
            <div className="text-center text-[var(--outline)]">
              <Users size={40} className="mx-auto mb-3 opacity-25" />
              <p className="text-sm">Select an offender to view full profile</p>
            </div>
          </Card>
        )}
      </div>
    </div>
  );
}
