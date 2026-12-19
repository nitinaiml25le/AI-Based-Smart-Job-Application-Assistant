import { FormEvent, useEffect, useState } from "react";
import { CalendarCheck, CheckSquare, Plus, RefreshCw, ShieldCheck, Sparkles, Square } from "lucide-react";
import { api } from "../api/client";
import { Badge, EmptyState, PageHeader, SkeletonCard } from "../components/ui/Primitives";
import { useToast } from "../context/ToastContext";

export default function LearningSprintPage() {
  const [sprints, setSprints] = useState<any[]>([]);
  const [activeSprint, setActiveSprint] = useState<any>(null);
  const [goalPrompt, setGoalPrompt] = useState("Prepare me for a Python developer internship in 45 days.");
  const [targetRole, setTargetRole] = useState("AI / Machine Learning Engineer");
  const [duration, setDuration] = useState<7 | 30 | 90>(7);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);

  const { showToast } = useToast();

  const loadSprints = () => {
    api
      .get<{ sprints: any[] }>("/sprints")
      .then((res) => {
        const list = res.sprints || [];
        setSprints(list);
        if (list.length) {
          setActiveSprint((prev: any) =>
            prev ? list.find((s) => s.id === prev.id) || list[0] : list[0]
          );
        }
      })
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadSprints();
  }, []);

  const handleCreateMission = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    try {
      const created = await api.post<any>("/sprints/mission", {
        goal_prompt: goalPrompt,
        target_role: "",
      });
      setSprints((prev) => [created, ...prev]);
      setActiveSprint(created);
      showToast(`Autonomous Mission planned: ${created.title}`, "success");
    } catch (err: any) {
      showToast(err.message, "error");
    } finally {
      setBusy(false);
    }
  };

  const handleApproveGate = async () => {
    if (!activeSprint) return;
    setBusy(true);
    try {
      const updated = await api.post<any>(`/sprints/${activeSprint.id}/approve`, { approved: true });
      setActiveSprint(updated);
      setSprints((prev) => prev.map((s) => (s.id === updated.id ? updated : s)));
      showToast("Mission approval gate confirmed!", "success");
    } catch (err: any) {
      showToast(err.message, "error");
    } finally {
      setBusy(false);
    }
  };

  const handleCreate = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    try {
      const created = await api.post<any>("/sprints", {
        target_role: targetRole,
        duration_days: duration,
      });
      setSprints((prev) => [created, ...prev]);
      setActiveSprint(created);
      showToast(`${duration}-day adaptive sprint created!`, "success");
    } catch (err: any) {
      showToast(err.message, "error");
    } finally {
      setBusy(false);
    }
  };

  const handleRecalibrate = async () => {
    if (!activeSprint) return;
    setBusy(true);
    try {
      const updated = await api.post<any>(`/sprints/${activeSprint.id}/recalibrate`, {});
      setActiveSprint(updated);
      setSprints((prev) => prev.map((s) => (s.id === updated.id ? updated : s)));
      showToast(updated.checkpoint_summary, "success");
    } catch (err: any) {
      showToast(err.message, "error");
    } finally {
      setBusy(false);
    }
  };

  const handleToggleTask = async (task: any) => {
    try {
      const updated = await api.patch<any>(`/sprints/tasks/${task.id}`, {
        is_completed: !task.is_completed,
      });
      setActiveSprint(updated);
      setSprints((prev) => prev.map((s) => (s.id === updated.id ? updated : s)));
    } catch (err: any) {
      showToast(err.message, "error");
    }
  };

  if (loading) return <SkeletonCard rows={5} />;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Autonomous Career Mission & Sprint Engine"
        subtitle="Turn natural-language career goals into weekly missions with task dependencies, checkpoints, adaptive replanning, and explicit approval gates."
      />

      <form onSubmit={handleCreateMission} className="saas-card p-5 space-y-3 border-l-4 border-l-[#F46049]">
        <div className="text-xs font-semibold uppercase text-[#F46049] flex items-center gap-1.5">
          <Sparkles className="h-3.5 w-3.5" /> Launch Goal-Driven Career Mission
        </div>
        <div className="flex flex-col sm:flex-row gap-3">
          <input
            required
            className="saas-input flex-1"
            value={goalPrompt}
            onChange={(e) => setGoalPrompt(e.target.value)}
            placeholder="e.g. Prepare me for a Python developer internship in 45 days."
          />
          <button type="submit" disabled={busy} className="btn-primary shrink-0">
            <Sparkles className="h-4 w-4" /> Plan Autonomous Mission
          </button>
        </div>
      </form>

      <form onSubmit={handleCreate} className="saas-card p-5 grid sm:grid-cols-4 gap-3 items-end">
        <div className="sm:col-span-2">
          <label className="text-xs font-medium text-slate-500">Target Career Role</label>
          <input required className="saas-input mt-1" value={targetRole} onChange={(e) => setTargetRole(e.target.value)} />
        </div>
        <div>
          <label className="text-xs font-medium text-slate-500">Sprint Horizon</label>
          <select className="saas-input mt-1" value={duration} onChange={(e) => setDuration(Number(e.target.value) as 7 | 30 | 90)}>
            <option value={7}>7-Day Sprint</option>
            <option value={30}>30-Day Sprint</option>
            <option value={90}>90-Day Sprint</option>
          </select>
        </div>
        <button type="submit" disabled={busy} className="btn-primary">
          <Plus className="h-4 w-4" /> Create Sprint
        </button>
      </form>

      {!activeSprint ? (
        <EmptyState
          icon={CalendarCheck}
          title="No active learning sprint yet"
          description="Create a 7, 30, or 90-day sprint above based on your real skill gaps and verification status."
        />
      ) : (
        <div className="grid lg:grid-cols-3 gap-6">
          <div className="saas-card p-4 space-y-2">
            <div className="text-xs font-semibold uppercase text-slate-500">Your Sprints</div>
            {sprints.map((sp) => (
              <button
                key={sp.id}
                onClick={() => setActiveSprint(sp)}
                className={`w-full text-left rounded-xl border p-3 text-xs transition ${
                  activeSprint.id === sp.id ? "border-[#F46049] bg-[#F46049]/10" : "border-slate-200 dark:border-white/10"
                }`}
              >
                <div className="font-semibold truncate">{sp.title}</div>
                <div className="text-slate-500 mt-0.5">{sp.progress_percentage}% complete ({sp.completed_tasks}/{sp.total_tasks})</div>
              </button>
            ))}
          </div>

          <div className="saas-card p-6 lg:col-span-2 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <h2 className="font-serif text-xl font-semibold">{activeSprint.title}</h2>
                  <Badge variant={activeSprint.execution_state === "completed" ? "emerald" : activeSprint.execution_state === "awaiting_approval" ? "amber" : "coral"}>
                    {activeSprint.execution_state || "active"}
                  </Badge>
                </div>
                <p className="text-xs text-slate-500">{activeSprint.checkpoint_summary}</p>
              </div>
              <div className="flex flex-wrap gap-2">
                {activeSprint.requires_approval && !activeSprint.approved_by_user && (
                  <button onClick={handleApproveGate} disabled={busy} className="btn-primary text-xs">
                    <ShieldCheck className="h-3.5 w-3.5" /> Approve Final Gate
                  </button>
                )}
                <button onClick={handleRecalibrate} disabled={busy} className="btn-secondary text-xs">
                  <RefreshCw className={`h-3.5 w-3.5 ${busy ? "animate-spin" : ""}`} />
                  Recalibrate from Lab Scores
                </button>
              </div>
            </div>

            <div className="h-2.5 rounded-full bg-slate-200 dark:bg-white/10 overflow-hidden">
              <div
                className="h-full rounded-full bg-gradient-to-r from-[#F46049] to-emerald-400 transition-all"
                style={{ width: `${activeSprint.progress_percentage}%` }}
              />
            </div>

            <div className="space-y-2.5">
              {(activeSprint.tasks || []).map((t: any) => (
                <div
                  key={t.id}
                  className="rounded-xl border border-slate-200 dark:border-white/10 bg-slate-50/70 dark:bg-[#0B101B] p-3.5 flex items-start gap-3 text-xs"
                >
                  <button onClick={() => handleToggleTask(t)} className="mt-0.5 shrink-0">
                    {t.is_completed ? (
                      <CheckSquare className="h-4 w-4 text-emerald-400" />
                    ) : (
                      <Square className="h-4 w-4 text-slate-400" />
                    )}
                  </button>
                  <div className="flex-1 space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className={`font-semibold text-sm ${t.is_completed ? "line-through text-slate-400" : ""}`}>
                        {t.title}
                      </span>
                      <Badge variant={t.task_type === "mini_project" ? "coral" : t.task_type === "reassessment" ? "emerald" : "default"}>
                        {t.task_type}
                      </Badge>
                      <Badge>{t.skill_name}</Badge>
                    </div>
                    <p className="text-slate-500 dark:text-slate-400">{t.description}</p>
                    {t.adapted_reason && (
                      <div className="text-[11px] text-[#F46049]">Adaptive Update: {t.adapted_reason}</div>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
