import { FormEvent, useEffect, useState } from "react";
import { Compass, ExternalLink, Info, Search, Sparkles } from "lucide-react";
import { api } from "../api/client";
import { Badge, EmptyState, PageHeader, SkeletonCard } from "../components/ui/Primitives";
import { useToast } from "../context/ToastContext";

const CATEGORIES = [
  "All",
  "Internship",
  "Graduate Trainee",
  "Hackathon",
  "Research",
  "Open Source",
  "Competition",
  "Scholarship",
  "Training",
];

export default function OpportunitiesPage() {
  const [category, setCategory] = useState("All");
  const [query, setQuery] = useState("");
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [searching, setSearching] = useState(false);

  const { showToast } = useToast();

  const fetchOpps = (cat = category, q = query) => {
    setSearching(true);
    const params = new URLSearchParams();
    if (cat && cat !== "All") params.set("category", cat);
    if (q.trim()) params.set("q", q.trim());
    api
      .get<any>(`/opportunities?${params.toString()}`)
      .then((res) => setData(res))
      .catch((e) => showToast(e.message, "error"))
      .finally(() => {
        setLoading(false);
        setSearching(false);
      });
  };

  useEffect(() => {
    fetchOpps("All", "");
  }, []);

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    fetchOpps(category, query);
  };

  if (loading) return <SkeletonCard rows={5} />;

  const opps = data?.opportunities || [];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Expanded Opportunity Discovery"
        subtitle="Explore internships, graduate trainee roles, hackathons, research, open-source programs, competitions, scholarships, and verified training."
      />

      {data?.source_disclosure && (
        <div className="saas-card p-4 border-l-4 border-l-[#F46049] flex items-start gap-3 text-xs text-slate-500 dark:text-slate-300">
          <Info className="h-4 w-4 text-[#F46049] shrink-0 mt-0.5" />
          <span>{data.source_disclosure}</span>
        </div>
      )}

      <form onSubmit={handleSubmit} className="saas-card p-5 space-y-4">
        <div className="flex flex-wrap gap-2">
          {CATEGORIES.map((cat) => (
            <button
              key={cat}
              type="button"
              onClick={() => {
                setCategory(cat);
                fetchOpps(cat, query);
              }}
              className={`rounded-full px-3.5 py-1.5 text-xs font-medium transition border ${
                category === cat
                  ? "bg-[#F46049] text-white border-[#F46049]"
                  : "border-slate-200 dark:border-white/10 text-slate-600 dark:text-slate-300 hover:border-[#F46049]/50"
              }`}
            >
              {cat}
            </button>
          ))}
        </div>

        <div className="flex flex-col sm:flex-row gap-3">
          <input
            className="saas-input flex-1"
            placeholder="Filter by keyword, skill, or organization (e.g. Python, ML, Open Source)..."
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
          <button type="submit" disabled={searching} className="btn-primary shrink-0">
            <Search className="h-4 w-4" /> {searching ? "Filtering..." : "Discover Opportunities"}
          </button>
        </div>
      </form>

      {opps.length === 0 ? (
        <EmptyState
          icon={Compass}
          title="No matching opportunities"
          description="Try clearing your search filter or switching to 'All' categories."
        />
      ) : (
        <div className="grid md:grid-cols-2 gap-5">
          {opps.map((o: any) => (
            <div key={o.id} className="saas-card p-5 flex flex-col justify-between gap-4">
              <div className="space-y-3">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="flex flex-wrap items-center gap-2 mb-1">
                      <Badge variant="coral">{o.category}</Badge>
                      <Badge variant="default">Deadline: {o.deadline}</Badge>
                    </div>
                    <h3 className="font-serif text-xl font-semibold">{o.title}</h3>
                    <div className="text-xs text-slate-500 mt-0.5">{o.organization} • {o.location}</div>
                  </div>
                  <div className="text-right shrink-0">
                    <div className="text-[11px] text-slate-500">Relevance</div>
                    <div className="font-serif text-2xl font-bold text-[#F46049]">{o.skill_relevance}%</div>
                  </div>
                </div>

                <p className="text-xs text-slate-600 dark:text-slate-300 leading-relaxed">{o.description}</p>

                <div className="rounded-xl bg-slate-100/70 dark:bg-[#0B101B] p-3 text-xs space-y-1">
                  <div><strong>Eligibility:</strong> {o.eligibility_analysis}</div>
                  <div className="flex flex-wrap gap-1.5 pt-1">
                    {(o.required_skills || []).map((sk: string) => {
                      const matched = (o.matched_skills || []).some((m: string) => m.toLowerCase() === sk.toLowerCase());
                      return <Badge key={sk} variant={matched ? "emerald" : "amber"}>{sk}</Badge>;
                    })}
                  </div>
                </div>

                <div className="flex flex-wrap gap-1.5">
                  {(o.quality_indicators || []).map((qi: string, idx: number) => (
                    <span key={idx} className="inline-flex items-center gap-1 text-[11px] text-emerald-400">
                      <Sparkles className="h-3 w-3" /> {qi}
                    </span>
                  ))}
                </div>
              </div>

              <div className="flex items-center justify-between pt-3 border-t border-slate-200 dark:border-white/10 text-[11px] text-slate-500">
                <span>{o.source_provider} • Verified {o.last_verified_at}</span>
                {o.source_url && (
                  <a
                    href={o.source_url}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1 font-semibold text-[#F46049] hover:underline"
                  >
                    Official Portal <ExternalLink className="h-3 w-3" />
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
