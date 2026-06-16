"use client";

import { useEffect, useState, useMemo } from "react";
import { 
  Zap, 
  TrendingUp, 
  TrendingDown, 
  MapPin, 
  AlertTriangle, 
  Shield, 
  Calendar, 
  Database, 
  Info, 
  Loader2, 
  LineChart as ChartIcon, 
  ArrowRight,
  TrendingUp as TrendUpIcon
} from "lucide-react";
import { useAuth } from "@/components/AuthWrapper";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { ResponsiveContainer, LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend } from "recharts";

const BACKEND = process.env.NEXT_PUBLIC_BACKEND_URL || "http://localhost:8000";

const DISTRICTS = [
  "All Districts",
  "Ballari",
  "Belagavi",
  "Bengaluru City",
  "Bengaluru Rural",
  "Hassan",
  "Hubballi-Dharwad",
  "Kalaburagi",
  "Kolar",
  "Mangaluru",
  "Mysuru",
  "Raichur",
  "Shivamogga",
  "Tumakuru",
  "Udupi",
  "Vijayapura"
];

const CRIME_TYPES = [
  "All Crimes",
  "Assault",
  "Cyber Fraud",
  "Domestic Violence",
  "Extortion",
  "Financial Crime",
  "Homicide",
  "Land Dispute",
  "Missing Person",
  "Narcotics",
  "Public Order",
  "Robbery",
  "Sexual Offence",
  "Theft",
  "Traffic Fatality"
];

