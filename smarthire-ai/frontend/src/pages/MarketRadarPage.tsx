import { useEffect, useState } from "react";
import { BarChart3, Building2, Info, RefreshCw, TrendingUp } from "lucide-react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api } from "../api/client";
import { Badge, PageHeader, SkeletonCard } from "../components/ui/Primitives";
import { useToast } from "../context/ToastContext";

export default function MarketRadarPage() {
  const [radar, setRadar] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);

  const { showToast } = useToast();

  const loadRadar = () => {
    setRefreshing(true);
    api
      .get<any>("/market/radar")
      .then(setRadar)
      .catch((e) => showToast(e.message, "error"))
      .finally(() => {
        setLoading(false);
        setRefreshing(false);
      });
  };

  useEffect(() => {
    loadRadar();
  }, []);

  if (loading || !radar) return <SkeletonCard rows={6} />;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Job Market Intelligence Radar"
        subtitle="Aggregates real skill demand, company requirements, and role trends strictly from stored job listings."
        actions={
          <button onClick={loadRadar} disabled={refreshing} className="btn-primary">
            <RefreshCw className={`h-4 w-4 ${refreshing ? "animate-spin" : ""}`} /> Refresh Radar
          </button>
        }
      />

      {/* Honest Data Sources & Limitations Disclosure */}
      <div className="saas-card p-4 border-amber-500/30 bg-amber-500/5 text-xs space-y-1.5">
        <div className="flex flex-wrap items-center gap-2 font-semibold text-amber-300">
          <Info className="h-4 w-4" />
          <span>Dataset Transparency: {radar.jobs_analyzed} stored job(s) • Collected {radar.collection_window}</span>
          {(radar.data_sources || []).map((ds: any) => (
            <Badge key={ds.provider} variant="amber">{ds.provider}: {ds.listings_count}</Badge>
          ))}
        </div>
        <p className="text-slate-400">{radar.limitations}</p>
      </div>

      {/* Top Requested Skills Chart + Emerging */}
      <div className="grid lg:grid-cols-3 gap-6">
        <div className="saas-card p-6 lg:col-span-2">
          <h2 className="font-serif text-xl font-semibold mb-4 flex items-center gap-2">
            <BarChart3 className="h-5 w-5 text-[#F46049]" /> Most Requested Skills (% of Stored Jobs)
          </h2>
          {radar.top_skills?.length === 0 ? (
            <p className="text-xs text-slate-500 py-8 text-center">No jobs stored yet. Run Smart Job Search to ingest job listings.</p>
          ) : (
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={radar.top_skills} margin={{ left: -12 }}>
                  <CartesianGrid strokeDasharray="3 3" strokeOpacity={0.12} />
                  <XAxis dataKey="skill" tick={{ fontSize: 10 }} />
                  <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                  <Tooltip contentStyle={{ backgroundColor: "#0F1624", borderRadius: "12px", fontSize: "12px" }} />
                  <Bar name="Demand %" dataKey="percentage" fill="#F46049" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        <div className="saas-card p-6 space-y-4">
          <h2 className="font-serif text-xl font-semibold flex items-center gap-2">
            <TrendingUp className="h-5 w-5 text-[#F46049]" /> Emerging & Preferred Skills
          </h2>
          <div className="flex flex-wrap gap-1.5">
            {(radar.emerging_skills || []).map((e: any) => (
              <Badge key={e.skill} variant="coral">{e.skill} ({e.mentions})</Badge>
            ))}
          </div>
          <div className="pt-3 border-t border-slate-200 dark:border-white/10 space-y-2">
            <div className="text-xs font-semibold uppercase text-slate-500">Recommended Skills to Learn</div>
            <ul className="space-y-1.5 text-xs text-slate-600 dark:text-slate-300 list-disc pl-4">
              {(radar.recommendations || []).map((r: string, i: number) => <li key={i}>{r}</li>)}
            </ul>
          </div>
        </div>
      </div>

      {/* Company Comparisons */}
      <div className="saas-card p-6 space-y-4">
        <h2 className="font-serif text-xl font-semibold flex items-center gap-2">
          <Building2 className="h-5 w-5 text-[#F46049]" /> Company Requirement Comparison
        </h2>
        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {(radar.company_comparisons || []).map((c: any) => (
            <div key={c.company} className="rounded-xl border border-slate-200 dark:border-white/10 bg-slate-50/70 dark:bg-[#0B101B] p-4 space-y-2">
              <div className="font-semibold text-sm">{c.company}</div>
              <div className="text-xs text-slate-500">{c.sample_roles.join(", ")}</div>
              <div className="flex flex-wrap gap-1">
                {(c.required_skills || []).map((sk: string) => <Badge key={sk}>{sk}</Badge>)}
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
