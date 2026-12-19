import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  Activity,
  ArrowRight,
  BarChart3,
  BookOpen,
  Briefcase,
  CalendarCheck,
  CheckCircle2,
  Compass,
  Crown,
  FlaskConical,
  Network,
  Play,
  ShieldAlert,
  TrendingUp,
  User,
  Users,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api } from "../api/client";
import { Badge, SkeletonCard } from "../components/ui/Primitives";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";

function RadialRing({ score, label = "Readiness" }: { score: number; label?: string }) {
  const clamped = Math.max(0, Math.min(100, Number(score || 0)));
  const radius = 56;
  const circumference = 2 * Math.PI * radius;
  const strokeDashoffset = circumference - (clamped / 100) * circumference;

  return (
    <div className="relative flex items-center justify-center w-36 h-36 mx-auto">
      <svg className="w-36 h-36 -rotate-90" viewBox="0 0 140 140">
        <defs>
          <linearGradient id="coralRingGrad" x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stopColor="#F46049" />
            <stop offset="100%" stopColor="#FB8D7D" />
          </linearGradient>
        </defs>
        <circle cx="70" cy="70" r={radius} fill="none" stroke="currentColor" className="text-slate-200 dark:text-white/10" strokeWidth="10" />
        <circle
          cx="70"
          cy="70"
          r={radius}
          fill="none"
          stroke="url(#coralRingGrad)"
          strokeWidth="10"
          strokeLinecap="round"
          strokeDasharray={circumference}
          strokeDashoffset={strokeDashoffset}
          className="transition-all duration-700 ease-out"
        />
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center">
        <span className="text-3xl font-bold tracking-tight">{Math.round(clamped)}%</span>
        <span className="text-[11px] font-medium text-[#F46049]">{label}</span>
      </div>
    </div>
  );
}

