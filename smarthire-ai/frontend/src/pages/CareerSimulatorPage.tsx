import { FormEvent, useEffect, useState } from "react";
import { AlertTriangle, Compass, Info, Play, RefreshCw, Sparkles } from "lucide-react";
import { Bar, BarChart, CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api } from "../api/client";
import { Badge, PageHeader, SkeletonCard } from "../components/ui/Primitives";
import { useToast } from "../context/ToastContext";

export default function CareerSimulatorPage() {
  const [twin, setTwin] = useState<any>(null);
  const [scenarioName, setScenarioName] = useState("Python + SQL + 2 ML Projects");
  const [targetRole, setTargetRole] = useState("AI / Machine Learning Engineer");
  const [horizonDays, setHorizonDays] = useState(60);
  const [addedSkillsInput, setAddedSkillsInput] = useState("PyTorch, FastAPI, Docker");
  const [addedProjects, setAddedProjects] = useState(2);
  const [improvedAssessScore, setImprovedAssessScore] = useState<string>("82");
  const [dsaBoost, setDsaBoost] = useState(true);

  const [result, setResult] = useState<any>(null);
  const [history, setHistory] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [syncingTwin, setSyncingTwin] = useState(false);

  const { showToast } = useToast();

  useEffect(() => {
    Promise.all([
      api.get<any>("/simulator/twin").catch(() => null),
      api.get<{ simulations: any[] }>("/simulator/history").catch(() => ({ simulations: [] })),
    ])
      .then(([twinRes, histRes]) => {
        setTwin(twinRes);
        const list = histRes.simulations || [];
        setHistory(list);
        if (list.length) setResult(list[0]);
      })
      .finally(() => setLoading(false));
  }, []);

  const handleRecalcTwin = async () => {
    setSyncingTwin(true);
    try {
      const updated = await api.post<any>(`/simulator/twin/recalculate?target_role=${encodeURIComponent(targetRole)}`, {});
      setTwin(updated);
      showToast(`Digital Twin synchronized (${updated.readiness_score}% readiness)!`, "success");
    } catch (err: any) {
      showToast(err.message, "error");
    } finally {
      setSyncingTwin(false);
    }
  };

  const handleRun = async (e: FormEvent) => {
    e.preventDefault();
    setRunning(true);
    try {
      const sim = await api.post<any>("/simulator/run", {
        scenario_name: scenarioName,
        target_role: targetRole,
        horizon_days: Number(horizonDays),
        added_skills: addedSkillsInput.split(",").map((s) => s.trim()).filter(Boolean),
        added_projects_count: Number(addedProjects),
        dsa_boost: dsaBoost,
        improved_assessment_score: improvedAssessScore ? Number(improvedAssessScore) : null,
        alternative_roles: ["Backend & Cloud Engineer", "Data Analyst / BI Associate"],
      });
      setResult(sim);
      setHistory((prev) => [sim, ...prev]);
      showToast("What-If Career Simulation complete!", "success");
    } catch (err: any) {
      showToast(err.message, "error");
    } finally {
      setRunning(false);
    }
  };

  if (loading) return <SkeletonCard rows={5} />;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Personal Career Digital Twin & What-If Simulator"
        subtitle="Inspect your evolving evidence-weighted capability twin and simulate skill, project, assessment, and target-role transitions."
        actions={
          <button onClick={handleRecalcTwin} disabled={syncingTwin} className="btn-secondary">
            <RefreshCw className={`h-4 w-4 ${syncingTwin ? "animate-spin" : ""}`} />
            {syncingTwin ? "Recalculating..." : "Sync Digital Twin"}
          </button>
        }
      />

      {twin && (
        <div className="saas-card p-6 space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <div className="text-xs uppercase tracking-widest text-[#F46049] font-semibold">Live Digital Twin State</div>
              <h2 className="font-serif text-2xl font-semibold mt-0.5">{twin.target_role}</h2>
            </div>
            <div className="flex flex-wrap gap-2">
              <Badge variant="coral">Twin Readiness: {twin.readiness_score}%</Badge>
              <Badge variant="emerald">Verified Skill Score: {twin.verified_skill_score}%</Badge>
              <Badge>Target Role Fit: {twin.target_role_match}%</Badge>
            </div>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-center">
            {[
              { label: "Verified", val: twin.counts?.verified ?? 0, cls: "text-emerald-400" },
              { label: "Tested", val: twin.counts?.tested ?? 0, cls: "text-blue-400" },
              { label: "Documented", val: twin.counts?.documented ?? 0, cls: "text-amber-400" },
              { label: "Claimed Only", val: twin.counts?.claimed ?? 0, cls: "text-[#F46049]" },
            ].map((b) => (
              <div key={b.label} className="rounded-xl bg-slate-100/70 dark:bg-[#0B101B] p-3">
                <div className={`font-serif text-2xl font-bold ${b.cls}`}>{b.val}</div>
                <div className="text-[11px] text-slate-500">{b.label}</div>
              </div>
            ))}
          </div>

          <div className="grid lg:grid-cols-2 gap-5">
            <div className="space-y-2 text-xs">
              <div className="font-semibold uppercase text-slate-500">Evidence Warnings & Recommended Next Actions</div>
              {(twin.missing_evidence_warnings || []).map((w: string, i: number) => (
                <div key={i} className="rounded-xl border border-amber-500/30 bg-amber-500/5 p-2.5 flex items-start gap-2 text-amber-300">
                  <AlertTriangle className="h-4 w-4 shrink-0 mt-0.5" />
                  <span>{w}</span>
                </div>
              ))}
              {(twin.recommended_actions || []).map((a: string, i: number) => (
                <div key={i} className="rounded-xl bg-slate-100/70 dark:bg-[#0B101B] p-2.5 text-slate-300">
                  • {a}
                </div>
              ))}
              {twin.formula_breakdown?.twin_readiness_formula && (
                <div className="text-[11px] text-slate-500 pt-1">
                  <strong>Transparent Formula:</strong> {twin.formula_breakdown.twin_readiness_formula}
                </div>
              )}
            </div>

            <div>
              <div className="text-xs font-semibold uppercase text-slate-500 mb-2">Readiness Snapshot History</div>
              <div className="h-40 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={(twin.readiness_trend || []).map((s: any, idx: number) => ({ name: `#${idx + 1}`, readiness: s.readiness_score, verified: s.verified_skill_score }))}>
                    <CartesianGrid strokeDasharray="3 3" strokeOpacity={0.12} />
                    <XAxis dataKey="name" tick={{ fontSize: 10 }} />
                    <YAxis domain={[0, 100]} tick={{ fontSize: 10 }} />
                    <Tooltip contentStyle={{ backgroundColor: "#0F1624", borderRadius: "10px", fontSize: "12px" }} />
                    <Line type="monotone" dataKey="readiness" name="Twin Readiness" stroke="#F46049" strokeWidth={2} />
                    <Line type="monotone" dataKey="verified" name="Verified Score" stroke="#34d399" strokeWidth={2} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          <div className="text-[11px] text-slate-500 flex items-start gap-2">
            <Info className="h-3.5 w-3.5 text-[#F46049] shrink-0 mt-0.5" />
            <span>{twin.disclaimer}</span>
          </div>
        </div>
      )}

      <form onSubmit={handleRun} className="saas-card p-6 space-y-4">
        <div className="grid sm:grid-cols-2 lg:grid-cols-5 gap-4">
          <div>
            <label className="text-xs font-medium text-slate-500">Scenario Label</label>
            <input required className="saas-input mt-1" value={scenarioName} onChange={(e) => setScenarioName(e.target.value)} />
          </div>
          <div>
            <label className="text-xs font-medium text-slate-500">Target Role</label>
            <select className="saas-input mt-1" value={targetRole} onChange={(e) => setTargetRole(e.target.value)}>
              <option value="AI / Machine Learning Engineer">AI / Machine Learning Engineer</option>
              <option value="Full-Stack Software Engineer">Full-Stack Software Engineer</option>
              <option value="Backend & Cloud Engineer">Backend & Cloud Engineer</option>
              <option value="Data Analyst / BI Associate">Data Analyst / BI Associate</option>
            </select>
          </div>
          <div>
            <label className="text-xs font-medium text-slate-500">Prep Horizon (Days)</label>
            <select className="saas-input mt-1" value={horizonDays} onChange={(e) => setHorizonDays(Number(e.target.value))}>
              <option value={30}>30 Days</option>
              <option value={60}>60 Days</option>
              <option value={90}>90 Days</option>
            </select>
          </div>
          <div>
            <label className="text-xs font-medium text-slate-500">Simulated Projects Added</label>
            <input type="number" min={0} max={5} className="saas-input mt-1" value={addedProjects} onChange={(e) => setAddedProjects(Number(e.target.value))} />
          </div>
          <div>
            <label className="text-xs font-medium text-slate-500">Target Arena Score (%)</label>
            <input type="number" min={0} max={100} className="saas-input mt-1" value={improvedAssessScore} onChange={(e) => setImprovedAssessScore(e.target.value)} />
          </div>
        </div>

        <div className="flex flex-col sm:flex-row gap-4 items-center">
          <div className="flex-1 w-full">
            <label className="text-xs font-medium text-slate-500">What if I learn these skills? (comma-separated)</label>
            <input className="saas-input mt-1" value={addedSkillsInput} onChange={(e) => setAddedSkillsInput(e.target.value)} placeholder="Python, SQL, PyTorch, Docker" />
          </div>
          <label className="inline-flex items-center gap-2 text-xs pt-5 cursor-pointer">
            <input type="checkbox" className="accent-[#F46049]" checked={dsaBoost} onChange={(e) => setDsaBoost(e.target.checked)} />
            <span>Include DSA Prep Boost</span>
          </label>
          <button type="submit" disabled={running} className="btn-primary sm:mt-5 shrink-0">
            <Play className="h-4 w-4" /> {running ? "Simulating..." : "Run What-If Simulation"}
          </button>
        </div>
      </form>

      {result && (
        <>
          <div className="grid sm:grid-cols-3 gap-4">
            <div className="saas-card p-5">
              <div className="text-xs text-slate-500">Estimated Role Match</div>
              <div className="font-serif text-2xl font-bold mt-1">
                {result.baseline_role_match}% → <span className="text-emerald-400">{result.simulated_role_match}%</span>
              </div>
            </div>
            <div className="saas-card p-5">
              <div className="text-xs text-slate-500">Estimated Readiness</div>
              <div className="font-serif text-2xl font-bold mt-1">
                {result.baseline_readiness} → <span className="text-[#F46049]">{result.simulated_readiness}</span>
              </div>
            </div>
            <div className="saas-card p-5">
              <div className="text-xs text-slate-500">Estimated Study Effort</div>
              <div className="font-serif text-2xl font-bold mt-1">~{result.estimated_effort_hours} hours</div>
            </div>
          </div>

          <div className="grid lg:grid-cols-2 gap-6">
            <div className="saas-card p-6">
              <h3 className="font-serif text-xl font-semibold mb-4 flex items-center gap-2">
                <Compass className="h-5 w-5 text-[#F46049]" /> Alternative Career Path Comparison
              </h3>
              <div className="h-60 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={result.path_comparisons || []} margin={{ left: -12 }}>
                    <CartesianGrid strokeDasharray="3 3" strokeOpacity={0.12} />
                    <XAxis dataKey="role" tick={{ fontSize: 10 }} />
                    <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                    <Tooltip contentStyle={{ backgroundColor: "#0F1624", borderRadius: "12px", fontSize: "12px" }} />
                    <Legend />
                    <Bar name="Current Match %" dataKey="current_match" fill="#64748b" radius={[6, 6, 0, 0]} />
                    <Bar name="Simulated Match %" dataKey="simulated_match" fill="#F46049" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="saas-card p-6 space-y-4">
              <h3 className="font-serif text-xl font-semibold flex items-center gap-2">
                <Sparkles className="h-5 w-5 text-[#F46049]" /> Recommended Sequence & Remaining Gaps
              </h3>
              <div>
                <div className="text-xs font-semibold uppercase text-slate-500 mb-1.5">Remaining Gaps After Scenario</div>
                <div className="flex flex-wrap gap-1.5">
                  {(result.remaining_gaps || []).length ? (
                    result.remaining_gaps.map((g: string) => <Badge key={g} variant="amber">{g}</Badge>)
                  ) : (
                    <Badge variant="emerald">Zero core gaps remaining in benchmark</Badge>
                  )}
                </div>
              </div>
              <ol className="space-y-2 text-xs text-slate-600 dark:text-slate-300 list-decimal pl-4">
                {(result.learning_sequence || []).map((step: string, i: number) => <li key={i}>{step}</li>)}
              </ol>
              <div className="rounded-xl bg-slate-100/80 dark:bg-[#0B101B] p-3 text-xs text-slate-500 flex items-start gap-2">
                <Info className="h-4 w-4 text-[#F46049] shrink-0 mt-0.5" />
                <span>{result.disclaimer}</span>
              </div>
            </div>
          </div>
        </>
      )}

      {history.length > 1 && (
        <div className="saas-card p-5 space-y-2">
          <div className="font-serif text-lg font-semibold">Saved Simulation Scenarios</div>
          <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-3">
            {history.slice(0, 6).map((s) => (
              <button
                key={s.id}
                onClick={() => setResult(s)}
                className="text-left rounded-xl border border-slate-200 dark:border-white/10 p-3 text-xs hover:border-[#F46049]/50 transition"
              >
                <div className="font-semibold truncate">{s.scenario_name}</div>
                <div className="text-slate-500 mt-0.5">{s.target_role} • {s.baseline_role_match}% → {s.simulated_role_match}%</div>
              </button>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
