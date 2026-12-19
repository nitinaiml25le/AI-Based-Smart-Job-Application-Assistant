import { FormEvent, useEffect, useState } from "react";
import { AlertTriangle, CheckCircle2, ShieldAlert, ShieldCheck } from "lucide-react";
import { api } from "../api/client";
import { Badge, PageHeader, SkeletonCard } from "../components/ui/Primitives";
import { useToast } from "../context/ToastContext";

export default function JobTrustPage() {
  const [jobs, setJobs] = useState<any[]>([]);
  const [reports, setReports] = useState<any[]>([]);
  const [selectedJobId, setSelectedJobId] = useState("");
  const [activeReport, setActiveReport] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [analyzing, setAnalyzing] = useState(false);

  const [custom, setCustom] = useState({
    title: "",
    company: "",
    salary_range: "",
    apply_url: "",
    description: "",
  });

  const { showToast } = useToast();

  useEffect(() => {
    Promise.all([
      api.post<any>("/jobs/search", { keywords: "", location: "", job_type: "" }).catch(() => ({ matches: [] })),
      api.get<{ reports: any[] }>("/trust/reports"),
    ])
      .then(([jRes, rRes]) => {
        setJobs(jRes.matches || []);
        const rList = rRes.reports || [];
        setReports(rList);
        if (rList.length) setActiveReport(rList[0]);
      })
      .finally(() => setLoading(false));
  }, []);

  const analyzeExistingJob = async () => {
    if (!selectedJobId) return;
    setAnalyzing(true);
    try {
      const rep = await api.post<any>("/trust/analyze", { job_id: Number(selectedJobId) });
      setActiveReport(rep);
      setReports((prev) => [rep, ...prev]);
      showToast(`Trust Score: ${rep.trust_score}/100 (${rep.risk_level} Risk)`, "info");
    } catch (e: any) {
      showToast(e.message, "error");
    } finally {
      setAnalyzing(false);
    }
  };

  const analyzeCustomListing = async (e: FormEvent) => {
    e.preventDefault();
    setAnalyzing(true);
    try {
      const rep = await api.post<any>("/trust/analyze", custom);
      setActiveReport(rep);
      setReports((prev) => [rep, ...prev]);
      showToast(`Analyzed listing — Risk Level: ${rep.risk_level}`, "info");
    } catch (err: any) {
      showToast(err.message, "error");
    } finally {
      setAnalyzing(false);
    }
  };

  if (loading) return <SkeletonCard rows={6} />;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Intelligent Job Trust & Risk Analyzer"
        subtitle="Evaluates listing transparency, URL safety, PII/fee red flags, and duplicates without making unsupported fraud accusations."
      />

      <div className="grid lg:grid-cols-2 gap-6">
        <div className="saas-card p-5 space-y-3">
          <div className="font-serif text-lg font-semibold">Analyze Discovered Job Listing</div>
          <div className="flex gap-2">
            <select className="saas-input flex-1" value={selectedJobId} onChange={(e) => setSelectedJobId(e.target.value)}>
              <option value="">Select a job from Smart Job Search...</option>
              {jobs.map((j) => (
                <option key={j.job_id} value={j.job_id}>{j.title} — {j.company}</option>
              ))}
            </select>
            <button onClick={analyzeExistingJob} disabled={!selectedJobId || analyzing} className="btn-primary shrink-0">
              Analyze Trust
            </button>
          </div>
        </div>

        <form onSubmit={analyzeCustomListing} className="saas-card p-5 space-y-3">
          <div className="font-serif text-lg font-semibold">Inspect External Job URL / Description</div>
          <div className="grid sm:grid-cols-2 gap-2">
            <input required className="saas-input" placeholder="Job Title" value={custom.title} onChange={(e) => setCustom({ ...custom, title: e.target.value })} />
            <input className="saas-input" placeholder="Company Name" value={custom.company} onChange={(e) => setCustom({ ...custom, company: e.target.value })} />
            <input className="saas-input" placeholder="Salary / Stipend Claim" value={custom.salary_range} onChange={(e) => setCustom({ ...custom, salary_range: e.target.value })} />
            <input className="saas-input" placeholder="Application URL (https://...)" value={custom.apply_url} onChange={(e) => setCustom({ ...custom, apply_url: e.target.value })} />
          </div>
          <textarea
            required
            rows={3}
            className="saas-input"
            placeholder="Paste job description text to inspect for suspicious clauses, fees, or data collection risks..."
            value={custom.description}
            onChange={(e) => setCustom({ ...custom, description: e.target.value })}
          />
          <button type="submit" disabled={analyzing} className="btn-secondary">
            {analyzing ? "Analyzing..." : "Run Risk & Credibility Audit"}
          </button>
        </form>
      </div>

      {activeReport && (
        <div className="saas-card p-6 space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <h2 className="font-serif text-2xl font-semibold">{activeReport.title}</h2>
              <p className="text-xs text-slate-500">{activeReport.company} • Confidence: {activeReport.confidence_level}</p>
            </div>
            <div className="flex items-center gap-3">
              <Badge variant={activeReport.risk_level === "Low" ? "emerald" : activeReport.risk_level === "Moderate" ? "amber" : "coral"}>
                {activeReport.risk_level} Risk
              </Badge>
              <div className="font-serif text-3xl font-bold text-[#F46049]">{activeReport.trust_score}/100</div>
            </div>
          </div>

          <div>
            <div className="text-xs font-semibold uppercase text-slate-500 mb-2">Risk Indicators & Evidence</div>
            {activeReport.risk_indicators?.length === 0 ? (
              <div className="rounded-xl bg-emerald-500/10 border border-emerald-500/20 p-3 text-xs text-emerald-300 flex items-center gap-2">
                <ShieldCheck className="h-4 w-4" /> No heuristic red flags detected in listing text or URL.
              </div>
            ) : (
              <div className="space-y-2">
                {activeReport.risk_indicators.map((ind: any, idx: number) => (
                  <div key={idx} className="rounded-xl border border-slate-200 dark:border-white/10 p-3 text-xs space-y-1">
                    <div className="flex items-center gap-2">
                      <ShieldAlert className="h-4 w-4 text-[#F46049]" />
                      <span className="font-semibold">{ind.label}</span>
                      <Badge variant={ind.severity === "high" ? "coral" : "amber"}>{ind.severity}</Badge>
                    </div>
                    <p className="text-slate-600 dark:text-slate-300">{ind.reason}</p>
                    <p className="text-slate-400">Evidence: <code>{ind.evidence}</code></p>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="grid md:grid-cols-2 gap-4">
            <div>
              <div className="text-xs font-semibold uppercase text-slate-500 mb-2">Recommended Precautions</div>
              <ul className="space-y-1.5 text-xs text-slate-600 dark:text-slate-300">
                {(activeReport.precautions || []).map((p: string, i: number) => (
                  <li key={i} className="flex items-start gap-2">
                    <CheckCircle2 className="h-3.5 w-3.5 text-emerald-400 shrink-0 mt-0.5" />
                    <span>{p}</span>
                  </li>
                ))}
              </ul>
            </div>
            <div className="rounded-xl bg-slate-100/80 dark:bg-[#0B101B] p-4 text-xs text-slate-500 flex items-start gap-2">
              <AlertTriangle className="h-4 w-4 text-amber-400 shrink-0 mt-0.5" />
              <span>{activeReport.disclaimer}</span>
            </div>
          </div>
        </div>
      )}

      {reports.length > 1 && (
        <div className="saas-card p-5 space-y-2">
          <div className="font-serif text-lg font-semibold">Recent Trust Audits</div>
          <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-3">
            {reports.slice(0, 6).map((r) => (
              <button
                key={r.id}
                onClick={() => setActiveReport(r)}
                className="text-left rounded-xl border border-slate-200 dark:border-white/10 p-3 text-xs hover:border-[#F46049]/50 transition"
              >
                <div className="font-semibold truncate">{r.title}</div>
                <div className="text-slate-500 mt-0.5">{r.company} • Trust {r.trust_score}/100</div>
              </button>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
