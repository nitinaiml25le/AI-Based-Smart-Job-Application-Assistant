import { ReactNode, useEffect, useState } from "react";
import { NavLink, useNavigate } from "react-router-dom";
import {
  BarChart3,
  Bell,
  Bot,
  Briefcase,
  CalendarCheck,
  Compass,
  Cpu,
  FileText,
  FlaskConical,
  Hexagon,
  Kanban,
  LayoutDashboard,
  LogOut,
  Menu,
  MessageSquareCode,
  Moon,
  Network,
  SearchCheck,
  ShieldAlert,
  Sun,
  Target,
  TrendingUp,
  UserCheck,
  X,
} from "lucide-react";
import { api } from "../../api/client";
import { useAuth } from "../../context/AuthContext";
import { useTheme } from "../../context/ThemeContext";

const NAV_ITEMS = [
  { to: "/dashboard", label: "Command Center", icon: LayoutDashboard },
  { to: "/profile", label: "Student Profile", icon: UserCheck },
  { to: "/evidence", label: "Skill Evidence Graph", icon: Network },
  { to: "/skill-lab", label: "Competency Arena", icon: FlaskConical },
  { to: "/simulator", label: "Digital Twin & Sim", icon: Compass },
  { to: "/jobs", label: "Smart Job Search", icon: Briefcase },
  { to: "/opportunities", label: "Opportunity Radar", icon: Cpu },
  { to: "/trust", label: "Job Trust & Risk", icon: ShieldAlert },
  { to: "/job-analysis", label: "AI Job Analysis", icon: SearchCheck },
  { to: "/skills", label: "Skill Gap & Roadmap", icon: Target },
  { to: "/sprints", label: "Career Missions", icon: CalendarCheck },
  { to: "/resume", label: "Resume & Hiring Sim", icon: FileText },
  { to: "/interview", label: "Interview Coach", icon: MessageSquareCode },
  { to: "/market", label: "Market Radar", icon: BarChart3 },
  { to: "/tracker", label: "Application Tracker", icon: Kanban },
  { to: "/outcomes", label: "Outcome Loop", icon: TrendingUp },
  { to: "/chatbot", label: "AI Career Chatbot", icon: Bot },
];

