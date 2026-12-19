import { ChangeEvent, useEffect, useState } from "react";
import { CheckCircle2, FileText, ShieldCheck, Sparkles, Upload, UserCheck } from "lucide-react";
import { api } from "../api/client";
import { Badge, EmptyState, PageHeader, SkeletonCard } from "../components/ui/Primitives";
import { useToast } from "../context/ToastContext";

export default function ResumePage() {
  const [resume, setResume] = useState<any>(null);
  const [jobs, setJobs] = useState<any[]>([]);
  const [selectedJobId, setSelectedJobId] = useState("");
  const [targetRole, setTargetRole] = useState("Software / AI Engineer");
  const [recruiterSim, setRecruiterSim] = useState<any>(null);
  const [hiringReport, setHiringReport] = useState<any>(null);
  const [targetJd, setTargetJd] = useState("");
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [simulating, setSimulating] = useState(false);
  const [simulatingHiring, setSimulatingHiring] = useState(false);

  const { showToast } = useToast();

  useEffect(() => {
    Promise.all([
      api.get<{ resume: any }>("/resume/latest"),
      api.post<any>("/jobs/search", { keywords: "", location: "", job_type: "" }).catch(() => ({ matches: [] })),
      api.get<{ audits: any[] }>("/recruiter/history").catch(() => ({ audits: [] })),
      api.get<{ reports: any[] }>("/recruiter/hiring-history").catch(() => ({ reports: [] })),
    ])
      .then(([rRes, jRes, aRes, hRes]) => {
        setResume(rRes.resume);
        setJobs(jRes.matches || []);
        if (aRes.audits?.length) setRecruiterSim(aRes.audits[0]);
        if (hRes.reports?.length) setHiringReport(hRes.reports[0]);
      })
      .catch((e) => showToast(e.message, "error"))
      .finally(() => setLoading(false));
  }, []);

  const handleUpload = async (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploading(true);
    const fd = new FormData();
    fd.append("file", file);
    fd.append("target_jd", targetJd);
    try {
      const uploaded = await api.upload<any>("/resume/upload", fd);
      setResume(uploaded);
      showToast(`Parsed "${uploaded.filename}" — ATS Score: ${uploaded.ats_score}/100`, "success");
    } catch (err: any) {
      showToast(err.message, "error");
    } finally {
      setUploading(false);
    }
  };

  const handleRecruiterSim = async () => {
    if (!resume) return;
    setSimulating(true);
    try {
      const res = await api.post<any>("/recruiter/simulate", {
        resume_id: resume.resume_id,
        job_id: selectedJobId ? Number(selectedJobId) : null,
        target_role: targetRole,
      });
      setRecruiterSim(res);
      showToast("4-Lens Recruiter Perspective Simulation complete!", "success");
    } catch (err: any) {
      showToast(err.message, "error");
    } finally {
      setSimulating(false);
    }
  };

  const handleHiringSim = async () => {
    setSimulatingHiring(true);
    try {
      const res = await api.post<any>("/recruiter/hiring-decision", {
        resume_id: resume?.resume_id || null,
        job_id: selectedJobId ? Number(selectedJobId) : null,
        target_role: targetRole,
      });
      setHiringReport(res);
      showToast(`Explainable Hiring Simulation: ${res.overall_alignment}% evidence alignment!`, "success");
    } catch (err: any) {
      showToast(err.message, "error");
    } finally {
      setSimulatingHiring(false);
    }
  };

  if (loading) return <SkeletonCard rows={6} />;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Resume Intelligence & Recruiter Simulator"
        subtitle="Upload PDF resumes for PyMuPDF extraction, ATS audit, and 4-perspective recruiter review without inventing experience."
        actions={
          <label className="btn-primary cursor-pointer">
            <Upload className="h-4 w-4" />
            {uploading ? "Analyzing PDF..." : "Upload PDF Resume"}
            <input type="file" accept=".pdf" onChange={handleUpload} className="hidden" disabled={uploading} />
          </label>
        }
      />

      <div className="saas-card p-5 space-y-2">
        <label className="text-xs font-medium text-slate-500">
          Optional Target Job Description (paste before uploading PDF to compare ATS keywords)
        </label>
        <textarea
          rows={3}
          className="saas-input"
          placeholder="Paste a target job description here before clicking Upload PDF Resume..."
          value={targetJd}
          onChange={(e) => setTargetJd(e.target.value)}
        />
      </div>

      {!resume ? (
        <EmptyState
          icon={FileText}
          title="No PDF resume uploaded yet"
          description="Upload your text-based PDF resume (up to 5 MB) to unlock ATS auditing and the 4-lens Recruiter Perspective Simulator."
        />
      ) : (
        <>
          <div className="grid lg:grid-cols-3 gap-6">
            <div className="saas-card p-6 flex flex-col items-center justify-center text-center">
              <div className="text-xs uppercase font-semibold text-slate-500">Latest Resume</div>
              <div className="font-semibold text-sm mt-1 truncate max-w-full">{resume.filename}</div>
              <div className="font-serif text-5xl font-bold text-[#F46049] mt-4">{resume.ats_score}</div>
              <div className="text-xs text-slate-500 mt-1">ATS Compatibility / 100</div>
            </div>

            <div className="saas-card p-6 lg:col-span-2 space-y-4">
              <div>
                <div className="text-xs font-semibold uppercase text-slate-500 mb-1.5">Extracted Skills</div>
                <div className="flex flex-wrap gap-1.5">
                  {(resume.parsed_data?.extracted_skills || []).map((s: string) => (
                    <Badge key={s} variant="coral">{s}</Badge>
                  ))}
                </div>
              </div>

              <div className="grid sm:grid-cols-2 gap-4 pt-2">
                <div>
                  <div className="text-xs font-semibold text-emerald-400 mb-2">Strengths</div>
                  <ul className="space-y-1.5 text-xs text-slate-600 dark:text-slate-300">
                    {(resume.analysis_feedback?.strengths || []).map((s: string, i: number) => (
                      <li key={i} className="flex items-start gap-2">
                        <CheckCircle2 className="h-3.5 w-3.5 text-emerald-400 shrink-0 mt-0.5" />
                        <span>{s}</span>
                      </li>
                    ))}
                  </ul>
                </div>
                <div>
                  <div className="text-xs font-semibold text-[#F46049] mb-2">Recommended Improvements</div>
                  <ul className="space-y-1.5 text-xs text-slate-600 dark:text-slate-300 list-disc pl-4">
                    {(resume.analysis_feedback?.improvements || []).map((imp: string, i: number) => (
                      <li key={i}>{imp}</li>
                    ))}
                  </ul>
                </div>
              </div>
            </div>
          </div>

          {/* Feature 5: Recruiter Perspective Simulator */}
          <div className="saas-card p-6 space-y-5">
            <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
              <div>
                <h2 className="font-serif text-2xl font-semibold flex items-center gap-2">
                  <UserCheck className="h-5 w-5 text-[#F46049]" /> Recruiter Perspective Simulator
                </h2>
                <p className="text-xs text-slate-500">
                  Evaluates your resume across ATS Screening, Technical Recruiter, Hiring Manager, and Job-Specific lenses.
                </p>
              </div>
              <div className="flex flex-wrap gap-2">
                <select className="saas-input max-w-xs" value={selectedJobId} onChange={(e) => setSelectedJobId(e.target.value)}>
                  <option value="">Target Role Text Only</option>
                  {jobs.map((j) => <option key={j.job_id} value={j.job_id}>{j.title} @ {j.company}</option>)}
                </select>
                {!selectedJobId && (
                  <input className="saas-input max-w-xs" value={targetRole} onChange={(e) => setTargetRole(e.target.value)} />
                )}
                <button onClick={handleRecruiterSim} disabled={simulating} className="btn-primary">
                  <Sparkles className="h-4 w-4" /> {simulating ? "Simulating..." : "Run 4-Lens Review"}
                </button>
                <button onClick={handleHiringSim} disabled={simulatingHiring} className="btn-secondary">
                  <ShieldCheck className="h-4 w-4" /> {simulatingHiring ? "Evaluating..." : "Explainable Hiring Sim"}
                </button>
              </div>
            </div>

            {recruiterSim && (
              <div className="space-y-5 pt-3 border-t border-slate-200 dark:border-white/10">
                <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
                  {[
                    { title: "1. ATS Screening", data: recruiterSim.perspectives?.ats_screening },
                    { title: "2. Technical Recruiter", data: recruiterSim.perspectives?.technical_recruiter },
                    { title: "3. Hiring Manager", data: recruiterSim.perspectives?.hiring_manager },
                    { title: "4. Job-Specific Fit", data: recruiterSim.perspectives?.job_specific_fit },
                  ].map((lens) => (
                    <div key={lens.title} className="rounded-xl border border-slate-200 dark:border-white/10 bg-slate-50/70 dark:bg-[#0B101B] p-4 space-y-2 text-xs">
                      <div className="flex justify-between items-center">
                        <span className="font-semibold">{lens.title}</span>
                        <Badge variant={(lens.data?.score || 0) >= 70 ? "emerald" : "amber"}>{lens.data?.score ?? 0}%</Badge>
                      </div>
                      {lens.data?.verdict && <div className="text-[#F46049] font-medium">{lens.data.verdict}</div>}
                      {(lens.data?.findings || []).map((f: string, i: number) => (
                        <p key={i} className="text-slate-500">{f}</p>
                      ))}
                      {(lens.data?.suggestions || []).map((s: string, i: number) => (
                        <p key={i} className="text-slate-300 font-medium">Tip: {s}</p>
                      ))}
                    </div>
                  ))}
                </div>

                {recruiterSim.missing_evidence?.length > 0 && (
                  <div className="text-xs text-amber-300">
                    <strong>Skills Lacking Project/Test Evidence:</strong> {recruiterSim.missing_evidence.join(", ")}
                  </div>
                )}

                {recruiterSim.bullet_rewrites?.length > 0 && (
                  <div className="space-y-1.5">
                    <div className="text-xs font-semibold uppercase text-slate-500">Truthful Bullet Improvement Templates</div>
                    <div className="rounded-xl bg-[#070B14] border border-white/10 p-4 space-y-2 text-xs text-slate-200">
                      {recruiterSim.bullet_rewrites.map((b: string, i: number) => (
                        <div key={i}>• {b}</div>
                      ))}
                    </div>
                  </div>
                )}

                <div className="flex items-center gap-2 text-[11px] text-emerald-400">
                  <ShieldCheck className="h-4 w-4 shrink-0" />
                  <span>{recruiterSim.integrity_notice}</span>
                </div>
              </div>
            )}

            {hiringReport && (
              <div className="space-y-4 pt-5 border-t border-slate-200 dark:border-white/10">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <h3 className="font-serif text-xl font-semibold">Explainable Hiring Decision Simulation</h3>
                    <p className="text-xs text-slate-500">Target: {hiringReport.target_role} • Transparent alignment across evidence, resume, projects & education</p>
                  </div>
                  <Badge variant={hiringReport.overall_alignment >= 70 ? "emerald" : "coral"}>
                    Overall Alignment: {hiringReport.overall_alignment}%
                  </Badge>
                </div>

                <div className="grid md:grid-cols-3 gap-4 text-xs">
                  <div className="rounded-xl border border-emerald-500/30 bg-emerald-500/5 p-4 space-y-2">
                    <div className="font-semibold text-emerald-400">Satisfied ({hiringReport.satisfied_requirements?.length || 0})</div>
                    {(hiringReport.satisfied_requirements || []).map((it: any, idx: number) => (
                      <div key={idx}><strong>{it.requirement}</strong>: <span className="text-slate-400">{it.reason}</span></div>
                    ))}
                  </div>
                  <div className="rounded-xl border border-amber-500/30 bg-amber-500/5 p-4 space-y-2">
                    <div className="font-semibold text-amber-400">Partially Satisfied ({hiringReport.partially_satisfied?.length || 0})</div>
                    {(hiringReport.partially_satisfied || []).map((it: any, idx: number) => (
                      <div key={idx}><strong>{it.requirement}</strong>: <span className="text-slate-400">{it.reason}</span></div>
                    ))}
                  </div>
                  <div className="rounded-xl border border-rose-500/30 bg-rose-500/5 p-4 space-y-2">
                    <div className="font-semibold text-rose-400">Missing Requirements ({hiringReport.missing_requirements?.length || 0})</div>
                    {(hiringReport.missing_requirements || []).map((it: any, idx: number) => (
                      <div key={idx}><strong>{it.requirement}</strong>: <span className="text-slate-400">{it.reason}</span></div>
                    ))}
                  </div>
                </div>

                {hiringReport.unverified_claims?.length > 0 && (
                  <div className="text-xs text-amber-300">
                    <strong>Unverified Claims Flagged:</strong> {hiringReport.unverified_claims.join(", ")}
                  </div>
                )}

                {hiringReport.preparation_recommendations?.length > 0 && (
                  <div className="rounded-xl bg-slate-100/70 dark:bg-[#0B101B] p-4 space-y-1 text-xs">
                    <div className="font-semibold text-[#F46049]">Role-Specific Preparation Actions</div>
                    {hiringReport.preparation_recommendations.map((rec: string, i: number) => (
                      <div key={i}>• {rec}</div>
                    ))}
                  </div>
                )}

                <div className="text-[11px] text-slate-500">{hiringReport.disclaimer}</div>
              </div>
            )}
          </div>
        </>
      )}
    </div>
  );
}