export default function ForecastPage() {
  const { user } = useAuth();
  
  // Interactive Controls
  const [district, setDistrict] = useState("All Districts");
  const [crimeType, setCrimeType] = useState("All Crimes");
  const [days, setDays] = useState<number>(90);
  const [activeTab, setActiveTab] = useState("radar");
  const [warningFilter, setWarningFilter] = useState("All");

  // Data states
  const [alerts, setAlerts] = useState<any[]>([]);
  const [hotspots, setHotspots] = useState<any[]>([]);
  const [crimeForecasts, setCrimeForecasts] = useState<any[]>([]);
  const [emergingPatterns, setEmergingPatterns] = useState<any[]>([]);
  const [prophetData, setProphetData] = useState<any>(null);

  // Loading & Error states
  const [globalLoading, setGlobalLoading] = useState(true);
  const [prophetLoading, setProphetLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // 1. Fetch static aggregations (once)
  useEffect(() => {
    if (!user?.token) return;
    const headers = { Authorization: `Bearer ${user.token}` };
    
    Promise.allSettled([
      fetch(`${BACKEND}/api/forecast/early-warning`, { headers }).then(r => r.ok ? r.json() : Promise.reject()),
      fetch(`${BACKEND}/api/forecast/hotspots`, { headers }).then(r => r.ok ? r.json() : Promise.reject()),
      fetch(`${BACKEND}/api/forecast/crime-type`, { headers }).then(r => r.ok ? r.json() : Promise.reject()),
      fetch(`${BACKEND}/api/forecast/emerging-patterns`, { headers }).then(r => r.ok ? r.json() : Promise.reject()),
    ]).then(([a, h, c, ep]) => {
      if (a.status === "fulfilled") setAlerts(a.value.alerts || []);
      if (h.status === "fulfilled") setHotspots(h.value.predictions || []);
      if (c.status === "fulfilled") setCrimeForecasts(c.value.forecasts || []);
      if (ep.status === "fulfilled") setEmergingPatterns(ep.value.patterns || []);
      
      if (a.status === "rejected" && h.status === "rejected" && c.status === "rejected") {
        setError("Backend unreachable — check FastAPI server configuration.");
      }
    }).finally(() => setGlobalLoading(false));
  }, [user]);

  // 2. Fetch Prophet Forecast (whenever inputs change)
  useEffect(() => {
    if (!user?.token) return;
    setProphetLoading(true);
    
    const headers = { Authorization: `Bearer ${user.token}` };
    const queryParams = new URLSearchParams({
      days: days.toString(),
      ...(district !== "All Districts" && { district }),
      ...(crimeType !== "All Crimes" && { crime_type: crimeType })
    });

    fetch(`${BACKEND}/api/forecast/prophet?${queryParams.toString()}`, { headers })
      .then(r => r.ok ? r.json() : Promise.reject())
      .then(data => {
        setProphetData(data);
      })
      .catch(() => {
        console.error("Failed to load Prophet forecast");
      })
      .finally(() => setProphetLoading(false));
  }, [user, district, crimeType, days]);

  // Filter alerts by severity
  const filteredAlerts = useMemo(() => {
    if (warningFilter === "All") return alerts;
    return alerts.filter(a => a.severity === warningFilter);
  }, [alerts, warningFilter]);

  // Derive peak seasonality insights from Prophet coefficients
  const seasonalityInsights = useMemo(() => {
    if (!prophetData?.forecast || prophetData.forecast.length === 0) return null;
    
    // Find sample with max weekly offset
    const weekdays = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];
    let maxWeeklyVal = -999;
    let peakWdayIndex = 0;
    
    // Find sample with max yearly offset
    const months = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
    let maxYearlyVal = -999;
    let peakMonthIndex = 0;

    prophetData.forecast.forEach((f: any) => {
      if (f.weekly !== undefined && f.weekly > maxWeeklyVal) {
        maxWeeklyVal = f.weekly;
        // Parse day index (standard datetime parse is needed, but we can approximate by parsing date)
        const date = new Date(f.date);
        peakWdayIndex = date.getDay(); // 0 = Sunday, 1 = Monday
      }
      if (f.yearly !== undefined && f.yearly > maxYearlyVal) {
        maxYearlyVal = f.yearly;
        const date = new Date(f.date);
        peakMonthIndex = date.getMonth(); // 0 = Jan
      }
    });

    // Adjust getDay 0-indexed where 0 is Sunday
    const peakWday = weekdays[(peakWdayIndex + 6) % 7]; // Map Sunday back/forward
    const peakMonth = months[peakMonthIndex];

    return {
      peakWday,
      peakMonth,
      isFallback: !!prophetData.fallback
    };
  }, [prophetData]);

  // Format Recharts chart data (slice to only show recent 1 year of actuals + future for readability)
  const chartData = useMemo(() => {
    if (!prophetData?.forecast) return [];
    
    // The dataset starts from 2020-01-01 and ends in May 2026 + forecast days.
    // To make it readable, let's filter to start from 2025-01-01.
    return prophetData.forecast.filter((f: any) => {
      return new Date(f.date) >= new Date("2025-01-01");
    });
  }, [prophetData]);

  // Interaction helper: Click an emerging pattern to chart it
  const handleInspectPattern = (pPattern: any) => {
    setDistrict(pPattern.district);
    setCrimeType(pPattern.crime_type);
    setActiveTab("chart");
  };

  // Investigator role block
  if (user?.role === "investigator") return (
    <div className="flex items-center justify-center h-full p-6">
      <Card className="max-w-md w-full border-[rgba(255,180,171,0.3)] bg-[rgba(255,180,171,0.04)]">
        <CardContent className="pt-8 pb-8 text-center">
          <div className="text-4xl mb-3">🔒</div>
          <h2 className="text-base font-semibold text-[var(--on-surface)] mb-2">Access Restricted</h2>
          <p className="text-xs text-[var(--on-surface-variant)] leading-relaxed">
            Investigator accounts do not have clearance for predictive forecasting. Switch to Analyst role or contact a supervisor.
          </p>
        </CardContent>
      </Card>
    </div>
  );

  if (error) return (
    <div className="flex items-center justify-center h-full p-6">
      <Card className="max-w-md w-full">
        <CardContent className="pt-8 pb-8 text-center">
          <div className="text-4xl mb-3">⚠️</div>
          <h2 className="text-base font-semibold text-[var(--on-surface)] mb-2">Backend Unreachable</h2>
          <p className="text-xs text-[var(--on-surface-variant)] mb-4">{error}</p>
          <Button variant="ksp" size="sm" onClick={() => window.location.reload()}>Retry</Button>
        </CardContent>
      </Card>
    </div>
  );

  const criticalCount = alerts.filter((a: any) => a.severity === "Critical").length;

  return (
    <div className="p-4 flex flex-col gap-4 bg-[var(--surface)] min-h-screen animate-fade-slide">
      
      {/* ── Top Header ──────────────────────────────────────── */}
      <div className="flex items-center justify-between shrink-0">
        <div>
          <div className="eyebrow">Crime Forecasting & Intelligence</div>
          <h1 className="text-2xl font-extrabold text-[var(--on-surface)] tracking-tight">
            Predictive <span className="text-[var(--primary)]">Sentinel Console</span>
          </h1>
          <p className="text-xs text-[var(--on-surface-variant)] mt-0.5">
            AI-driven pattern recognition · Interactive seasonality forecasting · Repeat offender radar
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Badge variant="medium" className="h-6 gap-1 bg-[rgba(255,217,102,0.1)] text-[var(--ksp-amber)] border border-[rgba(255,217,102,0.3)]">
            <Zap size={11} className="fill-[var(--ksp-amber)]" />
            {criticalCount} Critical Threats
          </Badge>
          <Badge variant="info" className="h-6">KSP Model v2.3</Badge>
        </div>
      </div>

      <div className="grid grid-cols-12 gap-3 items-start">
        
        {/* ── Left Side: Controls & Insights (3 cols) ────────── */}
        <div className="col-span-3 flex flex-col gap-3">
          
          {/* Settings Card */}
          <Card className="border-[var(--border)]">
            <CardHeader className="py-3 px-4 border-b border-[rgba(0,0,0,0.05)]">
              <CardTitle className="text-xs font-mono uppercase tracking-wider text-[var(--primary)]">Forecast Parameterizer</CardTitle>
            </CardHeader>
            <CardContent className="p-4 space-y-3">
              
              {/* District Select */}
              <div className="space-y-1">
                <label className="text-[10px] font-mono uppercase text-[var(--outline)]">Jurisdiction</label>
                <Select value={district} onValueChange={setDistrict}>
                  <SelectTrigger className="h-9 text-xs">
                    <SelectValue placeholder="Select District" />
                  </SelectTrigger>
                  <SelectContent>
                    {DISTRICTS.map(d => (
                      <SelectItem key={d} value={d} className="text-xs">{d}</SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>

              {/* Crime Type Select */}
              <div className="space-y-1">
                <label className="text-[10px] font-mono uppercase text-[var(--outline)]">Crime Classification</label>
                <Select value={crimeType} onValueChange={setCrimeType}>
                  <SelectTrigger className="h-9 text-xs">
                    <SelectValue placeholder="Select Crime Category" />
                  </SelectTrigger>
                  <SelectContent>
                    {CRIME_TYPES.map(c => (
                      <SelectItem key={c} value={c} className="text-xs">{c}</SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>

              {/* Horizon Selector */}
              <div className="space-y-1">
                <label className="text-[10px] font-mono uppercase text-[var(--outline)]">Projection Horizon</label>
                <div className="grid grid-cols-3 gap-1">
                  {[30, 90, 180].map(h => (
                    <Button 
                      key={h}
                      variant={days === h ? "ksp" : "ksp-ghost"}
                      size="sm"
                      className="h-8 text-xs font-semibold"
                      onClick={() => setDays(h)}
                    >
                      {h} Days
                    </Button>
                  ))}
                </div>
              </div>

            </CardContent>
          </Card>

          {/* AI Insights Card */}
          <Card className="border-[var(--border)]">
            <CardHeader className="py-3 px-4 border-b border-[rgba(0,0,0,0.05)]">
              <CardTitle className="text-xs font-mono uppercase tracking-wider text-[var(--primary)]">Signal Analysis</CardTitle>
            </CardHeader>
            <CardContent className="p-4 space-y-4">
              {prophetLoading ? (
                <div className="space-y-3 py-2">
                  <Skeleton className="h-10 w-full" />
                  <Skeleton className="h-10 w-full" />
                  <Skeleton className="h-10 w-full" />
                </div>
              ) : prophetData ? (
                <>
                  <div className="p-2.5 rounded bg-[var(--surface-container-high)] flex items-center justify-between">
                    <div>
                      <div className="text-[9px] font-mono uppercase text-[var(--outline)]">Historical Basis</div>
                      <div className="text-sm font-bold font-data text-[var(--on-surface)] mt-0.5">
                        {Number(prophetData.base_count).toLocaleString()} cases
                      </div>
                    </div>
                    <Database size={16} className="text-[var(--primary)] opacity-60" />
                  </div>

                  <div className="p-2.5 rounded bg-[var(--surface-container-high)] flex items-center justify-between">
                    <div>
                      <div className="text-[9px] font-mono uppercase text-[var(--outline)]">Projected YoY Shift</div>
                      <div className="flex items-center gap-1 mt-0.5">
                        <span className={`text-sm font-bold font-data ${prophetData.yoy_trend_pct > 0 ? "text-[var(--error)]" : "text-[var(--ksp-green)]"}`}>
                          {prophetData.yoy_trend_pct > 0 ? "+" : ""}{prophetData.yoy_trend_pct}%
                        </span>
                        {prophetData.yoy_trend_pct > 0 ? (
                          <TrendingUp size={12} className="text-[var(--error)]" />
                        ) : (
                          <TrendingDown size={12} className="text-[var(--ksp-green)]" />
                        )}
                      </div>
                    </div>
                  </div>

                  {seasonalityInsights && (
                    <div className="space-y-2.5">
                      <div className="text-[9px] font-mono uppercase text-[var(--outline)]">Decomposed Seasonality Peaks</div>
                      <div className="grid grid-cols-2 gap-2 text-xs">
                        <div className="p-2 rounded bg-[var(--surface-container)] border border-[var(--outline-variant)]">
                          <div className="text-[8px] text-[var(--outline)] uppercase font-mono">Peak Weekday</div>
                          <div className="font-semibold mt-0.5 text-[var(--on-surface)] truncate">{seasonalityInsights.peakWday}</div>
                        </div>
                        <div className="p-2 rounded bg-[var(--surface-container)] border border-[var(--outline-variant)]">
                          <div className="text-[8px] text-[var(--outline)] uppercase font-mono">Peak Month</div>
                          <div className="font-semibold mt-0.5 text-[var(--on-surface)] truncate">{seasonalityInsights.peakMonth}</div>
                        </div>
                      </div>
                      
                      {seasonalityInsights.isFallback && (
                        <div className="flex items-start gap-1.5 p-2 rounded bg-amber-500/10 border border-amber-500/20 text-[10px] text-amber-800 leading-snug">
                          <Info size={12} className="shrink-0 mt-0.5 text-amber-700" />
                          <span>Forecasting using adaptive fallback algorithm due to highly sparse data.</span>
                        </div>
                      )}
                    </div>
                  )}
                </>
              ) : (
                <div className="text-center py-4 text-xs text-[var(--outline)] italic">
                  Select parameters to generate analytical signals.
                </div>
              )}
            </CardContent>
          </Card>
        </div>

        {/* ── Right Side: Main Tabs & Visuals (9 cols) ───────── */}
        <div className="col-span-9">
          
          <Tabs value={activeTab} onValueChange={setActiveTab} className="space-y-3">
            <div className="flex items-center justify-between bg-[var(--surface-container-high)] p-1 rounded-lg border border-[var(--outline-variant)]">
              <TabsList className="bg-transparent border-0 gap-1 p-0">
                <TabsTrigger value="radar" className="text-xs px-4 py-1.5 font-bold data-[state=active]:bg-[var(--surface)]">
                  <AlertTriangle size={12} className="mr-1.5" /> Early Warning Radar
                </TabsTrigger>
                <TabsTrigger value="chart" className="text-xs px-4 py-1.5 font-bold data-[state=active]:bg-[var(--surface)]">
                  <ChartIcon size={12} className="mr-1.5" /> AI Predictive Chart
                </TabsTrigger>
                <TabsTrigger value="patterns" className="text-xs px-4 py-1.5 font-bold data-[state=active]:bg-[var(--surface)]">
                  <TrendingUp size={12} className="mr-1.5" /> Emerging Patterns
                </TabsTrigger>
              </TabsList>

              {/* Contextual Toolbar inside Tabs header */}
              {activeTab === "radar" && (
                <div className="flex items-center gap-1.5 pr-2">
                  <span className="text-[10px] font-mono text-[var(--outline)] uppercase">Severity:</span>
                  {["All", "Critical", "High"].map(sev => (
                    <button 
                      key={sev}
                      onClick={() => setWarningFilter(sev)}
                      className={`px-2 py-0.5 rounded text-[10px] font-semibold border ${
                        warningFilter === sev 
                          ? "bg-[var(--primary)] text-white border-transparent"
                          : "bg-white text-[var(--on-surface-variant)] border-[var(--outline-variant)] hover:bg-[var(--surface-container-high)]"
                      }`}
                    >
                      {sev}
                    </button>
                  ))}
                </div>
              )}
            </div>

            {/* TAB 1: Early Warning Radar */}
            <TabsContent value="radar" className="m-0 focus-visible:ring-0">
              <Card className="border-[var(--border)] flex flex-col">
                <CardHeader className="py-3 px-4 border-b border-[rgba(0,0,0,0.05)] flex-row items-center justify-between space-y-0">
                  <div>
                    <CardTitle className="text-xs font-mono uppercase tracking-wider text-[var(--primary)]">Sentinel Threat Alerts</CardTitle>
                    <CardDescription className="text-[10px] mt-0.5">Active intelligence feeds highlighting recidivism, gang activity, and local hotspots.</CardDescription>
                  </div>
                  <Badge variant="medium" className="text-[9px]">{filteredAlerts.length} Warning Indicators</Badge>
                </CardHeader>
                <CardContent className="p-3">
                  <ScrollArea className="h-[430px] pr-2">
                    {globalLoading ? (
                      <div className="space-y-2">
                        {Array.from({ length: 4 }).map((_, i) => <Skeleton key={i} className="h-24 rounded-lg" />)}
                      </div>
                    ) : filteredAlerts.length === 0 ? (
                      <div className="text-center py-20 text-[var(--outline)] text-xs">
                        <Shield size={36} className="mx-auto mb-3 opacity-25" />
                        No active warnings found for selected severity.
                      </div>
                    ) : (
                      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                        {filteredAlerts.map((alert, i) => {
                          const isCritical = alert.severity === "Critical";
                          const isHigh = alert.severity === "High";
                          return (
                            <div 
                              key={i} 
                              className={`rounded-lg border p-3.5 flex flex-col justify-between transition-all hover:shadow-md ${
                                isCritical ? "border-[rgba(180,35,24,0.25)] bg-[rgba(180,35,24,0.02)]" :
                                isHigh     ? "border-[rgba(183,121,31,0.25)] bg-[rgba(183,121,31,0.02)]" :
                                             "border-[var(--outline-variant)] bg-[var(--surface-container-low)]"
                              }`}
                            >
                              <div>
                                <div className="flex items-center gap-1.5 mb-2">
                                  <AlertTriangle size={13} className={isCritical ? "text-[var(--error)]" : isHigh ? "text-[var(--ksp-amber)]" : "text-[var(--primary)]"} />
                                  <span className="text-xs font-bold text-[var(--on-surface)] truncate max-w-[190px]">{alert.title}</span>
                                  <Badge 
                                    variant={isCritical ? "critical" : isHigh ? "high" : "medium"} 
                                    className="text-[8px] ml-auto"
                                  >
                                    {alert.severity}
                                  </Badge>
                                </div>
                                
                                <p className="text-[11px] text-[var(--on-surface-variant)] leading-normal mb-3">
                                  {alert.description}
                                </p>
                              </div>

                              <div className="space-y-2">
                                {alert.action && (
                                  <div className="px-2 py-1.5 rounded bg-[var(--surface-dim)] border border-[var(--outline-variant)]">
                                    <div className="text-[8px] font-mono text-[var(--outline)] uppercase">Tactical Action Recommendation</div>
                                    <p className="text-[10px] text-[var(--on-surface)] font-medium mt-0.5">
                                      {alert.action}
                                    </p>
                                  </div>
                                )}
                                <div className="text-[8px] font-mono text-[var(--outline)] text-right">
                                  LAST INCIDENT: {alert.last_seen}
                                </div>
                              </div>
                            </div>
                          );
                        })}
                      </div>
                    )}
                  </ScrollArea>
                </CardContent>
              </Card>
            </TabsContent>

            {/* TAB 2: AI Predictive Chart */}
            <TabsContent value="chart" className="m-0 focus-visible:ring-0">
              <Card className="border-[var(--border)]">
                <CardHeader className="py-3 px-4 border-b border-[rgba(0,0,0,0.05)]">
                  <div className="flex items-center justify-between">
                    <div>
                      <CardTitle className="text-xs font-mono uppercase tracking-wider text-[var(--primary)]">
                        Timeline Forecast: {district} · {crimeType}
                      </CardTitle>
                      <CardDescription className="text-[10px] mt-0.5">
                        Prophet AI fit showing 30-day smoothed crime rate (actuals) mapped against the forecast window (yellow).
                      </CardDescription>
                    </div>
                    {prophetLoading && (
                      <div className="flex items-center gap-1 text-[11px] text-[var(--primary)] font-semibold">
                        <Loader2 size={12} className="animate-spin" />
                        Updating Model...
                      </div>
                    )}
                  </div>
                </CardHeader>
                
                <CardContent className="p-4 relative">
                  <div className="h-[310px] w-full">
                    {prophetLoading && !prophetData ? (
                      <div className="flex flex-col items-center justify-center h-full gap-2">
                        <Loader2 size={24} className="animate-spin text-[var(--primary)]" />
                        <span className="text-xs text-[var(--outline)]">Fitting Prophet time-series parameters...</span>
                      </div>
                    ) : chartData.length === 0 ? (
                      <div className="flex items-center justify-center h-full text-xs text-[var(--outline)] italic">
                        No forecasting data loaded.
                      </div>
                    ) : (
                      <ResponsiveContainer width="100%" height="100%">
                        <LineChart data={chartData} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
                          <CartesianGrid stroke="#e3eaf1" strokeDasharray="3 3" />
                          <XAxis 
                            dataKey="date" 
                            tickFormatter={(str) => {
                              const d = new Date(str);
                              return d.toLocaleDateString("en-US", { month: "short", year: "2-digit" });
                            }}
                            tick={{ fill: "#526070", fontSize: 10 }}
                            axisLine={false}
                            tickLine={false}
                          />
                          <YAxis 
                            tick={{ fill: "#526070", fontSize: 10 }} 
                            axisLine={false} 
                            tickLine={false} 
                          />
                          <Tooltip 
                            contentStyle={{ background: "#ffffff", border: "1px solid var(--outline-variant)", borderRadius: "6px" }}
                            labelStyle={{ fontSize: "10px", fontWeight: "bold", fontFamily: "var(--font-data)", color: "var(--on-surface-variant)" }}
                            itemStyle={{ fontSize: "11px", padding: "1px 0" }}
                            labelFormatter={(str) => `DATE: ${str}`}
                          />
                          <Legend wrapperStyle={{ fontSize: "10px", marginTop: "10px" }} />
                          
                          <Line 
                            type="monotone" 
                            dataKey="actual" 
                            stroke="var(--primary)" 
                            strokeWidth={2.5} 
                            dot={false} 
                            name="Actual (30d MA)" 
                          />
                          
                          <Line 
                            type="monotone" 
                            dataKey="predicted" 
                            stroke="#d97706" 
                            strokeWidth={2} 
                            dot={false} 
                            name="AI Predicted Rate" 
                          />
                          
                          <Line 
                            type="monotone" 
                            dataKey="predicted_upper" 
                            stroke="#f59e0b" 
                            strokeWidth={1} 
                            strokeDasharray="4 4"
                            dot={false} 
                            name="Confidence Upper Limit" 
                          />

                          <Line 
                            type="monotone" 
                            dataKey="predicted_lower" 
                            stroke="#f59e0b" 
                            strokeWidth={1} 
                            strokeDasharray="4 4"
                            dot={false} 
                            name="Confidence Lower Limit" 
                          />
                        </LineChart>
                      </ResponsiveContainer>
                    )}
                  </div>

                  <div className="mt-4 grid grid-cols-3 gap-2 text-center text-xs">
                    <div className="p-2 bg-[var(--surface-container-high)] rounded">
                      <div className="text-[9px] font-mono text-[var(--outline)] uppercase">Forecast Confidence</div>
                      <div className="font-semibold text-[var(--on-surface)] mt-0.5">85% Range Boundary</div>
                    </div>
                    <div className="p-2 bg-[var(--surface-container-high)] rounded">
                      <div className="text-[9px] font-mono text-[var(--outline)] uppercase">Seasonality Period</div>
                      <div className="font-semibold text-[var(--on-surface)] mt-0.5">Weekly + Yearly Cycle</div>
                    </div>
                    <div className="p-2 bg-[var(--surface-container-high)] rounded">
                      <div className="text-[9px] font-mono text-[var(--outline)] uppercase">Data Ingest Version</div>
                      <div className="font-semibold text-[var(--on-surface)] mt-0.5">Sentinel Ingest v100k</div>
                    </div>
                  </div>
                </CardContent>
              </Card>
            </TabsContent>

            {/* TAB 3: Emerging Crime Patterns */}
            <TabsContent value="patterns" className="m-0 focus-visible:ring-0">
              <Card className="border-[var(--border)] flex flex-col">
                <CardHeader className="py-3 px-4 border-b border-[rgba(0,0,0,0.05)]">
                  <CardTitle className="text-xs font-mono uppercase tracking-wider text-[var(--primary)]">
                    Accelerating Crime Concentrations
                  </CardTitle>
                  <CardDescription className="text-[10px] mt-0.5">
                    Analyzes case volume shifts comparing the current 6 months vs prior 6 months. Sorts by AI acceleration score to prioritize emerging threats.
                  </CardDescription>
                </CardHeader>
                <CardContent className="p-0">
                  <ScrollArea className="h-[430px] pr-2">
                    {globalLoading ? (
                      <div className="p-4 space-y-2">
                        {Array.from({ length: 5 }).map((_, i) => <Skeleton key={i} className="h-10 w-full" />)}
                      </div>
                    ) : emergingPatterns.length === 0 ? (
                      <div className="text-center py-20 text-[var(--outline)] text-xs">
                        No significant emerging patterns detected in recent records.
                      </div>
                    ) : (
                      <div className="overflow-x-auto">
                        <table className="w-full text-left border-collapse text-xs">
                          <thead>
                            <tr className="bg-[var(--surface-container-high)] font-mono text-[9px] text-[var(--outline)] uppercase border-b border-[var(--outline-variant)]">
                              <th className="py-2.5 px-4 font-bold">District Location</th>
                              <th className="py-2.5 px-4 font-bold">Crime Type</th>
                              <th className="py-2.5 px-4 font-bold text-center">Past 6M Count</th>
                              <th className="py-2.5 px-4 font-bold text-center">Recent 6M Count</th>
                              <th className="py-2.5 px-4 font-bold text-right">YoY Surge</th>
                              <th className="py-2.5 px-4 font-bold text-right">Acceleration Score</th>
                              <th className="py-2.5 px-4 text-center font-bold">Interactive</th>
                            </tr>
                          </thead>
                          <tbody className="divide-y divide-[var(--outline-variant)]">
                            {emergingPatterns.map((pattern, idx) => (
                              <tr key={idx} className="hover:bg-[var(--surface-container-high)]/50 transition-colors">
                                <td className="py-3 px-4 font-bold text-[var(--on-surface)]">{pattern.district}</td>
                                <td className="py-3 px-4 font-medium text-[var(--on-surface-variant)]">{pattern.crime_type}</td>
                                <td className="py-3 px-4 text-center font-data text-[var(--outline)]">{pattern.prior_count}</td>
                                <td className="py-3 px-4 text-center font-data font-semibold text-[var(--on-surface)]">{pattern.recent_count}</td>
                                <td className="py-3 px-4 text-right">
                                  <Badge variant="critical" className="text-[9px] font-mono font-bold bg-red-500/10 text-red-600 border border-red-500/20">
                                    +{pattern.growth_percent}%
                                  </Badge>
                                </td>
                                <td className="py-3 px-4 text-right font-data font-bold text-[var(--error)]">
                                  {pattern.acceleration_score}
                                </td>
                                <td className="py-3 px-4 text-center">
                                  <Button
                                    variant="ksp-ghost"
                                    size="sm"
                                    className="h-6 px-2 text-[10px] gap-1 font-semibold border border-[var(--outline-variant)]"
                                    onClick={() => handleInspectPattern(pattern)}
                                  >
                                    Chart <ArrowRight size={10} />
                                  </Button>
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    )}
                  </ScrollArea>
                </CardContent>
              </Card>
            </TabsContent>
          </Tabs>

        </div>

      </div>

    </div>
  );
}
