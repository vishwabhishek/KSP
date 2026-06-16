"use client";

import { useEffect, useMemo, useState } from "react";
import { Bar, BarChart, CartesianGrid, Cell, Line, LineChart, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { BarChart3, MapPin, TrendingUp, Users } from "lucide-react";
import { useAuth } from "@/components/AuthWrapper";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { Skeleton } from "@/components/ui/skeleton";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { apiGet } from "@/lib/api";

type MonthlyPoint = { month: number; count: number; severe?: number };
type CrimeTypePoint = { crime_type: string; count: number };
type Hotspot = { location?: string; district?: string; total_crimes?: number; total?: number; critical?: number };
type Demographics = {
  age_groups?: { age_group: string; count: number }[];
  gender?: { gender: string; count: number }[];
  socio_economic?: { ses: string; count: number }[];
};
type Trends = {
  yoy_changes?: { major_crime: string; pct: number; cur?: number; prev?: number }[];
};
type Seasonal = {
  monthly?: MonthlyPoint[];
  crime_type_distribution?: CrimeTypePoint[];
  day_of_week?: { day: string; count: number }[];
};

const months = ["", "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const colors = ["#2454a6", "#197a83", "#2f855a", "#b7791f", "#b42318", "#6d5bd0"];

export default function AnalyticsPage() {
  const { user } = useAuth();
  const [trends, setTrends] = useState<Trends | null>(null);
  const [hotspots, setHotspots] = useState<Hotspot[]>([]);
  const [demographics, setDemographics] = useState<Demographics | null>(null);
  const [seasonal, setSeasonal] = useState<Seasonal | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!user?.token) return;
    setLoading(true);
    Promise.allSettled([
      apiGet<Trends>("/api/analytics/crime-trends", user.token),
      apiGet<{ hotspots?: Hotspot[] }>("/api/analytics/hotspots", user.token),
      apiGet<Demographics>("/api/analytics/demographics", user.token),
      apiGet<Seasonal>("/api/analytics/seasonal", user.token),
    ])
      .then(([trendResult, hotspotResult, demographicsResult, seasonalResult]) => {
        if (trendResult.status === "fulfilled") setTrends(trendResult.value);
        if (hotspotResult.status === "fulfilled") setHotspots((hotspotResult.value.hotspots || []).slice(0, 10));
        if (demographicsResult.status === "fulfilled") setDemographics(demographicsResult.value);
        if (seasonalResult.status === "fulfilled") setSeasonal(seasonalResult.value);
      })
      .finally(() => setLoading(false));
  }, [user]);

  const monthly = useMemo(
    () => (seasonal?.monthly || []).map((item) => ({ month: months[item.month] || String(item.month), total: item.count, severe: item.severe || 0 })),
    [seasonal]
  );
  const crimeTypes = useMemo(
    () => (seasonal?.crime_type_distribution || []).slice(0, 6).map((item) => ({ name: item.crime_type, value: item.count })),
    [seasonal]
  );
  const hotspotChart = hotspots.map((item) => ({
    location: (item.location || item.district || "Unknown").slice(0, 14),
    total: item.total_crimes || item.total || 0,
    critical: item.critical || 0,
  }));

  return (
    <div className="page-shell page-stack animate-fade-slide">
      <header className="page-header">
        <div>
          <div className="eyebrow">Crime analytics</div>
          <h1 className="page-title">Trends, hotspots, and demographics</h1>
          <p className="page-subtitle">
            Review statewide movement across monthly volume, high-pressure districts, accused demographics, and seasonal behavior.
          </p>
        </div>
        <Badge variant="medium">Karnataka 2024</Badge>
      </header>

      {loading ? (
        <div className="grid gap-4 lg:grid-cols-2">
          <Skeleton className="h-80 rounded-lg" />
          <Skeleton className="h-80 rounded-lg" />
        </div>
      ) : (
        <Tabs defaultValue="trends" className="space-y-4">
          <TabsList>
            <TabsTrigger value="trends">Trends</TabsTrigger>
            <TabsTrigger value="hotspots">Hotspots</TabsTrigger>
            <TabsTrigger value="demographics">Demographics</TabsTrigger>
            <TabsTrigger value="seasonal">Seasonal</TabsTrigger>
          </TabsList>

          <TabsContent value="trends" className="grid gap-4 xl:grid-cols-[1.2fr_0.8fr]">
            <Card>
              <CardHeader className="border-b border-[var(--outline-variant)]">
                <div className="flex items-center gap-2">
                  <TrendingUp className="h-4 w-4 text-[var(--primary)]" />
                  <CardTitle>Monthly volume</CardTitle>
                </div>
              </CardHeader>
              <CardContent className="p-4">
                <ResponsiveContainer width="100%" height={310}>
                  <LineChart data={monthly}>
                    <CartesianGrid stroke="#e3eaf1" />
                    <XAxis dataKey="month" tick={{ fill: "#526070", fontSize: 12 }} axisLine={false} tickLine={false} />
                    <YAxis tick={{ fill: "#526070", fontSize: 12 }} axisLine={false} tickLine={false} />
                    <Tooltip />
                    <Line type="monotone" dataKey="total" stroke="#2454a6" strokeWidth={2} dot={false} name="Total" />
                    <Line type="monotone" dataKey="severe" stroke="#b42318" strokeWidth={2} dot={false} name="Severe" />
                  </LineChart>
                </ResponsiveContainer>
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="border-b border-[var(--outline-variant)]">
                <CardTitle>Year-over-year movement</CardTitle>
              </CardHeader>
              <CardContent className="space-y-4 p-4">
                {(trends?.yoy_changes || []).slice(0, 8).map((item) => {
                  const positive = item.pct > 0;
                  return (
                    <div key={item.major_crime}>
                      <div className="mb-2 flex items-center justify-between gap-3">
                        <span className="truncate text-sm font-medium text-[var(--on-surface)]">{item.major_crime}</span>
                        <Badge variant={positive ? "critical" : "low"}>{positive ? "+" : ""}{item.pct.toFixed(1)}%</Badge>
                      </div>
                      <Progress value={Math.min(100, Math.abs(item.pct))} />
                    </div>
                  );
                })}
              </CardContent>
            </Card>
          </TabsContent>

          <TabsContent value="hotspots" className="grid gap-4 xl:grid-cols-[1fr_0.8fr]">
            <Card>
              <CardHeader className="border-b border-[var(--outline-variant)]">
                <div className="flex items-center gap-2">
                  <MapPin className="h-4 w-4 text-[var(--ksp-amber)]" />
                  <CardTitle>Top districts</CardTitle>
                </div>
              </CardHeader>
              <CardContent className="p-4">
                <ResponsiveContainer width="100%" height={330}>
                  <BarChart data={hotspotChart} layout="vertical">
                    <CartesianGrid stroke="#e3eaf1" horizontal={false} />
                    <XAxis type="number" tick={{ fill: "#526070", fontSize: 12 }} axisLine={false} tickLine={false} />
                    <YAxis type="category" dataKey="location" tick={{ fill: "#526070", fontSize: 12 }} axisLine={false} tickLine={false} width={100} />
                    <Tooltip />
                    <Bar dataKey="total" fill="#2454a6" radius={[0, 6, 6, 0]} name="Total" />
                    <Bar dataKey="critical" fill="#b42318" radius={[0, 6, 6, 0]} name="Critical" />
                  </BarChart>
                </ResponsiveContainer>
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="border-b border-[var(--outline-variant)]">
                <CardTitle>Crime mix</CardTitle>
              </CardHeader>
              <CardContent className="p-4">
                <ResponsiveContainer width="100%" height={260}>
                  <PieChart>
                    <Pie data={crimeTypes} dataKey="value" nameKey="name" innerRadius={55} outerRadius={90}>
                      {crimeTypes.map((item, index) => <Cell key={item.name} fill={colors[index % colors.length]} />)}
                    </Pie>
                    <Tooltip />
                  </PieChart>
                </ResponsiveContainer>
                <div className="mt-2 grid gap-2">
                  {crimeTypes.map((item, index) => (
                    <div key={item.name} className="flex items-center gap-2 text-sm">
                      <span className="h-2.5 w-2.5 rounded-full" style={{ background: colors[index % colors.length] }} />
                      <span className="flex-1 truncate text-[var(--on-surface)]">{item.name}</span>
                      <span className="font-data text-xs text-[var(--on-surface-variant)]">{item.value.toLocaleString()}</span>
                    </div>
                  ))}
                </div>
              </CardContent>
            </Card>
          </TabsContent>

          <TabsContent value="demographics" className="grid gap-4 xl:grid-cols-3">
            <Card>
              <CardHeader className="border-b border-[var(--outline-variant)]">
                <div className="flex items-center gap-2">
                  <Users className="h-4 w-4 text-[var(--ksp-violet)]" />
                  <CardTitle>Accused age</CardTitle>
                </div>
              </CardHeader>
              <CardContent className="p-4">
                <ResponsiveContainer width="100%" height={230}>
                  <BarChart data={demographics?.age_groups || []}>
                    <CartesianGrid stroke="#e3eaf1" />
                    <XAxis dataKey="age_group" tick={{ fill: "#526070", fontSize: 12 }} axisLine={false} tickLine={false} />
                    <YAxis tick={{ fill: "#526070", fontSize: 12 }} axisLine={false} tickLine={false} />
                    <Tooltip />
                    <Bar dataKey="count" fill="#6d5bd0" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="border-b border-[var(--outline-variant)]">
                <CardTitle>Gender distribution</CardTitle>
              </CardHeader>
              <CardContent className="space-y-4 p-4">
                {(demographics?.gender || []).map((item, index, arr) => {
                  const max = Math.max(...arr.map((entry) => entry.count), 1);
                  return (
                    <div key={item.gender}>
                      <div className="mb-2 flex justify-between text-sm">
                        <span>{item.gender}</span>
                        <span className="font-data text-xs text-[var(--on-surface-variant)]">{item.count.toLocaleString()}</span>
                      </div>
                      <Progress value={(item.count / max) * 100} />
                    </div>
                  );
                })}
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="border-b border-[var(--outline-variant)]">
                <CardTitle>Socio-economic background</CardTitle>
              </CardHeader>
              <CardContent className="space-y-4 p-4">
                {(demographics?.socio_economic || []).slice(0, 5).map((item, index, arr) => {
                  const max = Math.max(...arr.map((entry) => entry.count), 1);
                  return (
                    <div key={item.ses}>
                      <div className="mb-2 flex justify-between text-sm">
                        <span>{item.ses}</span>
                        <span className="font-data text-xs text-[var(--on-surface-variant)]">{item.count.toLocaleString()}</span>
                      </div>
                      <Progress value={(item.count / max) * 100} />
                    </div>
                  );
                })}
              </CardContent>
            </Card>
          </TabsContent>

          <TabsContent value="seasonal">
            <Card>
              <CardHeader className="border-b border-[var(--outline-variant)]">
                <div className="flex items-center gap-2">
                  <BarChart3 className="h-4 w-4 text-[var(--ksp-cyan)]" />
                  <CardTitle>Day-of-week distribution</CardTitle>
                </div>
              </CardHeader>
              <CardContent className="grid gap-3 p-4 md:grid-cols-7">
                {(seasonal?.day_of_week || []).map((item, index, arr) => {
                  const max = Math.max(...arr.map((entry) => entry.count), 1);
                  return (
                    <div key={item.day} className="rounded-lg border border-[var(--outline-variant)] bg-[var(--muted)] p-3">
                      <div className="text-sm font-semibold text-[var(--on-surface)]">{item.day}</div>
                      <div className="mt-2 font-data text-xl font-bold text-[var(--primary)]">{item.count.toLocaleString()}</div>
                      <Progress value={(item.count / max) * 100} className="mt-3 h-1.5" />
                    </div>
                  );
                })}
              </CardContent>
            </Card>
          </TabsContent>
        </Tabs>
      )}
    </div>
  );
}
