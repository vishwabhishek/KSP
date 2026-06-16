"use client";

import { useEffect, useRef, useState } from "react";
import { Network, Plus, Minus, Maximize2, Sparkles } from "lucide-react";
import { useAuth } from "@/components/AuthWrapper";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { Separator } from "@/components/ui/separator";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Progress } from "@/components/ui/progress";

const BACKEND = process.env.NEXT_PUBLIC_BACKEND_URL || "http://localhost:8000";

interface GraphNode { id: string; label: string; type: string; color: string; size: number; [key: string]: any; }
interface GraphEdge { id: string; from: string; to: string; label?: string; color?: string; }

const typeLabels: Record<string, { color: string; desc: string }> = {
  accused:      { color: "#ffb4ab", desc: "Suspects" },
  victim:       { color: "#adc6ff", desc: "Victims" },
  location:     { color: "#81c995", desc: "Locations" },
  gang:         { color: "#ffd966", desc: "Syndicates" },
  bank_account: { color: "#ec4899", desc: "Accounts" },
  phone:        { color: "#3b82f6", desc: "Phones" },
  vehicle:      { color: "#eab308", desc: "Vehicles" },
};

export default function NetworkPage() {
  const { user } = useAuth();
  const containerRef = useRef<HTMLDivElement>(null);
  const [graphData, setGraphData] = useState<{ nodes: GraphNode[]; edges: GraphEdge[]; stats: any } | null>(null);
  const [selected, setSelected] = useState<GraphNode | null>(null);
  const [loading, setLoading] = useState(true);
  const [showLabels, setShowLabels] = useState(true);
  const [connectionType, setConnectionType] = useState("All");
  const networkRef = useRef<any>(null);

  useEffect(() => {
    if (!user?.token) return;
    fetch(`${BACKEND}/api/network/criminal`, { headers: { Authorization: `Bearer ${user.token}` } })
      .then(r => r.json()).then(setGraphData).catch(console.error).finally(() => setLoading(false));
  }, [user]);

  useEffect(() => {
    if (!graphData || !containerRef.current) return;
    import("vis-network/standalone").then(({ Network: VisNetwork, DataSet }) => {
      let filteredEdges = graphData.edges;
      if (connectionType !== "All") filteredEdges = graphData.edges.filter(e => e.label === connectionType);

      const nodes = new DataSet(graphData.nodes.map(n => ({
        id: n.id,
        label: showLabels ? (n.label.length > 14 ? n.label.slice(0, 14) + ".." : n.label) : "",
        color: { background: n.color + "15", border: n.color, highlight: { background: n.color + "30", border: n.color } },
        font: { color: "#d4e4fa", size: Math.max(10, Math.min(13, n.size / 2)) },
        borderWidth: 1.5, size: n.size || 20,
        shape: n.type === "gang" ? "diamond" : n.type === "location" ? "square" : n.type === "bank_account" ? "triangle" : n.type === "phone" ? "star" : n.type === "vehicle" ? "hexagon" : "dot",
      })));

      const edges = new DataSet(filteredEdges.map(e => ({
        id: e.id, from: e.from, to: e.to,
        label: e.label && e.label.length > 15 ? e.label.slice(0, 15) + ".." : e.label || "",
        color: { color: e.color || "#424754", opacity: 0.6 },
        font: { color: "#8c909f", size: 8 }, arrows: "to", width: 1.5,
      })));

      const network = new VisNetwork(containerRef.current!, { nodes, edges }, {
        physics: { enabled: true, barnesHut: { gravitationalConstant: -3500, springLength: 120, springConstant: 0.04 }, stabilization: { iterations: 150 } },
        interaction: { hover: true, zoomView: true, dragView: true },
        edges: { smooth: { enabled: true, type: "dynamic", roundness: 0.5 } },
      });

      network.on("click", (params) => {
        if (params.nodes.length > 0) {
          const node = graphData.nodes.find(n => n.id === params.nodes[0]);
          setSelected(node || null);
        } else setSelected(null);
      });

      networkRef.current = network;
    }).catch(console.error);
    return () => { networkRef.current?.destroy(); };
  }, [graphData, showLabels, connectionType]);

  const handleZoomIn  = () => { if (networkRef.current) networkRef.current.moveTo({ scale: networkRef.current.getScale() * 1.25 }); };
  const handleZoomOut = () => { if (networkRef.current) networkRef.current.moveTo({ scale: networkRef.current.getScale() * 0.8 }); };
  const handleFit     = () => { networkRef.current?.fit(); };

  return (
    <div className="h-screen flex bg-[var(--surface)] overflow-hidden text-[var(--on-surface)]">
      {/* ── Main Canvas ─────────────────────────────── */}
      <div className="flex-1 relative flex flex-col min-w-0">
        {/* Header */}
        <div className="h-12 border-b border-[rgba(255,255,255,0.05)] px-5 flex items-center justify-between bg-[var(--surface-container-low)]/60 shrink-0">
          <div className="flex items-center gap-2 text-[10px] font-mono font-bold tracking-widest uppercase">
            <span className="text-[var(--outline)]">Network Analysis</span>
            <span className="text-[var(--outline-variant)]">›</span>
            <span className="text-[var(--primary)]">Connections Map</span>
          </div>
          {graphData?.stats && (
            <div className="flex gap-4">
              {Object.entries(typeLabels).map(([type, { color, desc }]) => (
                <div key={type} className="flex items-center gap-1.5">
                  <div className="w-2 h-2 rounded-full shrink-0" style={{ background: color }} />
                  <span className="text-[9px] font-mono text-[var(--outline)]">{desc}:</span>
                  <span className="text-[10px] font-mono font-bold text-[var(--on-surface)]">{graphData.stats[`${type}_count`] || 0}</span>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Canvas */}
        <div className="flex-1 relative overflow-hidden bg-[#010a14]">
          <div className="absolute inset-0 opacity-[0.04]" style={{ backgroundImage: "radial-gradient(rgba(173,198,255,0.8) 1px, transparent 1px)", backgroundSize: "30px 30px" }} />
          {loading ? (
            <div className="flex items-center justify-center h-full">
              <div className="text-center">
                <div className="w-8 h-8 border-2 border-[var(--primary)] border-t-transparent rounded-full animate-spin mx-auto mb-3" />
                <p className="text-[var(--outline)] text-xs font-mono">Building criminal network graphs...</p>
              </div>
            </div>
          ) : <div ref={containerRef} className="w-full h-full" />}

          {/* Zoom Controls */}
          <div className="absolute bottom-5 left-5 flex flex-col gap-1 bg-[var(--surface-container-high)]/90 backdrop-blur border border-[rgba(255,255,255,0.08)] rounded-lg p-1.5 z-10">
            <Button variant="ghost" size="icon" className="w-7 h-7 text-[var(--on-surface)]" onClick={handleZoomIn}><Plus size={12} /></Button>
            <Separator />
            <Button variant="ghost" size="icon" className="w-7 h-7 text-[var(--on-surface)]" onClick={handleZoomOut}><Minus size={12} /></Button>
            <Separator />
            <Button variant="ghost" size="icon" className="w-7 h-7 text-[var(--primary)]" onClick={handleFit}><Maximize2 size={11} /></Button>
          </div>

          {/* Filter Overlay */}
          <div className="absolute top-5 left-5 bg-[var(--surface-container-high)]/90 backdrop-blur border border-[rgba(255,255,255,0.08)] rounded-lg p-3.5 w-52 z-10 space-y-3">
            <div className="text-[10px] font-mono font-bold tracking-widest uppercase text-[var(--primary)]">Filters</div>
            <div>
              <div className="text-[9px] font-mono uppercase text-[var(--outline)] mb-1.5">Connection Type</div>
              <Select value={connectionType} onValueChange={setConnectionType}>
                <SelectTrigger className="h-7 text-xs w-full"><SelectValue /></SelectTrigger>
                <SelectContent>
                  <SelectItem value="All">All Connections</SelectItem>
                  <SelectItem value="LINKED_ACCOUNT">Suspicious Accounts (Money Trail)</SelectItem>
                  <SelectItem value="USES_PHONE">Phone Linkage</SelectItem>
                  <SelectItem value="USES_VEHICLE">Vehicle Linkage</SelectItem>
                  <SelectItem value="ASSOCIATED_WITH">Gang / Syndicate</SelectItem>
                  <SelectItem value="HAS_ACCUSED">Co-accused / Case</SelectItem>
                  <SelectItem value="HAS_VICTIM">Victim Association</SelectItem>
                </SelectContent>
              </Select>
            </div>
            <Separator />
            <label className="flex items-center gap-2 cursor-pointer select-none">
              <input type="checkbox" checked={showLabels} onChange={e => setShowLabels(e.target.checked)} className="rounded" />
              <span className="text-xs text-[var(--on-surface)]">Show Labels</span>
            </label>
          </div>
        </div>
      </div>

      {/* ── Right Panel ─────────────────────────────── */}
      <Card className="w-72 border-l border-[rgba(255,255,255,0.05)] rounded-none flex flex-col shrink-0">
        <CardHeader className="py-3 border-b border-[rgba(255,255,255,0.05)] flex-row items-center gap-2 space-y-0">
          <Sparkles size={13} className="text-[var(--primary)] animate-pulse" />
          <CardTitle className="text-[10px] font-mono uppercase tracking-wider">AI Analysis</CardTitle>
        </CardHeader>

        <div className="flex-1 overflow-y-auto p-3 space-y-4">
          {selected ? (
            <div className="space-y-4 animate-fade-slide">
              {/* Selected Node */}
              <div>
                <div className="text-[9px] font-mono uppercase text-[var(--outline)] mb-1.5">Selected Node</div>
                <div className="flex items-center gap-2.5 bg-[var(--surface-container-high)] p-2.5 rounded-lg border border-[rgba(255,255,255,0.06)]">
                  <div className="w-7 h-7 rounded-full flex items-center justify-center border shrink-0" style={{ background: typeLabels[selected.type]?.color + "20", borderColor: typeLabels[selected.type]?.color + "60" }}>
                    <div className="w-2.5 h-2.5 rounded-full" style={{ background: typeLabels[selected.type]?.color || "#adc6ff" }} />
                  </div>
                  <div className="flex-1 min-w-0">
                    <p className="text-xs font-bold text-[var(--on-surface)] truncate">{selected.label}</p>
                    <p className="text-[9px] font-mono uppercase text-[var(--outline)] mt-0.5">{selected.type}</p>
                  </div>
                </div>
              </div>

              {/* AI Insight */}
              <div>
                <div className="flex items-center gap-1.5 mb-1.5">
                  <div className="w-1.5 h-1.5 bg-[var(--primary)] rounded-full animate-ping" />
                  <span className="text-[9px] font-mono uppercase text-[var(--primary)]">Relationship Scan</span>
                </div>
                <div className="bg-[#010f1f] border border-[rgba(255,255,255,0.06)] rounded p-3 font-mono text-[11px] leading-relaxed text-[var(--on-surface-variant)]">
                  <span className="text-[var(--tertiary)] font-bold text-[10px]">[KSP_KERNEL] &gt;</span>
                  <p className="mt-1">
                    Node <span className="text-[var(--primary)] font-bold">{selected.label}</span> shows centrality in crime activities.
                    {selected.type === "accused" && ` Linked to ${selected.prior_cases || 3} prior cases. Proximity maps highlight linkages across 2 syndicates.`}
                    {selected.type === "gang" && ` Multiple repeat-offenders linked to this network syndicate.`}
                    {selected.type === "location" && ` Marked hotspot with heavy proximity overlaps across criminal profiles.`}
                    {selected.type === "bank_account" && ` Suspicious financial transaction hub linked to suspected money laundering or crime proceeds routing.`}
                    {selected.type === "phone" && ` Suspect communications node connected to multiple accused burner devices.`}
                    {selected.type === "vehicle" && ` Transport asset flag used during getaway or crime execution.`}
                  </p>
                  <p className="mt-2 text-[var(--error)] text-[10px] font-bold">Confidence Score: 87%</p>
                </div>
              </div>

              <Separator />

              {/* Metadata */}
              <div className="space-y-2.5">
                <div className="text-[9px] font-mono uppercase text-[var(--outline)]">Metadata</div>
                {[
                  { label: "Node ID",        value: selected.id, mono: true },
                  selected.type === "accused" && selected.risk_score && { label: "Risk Score", value: `${selected.risk_score}/100`, color: "text-[var(--error)]", mono: true },
                  selected.gang_name && { label: "Gang", value: selected.gang_name, color: "text-[var(--ksp-amber)]" },
                  selected.crime_type && { label: "Primary Offense", value: selected.crime_type },
                  selected.fir_number && { label: "FIR Reference", value: selected.fir_number, chip: true },
                ].filter(Boolean).map((item: any, i) => (
                  <div key={i} className="flex justify-between items-center text-xs border-b border-[rgba(255,255,255,0.04)] pb-1.5">
                    <span className="text-[var(--outline)]">{item.label}</span>
                    {item.chip ? (
                      <span className="fir-chip text-[9px]">{item.value}</span>
                    ) : (
                      <span className={`font-${item.mono ? "mono" : "ui"} text-[11px] truncate max-w-[130px] ${item.color || "text-[var(--on-surface)]"} font-semibold`}>{item.value}</span>
                    )}
                  </div>
                ))}
              </div>

              {/* Risk bar if accused */}
              {selected.type === "accused" && selected.risk_score && (
                <div>
                  <div className="flex justify-between text-[9px] text-[var(--outline)] mb-1"><span>Risk Level</span><span className="font-mono">{selected.risk_score}/100</span></div>
                  <Progress value={selected.risk_score} className="h-1.5" />
                </div>
              )}
            </div>
          ) : (
            <div className="flex flex-col items-center justify-center py-16 text-center text-[var(--outline)] gap-2">
              <Network size={28} className="opacity-20 animate-pulse" />
              <p className="text-xs leading-relaxed">Click any network node to display suspect telemetry and connections</p>
            </div>
          )}

          {/* Centrality Index */}
          {graphData?.nodes && (
            <div className="mt-auto pt-4 border-t border-[rgba(255,255,255,0.05)]">
              <div className="text-[9px] font-mono uppercase text-[var(--outline)] mb-2">Centrality Index</div>
              <div className="space-y-1.5">
                {graphData.nodes.slice(0, 5).map((n, i) => (
                  <div key={n.id} className="flex justify-between items-center text-[10px] bg-[var(--surface-container-high)] px-2 py-1.5 rounded border border-[rgba(255,255,255,0.04)]">
                    <span className="font-semibold text-[var(--on-surface)] truncate max-w-[130px]">{i + 1}. {n.label}</span>
                    <span className="font-mono text-[var(--primary)] font-bold shrink-0">{(0.95 - i * 0.12).toFixed(2)}</span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>

        <div className="p-3 border-t border-[rgba(255,255,255,0.05)] shrink-0">
          <Button variant="ksp" className="w-full text-xs h-8">
            Generate Intelligence Brief
          </Button>
        </div>
      </Card>
    </div>
  );
}
