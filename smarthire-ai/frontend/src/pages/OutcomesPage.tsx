import { FormEvent, useEffect, useState } from "react";
import { AlertTriangle, CheckCircle2, PlusCircle, TrendingUp } from "lucide-react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api } from "../api/client";
import { Badge, PageHeader, SkeletonCard } from "../components/ui/Primitives";
import { useToast } from "../context/ToastContext";

export default function OutcomesPage() {
  const [insights, setInsights] = useState<any>(null);
  const [apps, setApps] = useState<any[]>([]);
  const [resumes, setResumes] = useState<any[]>([]);
  const [applicationId, setApplicationId] = useState("");
  const [eventType, setEventType] = useState("submitted");
  const [resumeId, setResumeId] = useState("");
  const [notes, setNotes] = useState("");
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);

  const { showToast } = useToast();

  const loadData = () => {
    Promise.all([
      api.get<any>("/outcomes/insights"),
      api.get<any[]>("/applications").catch(() => []),
      api.get<{ resume: any }>("/resume/latest").catch(() => ({ resume: null })),
    ])
      .then(([ins, appList, resObj]) => {
        setInsights(ins);
        setApps(Array.isArray(appList) ? appList : []);
        setResumes(resObj?.resume ? [resObj.resume] : []);
      })
      .catch((e) => showToast(e.message, "error"))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadData();
  }, []);

  const handleRecord = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    try {
      await api.post<any>("/outcomes/events", {
        application_id: applicationId ? Number(applicationId) : null,
        event_type: eventType,
        resume_id: resumeId ? Number(resumeId) : null,
        notes,
      });
      setNotes("");
      showToast("Outcome event recorded in your learning loop!", "success");
      loadData();
    } catch (err: any) {
      showToast(err.message, "error");
    } finally {
      setBusy(false);
    }
  };

  if (loading || !insights) return <SkeletonCard rows={5} />;

  const sum = insights.summary || {};
  const funnelData = Object.entries(insights.application_funnel || {}).map(([stage, count]) => ({
    stage,
    count,
  }));

  return (
    <div className="space-y-6">
      <PageHeader
        title="Personal Career Outcome Learning Loop"
        subtitle="Track applications, employer responses, and resume/skill snapshots to learn empirically without confusing correlation with causation."
      />

      {insights.correlation_vs_causation_notice && (
        <div className="saas-card p-4 border-l-4 border-l-amber-400 flex items-start gap-3 text-xs text-slate-600 dark:text-slate-300">
          <AlertTriangle className="h-4 w-4 text-amber-400 shrink-0 mt-0.5" />
          <span>{insights.correlation_vs_causation_notice}</span>
        </div>
      )}

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        {[
          { label: "Total Applications", val: sum.total_applications ?? 0, accent: "" },
          { label: "Submitted", val: sum.total_submitted ?? 0, accent: "text-[#F46049]" },
          { label: "Interview / Offer", val: sum.interview_or_offer_count ?? 0, accent: "text-emerald-400" },
          { label: "Observed Progression", val: `${sum.observed_progression_rate ?? 0}%`, accent: "text-blue-400" },
        ].map((card) => (
          <div key={card.label} className="saas-card p-5">
            <div className="text-xs text-slate-500">{card.label}</div>
            <div className={`font-serif text-3xl font-bold mt-1 ${card.accent}`}>{card.val}</div>
          </div>
        ))}
      </div>

      <form onSubmit={handleRecord} className="saas-card p-6 space-y-4">
        <div className="font-serif text-xl font-semibold flex items-center gap-2">
          <PlusCircle className="h-5 w-5 text-[#F46049]" /> Log Real Application Outcome Event
        </div>
        <div className="grid sm:grid-cols-3 gap-4">
          <div>
            <label className="text-xs font-medium text-slate-500">Linked Application (Optional)</label>
            <select className="saas-input mt-1" value={applicationId} onChange={(e) => setApplicationId(e.target.value)}>
              <option value="">General Outcome Event</option>
              {apps.map((a) => (
                <option key={a.id} value={a.id}>{a.job_title} @ {a.company_name} ({a.status})</option>
              ))}
            </select>
          </div>
          <div>
            <label className="text-xs font-medium text-slate-500">Outcome Event Type</label>
            <select className="saas-input mt-1" value={eventType} onChange={(e) => setEventType(e.target.value)}>
              <option value="submitted">Application Submitted</option>
              <option value="recruiter_response">Recruiter Response</option>
              <option value="assessment_invite">Assessment Invite</option>
              <option value="interview_invite">Interview Invitation</option>
              <option value="offer_selected">Offer / Selected</option>
              <option value="rejected">Rejected / Closed</option>
            </select>
          </div>
          <div>
            <label className="text-xs font-medium text-slate-500">Resume Used (Optional)</label>
            <select className="saas-input mt-1" value={resumeId} onChange={(e) => setResumeId(e.target.value)}>
              <option value="">Latest / Unspecified</option>
              {resumes.map((r) => (
                <option key={r.resume_id} value={r.resume_id}>{r.filename} (ATS {r.ats_score}%)</option>
              ))}
            </select>
          </div>
        </div>
        <div className="flex flex-col sm:flex-row gap-3">
          <input
            className="saas-input flex-1"
            placeholder="Notes: e.g. Passed initial resume screen after linking PyTorch repo..."
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
          />
          <button type="submit" disabled={busy} className="btn-primary shrink-0">
            {busy ? "Logging..." : "Record Outcome Event"}
          </button>
        </div>
      </form>

      <div className="grid lg:grid-cols-2 gap-6">
        <div className="saas-card p-6">
          <h3 className="font-serif text-xl font-semibold mb-4 flex items-center gap-2">
            <TrendingUp className="h-5 w-5 text-[#F46049]" /> Application Pipeline Funnel
          </h3>
          {funnelData.length === 0 ? (
            <div className="text-xs text-slate-500 py-10 text-center">No tracked applications yet.</div>
          ) : (
            <div className="h-60 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={funnelData}>
                  <CartesianGrid strokeDasharray="3 3" strokeOpacity={0.12} />
                  <XAxis dataKey="stage" tick={{ fontSize: 11 }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                  <Tooltip contentStyle={{ backgroundColor: "#0F1624", borderRadius: "10px", fontSize: "12px" }} />
                  <Bar dataKey="count" fill="#F46049" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        <div className="saas-card p-6 space-y-4">
          <h3 className="font-serif text-xl font-semibold">Observed Patterns & Recommendations</h3>
          <div className="space-y-2">
            <div className="text-xs font-semibold uppercase text-slate-500">Empirical Observations</div>
            {(insights.observed_patterns || []).map((p: string, i: number) => (
              <div key={i} className="rounded-xl bg-slate-100/70 dark:bg-[#0B101B] p-3 text-xs">{p}</div>
            ))}
          </div>
          <div className="space-y-2">
            <div className="text-xs font-semibold uppercase text-slate-500">Recommended Adjustments</div>
            {(insights.recommendations || []).map((r: string, i: number) => (
              <div key={i} className="flex items-start gap-2 text-xs text-emerald-400">
                <CheckCircle2 className="h-4 w-4 shrink-0 mt-0.5" />
                <span>{r}</span>
              </div>
            ))}
          </div>
        </div>
      </div>

      {(insights.recent_events || []).length > 0 && (
        <div className="saas-card p-6 space-y-3">
          <h3 className="font-serif text-lg font-semibold">Outcome Snapshot Timeline</h3>
          <div className="space-y-2">
            {insights.recent_events.map((ev: any) => (
              <div key={ev.id} className="rounded-xl border border-slate-200 dark:border-white/10 p-3 flex flex-wrap items-center justify-between gap-2 text-xs">
                <div className="flex items-center gap-2">
                  <Badge variant={ev.event_type === "offer_selected" || ev.event_type === "interview_invite" ? "emerald" : ev.event_type === "rejected" ? "amber" : "coral"}>
                    {ev.event_type}
                  </Badge>
                  <span>{ev.notes || "Outcome logged"}</span>
                </div>
                <span className="text-slate-500">
                  Readiness@event: {ev.snapshot_readiness}% • Verified@event: {ev.snapshot_verified_score}%
                </span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