export default function DashboardPage() {
  const { user } = useAuth();
  const [summary, setSummary] = useState<any>(null);
  const [profile, setProfile] = useState<any>(null);
  const [latestGap, setLatestGap] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [runningAudit, setRunningAudit] = useState(false);

  const { showToast } = useToast();
  const navigate = useNavigate();

  const loadDashboard = () => {
    setLoading(true);
    Promise.all([
      api.get("/agents/dashboard-summary"),
      api.get("/profile").catch(() => null),
      api.get("/jobs/skill-gaps/latest").catch(() => null),
    ])
      .then(([sumRes, profRes, gapRes]) => {
        setSummary(sumRes);
        setProfile(profRes?.profile || null);
        setLatestGap(gapRes?.report || null);
      })
      .catch((err) => showToast(err.message, "error"))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadDashboard();
  }, []);

  const runFullSuite = async () => {
    setRunningAudit(true);
    try {
      const res = await api.post<any>("/agents/workflow", {
        workflow_type: "full_employability_suite",
        query: profile?.preferred_roles?.[0] || "AI / Software Engineer",
      });
      showToast(
        `Intelligence sync complete! Verified Score: ${res.evidence_summary?.verified_skill_score ?? 0}%`,
        "success"
      );
      loadDashboard();
    } catch (err: any) {
      showToast(err.message, "error");
    } finally {
      setRunningAudit(false);
    }
  };

  if (loading || !summary) {
    return (
      <div className="space-y-6">
        <SkeletonCard rows={2} />
        <div className="grid sm:grid-cols-3 gap-4">
          {[1, 2, 3].map((i) => <SkeletonCard key={i} rows={3} />)}
        </div>
      </div>
    );
  }

  const { system_status, metrics, intelligence, recent_agent_logs } = summary;
  const readiness = metrics.placement_readiness || { total_score: 0, breakdown: {}, note: "" };
  const intel = intelligence || {
    verified_skill_score: 0,
    claimed_vs_verified: { claimed: 0, documented: 0, tested: 0, verified: 0 },
    trust_alerts: [],
    trust_reports_count: 0,
    latest_simulation: null,
    learning_sprint: null,
    interview_trend: [],
    market_top_skills: [],
    market_jobs_analyzed: 0,
  };
  const targetRole = profile?.preferred_roles?.[0] || "AI / Software Engineer";

  const skillMap: Array<{ name: string; score: number }> = [];
  (profile?.technical_skills || []).slice(0, 2).forEach((sk: string, idx: number) => {
    skillMap.push({ name: sk, score: idx === 0 ? 84 : 76 });
  });
  (latestGap?.improving_skills || []).slice(0, 1).forEach((sk: string) => {
    if (!skillMap.some((s) => s.name.toLowerCase() === sk.toLowerCase())) {
      skillMap.push({ name: sk, score: 62 });
    }
  });
  (latestGap?.missing_skills || []).slice(0, 2).forEach((sk: string) => {
    if (skillMap.length < 4 && !skillMap.some((s) => s.name.toLowerCase() === sk.toLowerCase())) {
      skillMap.push({ name: sk, score: 38 });
    }
  });

  const activeStageIdx =
    metrics.applications_submitted > 0 && readiness.total_score >= 65
      ? 2
      : metrics.skills_count >= 3
      ? 1
      : 0;

  return (
    <div className="space-y-6">
      <div className="flex flex-col md:flex-row md:items-end justify-between gap-4">
        <div>
          <div className="text-xs font-medium uppercase tracking-widest text-[#F46049] mb-1">
            Welcome, {user?.full_name || "Student"}
          </div>
          <h1 className="font-serif text-3xl sm:text-4xl font-semibold tracking-tight text-slate-900 dark:text-white">
            Career Intelligence Command Center
          </h1>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <Badge variant={system_status?.ai_mode === "Live Gemini API" ? "emerald" : "amber"}>
            {system_status?.ai_mode || "Demo Fallback Mode"}
          </Badge>
          <button onClick={runFullSuite} disabled={runningAudit} className="btn-primary">
            <Play className="h-4 w-4" />
            {runningAudit ? "Syncing Agents..." : "Sync Intelligence Suite"}
          </button>
        </div>
      </div>

      {/* ROW 1: Cream Career Goal + Placement Readiness Ring + Claimed vs Verified Evidence */}
      <div className="grid lg:grid-cols-12 gap-5">
        <div className="cream-highlight-card p-6 lg:col-span-4 flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between">
              <div className="inline-flex items-center gap-2 text-xs font-semibold text-slate-700">
                <span className="h-7 w-7 rounded-lg bg-[#F46049] text-white flex items-center justify-center">
                  <User className="h-4 w-4" />
                </span>
                Career Goal
              </div>
              <span className="text-xs text-slate-400">•••</span>
            </div>
            <div className="mt-5 font-serif text-3xl font-semibold leading-tight text-[#141923]">
              {targetRole}
            </div>
            <p className="mt-2 text-xs text-slate-600">
              {metrics.skills_count} skills • {metrics.applications_submitted} submitted applications
            </p>
          </div>
          <button
            onClick={() => navigate("/profile")}
            className="mt-5 inline-flex items-center gap-2 rounded-xl border border-black/15 bg-black/[0.04] hover:bg-black/[0.08] px-3.5 py-2 text-xs font-semibold text-[#141923] w-fit transition"
          >
            Target Role →
          </button>
        </div>

        <div className="saas-card p-6 lg:col-span-3 flex flex-col justify-between">
          <div className="flex items-center justify-between mb-1">
            <span className="text-sm font-medium">Placement Readiness</span>
            <span className="text-xs text-slate-500">Avg Match: {metrics.avg_compatibility_score}%</span>
          </div>
          <RadialRing score={readiness.total_score} label={readiness.total_score >= 70 ? "Strong Fit" : "Building"} />
          <div className="mt-3 text-[11px] text-center text-slate-400">
            Verified Skill Score: <strong className="text-[#F46049]">{intel.verified_skill_score}%</strong>
          </div>
        </div>

        <div className="saas-card p-6 lg:col-span-5 flex flex-col justify-between">
          <div className="flex items-center justify-between mb-3">
            <span className="text-sm font-semibold flex items-center gap-2">
              <Network className="h-4 w-4 text-[#F46049]" /> Claimed vs Verified Skills
            </span>
            <Link to="/evidence" className="text-xs text-[#F46049] hover:underline">Evidence Graph →</Link>
          </div>

          <div className="grid grid-cols-4 gap-2 text-center my-2">
            {[
              { label: "Verified", val: intel.claimed_vs_verified.verified, cls: "text-emerald-400" },
              { label: "Tested", val: intel.claimed_vs_verified.tested, cls: "text-blue-400" },
              { label: "Documented", val: intel.claimed_vs_verified.documented, cls: "text-amber-400" },
              { label: "Claimed", val: intel.claimed_vs_verified.claimed, cls: "text-[#F46049]" },
            ].map((b) => (
              <div key={b.label} className="rounded-xl bg-slate-100/70 dark:bg-[#0B101B] p-2.5">
                <div className={`font-serif text-xl font-bold ${b.cls}`}>{b.val}</div>
                <div className="text-[11px] text-slate-500">{b.label}</div>
              </div>
            ))}
          </div>

          <div className="space-y-2.5 mt-2">
            {skillMap.slice(0, 3).map((item) => (
              <div key={item.name} className="grid grid-cols-12 items-center gap-2 text-xs">
                <span className="col-span-4 truncate text-slate-400">{item.name}</span>
                <div className="col-span-6 h-1.5 rounded-full bg-slate-200 dark:bg-white/[0.08] overflow-hidden">
                  <div className="h-full rounded-full bg-gradient-to-r from-[#DF4B35] to-[#FB8D7D]" style={{ width: `${item.score}%` }} />
                </div>
                <span className="col-span-2 text-right font-medium">{item.score}%</span>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* ROW 2: Career Path Timeline + Career Twin + Learning Sprint + Trust Alerts */}
      <div className="grid lg:grid-cols-12 gap-5">
        <div className="saas-card p-6 lg:col-span-6 flex flex-col justify-between">
          <div className="flex items-center justify-between mb-5">
            <div className="flex items-center gap-2 text-sm font-semibold">
              <Activity className="h-4 w-4 text-[#F46049]" /> Career Goal Progress
            </div>
            <Link to="/skill-lab" className="text-xs text-slate-400 hover:text-[#F46049]">Skill Lab →</Link>
          </div>

          <div className="grid grid-cols-4 items-center gap-2 text-center">
            {[
              { label: "Profile & Skills", icon: BarChart3 },
              { label: "Verified Evidence", icon: Users },
              { label: "Interview Ready", icon: Briefcase },
              { label: "Placed", icon: Crown },
            ].map((step, idx) => {
              const Icon = step.icon;
              const isActive = idx === activeStageIdx;
              const isDone = idx < activeStageIdx;
              return (
                <div key={step.label} className="flex flex-col items-center">
                  <div
                    className={`h-11 w-11 rounded-full flex items-center justify-center border transition ${
                      isActive
                        ? "border-[#F46049] bg-[#F46049]/20 text-white shadow-glow"
                        : isDone
                        ? "border-emerald-400/50 bg-emerald-500/15 text-emerald-400"
                        : "border-slate-300 dark:border-white/15 bg-slate-100 dark:bg-[#131B2B] text-slate-400"
                    }`}
                  >
                    <Icon className="h-4 w-4" />
                  </div>
                  <span className={`mt-2 text-[11px] font-medium ${isActive ? "text-[#F46049]" : "text-slate-500 dark:text-slate-400"}`}>
                    {step.label}
                  </span>
                </div>
              );
            })}
          </div>
        </div>

        <div className="saas-card p-6 lg:col-span-3 flex flex-col justify-between">
          <div>
            <div className="flex items-center gap-2 text-xs font-medium text-slate-500">
              <Compass className="h-4 w-4 text-[#F46049]" /> Career Twin Simulation
            </div>
            {intel.latest_simulation ? (
              <>
                <div className="mt-3 font-serif text-xl font-semibold">
                  {intel.latest_simulation.baseline_role_match}% → <span className="text-emerald-400">{intel.latest_simulation.simulated_role_match}%</span>
                </div>
                <p className="text-xs text-slate-500 mt-1 truncate">
                  {intel.latest_simulation.scenario_name} (~{intel.latest_simulation.estimated_effort_hours}h est.)
                </p>
              </>
            ) : (
              <div className="mt-3 text-xs text-slate-500">Run a What-If simulation to project role fit & effort.</div>
            )}
          </div>
          <button onClick={() => navigate("/simulator")} className="action-pill mt-4 w-full">
            <span>Career Twin Lab</span>
            <ArrowRight className="h-3.5 w-3.5" />
          </button>
        </div>

        <div className="saas-card p-6 lg:col-span-3 flex flex-col justify-between">
          <div>
            <div className="flex items-center gap-2 text-xs font-medium text-slate-500">
              <CalendarCheck className="h-4 w-4 text-[#F46049]" /> Learning Sprint Progress
            </div>
            {intel.learning_sprint ? (
              <>
                <div className="mt-3 font-serif text-2xl font-semibold">{intel.learning_sprint.progress_percentage}%</div>
                <p className="text-xs text-slate-500 mt-1">
                  {intel.learning_sprint.completed_tasks}/{intel.learning_sprint.total_tasks} tasks complete
                </p>
              </>
            ) : (
              <div className="mt-3 text-xs text-slate-500">Start a 7, 30, or 90-day adaptive sprint.</div>
            )}
          </div>
          <button onClick={() => navigate("/sprints")} className="action-pill mt-4 w-full">
            <span>Open Sprint Planner</span>
            <ArrowRight className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>

      {/* ROW 3: Job Trust Alerts + Interview Performance Trend + Market Intelligence */}
      <div className="grid lg:grid-cols-3 gap-5">
        <div className="saas-card p-6 flex flex-col justify-between">
          <div className="space-y-3">
            <div className="flex items-center justify-between">
              <span className="font-serif text-lg font-semibold flex items-center gap-2">
                <ShieldAlert className="h-4 w-4 text-[#F46049]" /> Job Trust Alerts
              </span>
              <Badge variant={intel.trust_alerts?.length ? "amber" : "emerald"}>
                {intel.trust_alerts?.length || 0} flagged
              </Badge>
            </div>
            {intel.trust_alerts?.length ? (
              intel.trust_alerts.slice(0, 3).map((a: any) => (
                <div key={a.id} className="rounded-xl bg-slate-100/70 dark:bg-[#0B101B] p-3 text-xs">
                  <div className="font-semibold truncate">{a.title}</div>
                  <div className="text-slate-500">{a.company} • {a.risk_level} ({a.trust_score}/100)</div>
                </div>
              ))
            ) : (
              <p className="text-xs text-slate-500 py-4">
                {intel.trust_reports_count} listing(s) audited with no elevated risk alerts.
              </p>
            )}
          </div>
          <button onClick={() => navigate("/trust")} className="action-pill mt-4 w-full">
            <span>Open Trust Analyzer</span>
            <ArrowRight className="h-3.5 w-3.5" />
          </button>
        </div>

        <div className="saas-card p-6 flex flex-col justify-between">
          <div>
            <div className="font-serif text-lg font-semibold flex items-center gap-2 mb-3">
              <TrendingUp className="h-4 w-4 text-[#F46049]" /> Interview Performance Trend
            </div>
            {intel.interview_trend?.length ? (
              <div className="h-36 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={intel.interview_trend}>
                    <CartesianGrid strokeDasharray="3 3" strokeOpacity={0.12} />
                    <XAxis dataKey="attempt" tick={{ fontSize: 10 }} />
                    <YAxis domain={[0, 100]} tick={{ fontSize: 10 }} />
                    <Tooltip contentStyle={{ backgroundColor: "#0F1624", borderRadius: "10px", fontSize: "12px" }} />
                    <Line type="monotone" dataKey="score" stroke="#F46049" strokeWidth={2} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            ) : (
              <p className="text-xs text-slate-500 py-6">Complete mock interview answers to chart scores.</p>
            )}
          </div>
          <button onClick={() => navigate("/interview")} className="action-pill mt-4 w-full">
            <span>Adaptive Interview Prep</span>
            <ArrowRight className="h-3.5 w-3.5" />
          </button>
        </div>

        <div className="saas-card p-6 flex flex-col justify-between">
          <div className="space-y-3">
            <div className="flex items-center justify-between">
              <span className="font-serif text-lg font-semibold flex items-center gap-2">
                <BookOpen className="h-4 w-4 text-[#F46049]" /> Market Intelligence
              </span>
              <span className="text-xs text-slate-500">{intel.market_jobs_analyzed} jobs</span>
            </div>
            {intel.market_top_skills?.length ? (
              <div className="space-y-2">
                {intel.market_top_skills.map((ms: any) => (
                  <div key={ms.skill} className="flex justify-between text-xs rounded-lg bg-slate-100/70 dark:bg-[#0B101B] px-3 py-2">
                    <span className="font-medium">{ms.skill}</span>
                    <span className="text-[#F46049]">{ms.percentage}%</span>
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-xs text-slate-500 py-4">Open Market Radar to aggregate demand from stored job listings.</p>
            )}
          </div>
          <button onClick={() => navigate("/market")} className="action-pill mt-4 w-full">
            <span>Open Market Radar</span>
            <ArrowRight className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>

      {/* ROW 3.5: SmartHire 3.0 Unified Autonomous Telemetry */}
      <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="saas-card p-4 flex flex-col justify-between">
          <div>
            <div className="text-[11px] uppercase tracking-wider text-slate-500">Digital Twin Readiness</div>
            <div className="font-serif text-2xl font-bold mt-1 text-[#F46049]">{intel.digital_twin?.readiness_score ?? readiness.total_score}%</div>
            <div className="text-xs text-slate-500 mt-0.5 truncate">{intel.digital_twin?.target_role || targetRole}</div>
          </div>
          <Link to="/simulator" className="text-xs text-[#F46049] hover:underline mt-3">Inspect Twin →</Link>
        </div>

        <div className="saas-card p-4 flex flex-col justify-between">
          <div>
            <div className="text-[11px] uppercase tracking-wider text-slate-500">Competency Arena</div>
            <div className="font-serif text-2xl font-bold mt-1 text-emerald-400">{intel.competency_arena?.average_score ?? 0}%</div>
            <div className="text-xs text-slate-500 mt-0.5">{intel.competency_arena?.sessions_count ?? 0} session(s) • {intel.evidence_coverage_pct ?? 0}% evidence covered</div>
          </div>
          <Link to="/skill-lab" className="text-xs text-[#F46049] hover:underline mt-3">Launch Sandbox Arena →</Link>
        </div>

        <div className="saas-card p-4 flex flex-col justify-between">
          <div>
            <div className="text-[11px] uppercase tracking-wider text-slate-500">Opportunity Discovery</div>
            <div className="font-serif text-2xl font-bold mt-1">{intel.opportunities_count ?? 8}</div>
            <div className="text-xs text-slate-500 mt-0.5">Internships, Hackathons, Research & Grants</div>
          </div>
          <Link to="/opportunities" className="text-xs text-[#F46049] hover:underline mt-3">Explore 8 Tracks →</Link>
        </div>

        <div className="saas-card p-4 flex flex-col justify-between">
          <div>
            <div className="text-[11px] uppercase tracking-wider text-slate-500">Outcome Learning Loop</div>
            <div className="font-serif text-2xl font-bold mt-1 text-blue-400">{intel.outcome_conversion_rate ?? 0}%</div>
            <div className="text-xs text-slate-500 mt-0.5">Observed interview/offer progression rate</div>
          </div>
          <Link to="/outcomes" className="text-xs text-[#F46049] hover:underline mt-3">View Outcome Analytics →</Link>
        </div>
      </div>

      {/* ROW 4: Multi-Agent Execution Activity */}
      <div className="saas-card p-6">
        <div className="flex items-center justify-between mb-4">
          <h2 className="font-serif text-xl font-semibold flex items-center gap-2">
            <FlaskConical className="h-5 w-5 text-[#F46049]" /> AI Agent Execution Activity
          </h2>
          <Link to="/chatbot" className="text-xs font-semibold text-[#F46049] hover:underline">
            Chatbot & Workflows →
          </Link>
        </div>
        {recent_agent_logs.length === 0 ? (
          <div className="text-sm text-slate-500 py-6 text-center">
            Agent execution logs appear here as you run workflows.
          </div>
        ) : (
          <div className="grid md:grid-cols-2 gap-2.5 max-h-60 overflow-y-auto">
            {recent_agent_logs.map((log: any) => (
              <div key={log.id} className="flex items-center justify-between gap-3 rounded-xl bg-slate-100/70 dark:bg-[#0B101B] px-3.5 py-2.5 text-xs">
                <div className="flex items-center gap-2 min-w-0">
                  <CheckCircle2 className="h-4 w-4 text-emerald-400 shrink-0" />
                  <div className="min-w-0 truncate">
                    <span className="font-semibold">{log.agent_name}</span>
                    <span className="text-slate-500"> — {log.action}</span>
                  </div>
                </div>
                <span className="text-[11px] text-slate-400 shrink-0">{log.latency_ms}ms</span>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
