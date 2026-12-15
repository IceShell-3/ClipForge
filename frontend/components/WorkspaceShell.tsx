"use client";

import type { ReactNode } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  BarChart3,
  Cpu,
  Film,
  LayoutDashboard,
  ListVideo,
  Scissors,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { useWorkspace } from "@/components/WorkspaceProvider";

type NavTab =
  | "dashboard"
  | "media"
  | "studio"
  | "queue"
  | "analysis"
  | "campaigns"
  | "analytics";

export function WorkspaceShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const { capabilities, media, projects, renders, backendError, retryBackend } = useWorkspace();

  const navItems: Array<{
    id: NavTab;
    label: string;
    icon: typeof LayoutDashboard;
    badge?: string;
  }> = [
    { id: "dashboard", label: "Dashboard", icon: LayoutDashboard },
    { id: "media", label: "Media Library", icon: Film, badge: String(media.length) },
    { id: "studio", label: "Project Studio", icon: Scissors, badge: String(projects.length) },
    {
      id: "queue",
      label: "Render Queue",
      icon: ListVideo,
      badge: renders.filter((r) => r.status === "running" || r.status === "queued").length
        ? `${renders.filter((r) => r.status === "running" || r.status === "queued").length} active`
        : String(renders.length),
    },
    { id: "analysis", label: "AI Analysis", icon: Sparkles },
    { id: "campaigns", label: "Campaigns", icon: ShieldCheck, badge: "Ph 4" },
    { id: "analytics", label: "Analytics & Earnings", icon: BarChart3, badge: "Ph 5" },
  ];

  return (
    <div className="flex min-h-screen bg-background text-foreground">
      <aside className="flex w-64 shrink-0 flex-col border-r border-border bg-card/60">
        <div className="flex items-center justify-between border-b border-border px-4 py-4">
          <div>
            <div className="text-base font-bold tracking-tight">ClipForge AI</div>
            <div className="text-[11px] text-muted-foreground">Local Clipping Studio v0.1</div>
          </div>
          <Badge variant="default">Ph 1</Badge>
        </div>

        <nav className="flex-1 space-y-1 p-3" aria-label="Primary navigation">
          {navItems.map((item) => {
            const Icon = item.icon;
            const href = item.id === "dashboard" ? "/" : `/${item.id}`;
            const active = pathname === href || (href !== "/" && pathname.startsWith(href));
            return (
              <Link
                key={item.id}
                href={href}
                className={`flex w-full items-center justify-between rounded-md px-3 py-2 text-sm transition-colors ${
                  active
                    ? "bg-primary text-primary-foreground font-medium"
                    : "text-muted-foreground hover:bg-accent hover:text-foreground"
                }`}
              >
                <span className="flex items-center gap-2.5">
                  <Icon className="h-4 w-4" />
                  {item.label}
                </span>
                {item.badge && (
                  <span
                    className={`rounded px-1.5 py-0.5 text-[10px] font-medium ${
                      active ? "bg-white/20 text-white" : "bg-secondary text-muted-foreground"
                    }`}
                  >
                    {item.badge}
                  </span>
                )}
              </Link>
            );
          })}
        </nav>

        <div className="border-t border-border p-3 text-xs">
          <div className="flex items-center gap-2 text-muted-foreground">
            <Cpu className="h-3.5 w-3.5 text-indigo-400" />
            <span className="truncate">
              {capabilities
                ? `${capabilities.encoders.recommended} · ${capabilities.gpus[0]?.name ?? "CPU"}`
                : "Detecting hardware…"}
            </span>
          </div>
        </div>
      </aside>

      <main className="flex-1 overflow-auto p-6 lg:p-8">
        {backendError && (
          <div
            role="alert"
            className="mb-6 flex items-center justify-between gap-4 rounded-md border border-red-500/40 bg-red-500/10 px-4 py-3 text-sm text-red-300"
          >
            <span>Backend connection issue: {backendError}</span>
            <button
              type="button"
              onClick={retryBackend}
              className="rounded border border-red-400/40 px-2.5 py-1 text-xs font-medium hover:bg-red-500/20"
            >
              Retry
            </button>
          </div>
        )}

        {children}
      </main>
    </div>
  );
}