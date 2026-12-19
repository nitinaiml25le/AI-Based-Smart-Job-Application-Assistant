import { FormEvent, useEffect, useState } from "react";
import { CheckCircle2, Code2, FlaskConical, History, Send, ShieldAlert, Sparkles } from "lucide-react";
import { api } from "../api/client";
import { Badge, PageHeader, SkeletonCard } from "../components/ui/Primitives";
import { useToast } from "../context/ToastContext";

export default function SkillLabPage() {
  const [skillName, setSkillName] = useState("Python");
  const [trackType, setTrackType] = useState("python_code");
  const [difficulty, setDifficulty] = useState("Beginner");
  const [session, setSession] = useState<any>(null);
  const [history, setHistory] = useState<any[]>([]);
  const [answer, setAnswer] = useState("");
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);

  const { showToast } = useToast();

  const loadHistory = () => {
    api
      .get<{ sessions: any[] }>("/assessment/history")
      .then((res) => setHistory(res.sessions || []))
      .catch(() => {})
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadHistory();
  }, []);

  const handleStart = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    try {
      const s = await api.post<any>("/assessment/arena/start", {
        skill_name: skillName,
        track_type: trackType,
        initial_difficulty: difficulty,
      });
      setSession(s);
      const firstQ = (s.questions_asked || [])[0];
      setAnswer(firstQ?.starter_code || "");
      showToast(`Practical Arena started (${s.execution_mode}) for ${skillName}!`, "success");
    } catch (err: any) {
      showToast(err.message, "error");
    } finally {
      setBusy(false);
    }
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!session) return;
    const currentIdx = (session.attempts || []).length;
    setBusy(true);
    try {
      const updated = await api.post<any>("/assessment/arena/submit", {
        session_id: session.id,
        question_index: currentIdx,
        submission_text: answer,
      });
      setSession(updated);
      const nextQ = (updated.questions_asked || []).find((q: any) => q.q_index === (updated.attempts || []).length);
      setAnswer(nextQ?.starter_code || "");
      loadHistory();
      showToast(
        updated.status === "completed"
          ? `Arena completed! Final Score: ${updated.overall_score}/100`
          : `Adapted difficulty to ${updated.current_difficulty}`,
        "success"
      );
    } catch (err: any) {
      showToast(err.message, "error");
    } finally {
      setBusy(false);
    }
  };

  if (loading) return <SkeletonCard rows={5} />;

  const currentIdx = session ? (session.attempts || []).length : 0;
  const activeQuestion = session && session.status === "in_progress"
    ? (session.questions_asked || []).find((q: any) => q.q_index === currentIdx)
    : null;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Practical Competency Arena & Adaptive Lab"
        subtitle="Hands-on Python, SQL, DSA, Debugging, Java (rubric), AI/ML, and Project challenges with isolated sandbox test verification."
      />

      <form onSubmit={handleStart} className="saas-card p-5 grid sm:grid-cols-4 gap-3 items-end">
        <div>
          <label className="text-xs font-medium text-slate-500">Skill to Verify</label>
          <input required className="saas-input mt-1" value={skillName} onChange={(e) => setSkillName(e.target.value)} placeholder="Python, SQL, Java, PyTorch" />
        </div>
        <div>
          <label className="text-xs font-medium text-slate-500">Practical Track</label>
          <select className="saas-input mt-1" value={trackType} onChange={(e) => setTrackType(e.target.value)}>
            <option value="python_code">Python Programming (Isolated Sandbox)</option>
            <option value="sql_query">SQL Query Exercise (In-Memory SQLite)</option>
            <option value="dsa">Data Structures & Algorithms (Python Sandbox)</option>
            <option value="debugging">Debugging Challenge (Python Sandbox)</option>
            <option value="java_rubric">Java Programming (Non-Executable Rubric)</option>
            <option value="ai_ml">AI / ML Practical Task (Rubric)</option>
            <option value="project">Project Architecture Assignment (Rubric)</option>
          </select>
        </div>
        <div>
          <label className="text-xs font-medium text-slate-500">Starting Difficulty</label>
          <select className="saas-input mt-1" value={difficulty} onChange={(e) => setDifficulty(e.target.value)}>
            <option value="Beginner">Beginner</option>
            <option value="Intermediate">Intermediate</option>
            <option value="Advanced">Advanced</option>
          </select>
        </div>
        <button type="submit" disabled={busy} className="btn-primary">
          <Code2 className="h-4 w-4" /> Start Competency Arena
        </button>
      </form>

      {session && (
        <div className="saas-card p-6 space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="font-serif text-xl font-semibold">
                {session.skill_name} ({session.track_type || session.domain}) — Challenge {Math.min(currentIdx + 1, 3)} of 3
              </h2>
              <p className="text-xs text-slate-500">Running Score: {session.overall_score}/100</p>
            </div>
            <div className="flex flex-wrap gap-2">
              <Badge variant={session.sandbox_supported ? "emerald" : "default"}>
                Mode: {session.execution_mode || "rubric"}
              </Badge>
              <Badge variant="amber">Difficulty: {session.current_difficulty}</Badge>
              <Badge variant={session.status === "completed" ? "emerald" : "coral"}>{session.status}</Badge>
            </div>
          </div>

          {session.execution_limitation_note && (
            <div className="rounded-xl bg-slate-100/70 dark:bg-[#0B101B] p-3 text-[11px] text-slate-400 flex items-center gap-2">
              <ShieldAlert className="h-4 w-4 text-[#F46049] shrink-0" />
              <span>{session.execution_limitation_note}</span>
            </div>
          )}

          {activeQuestion && (
            <form onSubmit={handleSubmit} className="space-y-3">
              <div className="rounded-xl border border-[#F46049]/30 bg-[#F46049]/5 p-4 text-sm font-medium">
                {activeQuestion.prompt}
              </div>
              <textarea
                required
                minLength={5}
                rows={7}
                className="saas-input font-mono text-xs"
                placeholder="Write your executable Python/SQL code or structured engineering solution..."
                value={answer}
                onChange={(e) => setAnswer(e.target.value)}
              />
              <button type="submit" disabled={busy} className="btn-primary">
                <Send className="h-4 w-4" /> {busy ? "Executing & Grading..." : "Run & Submit Solution"}
              </button>
            </form>
          )}

          {(session.attempts || []).length > 0 && (
            <div className="space-y-2 pt-3 border-t border-slate-200 dark:border-white/10">
              <div className="text-xs font-semibold uppercase text-slate-500">Attempt Evaluations & Test Cases</div>
              {session.attempts.map((a: any) => (
                <div key={a.id} className="rounded-xl bg-slate-100/70 dark:bg-[#0B101B] p-3.5 text-xs space-y-2">
                  <div className="flex justify-between">
                    <span className="font-semibold">Challenge #{a.question_index + 1} ({a.difficulty})</span>
                    <Badge variant={a.score >= 70 ? "emerald" : "amber"}>{a.score}/100 → Next: {a.next_difficulty}</Badge>
                  </div>
                  <p className="text-slate-600 dark:text-slate-300">{a.feedback}</p>
                  {a.test_results?.length > 0 && (
                    <div className="grid sm:grid-cols-2 gap-2 pt-1">
                      {a.test_results.map((tr: any) => (
                        <div key={tr.case} className={`rounded-lg border p-2 text-[11px] font-mono ${tr.passed ? "border-emerald-500/30 bg-emerald-500/5 text-emerald-300" : "border-rose-500/30 bg-rose-500/5 text-rose-300"}`}>
                          Case #{tr.case}: {tr.passed ? "PASS" : "FAIL"} • expected={JSON.stringify(tr.expected)} • got={JSON.stringify(tr.actual ?? tr.error)}
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}

          {session.status === "completed" && session.improvement_tasks?.length > 0 && (
            <div className="rounded-xl border border-emerald-500/30 bg-emerald-500/5 p-4 space-y-2 text-xs">
              <div className="font-bold text-emerald-400 flex items-center gap-1.5">
                <Sparkles className="h-4 w-4" /> Personalized Improvement Tasks (Synced to Skill Evidence Graph)
              </div>
              {session.improvement_tasks.map((t: string, i: number) => (
                <div key={i} className="flex items-start gap-2">
                  <CheckCircle2 className="h-3.5 w-3.5 text-emerald-400 shrink-0 mt-0.5" />
                  <span>{t}</span>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {history.length > 0 && (
        <div className="saas-card p-6 space-y-3">
          <div className="font-serif text-lg font-semibold flex items-center gap-2">
            <History className="h-4 w-4 text-[#F46049]" /> Performance Comparison History
          </div>
          <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-3">
            {history.map((h) => (
              <button
                key={h.id}
                onClick={() => setSession(h)}
                className="text-left rounded-xl border border-slate-200 dark:border-white/10 p-3.5 text-xs hover:border-[#F46049]/50 transition"
              >
                <div className="flex justify-between items-center">
                  <span className="font-semibold">{h.skill_name} ({h.domain})</span>
                  <Badge variant={h.overall_score >= 70 ? "emerald" : "amber"}>{h.overall_score}%</Badge>
                </div>
                <div className="text-slate-500 mt-1">Peak/Current: {h.current_difficulty} • {h.status}</div>
              </button>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
