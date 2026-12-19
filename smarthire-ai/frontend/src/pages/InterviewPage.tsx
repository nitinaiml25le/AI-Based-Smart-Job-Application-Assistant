import { FormEvent, useEffect, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { CheckCircle2, Eye, History, MessageSquareCode, Mic, MicOff, Send, Sparkles, Volume2 } from "lucide-react";
import { Line, LineChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api } from "../api/client";
import { Badge, EmptyState, PageHeader } from "../components/ui/Primitives";
import { useToast } from "../context/ToastContext";

export default function InterviewPage() {
  const [params] = useSearchParams();
  const initialJobId = params.get("jobId") || "";

  const [jobs, setJobs] = useState<any[]>([]);
  const [selectedJobId, setSelectedJobId] = useState(initialJobId);
  const [roleTitle, setRoleTitle] = useState("Software & AI Engineer");
  const [roundName, setRoundName] = useState("");

  const [questions, setQuestions] = useState<any[]>([]);
  const [activeQ, setActiveQ] = useState<any>(null);
  const [answerText, setAnswerText] = useState("");
  const [evalByQ, setEvalByQ] = useState<Record<number, any>>({});
  const [showModel, setShowModel] = useState(false);

  const [historyData, setHistoryData] = useState<{ history: any[]; summary: any }>({
    history: [],
    summary: { total_responses: 0, average_score: 0, average_communication: 0, recurring_weak_areas: [] },
  });

  const [generating, setGenerating] = useState(false);
  const [evaluating, setEvaluating] = useState(false);
  const [followingUp, setFollowingUp] = useState(false);
  const [listening, setListening] = useState(false);
  const speechStartRef = useRef<number | null>(null);
  const speechPausesRef = useRef<number>(0);

  const { showToast } = useToast();

  const loadHistory = () => {
    api
      .get<any>("/interview/history")
      .then((res) => setHistoryData(res))
      .catch(() => {});
  };

  useEffect(() => {
    api.post<any>("/jobs/search", { keywords: "", location: "", job_type: "" }).then((r) => setJobs(r.matches || [])).catch(() => {});
    loadHistory();
  }, []);

  const handleGenerate = async () => {
    setGenerating(true);
    try {
      const res = await api.post<any>("/interview/generate", {
        job_id: selectedJobId ? Number(selectedJobId) : null,
        role_title: roleTitle,
        job_description: "",
      });
      const qs = res.questions || [];
      setQuestions(qs);
      setRoundName(res.round_name || roleTitle);
      if (qs.length) {
        setActiveQ(qs[0]);
        setAnswerText("");
        setShowModel(false);
      }
      showToast(`Generated ${qs.length} adaptive interview questions!`, "success");
    } catch (e: any) {
      showToast(e.message, "error");
    } finally {
      setGenerating(false);
    }
  };

  const handleEvaluate = async (e: FormEvent) => {
    e.preventDefault();
    if (!activeQ) return;
    setEvaluating(true);
    let speech_metrics: Record<string, any> = {};
    if (speechStartRef.current) {
      const dur = Math.max(1, (Date.now() - speechStartRef.current) / 1000);
      const wc = answerText.trim().split(/\s+/).filter(Boolean).length;
      speech_metrics = {
        duration_seconds: Number(dur.toFixed(1)),
        words_per_minute: Number(((wc / dur) * 60).toFixed(1)),
        pause_count: speechPausesRef.current,
      };
    }
    try {
      const res = await api.post<any>("/interview/evaluate", {
        question_id: activeQ.id,
        user_answer: answerText,
        speech_metrics,
      });
      speechStartRef.current = null;
      speechPausesRef.current = 0;
      setEvalByQ((prev) => ({ ...prev, [activeQ.id]: { ...res, user_answer: answerText } }));
      loadHistory();
      showToast(`Evaluated! Score: ${res.score}/100 (Next difficulty: ${res.recommended_next_difficulty})`, "success");
    } catch (err: any) {
      showToast(err.message, "error");
    } finally {
      setEvaluating(false);
    }
  };

  const handleFollowUp = async () => {
    if (!activeQ) return;
    const prevAns = evalByQ[activeQ.id]?.user_answer || answerText;
    if (prevAns.trim().length < 5) {
      showToast("Submit an answer first before requesting an adaptive follow-up.", "info");
      return;
    }
    setFollowingUp(true);
    try {
      const fu = await api.post<any>("/interview/follow-up", {
        question_id: activeQ.id,
        previous_answer: prevAns,
      });
      setQuestions((prev) => [...prev, fu]);
      setActiveQ(fu);
      setAnswerText("");
      setShowModel(false);
      showToast(`Dynamic ${fu.difficulty} follow-up generated!`, "success");
    } catch (err: any) {
      showToast(err.message, "error");
    } finally {
      setFollowingUp(false);
    }
  };

  const speakQuestion = (text: string) => {
    if (typeof window !== "undefined" && "speechSynthesis" in window) {
      window.speechSynthesis.cancel();
      window.speechSynthesis.speak(new SpeechSynthesisUtterance(text));
    } else {
      showToast("Text-to-speech is not supported in this browser.", "info");
    }
  };

  const toggleVoiceInput = () => {
    const SpeechRec = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!SpeechRec) {
      showToast("Browser voice dictation is unavailable here; type your answer below.", "info");
      return;
    }
    if (listening) return;
    const rec = new SpeechRec();
    rec.lang = "en-US";
    rec.interimResults = false;
    if (!speechStartRef.current) speechStartRef.current = Date.now();
    else speechPausesRef.current += 1;
    setListening(true);
    rec.onresult = (ev: any) => {
      const transcript = ev.results?.[0]?.[0]?.transcript || "";
      setAnswerText((prev) => (prev ? `${prev} ${transcript}` : transcript));
    };
    rec.onerror = () => setListening(false);
    rec.onend = () => setListening(false);
    rec.start();
  };

  const currentEval = activeQ ? evalByQ[activeQ.id] : null;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Adaptive AI Interview Intelligence"
        subtitle="Dynamic follow-ups, difficulty scaling, communication & relevance scoring, voice practice, and performance trends."
      />

      {/* Stats + Historical Trend */}
      <div className="grid lg:grid-cols-3 gap-6">
        <div className="saas-card p-5 space-y-3">
          <div className="font-serif text-lg font-semibold flex items-center gap-2">
            <History className="h-4 w-4 text-[#F46049]" /> Performance Summary
          </div>
          <div className="grid grid-cols-3 gap-2 text-center">
            <div className="rounded-xl bg-slate-100 dark:bg-[#0B101B] p-2.5">
              <div className="text-[11px] text-slate-500">Answers</div>
              <div className="font-serif text-xl font-bold">{historyData.summary.total_responses}</div>
            </div>
            <div className="rounded-xl bg-slate-100 dark:bg-[#0B101B] p-2.5">
              <div className="text-[11px] text-slate-500">Avg Score</div>
              <div className="font-serif text-xl font-bold text-[#F46049]">{historyData.summary.average_score}%</div>
            </div>
            <div className="rounded-xl bg-slate-100 dark:bg-[#0B101B] p-2.5">
              <div className="text-[11px] text-slate-500">Clarity</div>
              <div className="font-serif text-xl font-bold text-emerald-400">{historyData.summary.average_communication}%</div>
            </div>
          </div>
          {historyData.summary.recurring_weak_areas?.length > 0 && (
            <div className="text-xs text-slate-400">
              <strong>Roadmap Focus:</strong> {historyData.summary.recurring_weak_areas.slice(0, 3).join("; ")}
            </div>
          )}
        </div>

        <div className="saas-card p-5 lg:col-span-2">
          <div className="text-xs font-semibold uppercase text-slate-500 mb-2">Historical Performance Trend</div>
          {historyData.history.length === 0 ? (
            <div className="text-xs text-slate-500 py-8 text-center">Submit mock interview answers to chart your progression.</div>
          ) : (
            <div className="h-36 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={historyData.history.map((h, i) => ({ name: `#${i + 1}`, score: h.score, comm: h.communication_score }))}>
                  <CartesianGrid strokeDasharray="3 3" strokeOpacity={0.12} />
                  <XAxis dataKey="name" tick={{ fontSize: 10 }} />
                  <YAxis domain={[0, 100]} tick={{ fontSize: 10 }} />
                  <Tooltip contentStyle={{ backgroundColor: "#0F1624", borderRadius: "10px", fontSize: "12px" }} />
                  <Line type="monotone" dataKey="score" name="Overall" stroke="#F46049" strokeWidth={2} />
                  <Line type="monotone" dataKey="comm" name="Communication" stroke="#34d399" strokeWidth={2} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>
      </div>

      {/* Session Generator */}
      <div className="saas-card p-5 grid sm:grid-cols-3 gap-4 items-end">
        <div>
          <label className="text-xs font-medium text-slate-500">Target Job (Optional)</label>
          <select className="saas-input mt-1" value={selectedJobId} onChange={(e) => setSelectedJobId(e.target.value)}>
            <option value="">Custom Role Title</option>
            {jobs.map((j) => <option key={j.job_id} value={j.job_id}>{j.title} @ {j.company}</option>)}
          </select>
        </div>
        <div>
          <label className="text-xs font-medium text-slate-500">Role Title</label>
          <input className="saas-input mt-1" value={roleTitle} onChange={(e) => setRoleTitle(e.target.value)} />
        </div>
        <button onClick={handleGenerate} disabled={generating} className="btn-primary">
          <Sparkles className="h-4 w-4" /> {generating ? "Generating..." : "Start Adaptive Interview"}
        </button>
      </div>

      {questions.length === 0 ? (
        <EmptyState
          icon={MessageSquareCode}
          title="Start an Adaptive Interview Session"
          description="Generate questions, get evaluated on technical accuracy and communication, and trigger dynamic follow-up questions."
        />
      ) : (
        <div className="grid lg:grid-cols-3 gap-6">
          <div className="saas-card p-4 space-y-2 max-h-[560px] overflow-y-auto">
            <div className="text-xs font-semibold uppercase text-slate-500 px-1">{roundName}</div>
            {questions.map((q) => (
              <button
                key={q.id}
                onClick={() => {
                  setActiveQ(q);
                  setAnswerText(evalByQ[q.id]?.user_answer || "");
                  setShowModel(false);
                }}
                className={`w-full text-left rounded-xl border p-3 text-xs transition ${
                  activeQ?.id === q.id
                    ? "border-[#F46049] bg-[#F46049]/10"
                    : "border-slate-200 dark:border-white/10 hover:bg-slate-100/60 dark:hover:bg-white/[0.04]"
                }`}
              >
                <div className="flex items-center justify-between gap-1 mb-1">
                  <div className="flex gap-1">
                    <Badge variant={q.question_type === "Technical" ? "coral" : "amber"}>{q.question_type}</Badge>
                    {q.is_follow_up && <Badge variant="emerald">Follow-up</Badge>}
                  </div>
                  <Badge>{q.difficulty || "Medium"}</Badge>
                </div>
                <div className="font-semibold line-clamp-2 text-slate-800 dark:text-slate-100">{q.question_text}</div>
              </button>
            ))}
          </div>

          {activeQ && (
            <div className="saas-card p-6 lg:col-span-2 space-y-5">
              <div className="flex items-start justify-between gap-3">
                <div>
                  <div className="flex flex-wrap items-center gap-2 mb-2">
                    <Badge variant="coral">{activeQ.question_type}</Badge>
                    <Badge variant="amber">{activeQ.difficulty || "Medium"}</Badge>
                    {activeQ.is_follow_up && <Badge variant="emerald">Dynamic Follow-Up</Badge>}
                  </div>
                  <h2 className="font-serif text-xl font-semibold leading-snug">{activeQ.question_text}</h2>
                </div>
                <button onClick={() => speakQuestion(activeQ.question_text)} className="btn-secondary p-2 shrink-0" title="Read question aloud">
                  <Volume2 className="h-4 w-4" />
                </button>
              </div>

              <form onSubmit={handleEvaluate} className="space-y-3">
                <div className="flex items-center justify-between">
                  <label className="text-xs font-semibold text-slate-500">Your Interview Response</label>
                  <button type="button" onClick={toggleVoiceInput} className="btn-secondary py-1 px-2.5 text-xs">
                    {listening ? <MicOff className="h-3.5 w-3.5 text-[#F46049]" /> : <Mic className="h-3.5 w-3.5" />}
                    {listening ? "Listening..." : "Voice Dictate"}
                  </button>
                </div>
                <textarea
                  required
                  minLength={5}
                  rows={5}
                  className="saas-input"
                  placeholder="Type or dictate your detailed answer..."
                  value={answerText}
                  onChange={(e) => setAnswerText(e.target.value)}
                />
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <button type="button" onClick={() => setShowModel((s) => !s)} className="btn-secondary text-xs">
                    <Eye className="h-3.5 w-3.5" /> {showModel ? "Hide Model Answer" : "View Model Answer"}
                  </button>
                  <div className="flex gap-2">
                    <button type="button" onClick={handleFollowUp} disabled={followingUp} className="btn-secondary text-xs">
                      <Sparkles className="h-3.5 w-3.5" /> {followingUp ? "Adapting..." : "Ask Adaptive Follow-Up"}
                    </button>
                    <button type="submit" disabled={evaluating} className="btn-primary text-xs">
                      <Send className="h-3.5 w-3.5" /> {evaluating ? "Evaluating..." : "Submit & Evaluate"}
                    </button>
                  </div>
                </div>
              </form>

              {currentEval && (
                <div className="rounded-xl border border-[#F46049]/30 bg-[#F46049]/5 p-4 space-y-2.5">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="text-sm font-bold">Adaptive Evaluation</span>
                    <div className="flex flex-wrap gap-2">
                      <Badge variant={currentEval.score >= 70 ? "emerald" : "amber"}>Score: {currentEval.score}/100</Badge>
                      {currentEval.technical_accuracy !== undefined && <Badge>Tech Accuracy: {currentEval.technical_accuracy}%</Badge>}
                      <Badge>Relevance: {currentEval.relevance_score}%</Badge>
                      <Badge>Communication: {currentEval.communication_score}%</Badge>
                    </div>
                  </div>
                  <p className="text-xs text-slate-700 dark:text-slate-200">{currentEval.improvement_feedback}</p>
                  {currentEval.improved_example && (
                    <div className="rounded-lg bg-slate-100/70 dark:bg-[#0B101B] p-3 text-xs">
                      <strong className="text-emerald-400">Improved Answer Example:</strong> {currentEval.improved_example}
                    </div>
                  )}
                  {currentEval.speech_metrics?.words_per_minute && (
                    <div className="text-[11px] text-slate-400">
                      Speech Cadence: {currentEval.speech_metrics.words_per_minute} WPM • {currentEval.speech_metrics.pause_count} pause(s) — {currentEval.speech_metrics.pace_feedback} ({currentEval.speech_metrics.disclaimer})
                    </div>
                  )}
                  {currentEval.strengths?.length > 0 && (
                    <div className="space-y-1 text-xs text-emerald-400">
                      {currentEval.strengths.map((s: string, i: number) => (
                        <div key={i} className="flex items-start gap-1.5">
                          <CheckCircle2 className="h-3.5 w-3.5 shrink-0 mt-0.5" />
                          <span>{s}</span>
                        </div>
                      ))}
                    </div>
                  )}
                  {currentEval.weak_areas?.length > 0 && (
                    <div className="text-xs text-[#F46049]">
                      <strong>Weak Areas:</strong> {currentEval.weak_areas.join(" • ")}
                    </div>
                  )}
                </div>
              )}

              {showModel && (
                <div className="rounded-xl border border-slate-200 dark:border-white/10 bg-slate-100/70 dark:bg-[#0B101B] p-4 space-y-1.5 text-xs">
                  <div className="font-bold text-[#F46049]">Model Answer</div>
                  <p className="text-slate-700 dark:text-slate-200 leading-relaxed">{activeQ.model_answer}</p>
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
