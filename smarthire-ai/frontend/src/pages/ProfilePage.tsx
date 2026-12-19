import { FormEvent, useEffect, useState } from "react";
import { Plus, Save, Trash2 } from "lucide-react";
import { api } from "../api/client";
import { Badge, PageHeader, SkeletonCard } from "../components/ui/Primitives";
import { useToast } from "../context/ToastContext";

export default function ProfilePage() {
  const [userInfo, setUserInfo] = useState<{ full_name: string; email: string } | null>(null);
  const [profile, setProfile] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);

  const [newProject, setNewProject] = useState({ title: "", description: "", tech_stack: "" });
  const [newCert, setNewCert] = useState("");
  const [techInput, setTechInput] = useState("");
  const [langInput, setLangInput] = useState("");
  const [softInput, setSoftInput] = useState("");
  const [interestInput, setInterestInput] = useState("");
  const [locInput, setLocInput] = useState("");
  const [roleInput, setRoleInput] = useState("");

  const { showToast } = useToast();

  useEffect(() => {
    setLoading(true);
    api
      .get<{ user: any; profile: any }>("/profile")
      .then((res) => {
        setUserInfo(res.user);
        const p = res.profile;
        setProfile(p);
        setTechInput((p.technical_skills || []).join(", "));
        setLangInput((p.programming_languages || []).join(", "));
        setSoftInput((p.soft_skills || []).join(", "));
        setInterestInput((p.career_interests || []).join(", "));
        setLocInput((p.preferred_locations || []).join(", "));
        setRoleInput((p.preferred_roles || []).join(", "));
      })
      .catch((e) => showToast(e.message, "error"))
      .finally(() => setLoading(false));
  }, []);

  const splitCsv = (str: string) =>
    str
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);

  const handleSaveProfile = async (e: FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      await api.put("/profile", {
        college: profile.college || "",
        degree: profile.degree || "",
        branch: profile.branch || "",
        semester: profile.semester || "",
        cgpa: profile.cgpa ? Number(profile.cgpa) : null,
        programming_languages: splitCsv(langInput),
        technical_skills: splitCsv(techInput),
        soft_skills: splitCsv(softInput),
        projects: profile.projects || [],
        certifications: profile.certifications || [],
        career_interests: splitCsv(interestInput),
        preferred_locations: splitCsv(locInput),
        preferred_roles: splitCsv(roleInput),
        experience_level: profile.experience_level || "Fresher",
      });
      showToast("Student profile saved to database!", "success");
    } catch (err: any) {
      showToast(err.message, "error");
    } finally {
      setSaving(false);
    }
  };

  const handleAddProject = () => {
    if (!newProject.title.trim()) return;
    const item = {
      title: newProject.title.trim(),
      description: newProject.description.trim(),
      tech_stack: splitCsv(newProject.tech_stack),
    };
    setProfile((p: any) => ({ ...p, projects: [...(p.projects || []), item] }));
    setNewProject({ title: "", description: "", tech_stack: "" });
  };

  const handleAddCert = () => {
    if (!newCert.trim()) return;
    setProfile((p: any) => ({ ...p, certifications: [...(p.certifications || []), newCert.trim()] }));
    setNewCert("");
  };

  if (loading || !profile) return <SkeletonCard rows={6} />;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Student Career Profile"
        subtitle={`${userInfo?.full_name || ""} (${userInfo?.email || ""}) — keep your skills, projects, and target roles updated for accurate AI matching.`}
      />

      {profile.ai_career_summary && (
        <div className="saas-card p-5 border-[#F46049]/30 bg-[#F46049]/5 text-sm">
          <div className="text-xs font-semibold uppercase tracking-wider text-[#F46049] mb-1">
            Career Profile Agent Summary
          </div>
          <p className="text-slate-700 dark:text-slate-200">{profile.ai_career_summary}</p>
        </div>
      )}

      <form onSubmit={handleSaveProfile} className="space-y-6">
        <div className="saas-card p-6 space-y-4">
          <h2 className="font-serif text-xl font-semibold">Academic Information</h2>
          <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
            <div>
              <label className="text-xs font-medium text-slate-500">College / University</label>
              <input className="saas-input mt-1" value={profile.college || ""} onChange={(e) => setProfile({ ...profile, college: e.target.value })} placeholder="e.g. VTU / NIT" />
            </div>
            <div>
              <label className="text-xs font-medium text-slate-500">Degree</label>
              <input className="saas-input mt-1" value={profile.degree || ""} onChange={(e) => setProfile({ ...profile, degree: e.target.value })} />
            </div>
            <div>
              <label className="text-xs font-medium text-slate-500">Branch / Specialization</label>
              <input className="saas-input mt-1" value={profile.branch || ""} onChange={(e) => setProfile({ ...profile, branch: e.target.value })} />
            </div>
            <div>
              <label className="text-xs font-medium text-slate-500">Semester</label>
              <input className="saas-input mt-1" value={profile.semester || ""} onChange={(e) => setProfile({ ...profile, semester: e.target.value })} />
            </div>
            <div>
              <label className="text-xs font-medium text-slate-500">CGPA (optional)</label>
              <input type="number" step="0.01" max="10" className="saas-input mt-1" value={profile.cgpa ?? ""} onChange={(e) => setProfile({ ...profile, cgpa: e.target.value })} placeholder="8.5" />
            </div>
            <div>
              <label className="text-xs font-medium text-slate-500">Experience Level</label>
              <select className="saas-input mt-1" value={profile.experience_level || "Fresher"} onChange={(e) => setProfile({ ...profile, experience_level: e.target.value })}>
                <option value="Student">Student</option>
                <option value="Fresher">Fresher</option>
                <option value="0-1 Years">0-1 Years</option>
                <option value="Experienced">Experienced</option>
              </select>
            </div>
          </div>
        </div>

        <div className="saas-card p-6 space-y-4">
          <h2 className="font-serif text-xl font-semibold">Skills & Career Preferences</h2>
          <div className="grid sm:grid-cols-2 gap-4">
            <div className="sm:col-span-2">
              <label className="text-xs font-medium text-slate-500">Technical Skills (comma-separated)</label>
              <input className="saas-input mt-1" value={techInput} onChange={(e) => setTechInput(e.target.value)} placeholder="Python, FastAPI, React, SQL, Machine Learning, Docker" />
            </div>
            <div>
              <label className="text-xs font-medium text-slate-500">Programming Languages</label>
              <input className="saas-input mt-1" value={langInput} onChange={(e) => setLangInput(e.target.value)} placeholder="Python, JavaScript, SQL" />
            </div>
            <div>
              <label className="text-xs font-medium text-slate-500">Soft Skills</label>
              <input className="saas-input mt-1" value={softInput} onChange={(e) => setSoftInput(e.target.value)} placeholder="Communication, Leadership" />
            </div>
            <div>
              <label className="text-xs font-medium text-slate-500">Career Interests</label>
              <input className="saas-input mt-1" value={interestInput} onChange={(e) => setInterestInput(e.target.value)} placeholder="AI/ML, Full-Stack Development" />
            </div>
            <div>
              <label className="text-xs font-medium text-slate-500">Preferred Job Roles</label>
              <input className="saas-input mt-1" value={roleInput} onChange={(e) => setRoleInput(e.target.value)} placeholder="AI / Machine Learning Intern, Full-Stack Engineer" />
            </div>
            <div className="sm:col-span-2">
              <label className="text-xs font-medium text-slate-500">Preferred Locations</label>
              <input className="saas-input mt-1" value={locInput} onChange={(e) => setLocInput(e.target.value)} placeholder="Bengaluru, Hyderabad, Remote" />
            </div>
          </div>
        </div>

        <div className="grid lg:grid-cols-2 gap-6">
          <div className="saas-card p-6 space-y-4">
            <h2 className="font-serif text-xl font-semibold">Projects</h2>
            <div className="space-y-2">
              {(profile.projects || []).map((proj: any, idx: number) => (
                <div key={idx} className="rounded-xl border border-slate-200 dark:border-white/10 p-3 flex justify-between gap-2">
                  <div>
                    <div className="font-semibold text-sm">{proj.title}</div>
                    <p className="text-xs text-slate-500">{proj.description}</p>
                    <div className="mt-1 flex flex-wrap gap-1">
                      {(proj.tech_stack || []).map((t: string) => <Badge key={t} variant="coral">{t}</Badge>)}
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() => setProfile({ ...profile, projects: profile.projects.filter((_: any, i: number) => i !== idx) })}
                    className="text-rose-500 hover:bg-rose-500/10 p-1.5 rounded-lg h-fit"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              ))}
            </div>
            <div className="space-y-2 pt-2 border-t border-slate-200 dark:border-white/10">
              <input className="saas-input" placeholder="Project Title" value={newProject.title} onChange={(e) => setNewProject({ ...newProject, title: e.target.value })} />
              <input className="saas-input" placeholder="Short description & measurable outcome" value={newProject.description} onChange={(e) => setNewProject({ ...newProject, description: e.target.value })} />
              <div className="flex gap-2">
                <input className="saas-input" placeholder="Tech stack (Python, React, FastAPI)" value={newProject.tech_stack} onChange={(e) => setNewProject({ ...newProject, tech_stack: e.target.value })} />
                <button type="button" onClick={handleAddProject} className="btn-secondary shrink-0">
                  <Plus className="h-4 w-4" /> Add
                </button>
              </div>
            </div>
          </div>

          <div className="saas-card p-6 space-y-4">
            <h2 className="font-serif text-xl font-semibold">Certifications</h2>
            <div className="space-y-2">
              {(profile.certifications || []).map((c: string, idx: number) => (
                <div key={idx} className="rounded-xl border border-slate-200 dark:border-white/10 p-3 flex justify-between items-center text-sm">
                  <span>{c}</span>
                  <button
                    type="button"
                    onClick={() => setProfile({ ...profile, certifications: profile.certifications.filter((_: any, i: number) => i !== idx) })}
                    className="text-rose-500 hover:bg-rose-500/10 p-1.5 rounded-lg"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              ))}
            </div>
            <div className="flex gap-2 pt-2 border-t border-slate-200 dark:border-white/10">
              <input className="saas-input" placeholder="Certification Name (e.g. AWS Cloud Practitioner)" value={newCert} onChange={(e) => setNewCert(e.target.value)} />
              <button type="button" onClick={handleAddCert} className="btn-secondary shrink-0">
                <Plus className="h-4 w-4" /> Add
              </button>
            </div>
          </div>
        </div>

        <div className="flex justify-end">
          <button type="submit" disabled={saving} className="btn-primary px-6 py-3">
            <Save className="h-4 w-4" />
            {saving ? "Saving..." : "Save Full Profile"}
          </button>
        </div>
      </form>
    </div>
  );
}