export default function AppShell({ children }: { children: ReactNode }) {
  const { user, logout } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const navigate = useNavigate();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [health, setHealth] = useState<{ ai_live: boolean; jobs_live: boolean } | null>(null);
  const [notifCount, setNotifCount] = useState(0);

  useEffect(() => {
    api.get<{ ai_live: boolean; jobs_live: boolean }>("/health").then(setHealth).catch(() => {});
    api.get<any[]>("/applications/notifications").then((n) => setNotifCount(n.length)).catch(() => {});
  }, []);

  const handleLogout = () => {
    logout();
    navigate("/auth");
  };

  const SidebarContent = () => (
    <div className="flex h-full flex-col">
      <div className="flex items-center gap-3 px-5 py-5 border-b border-slate-200/70 dark:border-white/[0.07]">
        <div className="h-9 w-9 rounded-xl bg-gradient-to-br from-[#F46049] to-[#FB856B] flex items-center justify-center text-white shadow-glow">
          <Hexagon className="h-5 w-5" />
        </div>
        <div>
          <div className="font-semibold text-base tracking-tight text-slate-900 dark:text-white">
            SmartHire<span className="text-[#F46049]">.AI</span>
          </div>
          <div className="text-[11px] text-slate-500 dark:text-slate-400">
            Career Intelligence
          </div>
        </div>
      </div>

      <nav className="flex-1 overflow-y-auto px-3 py-4 space-y-1">
        {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
          <NavLink
            key={to}
            to={to}
            onClick={() => setMobileOpen(false)}
            className={({ isActive }) =>
              `flex items-center gap-3 rounded-xl px-3.5 py-2 text-[13px] font-medium transition ${
                isActive
                  ? "bg-[#F46049]/15 text-[#E04F39] dark:text-[#FB8D7D] border border-[#F46049]/30"
                  : "text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-white/[0.04] hover:text-slate-900 dark:hover:text-slate-100"
              }`
            }
          >
            <Icon className="h-4 w-4 shrink-0" />
            <span>{label}</span>
          </NavLink>
        ))}
      </nav>

      <div className="p-3 border-t border-slate-200/70 dark:border-white/[0.07] space-y-2">
        <div className="rounded-xl bg-slate-100/80 dark:bg-[#131B2B] border border-slate-200/60 dark:border-white/[0.06] p-3 text-xs">
          <div className="flex items-center gap-1.5 font-semibold text-slate-700 dark:text-slate-200">
            <Cpu className="h-3.5 w-3.5 text-[#F46049]" />
            <span>{health?.ai_live ? "Live Gemini API" : "Demo Fallback Mode"}</span>
          </div>
          <p className="mt-1 text-[11px] text-slate-500 dark:text-slate-400 leading-snug">
            {health?.ai_live
              ? "Connected to Google Gemini AI."
              : "Algorithmic fallback active. Add GEMINI_API_KEY in backend/.env for live AI."}
          </p>
        </div>

        <button
          onClick={handleLogout}
          className="w-full flex items-center gap-2.5 rounded-xl px-3.5 py-2 text-sm font-medium text-rose-600 dark:text-rose-400 hover:bg-rose-500/10 transition"
        >
          <LogOut className="h-4 w-4" />
          <span>Sign Out</span>
        </button>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen flex bg-[#F7F4EF] dark:bg-[#070B14]">
      <aside className="hidden lg:block w-64 shrink-0 border-r border-slate-200/80 dark:border-white/[0.07] bg-white dark:bg-[#0B101B] sticky top-0 h-screen">
        <SidebarContent />
      </aside>

      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div className="w-72 bg-white dark:bg-[#0B101B] h-full shadow-2xl border-r border-white/10">
            <div className="flex justify-end p-2">
              <button onClick={() => setMobileOpen(false)} className="p-2 text-slate-400">
                <X className="h-5 w-5" />
              </button>
            </div>
            <SidebarContent />
          </div>
          <div className="flex-1 bg-black/60" onClick={() => setMobileOpen(false)} />
        </div>
      )}

      <div className="flex-1 flex flex-col min-w-0">
        <header className="sticky top-0 z-30 h-16 glass-panel border-b border-slate-200/80 dark:border-white/[0.07] px-4 sm:px-6 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setMobileOpen(true)}
              className="lg:hidden p-2 rounded-lg text-slate-500 hover:bg-slate-100 dark:hover:bg-white/5"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div className="hidden sm:flex items-center gap-2 text-xs font-medium px-3 py-1 rounded-full bg-[#F46049]/10 text-[#E04F39] dark:text-[#FB8D7D] border border-[#F46049]/25">
              <span className="h-2 w-2 rounded-full bg-emerald-400 animate-pulse" />
              15-Agent Intelligence Ecosystem Active
            </div>
          </div>

          <div className="flex items-center gap-2.5">
            <button
              onClick={() => navigate("/dashboard")}
              className="hidden md:inline-flex items-center rounded-full border border-slate-300 dark:border-white/10 bg-white/70 dark:bg-[#131B2B] px-3.5 py-1.5 text-xs font-medium text-slate-600 dark:text-slate-300 hover:border-[#F46049]/40 transition"
            >
              Your Dashboard
            </button>
            <button
              onClick={() => navigate("/tracker")}
              className="relative p-2 rounded-xl border border-slate-200 dark:border-white/10 hover:bg-slate-100 dark:hover:bg-white/5 transition"
              title="Notifications & Application Tracker"
            >
              <Bell className="h-4 w-4 text-slate-600 dark:text-slate-300" />
              {notifCount > 0 && (
                <span className="absolute -top-1 -right-1 h-4 min-w-[16px] px-1 rounded-full bg-[#F46049] text-[10px] font-bold text-white flex items-center justify-center">
                  {notifCount}
                </span>
              )}
            </button>

            <button
              onClick={toggleTheme}
              className="p-2 rounded-xl border border-slate-200 dark:border-white/10 hover:bg-slate-100 dark:hover:bg-white/5 transition"
              title="Toggle theme"
            >
              {theme === "dark" ? (
                <Sun className="h-4 w-4 text-amber-400" />
              ) : (
                <Moon className="h-4 w-4 text-slate-700" />
              )}
            </button>

            <div className="hidden sm:flex items-center gap-2 pl-2 border-l border-slate-200 dark:border-white/10">
              <div className="h-8 w-8 rounded-full bg-gradient-to-br from-[#F46049] to-[#FB856B] text-white text-xs font-bold flex items-center justify-center">
                {(user?.full_name || "S").charAt(0).toUpperCase()}
              </div>
              <div className="text-xs leading-tight">
                <div className="font-semibold text-slate-900 dark:text-white">{user?.full_name}</div>
                <div className="text-slate-500 dark:text-slate-400 truncate max-w-[140px]">{user?.email}</div>
              </div>
            </div>
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-7xl w-full mx-auto">
          {children}
        </main>
      </div>
    </div>
  );
}
