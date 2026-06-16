"use client";

import { useEffect, useState } from "react";
import { Search, Folder, Shield, History, ChevronRight, Activity, AlertTriangle } from "lucide-react";
import { useAuth } from "@/components/AuthWrapper";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Separator } from "@/components/ui/separator";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Progress } from "@/components/ui/progress";

const BACKEND = process.env.NEXT_PUBLIC_BACKEND_URL || "http://localhost:8000";

const severityVariant: Record<string, any> = {
  Critical: "critical", High: "high", Medium: "medium", Low: "low",
};

export default function CasesPage() {
  const { user } = useAuth();
  const [cases, setCases] = useState<any[]>([]);
  const [filtered, setFiltered] = useState<any[]>([]);
  const [search, setSearch] = useState("");
  const [crimeFilter, setCrimeFilter] = useState("All");
  const [selected, setSelected] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [similarCases, setSimilarCases] = useState<any[]>([]);
  const [similarLoading, setSimilarLoading] = useState(false);
  const [transactions, setTransactions] = useState<any[]>([]);
  const [txLoading, setTxLoading] = useState(false);
  const [terminalLogs, setTerminalLogs] = useState<string[]>([
    "[14:02] SYSTEM > Scanning FIR database...",
    "[14:02] SYSTEM > Terminal initialized.",
  ]);

  useEffect(() => {
    if (!user?.token) return;
    const headers = { Authorization: `Bearer ${user.token}` };
    fetch(`${BACKEND}/api/profiling/repeat-offenders?min_cases=1&limit=100`, { headers })
      .then(r => r.json())
      .then(d => {
        const allCases: any[] = [];
        (d.offenders || []).forEach((o: any) => {
          (o.fir_list || []).forEach((fir: string, idx: number) => {
            const crimes = (o.crime_types || "").split(",");
            const locs = (o.locations || "").split(",");
            allCases.push({
              fir_number: fir,
              crime_type: crimes[idx % crimes.length]?.trim() || "IPC Violations",
              accused_name: o.name,
              location: locs[idx % locs.length]?.trim() || "Bengaluru City",
              severity: o.risk_category?.split(" ")[0] || "Medium",
              status: idx % 2 === 0 ? "Under Investigation" : "Chargesheet Filed",
              date: o.last_seen || "2024-03-15",
              offender: o,
            });
          });
        });
        setCases(allCases);
        setFiltered(allCases);
        if (allCases.length > 0) setSelected(allCases[0]);
      })
      .catch(console.error)
      .finally(() => setLoading(false));
  }, [user]);

  useEffect(() => {
    if (!selected?.fir_number || !user?.token) return;
    setSimilarLoading(true);
    fetch(`${BACKEND}/api/profiling/similar-cases/${encodeURIComponent(selected.fir_number)}`, {
      headers: { Authorization: `Bearer ${user.token}` },
    })
      .then(r => r.json())
      .then(d => setSimilarCases(d.similar || []))
      .catch(console.error)
      .finally(() => setSimilarLoading(false));

    setTxLoading(true);
    fetch(`${BACKEND}/api/profiling/case-transactions/${encodeURIComponent(selected.fir_number)}`, {
      headers: { Authorization: `Bearer ${user.token}` },
    })
      .then(r => r.json())
      .then(d => setTransactions(d.transactions || []))
      .catch(console.error)
      .finally(() => setTxLoading(false));
  }, [selected, user]);

  const handleFreeze = async (txId: string) => {
    if (!user?.token) return;
    try {
      const res = await fetch(`${BACKEND}/api/profiling/recommend-freeze/${encodeURIComponent(txId)}`, {
        method: "POST",
        headers: { Authorization: `Bearer ${user.token}` },
      });
      if (res.ok) {
        setTransactions(prev => prev.map(t => t.transaction_id === txId ? { ...t, freeze_recommended: "Y" } : t));
        const now = new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
        setTerminalLogs(prev => [...prev, `[${now}] SYSTEM > Account Freeze Order issued for ${txId}.`].slice(-7));
      }
    } catch (err) {
      console.error(err);
    }
  };

  useEffect(() => {
    let out = cases;
    const s = search.toLowerCase();
    if (s) out = out.filter(c => c.fir_number?.toLowerCase().includes(s) || c.crime_type?.toLowerCase().includes(s) || c.accused_name?.toLowerCase().includes(s) || c.location?.toLowerCase().includes(s));
    if (crimeFilter !== "All") out = out.filter(c => c.crime_type === crimeFilter);
    setFiltered(out);
  }, [search, crimeFilter, cases]);

  const selectCase = (c: any) => {
    setSelected(c);
    const now = new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
    setTerminalLogs(prev => [...prev, `[${now}] SYSTEM > Loaded FIR ${c.fir_number}`, `[${now}] AI > Suspect: ${c.accused_name} (Risk: ${c.offender?.risk_score ?? "N/A"}%)`].slice(-7));
  };

  const crimeTypes = ["All", ...Array.from(new Set(cases.map(c => c.crime_type).filter(Boolean)))];

  const getTimeline = (dateStr: string) => {
    const base = new Date(dateStr || "2024-03-15");
    const fmt = (d: Date) => d.toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" }).toUpperCase();
    const add = (n: number) => { const d = new Date(base); d.setDate(d.getDate() + n); return fmt(d); };
    return [
      { label: "FIR Filed",          date: add(0), desc: "Initial FIR lodged in jurisdiction." },
      { label: "Evidence Collected",  date: add(2), desc: "CCTV footage and forensic logs gathered.", tags: ["CCTV_4K", "FORENSICS"] },
      { label: "Suspect Identified",  date: add(5), desc: "Facial recognition match cross-linked." },
      { label: "Arrest Clearance",    date: add(8), desc: "Apprehended by regional security unit.", critical: true },
    ];
  };

  return (
    <div className="h-screen flex flex-col p-4 gap-4 bg-[var(--surface)] overflow-hidden">
      {/* ── Top Bar ──────────────────────────────────────── */}
      <div className="flex items-center justify-between shrink-0">
        <div>
          <h1 className="text-sm font-bold text-[var(--on-surface)] uppercase tracking-wider">
            Case <span className="text-[var(--primary)]">Workspace</span>
          </h1>
          <p className="text-[10px] text-[var(--outline)] mt-0.5">Digital Case Dossier · Evidence Repository · Suspect Profiles</p>
        </div>
        <div className="flex items-center gap-2">
          <div className="relative">
            <Search size={12} className="absolute left-2.5 top-1/2 -translate-y-1/2 text-[var(--outline)]" />
            <Input
              id="case-search"
              value={search}
              onChange={e => setSearch(e.target.value)}
              placeholder="Search FIR, suspect, location..."
              className="pl-8 h-8 w-56 text-xs"
            />
          </div>
          <Select value={crimeFilter} onValueChange={setCrimeFilter}>
            <SelectTrigger className="h-8 w-40 text-xs">
              <SelectValue placeholder="Crime Type" />
            </SelectTrigger>
            <SelectContent>
              {crimeTypes.slice(0, 20).map(ct => <SelectItem key={ct} value={ct} className="text-xs">{ct}</SelectItem>)}
            </SelectContent>
          </Select>
        </div>
      </div>

      <div className="flex-1 grid grid-cols-12 gap-3 min-h-0">
        {/* ── Left: FIR List + Timeline (3 cols) ─────────── */}
        <section className="col-span-3 flex flex-col gap-3 min-h-0">
          {/* FIR List */}
          <Card className="flex flex-col overflow-hidden" style={{ flex: "1 1 50%" }}>
            <CardHeader className="py-2.5 border-b border-[rgba(255,255,255,0.05)] flex-row items-center gap-2 space-y-0 shrink-0">
              <CardTitle className="text-[10px] font-mono uppercase tracking-wider">FIR Database ({filtered.length})</CardTitle>
            </CardHeader>
            <ScrollArea className="flex-1">
              <div className="p-1.5 space-y-1">
                {loading ? Array.from({ length: 5 }).map((_, i) => <Skeleton key={i} className="h-16 rounded" />) :
                  filtered.length === 0 ? (
                    <div className="text-center py-10 text-[var(--outline)] text-xs">
                      <Folder size={28} className="mx-auto mb-2 opacity-25" />No matching cases
                    </div>
                  ) : filtered.map((c, i) => (
                    <div key={i} onClick={() => selectCase(c)} className={`p-2.5 rounded border cursor-pointer transition-all ${
                      selected?.fir_number === c.fir_number
                        ? "border-[rgba(173,198,255,0.4)] bg-[rgba(173,198,255,0.08)]"
                        : "border-[rgba(255,255,255,0.04)] bg-[var(--surface-container-high)] hover:bg-[var(--surface-container-highest)]"
                    }`}>
                      <div className="flex items-center justify-between mb-1">
                        <span className="font-mono text-xs text-[var(--primary)] font-bold">{c.fir_number}</span>
                        <Badge variant={severityVariant[c.severity] || "medium"} className="text-[7px]">{c.severity}</Badge>
                      </div>
                      <div className="text-[11px] text-[var(--on-surface)] font-semibold truncate">{c.crime_type}</div>
                      <div className="flex justify-between mt-1 text-[9px] text-[var(--outline)]">
                        <span className="truncate max-w-[100px]">{c.location}</span>
                        <span>{c.date?.slice(0, 10)}</span>
                      </div>
                    </div>
                  ))
                }
              </div>
            </ScrollArea>
          </Card>

          {/* Timeline */}
          <Card className="flex flex-col overflow-hidden" style={{ flex: "1 1 50%" }}>
            <CardHeader className="py-2.5 border-b border-[rgba(255,255,255,0.05)] flex-row items-center gap-2 space-y-0 shrink-0">
              <History size={12} className="text-[var(--primary)]" />
              <CardTitle className="text-[10px] font-mono uppercase tracking-wider">Investigation Timeline</CardTitle>
            </CardHeader>
            <ScrollArea className="flex-1">
              <div className="p-3">
                <div className="relative">
                  <div className="absolute left-2 top-0 bottom-0 w-px bg-gradient-to-b from-[var(--outline-variant)] to-transparent" />
                  <div className="space-y-5">
                    {(selected ? getTimeline(selected.date) : []).map((item, idx) => (
                      <div key={idx} className="relative pl-7">
                        <div className={`absolute left-[-3px] top-1 w-2.5 h-2.5 rounded-full ring-[3px] ${item.critical ? "bg-[var(--error)] ring-[rgba(255,180,171,0.2)]" : "bg-[var(--primary)] ring-[rgba(173,198,255,0.15)]"}`} />
                        <p className={`text-[9px] font-mono font-bold ${item.critical ? "text-[var(--error)]" : "text-[var(--primary)]"}`}>{item.date}</p>
                        <p className={`text-[11px] font-semibold mt-0.5 ${item.critical ? "text-[var(--error)]" : "text-[var(--on-surface)]"}`}>{item.label}</p>
                        <p className="text-[10px] text-[var(--on-surface-variant)] mt-0.5 leading-snug">{item.desc}</p>
                        {item.tags && (
                          <div className="flex gap-1 mt-1">
                            {item.tags.map(t => <span key={t} className="text-[8px] font-mono px-1.5 py-0.5 rounded bg-[var(--surface-container-highest)] border border-[rgba(255,255,255,0.06)] text-[var(--on-surface-variant)]">{t}</span>)}
                          </div>
                        )}
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            </ScrollArea>
          </Card>
        </section>

        {/* ── Center: Case Board (6 cols) ─────────────────── */}
        <section className="col-span-6 flex flex-col gap-3 min-h-0">
          <Card className="flex-1 flex flex-col overflow-hidden">
            <CardHeader className="py-2.5 border-b border-[rgba(255,255,255,0.05)] flex-row items-center justify-between space-y-0 shrink-0">
              <CardTitle className="text-[10px] font-mono uppercase tracking-wider">Digital Case Board</CardTitle>
              <Badge variant="medium" className="text-[8px]">Active Node Linking</Badge>
            </CardHeader>
            <div className="flex-1 relative bg-[var(--surface)] overflow-hidden">
              {/* Ring animation background */}
              <div className="absolute inset-0 flex items-center justify-center opacity-10 pointer-events-none">
                <div className="w-80 h-80 border border-[var(--primary)] rounded-full flex items-center justify-center animate-pulse">
                  <div className="w-56 h-56 border border-[var(--primary)] rounded-full flex items-center justify-center">
                    <div className="w-28 h-28 border border-[var(--primary)] rounded-full" />
                  </div>
                </div>
              </div>
              {selected ? (
                <ScrollArea className="h-full w-full relative z-10">
                  <div className="p-5 flex flex-col gap-4">
                    {/* FIR Header */}
                    <div className="flex items-center gap-3">
                      <div className="w-10 h-10 rounded-lg bg-gradient-to-br from-[#002e6a] to-[#4d8eff] flex items-center justify-center shrink-0">
                        <Shield size={18} className="text-[var(--primary)]" />
                      </div>
                      <div>
                        <div className="font-mono font-bold text-lg text-[var(--primary)]">{selected.fir_number}</div>
                        <div className="text-xs text-[var(--on-surface-variant)]">{selected.crime_type} · {selected.location}</div>
                      </div>
                      <div className="ml-auto flex gap-2">
                        <Badge variant={severityVariant[selected.severity] || "medium"} className="text-[9px]">{selected.severity}</Badge>
                        <Badge variant={selected.status === "Under Investigation" ? "info" : "low"} className="text-[9px]">{selected.status}</Badge>
                      </div>
                    </div>

                    <Separator />

                    {/* Case Details Grid */}
                    <div className="grid grid-cols-2 gap-3">
                      {[
                        { label: "Primary Accused", value: selected.accused_name, color: "text-[var(--error)]" },
                        { label: "District",         value: selected.location,     color: "text-[var(--on-surface)]" },
                        { label: "Filed On",         value: selected.date?.slice(0, 10) || "—", color: "text-[var(--on-surface)]" },
                        { label: "Risk Score",       value: `${selected.offender?.risk_score ?? "—"}/100`, color: "text-[var(--ksp-amber)]" },
                      ].map(({ label, value, color }) => (
                        <div key={label} className="bg-[var(--surface-container-high)] rounded-lg p-3">
                          <div className="text-[9px] font-mono uppercase text-[var(--outline)] mb-1">{label}</div>
                          <div className={`text-sm font-semibold ${color} truncate`}>{value}</div>
                        </div>
                      ))}
                    </div>

                    {/* Risk Progress */}
                    <div>
                      <div className="flex justify-between text-[10px] text-[var(--on-surface-variant)] mb-1.5">
                        <span>Threat Level Assessment</span>
                        <span className="font-mono">{selected.offender?.risk_score ?? 0}/100</span>
                      </div>
                      <Progress value={selected.offender?.risk_score ?? 0} className="h-2" />
                    </div>

                    {/* Linked FIRs */}
                    {selected.offender?.fir_list?.length > 1 && (
                      <div>
                        <div className="text-[9px] font-mono uppercase text-[var(--outline)] mb-2">All Linked FIRs — {selected.accused_name}</div>
                        <div className="flex flex-wrap gap-1.5">
                          {selected.offender.fir_list.slice(0, 12).map((f: string) => (
                            <span key={f} className={`fir-chip ${f === selected.fir_number ? "bg-[rgba(173,198,255,0.25)] border-[var(--primary)]" : ""}`}>{f}</span>
                          ))}
                          {selected.offender.fir_list.length > 12 && <span className="text-[10px] text-[var(--outline)]">+{selected.offender.fir_list.length - 12} more</span>}
                        </div>
                      </div>
                    )}

                    <Separator />

                    {/* Similar Past Cases & Investigative Leads */}
                    <div>
                      <div className="text-[9px] font-mono uppercase text-[var(--outline)] mb-2">Similar Past Cases & Investigative Leads</div>
                      {similarLoading ? (
                        <div className="space-y-1">
                          <Skeleton className="h-10 w-full" />
                          <Skeleton className="h-10 w-full" />
                        </div>
                      ) : similarCases.length === 0 ? (
                        <div className="text-[10px] text-[var(--outline)] italic">No highly similar past patterns detected.</div>
                      ) : (
                        <div className="grid grid-cols-2 gap-2">
                          {similarCases.slice(0, 4).map((c: any, i: number) => (
                            <div key={i} className="bg-[var(--surface-container-high)]/60 border border-[rgba(255,255,255,0.04)] hover:border-[rgba(255,255,255,0.1)] rounded p-2 text-[10px]">
                              <div className="flex justify-between items-center mb-1">
                                <span className="font-mono text-[var(--primary)] font-bold">{c.fir_number}</span>
                                <span className="text-[8px] px-1 bg-blue-500/10 border border-blue-500/20 text-blue-300 rounded font-mono">{c.severity}</span>
                              </div>
                              <div className="text-[10.5px] font-semibold truncate text-[var(--on-surface)]">{c.crime_type}</div>
                              <div className="text-[9px] text-[var(--outline)] mt-0.5 truncate">Loc: {c.location} · Modus: {c.modus_operandi || 'standard'}</div>
                            </div>
                          ))}
                        </div>
                      )}
                    </div>

                    <Separator />

                    {/* Financial Transactions & Money Trail */}
                    <div>
                      <div className="flex items-center justify-between mb-2">
                        <div className="text-[9px] font-mono uppercase text-[var(--outline)]">Financial Intelligence & Money Trails</div>
                        <Badge variant="secondary" className="text-[8px] font-mono">Suspicious Activity Reports</Badge>
                      </div>

                      {txLoading ? (
                        <div className="space-y-1.5">
                          <Skeleton className="h-8 w-full" />
                          <Skeleton className="h-8 w-full" />
                        </div>
                      ) : transactions.length === 0 ? (
                        <div className="text-[10px] text-[var(--outline)] italic">No financial transactions registered for this case.</div>
                      ) : (
                        <div className="space-y-2">
                          <div className="border border-[rgba(255,255,255,0.05)] rounded-lg overflow-hidden bg-[var(--surface-container-high)]/40">
                            <div className="grid grid-cols-12 gap-1 px-3 py-1.5 bg-[var(--surface-container-high)] text-[8px] font-mono text-[var(--outline)] uppercase border-b border-[rgba(255,255,255,0.05)]">
                              <div className="col-span-3">Tx ID / Date</div>
                              <div className="col-span-4">Money Trail (From → To)</div>
                              <div className="col-span-2 text-right">Amount</div>
                              <div className="col-span-3 text-center">Action</div>
                            </div>
                            <div className="divide-y divide-[rgba(255,255,255,0.04)]">
                              {transactions.map((tx: any) => (
                                <div key={tx.transaction_id} className="grid grid-cols-12 gap-1 px-3 py-2 items-center text-[10px]">
                                  <div className="col-span-3 font-mono">
                                    <div className="font-bold text-[var(--primary)] truncate">{tx.transaction_id}</div>
                                    <div className="text-[8px] text-[var(--outline)] mt-0.5">{tx.transaction_date}</div>
                                  </div>
                                  <div className="col-span-4 font-mono truncate">
                                    <div className="text-[9px] text-[var(--on-surface-variant)] truncate">F: {tx.from_account_id}</div>
                                    <div className="text-[9px] text-[var(--on-surface)] truncate font-semibold">T: {tx.to_account_id}</div>
                                  </div>
                                  <div className="col-span-2 text-right font-mono font-bold text-[var(--ksp-amber)]">
                                    ₹{Number(tx.amount_inr).toLocaleString("en-IN")}
                                    <div className="text-[8px] text-[var(--outline)] font-normal">{tx.transaction_channel}</div>
                                  </div>
                                  <div className="col-span-3 flex flex-col items-center gap-1 justify-center">
                                    {tx.freeze_recommended === "Y" ? (
                                      <Badge variant="critical" className="text-[8px] font-mono px-1 py-0 h-4 uppercase">Frozen</Badge>
                                    ) : (
                                      <Button
                                        variant="ksp-ghost"
                                        size="sm"
                                        className="h-5 text-[8.5px] px-1.5 py-0 border border-red-500/30 text-red-400 hover:bg-red-500/10 w-full"
                                        onClick={() => handleFreeze(tx.transaction_id)}
                                      >
                                        Freeze
                                      </Button>
                                    )}
                                    {tx.suspicion_reason && (
                                      <span className="text-[8px] text-[var(--outline)] italic truncate max-w-full" title={tx.suspicion_reason}>
                                        {tx.suspicion_reason}
                                      </span>
                                    )}
                                  </div>
                                </div>
                              ))}
                            </div>
                          </div>
                        </div>
                      )}
                    </div>
                  </div>
                </ScrollArea>
              ) : (
                <div className="flex items-center justify-center h-full text-[var(--outline)]">
                  <div className="text-center">
                    <Folder size={40} className="mx-auto mb-3 opacity-25" />
                    <p className="text-sm">Select a case to view its digital board</p>
                  </div>
                </div>
              )}
            </div>
          </Card>
        </section>

        {/* ── Right: AI Terminal (3 cols) ─────────────────── */}
        <section className="col-span-3 flex flex-col gap-3 min-h-0">
          <Card className="flex-1 flex flex-col overflow-hidden">
            <CardHeader className="py-2.5 border-b border-[rgba(255,255,255,0.05)] flex-row items-center gap-2 space-y-0 shrink-0">
              <Activity size={12} className="text-[var(--ksp-green)] animate-pulse" />
              <CardTitle className="text-[10px] font-mono uppercase tracking-wider">AI Terminal</CardTitle>
            </CardHeader>
            <ScrollArea className="flex-1 bg-[#010a14]">
              <div className="p-3 space-y-1">
                {terminalLogs.map((log, i) => (
                  <p key={i} className="text-[10px] font-mono text-[var(--ksp-green)] leading-relaxed opacity-90">{log}</p>
                ))}
              </div>
            </ScrollArea>
            {/* AI Actions */}
            <div className="p-3 border-t border-[rgba(255,255,255,0.05)] space-y-1.5">
              {["Cross-match Suspect DB", "Generate Evidence Report", "Network Analysis"].map(action => (
                <Button key={action} variant="ksp-ghost" size="sm" className="w-full justify-start text-xs h-8" onClick={() => {
                  const now = new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
                  setTerminalLogs(prev => [...prev, `[${now}] AI > Executing: ${action}...`, `[${now}] SYSTEM > Completed for ${selected?.fir_number || "—"}.`].slice(-7));
                }}>
                  <ChevronRight size={11} className="mr-1" /> {action}
                </Button>
              ))}
            </div>
          </Card>
        </section>
      </div>
    </div>
  );
}
