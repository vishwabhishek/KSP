"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  BarChart3,
  ChevronUp,
  Folder,
  LayoutDashboard,
  Lock,
  LogOut,
  MessageSquare,
  Network,
  Shield,
  TrendingUp,
  Users,
} from "lucide-react";
import { useAuth } from "@/components/AuthWrapper";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from "@/components/ui/tooltip";
import { cn } from "@/lib/utils";

const navItems = [
  { href: "/", icon: LayoutDashboard, label: "Overview" },
  { href: "/chat", icon: MessageSquare, label: "AI Desk", badge: "RAG" },
  { href: "/analytics", icon: BarChart3, label: "Analytics" },
  { href: "/network", icon: Network, label: "Network" },
  { href: "/profiling", icon: Users, label: "Profiles" },
  { href: "/forecast", icon: TrendingUp, label: "Forecast", badge: "Analyst" },
  { href: "/cases", icon: Folder, label: "Cases" },
];

const roleLabels: Record<string, string> = {
  admin: "Administrator",
  supervisor: "Supervisor",
  analyst: "Analyst",
  investigator: "Investigator",
  policymaker: "Policymaker",
};

export default function Sidebar() {
  const pathname = usePathname();
  const { user, logout, changeRole } = useAuth();
  const initials = user?.username?.slice(0, 2).toUpperCase() || "KS";

  return (
    <TooltipProvider delayDuration={150}>
      <aside className="sticky top-0 flex h-screen w-[248px] shrink-0 flex-col border-r border-[var(--outline-variant)] bg-[var(--surface-container-low)]">
        <div className="border-b border-[var(--outline-variant)] px-4 py-4">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-[var(--primary)] text-[var(--on-primary)] shadow-sm">
              <Shield size={20} />
            </div>
            <div className="min-w-0">
              <div className="text-sm font-bold text-[var(--on-surface)]">KSP Intelligence</div>
              <div className="mt-0.5 text-xs text-[var(--on-surface-variant)]">Operations desk</div>
            </div>
          </div>
        </div>

        <nav className="flex-1 space-y-1 overflow-y-auto px-3 py-4">
          {navItems.map(({ href, icon: Icon, label, badge }) => {
            const active = pathname === href || (href !== "/" && pathname.startsWith(href));
            
            let restricted = false;
            let tooltipMsg = "";

            if (user?.role === "investigator" && href === "/forecast") {
              restricted = true;
              tooltipMsg = "Requires analyst access";
            } else if (user?.role === "policymaker") {
              const allowedForPolicy = ["/", "/analytics", "/forecast"];
              if (!allowedForPolicy.includes(href)) {
                restricted = true;
                tooltipMsg = "Restricted from viewing raw operational data (Data Protection Policy)";
              }
            }

            if (restricted) {
              return (
                <Tooltip key={href}>
                  <TooltipTrigger asChild>
                    <div className="flex cursor-not-allowed items-center gap-3 rounded-md px-3 py-2.5 text-sm text-[var(--outline)] opacity-70">
                      <Lock size={17} />
                      <span className="flex-1">{label}</span>
                      <Badge variant="secondary">Locked</Badge>
                    </div>
                  </TooltipTrigger>
                  <TooltipContent side="right">{tooltipMsg}</TooltipContent>
                </Tooltip>
              );
            }

            return (
              <Link key={href} href={href}>
                <div
                  className={cn(
                    "flex items-center gap-3 rounded-md px-3 py-2.5 text-sm transition-colors",
                    active
                      ? "bg-[var(--primary-container)] text-[var(--primary)]"
                      : "text-[var(--on-surface-variant)] hover:bg-[var(--accent)] hover:text-[var(--on-surface)]"
                  )}
                >
                  <Icon size={17} className="shrink-0" />
                  <span className="flex-1 font-medium">{label}</span>
                  {badge ? <Badge variant={active ? "medium" : "secondary"}>{badge}</Badge> : null}
                </div>
              </Link>
            );
          })}
        </nav>

        <div className="border-t border-[var(--outline-variant)] p-3">
          <div className="mb-3 rounded-lg border border-[var(--outline-variant)] bg-[var(--muted)] p-3">
            <div className="flex items-center gap-2 text-xs font-semibold text-[var(--on-surface)]">
              <span className="status-dot" />
              API monitored
            </div>
            <p className="mt-1 text-xs leading-5 text-[var(--on-surface-variant)]">
              Audit logging and role access are active for this terminal.
            </p>
          </div>

          <DropdownMenu>
            <DropdownMenuTrigger asChild>
              <Button variant="ghost" className="h-auto w-full justify-start gap-3 px-2 py-2">
                <Avatar className="h-8 w-8">
                  <AvatarFallback>{initials}</AvatarFallback>
                </Avatar>
                <div className="min-w-0 flex-1 text-left">
                  <div className="truncate text-sm font-semibold text-[var(--on-surface)]">{user?.username || "Officer"}</div>
                  <div className="truncate text-xs text-[var(--on-surface-variant)]">
                    {roleLabels[user?.role || "investigator"]}
                  </div>
                </div>
                <ChevronUp size={15} className="text-[var(--outline)]" />
              </Button>
            </DropdownMenuTrigger>
            <DropdownMenuContent side="top" align="start" className="w-56">
              <DropdownMenuLabel>Role view</DropdownMenuLabel>
              {["investigator", "analyst", "supervisor", "admin", "policymaker"].map((role) => (
                <DropdownMenuItem key={role} onClick={() => changeRole(role)}>
                  {roleLabels[role]}
                </DropdownMenuItem>
              ))}
              <DropdownMenuSeparator />
              <DropdownMenuItem onClick={logout} className="gap-2 text-[var(--error)]">
                <LogOut size={14} />
                Sign out
              </DropdownMenuItem>
            </DropdownMenuContent>
          </DropdownMenu>
        </div>
      </aside>
    </TooltipProvider>
  );
}
