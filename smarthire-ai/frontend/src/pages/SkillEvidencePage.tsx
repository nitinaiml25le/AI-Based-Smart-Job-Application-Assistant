import { ChangeEvent, FormEvent, useEffect, useState } from "react";
import { AlertTriangle, CheckCircle2, FileUp, GitBranch, Network, ShieldCheck, Sparkles } from "lucide-react";
import { api } from "../api/client";
import { Badge, PageHeader, SkeletonCard } from "../components/ui/Primitives";
import { useToast } from "../context/ToastContext";

const STATUS_META: Record<string, { label: string; color: string; badge: "coral" | "amber" | "emerald" | "default" }> = {
  claimed: { label: "Claimed Only (Unverified)", color: "#F46049", badge: "coral" },
  documented: { label: "Documented", color: "#fbbf24", badge: "amber" },
  tested: { label: "Tested", color: "#60a5fa", badge: "default" },
  verified: { label: "Verified", color: "#34d399", badge: "emerald" },
};

export default function SkillEvidencePage() {
  const [graph, setGraph] = useState<any>(null);
  const [selectedNode, setSelectedNode] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  const [githubSkill, setGithubSkill] = useState("");
  const [githubUrl, setGithubUrl] = useState("");
  const [docSkill, setDocSkill] = useState("");
  const [challengeData, setChallengeData] = useState<any>(null);
  const [submissionText, setSubmissionText] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const { showToast } = useToast();

  const loadGraph = () => {
    setLoading(true);
    api
      .get<any>("/evidence/graph")
      .then((res) => {
        setGraph(res);
        if (res.nodes?.length) {
          const first = res.nodes[0];
          setSelectedNode((prev: any) =>
            prev ? res.nodes.find((n: any) => n.skill_name === prev.skill_name) || first : first
          );
          if (!githubSkill) setGithubSkill(first.skill_name);
          if (!docSkill) setDocSkill(first.skill_name);
        }
      })
      .catch((e) => showToast(e.message, "error"))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadGraph();
  }, []);

  const handleAttachGithub = async (e: FormEvent) => {
    e.preventDefault();
    try {
      const updated = await api.post<any>("/evidence/github", {
        skill_name: githubSkill,
        github_url: githubUrl,
      });
      setGraph(updated);
      setGithubUrl("");
      showToast(`GitHub evidence linked to ${githubSkill}!`, "success");
    } catch (err: any) {
      showToast(err.message, "error");
    }
  };

  const handleUploadDoc = async (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file || !docSkill) return;
    const fd = new FormData();
    fd.append("skill_name", docSkill);
    fd.append("file", file);
    try {
      const updated = await api.upload<any>("/evidence/upload-doc", fd);
      setGraph(updated);
      showToast(`Project documentation attached to ${docSkill}!`, "success");
    } catch (err: any) {
      showToast(err.message, "error");
    }
  };

  const handleGenerateChallenge = async (skillName: string) => {
    try {
      const res = await api.post<any>("/evidence/challenge", { skill_name: skillName });
      setChallengeData(res);
      setSubmissionText("");
      showToast(`Practical challenge ready for ${skillName}`, "info");
    } catch (err: any) {
      showToast(err.message, "error");
    }
  };

  const handleSubmitChallenge = async (e: FormEvent) => {
    e.preventDefault();
    if (!challengeData) return;
    setSubmitting(true);
    try {
      const res = await api.post<any>("/evidence/challenge/submit", {
        skill_name: challengeData.skill_name,
        submission_text: submissionText,
      });
      setGraph(res.graph);
      showToast(
        `Challenge graded: ${res.evaluation.score}/100 (${res.evaluation.passed ? "Passed" : "Needs more detail"})`,
        res.evaluation.passed ? "success" : "info"
      );
    } catch (err: any) {
      showToast(err.message, "error");
    } finally {
      setSubmitting(false);
    }
  };

  if (loading || !graph) return <SkeletonCard rows={6} />;

  const { summary, nodes, history } = graph;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Skill Evidence Intelligence Graph"
        subtitle="Distinguishes Claimed, Documented, Tested, and Verified skills — resumes alone never auto-verify a skill."
      />

      {/* Claimed vs Verified KPIs */}
      <div className="grid grid-cols-2 lg:grid-cols-5 gap-4">
        {[
          { label: "Verified Skill Score", val: `${summary.verified_skill_score}%`, accent: "text-[#F46049]" },
          { label: "Verified", val: summary.verified_count, accent: "text-emerald-400" },
          { label: "Tested", val: summary.tested_count, accent: "text-blue-400" },
          { label: "Documented", val: summary.documented_count, accent: "text-amber-400" },
          { label: "Claimed Only", val: summary.claimed_count, accent: "text-[#F46049]" },
        ].map((k) => (
          <div key={k.label} className="saas-card p-4">
            <div className="text-xs text-slate-500">{k.label}</div>
            <div className={`font-serif text-2xl font-bold mt-1 ${k.accent}`}>{k.val}</div>
          </div>
        ))}
      </div>

      {summary.claimed_without_evidence?.length > 0 && (
        <div className="saas-card p-4 border-[#F46049]/35 bg-[#F46049]/5 flex items-start gap-3 text-xs">
          <AlertTriangle className="h-4 w-4 text-[#F46049] shrink-0 mt-0.5" />
          <div>
            <strong className="text-[#F46049]">Unverified Skill Claims Detected:</strong>{" "}
            {summary.claimed_without_evidence.join(", ")}. Link a GitHub repository, upload project documentation, or pass a verification challenge below.
          </div>
        </div>
      )}

      {/* Interactive Skill Graph + Inspector */}
      <div className="grid lg:grid-cols-3 gap-6">
        <div className="saas-card p-6 lg:col-span-2 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="font-serif text-xl font-semibold flex items-center gap-2">
              <Network className="h-5 w-5 text-[#F46049]" /> Interactive Evidence Graph
            </h2>
            <span className="text-xs text-slate-500">Click any skill node to inspect proof</span>
          </div>

          <div className="grid sm:grid-cols-2 md:grid-cols-3 gap-3">
            {nodes.map((node: any) => {
              const meta = STATUS_META[node.status] || STATUS_META.claimed;
              const isSelected = selectedNode?.skill_name === node.skill_name;
              return (
                <button
                  key={node.id}
                  onClick={() => {
                    setSelectedNode(node);
                    setGithubSkill(node.skill_name);
                    setDocSkill(node.skill_name);
                  }}
                  className={`text-left rounded-xl border p-3.5 transition ${
                    isSelected
                      ? "border-[#F46049] bg-[#F46049]/10 shadow-glow"
                      : "border-slate-200 dark:border-white/10 bg-slate-50/70 dark:bg-[#0B101B] hover:border-[#F46049]/40"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-semibold text-sm truncate">{node.skill_name}</span>
                    <span className="h-2.5 w-2.5 rounded-full shrink-0" style={{ backgroundColor: meta.color }} />
                  </div>
                  <div className="mt-2 flex items-center justify-between text-[11px]">
                    <Badge variant={meta.badge}>{node.status}</Badge>
                    <span className="text-slate-400">{node.confidence_score}% conf.</span>
                  </div>
                  <div className="mt-2 text-[11px] text-slate-500">
                    {node.evidence_count} supporting artifact(s)
                  </div>
                </button>
              );
            })}
          </div>
        </div>

        {/* Selected Node Details & Verification Challenge */}
        <div className="saas-card p-6 space-y-4">
          {selectedNode ? (
            <>
              <div className="flex items-center justify-between">
                <h3 className="font-serif text-xl font-semibold">{selectedNode.skill_name}</h3>
                <Badge variant={(STATUS_META[selectedNode.status] || STATUS_META.claimed).badge}>
                  {selectedNode.status}
                </Badge>
              </div>
              <div className="space-y-2 max-h-48 overflow-y-auto">
                {(selectedNode.sources || []).map((src: any, idx: number) => (
                  <div key={idx} className="rounded-lg bg-slate-100/80 dark:bg-[#0B101B] p-2.5 text-xs">
                    <div className="font-semibold flex items-center gap-1.5">
                      <ShieldCheck className="h-3.5 w-3.5 text-[#F46049]" />
                      <span>{src.title}</span>
                    </div>
                    <div className="text-slate-500 mt-0.5">{src.snippet}</div>
                  </div>
                ))}
              </div>
              <button
                onClick={() => handleGenerateChallenge(selectedNode.skill_name)}
                className="btn-primary w-full text-xs"
              >
                <Sparkles className="h-3.5 w-3.5" /> Generate Verification Challenge
              </button>
            </>
          ) : (
            <p className="text-xs text-slate-500">Select a skill node to inspect supporting evidence.</p>
          )}
        </div>
      </div>

      {/* Attach GitHub Repo + Project Doc Upload */}
      <div className="grid md:grid-cols-2 gap-6">
        <form onSubmit={handleAttachGithub} className="saas-card p-5 space-y-3">
          <div className="font-serif text-lg font-semibold flex items-center gap-2">
            <GitBranch className="h-4 w-4 text-[#F46049]" /> Link GitHub Repository Evidence
          </div>
          <div className="grid sm:grid-cols-3 gap-2">
            <select className="saas-input" value={githubSkill} onChange={(e) => setGithubSkill(e.target.value)}>
              {nodes.map((n: any) => <option key={n.skill_name} value={n.skill_name}>{n.skill_name}</option>)}
            </select>
            <input
              required
              className="saas-input sm:col-span-2"
              placeholder="https://github.com/username/project-repo"
              value={githubUrl}
              onChange={(e) => setGithubUrl(e.target.value)}
            />
          </div>
          <button type="submit" className="btn-secondary text-xs">Link Repository</button>
        </form>

        <div className="saas-card p-5 space-y-3">
          <div className="font-serif text-lg font-semibold flex items-center gap-2">
            <FileUp className="h-4 w-4 text-[#F46049]" /> Upload Project Documentation (.pdf, .md, .txt)
          </div>
          <div className="flex flex-wrap items-center gap-3">
            <select className="saas-input max-w-xs" value={docSkill} onChange={(e) => setDocSkill(e.target.value)}>
              {nodes.map((n: any) => <option key={n.skill_name} value={n.skill_name}>{n.skill_name}</option>)}
            </select>
            <label className="btn-secondary text-xs cursor-pointer">
              <FileUp className="h-3.5 w-3.5" /> Choose Documentation
              <input type="file" accept=".pdf,.md,.txt" onChange={handleUploadDoc} className="hidden" />
            </label>
          </div>
        </div>
      </div>

      {/* Practical Verification Challenge */}
      {challengeData && (
        <form onSubmit={handleSubmitChallenge} className="saas-card p-6 space-y-4 border-[#F46049]/40">
          <h3 className="font-serif text-xl font-semibold">
            Practical Verification Challenge: {challengeData.skill_name}
          </h3>
          <p className="text-sm text-slate-700 dark:text-slate-200">{challengeData.challenge.prompt}</p>
          <div className="flex flex-wrap gap-1.5">
            {(challengeData.challenge.criteria || []).map((c: string) => (
              <Badge key={c} variant="amber">{c}</Badge>
            ))}
          </div>
          <textarea
            required
            minLength={15}
            rows={4}
            className="saas-input"
            placeholder="Write your concrete implementation explanation, commands, architecture, or verification steps..."
            value={submissionText}
            onChange={(e) => setSubmissionText(e.target.value)}
          />
          <button type="submit" disabled={submitting} className="btn-primary">
            {submitting ? "Evaluating Proof..." : "Submit Practical Verification"}
          </button>
        </form>
      )}

      {/* Evidence Timeline */}
      {history?.length > 0 && (
        <div className="saas-card p-5 space-y-2">
          <div className="font-serif text-lg font-semibold">Skill Verification Timeline</div>
          <div className="space-y-1.5 max-h-48 overflow-y-auto text-xs">
            {history.map((h: any) => (
              <div key={h.id} className="flex items-center justify-between gap-2 rounded-lg bg-slate-100/70 dark:bg-[#0B101B] px-3 py-2">
                <div className="flex items-center gap-2">
                  <CheckCircle2 className="h-3.5 w-3.5 text-emerald-400" />
                  <span><strong>{h.skill_name}</strong> → {h.status} ({h.confidence_score}%)</span>
                </div>
                <span className="text-slate-400">{new Date(h.recorded_at).toLocaleString()}</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
