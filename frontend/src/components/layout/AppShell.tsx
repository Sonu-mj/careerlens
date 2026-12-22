import { useEffect, useState, type ReactNode } from "react";
import { Link, NavLink, useLocation, useNavigate } from "react-router-dom";
import {
  BriefcaseBusiness,
  Compass,
  FileSearch,
  History,
  LayoutDashboard,
  LogOut,
  Menu,
  MessageSquare,
  Radar,
  Settings,
  Sparkles,
  X,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Separator } from "@/components/ui/feedback";
import { useAuth } from "@/hooks/useAuth";
import { cn } from "@/lib/utils";
import { fetchBackendHealth } from "@/services/healthService";

interface NavItem {
  to: string;
  label: string;
  icon: typeof LayoutDashboard;
  badge?: string;
}

const NAV_ITEMS: NavItem[] = [
  { to: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
  { to: "/analyze", label: "Resume Analysis", icon: FileSearch },
  { to: "/jobs", label: "Job Matching", icon: BriefcaseBusiness },
  { to: "/skill-gaps", label: "Skill Gaps", icon: Radar },
  { to: "/roadmap", label: "Career Roadmap", icon: Compass },
  { to: "/assistant", label: "AI Assistant", icon: MessageSquare },
  { to: "/history", label: "History & Reports", icon: History },
  { to: "/settings", label: "Settings", icon: Settings },
];

export function AppShell({
  title,
  subtitle,
  children,
}: {
  title: string;
  subtitle: string;
  children: ReactNode;
}) {
  const [mobileOpen, setMobileOpen] = useState(false);
  const [apiStatus, setApiStatus] = useState<"checking" | "online" | "offline">("checking");
  const location = useLocation();
  const navigate = useNavigate();
  const { user, logout } = useAuth();

  const handleLogout = async () => {
    await logout();
    navigate("/login");
  };

  useEffect(() => {
    setMobileOpen(false);
  }, [location.pathname]);

  useEffect(() => {
    let active = true;
    fetchBackendHealth()
      .then((res) => {
        if (active) {
          setApiStatus(res.status === "ok" ? "online" : "offline");
        }
      })
      .catch(() => {
        if (active) {
          setApiStatus("offline");
        }
      });
    return () => {
      active = false;
    };
  }, []);

  const sidebarContent = (
    <div className="flex h-full flex-col bg-slate-950 text-slate-100">
      <div className="flex items-center justify-between px-5 py-5">
        <Link to="/" className="flex items-center gap-2.5 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-400 rounded-md">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-indigo-600 text-white shadow-sm">
            <Sparkles className="h-5 w-5" aria-hidden="true" />
          </div>
          <div>
            <span className="block text-sm font-semibold tracking-tight text-white">
              CareerLens AI
            </span>
            <span className="block text-[11px] text-slate-400">CareerLens Workspace</span>
          </div>
        </Link>
        <Button
          type="button"
          variant="ghost"
          size="icon"
          className="text-slate-300 hover:bg-slate-800 hover:text-white lg:hidden"
          onClick={() => setMobileOpen(false)}
          aria-label="Close navigation menu"
        >
          <X className="h-5 w-5" />
        </Button>
      </div>

      <Separator className="bg-slate-800" />

      <nav aria-label="Primary workspace navigation" className="flex-1 space-y-1 px-3 py-4">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          return (
            <NavLink
              key={item.to}
              to={item.to}
              className={({ isActive }) =>
                cn(
                  "flex items-center justify-between rounded-lg px-3 py-2.5 text-sm font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-400",
                  isActive
                    ? "bg-indigo-600 text-white shadow-sm"
                    : "text-slate-300 hover:bg-slate-900 hover:text-white",
                )
              }
            >
              <span className="flex items-center gap-3">
                <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                {item.label}
              </span>
            </NavLink>
          );
        })}
      </nav>

      <div className="border-t border-slate-800 p-4">
        <div className="rounded-lg bg-slate-900/90 p-3 text-xs text-slate-300">
          {user ? (
            <>
              <p className="truncate font-medium text-slate-100">{user.full_name}</p>
              <p className="mt-0.5 truncate text-slate-400">{user.email}</p>
              <Button
                type="button"
                size="sm"
                variant="outline"
                onClick={handleLogout}
                className="mt-3 h-8 w-full border-slate-700 bg-transparent text-xs text-slate-200 hover:bg-slate-800 hover:text-white"
              >
                <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
                Sign Out
              </Button>
            </>
          ) : (
            <>
              <p className="font-medium text-slate-100">Account Session</p>
              <p className="mt-1 text-slate-400">Sign in to access your saved analyses.</p>
              <div className="mt-3 flex gap-2">
                <Button asChild size="sm" variant="secondary" className="h-7 flex-1 text-xs">
                  <Link to="/login">Sign In</Link>
                </Button>
                <Button asChild size="sm" variant="outline" className="h-7 flex-1 border-slate-700 bg-transparent text-xs text-slate-200 hover:bg-slate-800 hover:text-white">
                  <Link to="/register">Register</Link>
                </Button>
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-background">
      {/* Desktop Sidebar */}
      <aside className="hidden w-64 shrink-0 border-r border-slate-800 lg:block">
        <div className="sticky top-0 h-screen">{sidebarContent}</div>
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden" role="dialog" aria-modal="true" aria-label="Mobile navigation">
          <div
            className="fixed inset-0 bg-slate-950/60 backdrop-blur-xs"
            onClick={() => setMobileOpen(false)}
          />
          <div className="relative z-10 w-72 max-w-[85vw]">{sidebarContent}</div>
        </div>
      )}

      {/* Main Content */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between border-b border-border bg-card/95 px-4 backdrop-blur-sm sm:px-6">
          <div className="flex items-center gap-3">
            <Button
              type="button"
              variant="ghost"
              size="icon"
              className="lg:hidden"
              onClick={() => setMobileOpen(true)}
              aria-label="Open navigation menu"
            >
              <Menu className="h-5 w-5" />
            </Button>
            <div>
              <h1 className="text-base font-semibold text-foreground sm:text-lg">{title}</h1>
              <p className="hidden text-xs text-muted-foreground sm:block">{subtitle}</p>
            </div>
          </div>

          <div className="flex items-center gap-2.5">
            <Badge
              variant={
                apiStatus === "online"
                  ? "success"
                  : apiStatus === "offline"
                    ? "warning"
                    : "secondary"
              }
            >
              {apiStatus === "online"
                ? "API /health: Online"
                : apiStatus === "offline"
                  ? "API /health: Offline"
                  : "Checking API..."}
            </Badge>
            <Button asChild variant="outline" size="sm" className="hidden sm:inline-flex">
              <Link to="/">Overview</Link>
            </Button>
          </div>
        </header>

        <main className="mx-auto w-full max-w-6xl flex-1 space-y-6 p-4 sm:p-6 lg:p-8">
          {children}
        </main>
      </div>
    </div>
  );
}
