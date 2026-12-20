import React, { useMemo, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { motion } from "framer-motion";
import {
  LayoutDashboard,
  Users,
  BookOpen,
  Target,
  ClipboardCheck,
  ScanText,
  Grid3X3,
  BarChart3,
  BrainCircuit,
  Sparkles,
  FileSpreadsheet,
  HardDrive,
  Workflow,
  Settings,
  ShieldCheck,
  Bell,
  Search,
  Sun,
  Moon,
  ChevronLeft,
  ChevronRight,
  LogOut,
  Menu,
  X,
  User as UserIcon,
  Check,
  TrendingUp,
} from "lucide-react";
import { BrandLogo } from "@/components/BrandLogo";
import { Badge, cn } from "@/components/ui/Primitives";
import { useAuth } from "@/contexts/AuthContext";
import { useTheme } from "@/contexts/ThemeContext";
import { api } from "@/services/api";

interface NavItem {
  label: string;
  path: string;
  icon: React.FC<{ className?: string }>;
  roles?: Array<"admin" | "faculty" | "hod">;
  group: string;
}

const NAV_ITEMS: NavItem[] = [
  { label: "Dashboard", path: "/dashboard", icon: LayoutDashboard, group: "Overview" },
  { label: "Automation Wizard", path: "/workflow", icon: Workflow, group: "Overview" },
  { label: "AI Insights", path: "/insights", icon: Sparkles, group: "Overview" },
  { label: "Students", path: "/students", icon: Users, group: "Academics" },
  { label: "Courses & Faculty", path: "/courses", icon: BookOpen, group: "Academics" },
  { label: "CO / PO / PSO", path: "/outcomes", icon: Target, group: "Academics" },
  { label: "Assessments & Marks", path: "/assessments", icon: ClipboardCheck, group: "Data & OCR" },
  { label: "OCR Extraction", path: "/ocr", icon: ScanText, group: "Data & OCR" },
  { label: "CO-PO Mapping", path: "/mapping", icon: Grid3X3, group: "Analytics & R" },
  { label: "Attainment Engine", path: "/attainment", icon: BarChart3, group: "Analytics & R" },
  { label: "ML Predictions", path: "/ml", icon: BrainCircuit, group: "Analytics & R" },
  { label: "Continuous Improvement", path: "/improvements", icon: TrendingUp, group: "Governance" },
  { label: "Reports", path: "/reports", icon: FileSpreadsheet, group: "Governance" },
  { label: "Cloud Storage", path: "/storage", icon: HardDrive, group: "Governance" },
  { label: "Audit Logs", path: "/audit-logs", icon: ShieldCheck, roles: ["admin", "hod"], group: "System" },
  { label: "Settings", path: "/settings", icon: Settings, group: "System" },
];

export const AppLayout: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { user, logout } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const location = useLocation();
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");
  const [notifOpen, setNotifOpen] = useState(false);
  const [profileOpen, setProfileOpen] = useState(false);

  const { data: notifData } = useQuery({
    queryKey: ["notifications"],
    queryFn: async () => (await api.get("/notifications")).data,
    refetchInterval: 30000,
    enabled: Boolean(user),
  });

  const { data: storageStatus } = useQuery({
    queryKey: ["storage-status"],
    queryFn: async () => (await api.get("/storage/status")).data,
    enabled: Boolean(user),
  });

  const visibleNav = useMemo(
    () => NAV_ITEMS.filter((item) => !item.roles || (user && item.roles.includes(user.role))),
    [user]
  );

  const searchResults = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    if (!q) return [];
    return visibleNav.filter((item) => item.label.toLowerCase().includes(q) || item.group.toLowerCase().includes(q));
  }, [searchQuery, visibleNav]);

  const currentNav = visibleNav.find((i) => location.pathname.startsWith(i.path));

  const markAllRead = async () => {
    await api.post("/notifications/read-all");
    queryClient.invalidateQueries({ queryKey: ["notifications"] });
  };

  const handleLogout = async () => {
    await logout();
    navigate("/login");
  };

  const groups = Array.from(new Set(visibleNav.map((i) => i.group)));

  const renderSidebarLinks = (isMobile = false) => (
    <nav className="flex-1 overflow-y-auto px-3 py-4 space-y-5">
      {groups.map((grp) => (
        <div key={grp}>
          {(!collapsed || isMobile) && (
            <p className="px-2.5 mb-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-400 dark:text-slate-500">
              {grp}
            </p>
          )}
          <div className="space-y-0.5">
            {visibleNav
              .filter((i) => i.group === grp)
              .map((item) => {
                const active = location.pathname === item.path || location.pathname.startsWith(`${item.path}/`);
                const Icon = item.icon;
                return (
                  <Link
                    key={item.path}
                    to={item.path}
                    onClick={() => isMobile && setMobileOpen(false)}
                    title={collapsed && !isMobile ? item.label : undefined}
                    className={cn(
                      "flex items-center gap-3 rounded-lg px-2.5 py-2 text-sm font-medium transition-colors",
                      active
                        ? "bg-indigo-50 text-indigo-700 dark:bg-indigo-950/60 dark:text-indigo-300"
                        : "text-slate-600 hover:bg-slate-100 hover:text-slate-900 dark:text-slate-400 dark:hover:bg-slate-800/70 dark:hover:text-slate-100"
                    )}
                  >
                    <Icon className={cn("w-4 h-4 shrink-0", active ? "text-indigo-600 dark:text-indigo-400" : "text-slate-400")} />
                    {(!collapsed || isMobile) && <span className="truncate">{item.label}</span>}
                  </Link>
                );
              })}
          </div>
        </div>
      ))}
    </nav>
  );

  return (
    <div className="min-h-screen flex bg-[#F8FAFC] dark:bg-[#0F172A] text-[#0F172A] dark:text-slate-100">
      {/* Desktop Collapsible Sidebar */}
      <aside
        className={cn(
          "hidden lg:flex flex-col border-r border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-950 transition-all duration-200 shrink-0 sticky top-0 h-screen",
          collapsed ? "w-[70px]" : "w-64"
        )}
      >
        <div className="h-16 px-4 flex items-center justify-between border-b border-slate-100 dark:border-slate-800">
          <Link to="/dashboard">
            <BrandLogo collapsed={collapsed} />
          </Link>
          <button
            onClick={() => setCollapsed((c) => !c)}
            className="p-1.5 rounded-lg text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800 hover:text-slate-600"
            aria-label="Toggle sidebar"
          >
            {collapsed ? <ChevronRight className="w-4 h-4" /> : <ChevronLeft className="w-4 h-4" />}
          </button>
        </div>
        {renderSidebarLinks(false)}
        <div className="p-3 border-t border-slate-100 dark:border-slate-800">
          {!collapsed ? (
            <div className="rounded-lg bg-slate-50 dark:bg-slate-900 p-2.5 text-xs">
              <div className="flex items-center justify-between">
                <span className="font-medium text-slate-600 dark:text-slate-300">Storage Mode</span>
                <span className={cn("h-2 w-2 rounded-full", storageStatus?.cloud_connected ? "bg-emerald-500" : "bg-amber-500")} />
              </div>
              <p className="text-[11px] text-slate-500 dark:text-slate-400 mt-1 truncate">
                {storageStatus?.mode_label || "Local Mode"}
              </p>
            </div>
          ) : (
            <div className="flex justify-center" title={storageStatus?.mode_label || "Local Mode"}>
              <span className={cn("h-2.5 w-2.5 rounded-full", storageStatus?.cloud_connected ? "bg-emerald-500" : "bg-amber-500")} />
            </div>
          )}
        </div>
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div className="fixed inset-0 bg-slate-950/50" onClick={() => setMobileOpen(false)} />
          <div className="relative w-72 max-w-[85vw] bg-white dark:bg-slate-950 h-full flex flex-col border-r border-slate-200 dark:border-slate-800 z-10">
            <div className="h-16 px-4 flex items-center justify-between border-b border-slate-100 dark:border-slate-800">
              <BrandLogo />
              <button onClick={() => setMobileOpen(false)} className="p-1.5 rounded-lg text-slate-500">
                <X className="w-5 h-5" />
              </button>
            </div>
            {renderSidebarLinks(true)}
          </div>
        </div>
      )}

      {/* Main Content Shell */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Sticky Top Header */}
        <header className="sticky top-0 z-30 h-16 border-b border-slate-200 dark:border-slate-800 bg-white/90 dark:bg-slate-950/90 backdrop-blur-md px-4 sm:px-6 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3 min-w-0">
            <button
              onClick={() => setMobileOpen(true)}
              className="lg:hidden p-2 rounded-lg text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800"
              aria-label="Open menu"
            >
              <Menu className="w-5 h-5" />
            </button>
            <div className="flex items-center gap-2 text-xs sm:text-sm text-slate-500 dark:text-slate-400 truncate">
              <span className="hidden sm:inline font-medium text-slate-400">AMGOI Kolhapur</span>
              <span className="hidden sm:inline">/</span>
              <span className="font-semibold text-slate-900 dark:text-white truncate">
                {currentNav?.label || "OutcomeIQ"}
              </span>
            </div>
          </div>

          {/* Global Quick Navigation Search */}
          <div className="relative hidden md:block w-72 lg:w-80">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Jump to module (e.g., OCR, Mapping, ML)..."
              className="w-full h-9 pl-9 pr-3 rounded-lg border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 text-xs text-slate-800 dark:text-slate-200 focus:outline-none focus:ring-2 focus:ring-indigo-500/30"
            />
            {searchResults.length > 0 && (
              <div className="absolute left-0 right-0 mt-1.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 shadow-elevated py-1.5 z-50">
                {searchResults.map((res) => (
                  <button
                    key={res.path}
                    onClick={() => {
                      navigate(res.path);
                      setSearchQuery("");
                    }}
                    className="w-full px-3 py-2 text-left text-xs hover:bg-slate-50 dark:hover:bg-slate-800 flex items-center justify-between"
                  >
                    <span className="font-medium text-slate-800 dark:text-slate-200">{res.label}</span>
                    <span className="text-[11px] text-slate-400">{res.group}</span>
                  </button>
                ))}
              </div>
            )}
          </div>

          {/* Right Controls: Theme, Notifications, Profile */}
          <div className="flex items-center gap-2">
            <button
              onClick={toggleTheme}
              className="p-2 rounded-lg text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800 dark:text-slate-400"
              title="Toggle light/dark mode"
              aria-label="Toggle theme"
            >
              {theme === "dark" ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
            </button>

            {/* Notifications */}
            <div className="relative">
              <button
                onClick={() => {
                  setNotifOpen((o) => !o);
                  setProfileOpen(false);
                }}
                className="relative p-2 rounded-lg text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800 dark:text-slate-400"
                aria-label="Notifications"
              >
                <Bell className="w-4 h-4" />
                {(notifData?.unread_count || 0) > 0 && (
                  <span className="absolute top-1.5 right-1.5 h-2 w-2 rounded-full bg-indigo-600" />
                )}
              </button>

              {notifOpen && (
                <div className="absolute right-0 mt-2 w-80 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 shadow-elevated z-50">
                  <div className="px-4 py-3 border-b border-slate-100 dark:border-slate-800 flex items-center justify-between">
                    <span className="text-xs font-semibold">Notifications ({notifData?.unread_count || 0})</span>
                    <button onClick={markAllRead} className="text-[11px] text-indigo-600 hover:underline flex items-center gap-1">
                      <Check className="w-3 h-3" /> Mark all read
                    </button>
                  </div>
                  <div className="max-h-72 overflow-y-auto divide-y divide-slate-100 dark:divide-slate-800">
                    {(notifData?.items || []).length === 0 ? (
                      <p className="p-4 text-xs text-slate-500 text-center">No notifications yet.</p>
                    ) : (
                      (notifData?.items || []).slice(0, 8).map((n: any) => (
                        <div
                          key={n.id}
                          onClick={() => {
                            setNotifOpen(false);
                            if (n.link_url) navigate(n.link_url);
                          }}
                          className={cn(
                            "p-3 text-xs cursor-pointer hover:bg-slate-50 dark:hover:bg-slate-800/60",
                            !n.is_read && "bg-indigo-50/40 dark:bg-indigo-950/20"
                          )}
                        >
                          <p className="font-semibold text-slate-900 dark:text-slate-100">{n.title}</p>
                          <p className="text-slate-500 dark:text-slate-400 mt-0.5 line-clamp-2">{n.message}</p>
                        </div>
                      ))
                    )}
                  </div>
                </div>
              )}
            </div>

            {/* User Profile Dropdown */}
            <div className="relative">
              <button
                onClick={() => {
                  setProfileOpen((o) => !o);
                  setNotifOpen(false);
                }}
                className="flex items-center gap-2.5 pl-2 pr-2.5 py-1.5 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors"
              >
                <div className="h-7 w-7 rounded-full bg-indigo-600 text-white text-xs font-semibold flex items-center justify-center">
                  {user?.profile?.full_name?.slice(0, 2).toUpperCase() || "OI"}
                </div>
                <div className="hidden sm:flex flex-col items-start leading-tight">
                  <span className="text-xs font-semibold text-slate-800 dark:text-slate-100 max-w-[130px] truncate">
                    {user?.profile?.full_name || user?.email}
                  </span>
                  <span className="text-[10px] uppercase tracking-wide text-indigo-600 dark:text-indigo-400 font-semibold">
                    {user?.role}
                  </span>
                </div>
              </button>

              {profileOpen && (
                <div className="absolute right-0 mt-2 w-60 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 shadow-elevated p-2 z-50">
                  <div className="px-3 py-2 border-b border-slate-100 dark:border-slate-800 mb-1">
                    <p className="text-xs font-semibold text-slate-900 dark:text-white truncate">{user?.profile?.full_name}</p>
                    <p className="text-[11px] text-slate-500 truncate">{user?.email}</p>
                    <Badge variant="indigo" className="mt-1.5 uppercase text-[10px]">{user?.role}</Badge>
                  </div>
                  <button
                    onClick={() => {
                      setProfileOpen(false);
                      navigate("/settings");
                    }}
                    className="w-full flex items-center gap-2 px-3 py-2 rounded-lg text-xs text-slate-700 dark:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-800"
                  >
                    <UserIcon className="w-3.5 h-3.5" /> Profile & Settings
                  </button>
                  <button
                    onClick={handleLogout}
                    className="w-full flex items-center gap-2 px-3 py-2 rounded-lg text-xs text-rose-600 hover:bg-rose-50 dark:hover:bg-rose-950/30"
                  >
                    <LogOut className="w-3.5 h-3.5" /> Sign Out
                  </button>
                </div>
              )}
            </div>
          </div>
        </header>

        {/* Page Body with restrained Framer Motion transition */}
        <main className="flex-1 p-4 sm:p-6 max-w-[1440px] w-full mx-auto">
          <motion.div
            key={location.pathname}
            initial={{ opacity: 0, y: 6 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.16, ease: "easeOut" }}
          >
            {children}
          </motion.div>
        </main>
      </div>
    </div>
  );
};
