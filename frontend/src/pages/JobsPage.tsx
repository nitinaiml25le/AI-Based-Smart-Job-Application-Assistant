import { FormEvent, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Briefcase, ExternalLink, MapPin, Search, SearchCheck, Sparkles } from "lucide-react";
import { api } from "../api/client";
import { Badge, EmptyState, PageHeader, ScoreBadge, SkeletonCard } from "../components/ui/Primitives";
import { useToast } from "../context/ToastContext";

export default function JobsPage() {
  const [filters, setFilters] = useState({ keywords: "AI", location: "", job_type: "" });
  const [matches, setMatches] = useState<any[]>([]);
  const [provider, setProvider] = useState("Demo Dataset");
  const [profileSummary, setProfileSummary] = useState("");
  const [loading, setLoading] = useState(true);
  const [searching, setSearching] = useState(false);

  const { showToast } = useToast();
  const navigate = useNavigate();

  const runSearch = async (override: any = null) => {
    setSearching(true);
    try {
      const res = await api.post<any>("/jobs/search", override || filters);
      setMatches(res.matches || []);
      setProvider(res.provider || "Demo Dataset");
      setProfileSummary(res.profile_summary || "");
    } catch (err: any) {
      showToast(err.message, "error");
    } finally {
      setLoading(false);
      setSearching(false);
    }
  };

  useEffect(() => {
    runSearch();
  }, []);

  const handleAddToTracker = async (job: any) => {
    try {
      await api.post("/applications", {
        job_id: job.job_id,
        company_name: job.company,
        job_title: job.title,
        apply_url: job.apply_url || "",
        status: "Saved",
      });
      showToast(`Added "${job.title}" to Application Tracker!`, "success");
    } catch (err: any) {
      showToast(err.message, "error");
    }
  };

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    runSearch();
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Smart Job Search & AI Matching"
        subtitle="Multi-agent discovery pipeline ranks roles against your profile skills, education, experience, and location."
      />

      <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 dark:border-white/[0.08] bg-white dark:bg-[#0F1624] px-4 py-2.5 text-xs">
        <div className="flex items-center gap-2">
          <Sparkles className="h-4 w-4 text-[#F46049]" />
          <span>Provider: <strong>{provider}</strong></span>
          {provider.toLowerCase().includes("demo") && (
            <Badge variant="amber">Demo Dataset (configure Adzuna/RapidAPI keys in backend/.env for live APIs)</Badge>
          )}
        </div>
        <span className="text-slate-500">{matches.length} opportunity match(es)</span>
      </div>

      {profileSummary && (
        <div className="saas-card p-4 text-xs text-slate-600 dark:text-slate-300 border-[#F46049]/25">
          <strong className="text-[#F46049]">Career Profile Agent:</strong> {profileSummary}
        </div>
      )}

      <form onSubmit={handleSubmit} className="saas-card p-4 grid sm:grid-cols-2 lg:grid-cols-4 gap-3">
        <div className="relative">
          <Search className="h-4 w-4 text-slate-400 absolute left-3.5 top-3" />
          <input
            className="saas-input pl-10"
            placeholder="Keywords (e.g. AI, Python, React)"
            value={filters.keywords}
            onChange={(e) => setFilters({ ...filters, keywords: e.target.value })}
          />
        </div>
        <input
          className="saas-input"
          placeholder="Location (Bengaluru, Remote)"
          value={filters.location}
          onChange={(e) => setFilters({ ...filters, location: e.target.value })}
        />
        <select
          className="saas-input"
          value={filters.job_type}
          onChange={(e) => setFilters({ ...filters, job_type: e.target.value })}
        >
          <option value="">All Job Types</option>
          <option value="Internship">Internship</option>
          <option value="Full-time">Full-time</option>
          <option value="Fresher">Fresher</option>
        </select>
        <button type="submit" disabled={searching} className="btn-primary">
          {searching ? "Agents Searching..." : "Discover & Rank Jobs"}
        </button>
      </form>

      {loading ? (
        <div className="space-y-4">
          {[1, 2, 3].map((i) => <SkeletonCard key={i} rows={3} />)}
        </div>
      ) : matches.length === 0 ? (
        <EmptyState
          icon={Briefcase}
          title="No jobs matched those filters"
          description="Try broadening your keywords or clearing location/job type filters."
        />
      ) : (
        <div className="grid gap-4">
          {matches.map((job) => (
            <div key={job.job_id} className="saas-card p-5 flex flex-col lg:flex-row lg:items-center justify-between gap-5">
              <div className="space-y-2 flex-1 min-w-0">
                <div className="flex flex-wrap items-center gap-2">
                  <h3 className="font-serif font-semibold text-xl text-slate-900 dark:text-white">{job.title}</h3>
                  <ScoreBadge score={job.compatibility_score} />
                  <Badge variant="coral">{job.job_type}</Badge>
                  {job.is_demo && <Badge>Sample Listing</Badge>}
                </div>

                <div className="flex flex-wrap items-center gap-4 text-xs text-slate-500 dark:text-slate-400">
                  <span className="font-semibold text-slate-700 dark:text-slate-200">{job.company}</span>
                  <span className="flex items-center gap-1"><MapPin className="h-3.5 w-3.5" /> {job.location}</span>
                  <span>Salary: {job.salary_range || "Not Disclosed"}</span>
                </div>

                <p className="text-sm text-slate-600 dark:text-slate-300">{job.simplified_summary}</p>

                <div className="text-xs text-slate-500 dark:text-slate-400 bg-slate-100/70 dark:bg-[#0B101B] rounded-xl px-3 py-2">
                  <strong className="text-[#F46049]">Why it fits:</strong> {job.explanation}
                </div>
              </div>

              <div className="flex flex-wrap lg:flex-col gap-2 shrink-0">
                <button onClick={() => navigate(`/job-analysis/${job.job_id}`)} className="btn-primary text-xs">
                  <SearchCheck className="h-3.5 w-3.5" /> Analyze JD
                </button>
                <button onClick={() => handleAddToTracker(job)} className="btn-secondary text-xs">
                  Track Application
                </button>
                {job.apply_url && (
                  <a
                    href={job.apply_url}
                    target="_blank"
                    rel="noreferrer"
                    className="btn-secondary text-xs justify-center"
                  >
                    <ExternalLink className="h-3.5 w-3.5" /> Original Link
                  </a>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
