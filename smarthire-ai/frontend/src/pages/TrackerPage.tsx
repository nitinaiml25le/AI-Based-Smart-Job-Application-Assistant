import { FormEvent, useEffect, useState } from "react";
import { Bell, ExternalLink, Plus } from "lucide-react";
import { api } from "../api/client";
import { Badge, ConfirmModal, PageHeader, SkeletonCard } from "../components/ui/Primitives";
import { useToast } from "../context/ToastContext";

const STAGES = ["Saved", "Applied", "Assessment", "Interview", "Selected", "Rejected"] as const;

export default function TrackerPage() {
  const [apps, setApps] = useState<any[]>([]);
  const [notifs, setNotifs] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [showAdd, setShowAdd] = useState(false);
  const [form, setForm] = useState({ company_name: "", job_title: "", apply_url: "", status: "Saved", deadline: "", notes: "" });
  const [confirmApplied, setConfirmApplied] = useState<{ app: any; nextStatus: string } | null>(null);

  const { showToast } = useToast();

  const loadTracker = () => {
    setLoading(true);
    Promise.all([api.get<any[]>("/applications"), api.get<any[]>("/applications/notifications")])
      .then(([appList, notifList]) => {
        setApps(appList || []);
        setNotifs(notifList || []);
      })
      .catch((e) => showToast(e.message, "error"))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadTracker();
  }, []);

  const handleCreate = async (e: FormEvent) => {
    e.preventDefault();
    try {
      await api.post("/applications", {
        company_name: form.company_name,
        job_title: form.job_title,
        apply_url: form.apply_url,
        status: form.status,
        deadline: form.deadline ? new Date(form.deadline).toISOString() : null,
        notes: form.notes,
      });
      setShowAdd(false);
      setForm({ company_name: "", job_title: "", apply_url: "", status: "Saved", deadline: "", notes: "" });
      showToast("Application added to tracker!", "success");
      loadTracker();
    } catch (err: any) {
      showToast(err.message, "error");
    }
  };

  const handleStatusChange = async (app: any, nextStatus: string, confirmed = false) => {
    if (nextStatus === "Applied" && app.status === "Saved" && !confirmed) {
      setConfirmApplied({ app, nextStatus });
      return;
    }
    try {
      await api.patch(`/applications/${app.id}`, { status: nextStatus, notes: app.notes });
      showToast(`Moved ${app.company_name} to ${nextStatus}`, "success");
      loadTracker();
    } catch (err: any) {
      showToast(err.message, "error");
    }
  };

  if (loading) return <SkeletonCard rows={6} />;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Application Tracker & Notifications"
        subtitle="Manage every job from Saved to Selected and review application deadline alerts."
        actions={
          <button onClick={() => setShowAdd(true)} className="btn-primary">
            <Plus className="h-4 w-4" /> Add Application
          </button>
        }
      />

      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
        {STAGES.map((stage) => {
          const items = apps.filter((a) => a.status === stage);
          return (
            <div key={stage} className="saas-card p-4 flex flex-col min-h-[240px]">
              <div className="flex items-center justify-between mb-3 pb-2 border-b border-slate-200 dark:border-white/10">
                <span className="font-serif font-semibold text-base">{stage}</span>
                <Badge>{items.length}</Badge>
              </div>
              <div className="space-y-3 flex-1">
                {items.length === 0 ? (
                  <div className="text-xs text-slate-400 text-center py-8">No applications in {stage}</div>
                ) : (
                  items.map((app) => (
                    <div key={app.id} className="rounded-xl border border-slate-200 dark:border-white/10 bg-slate-50/70 dark:bg-[#0B101B] p-3.5 space-y-2">
                      <div className="font-semibold text-sm truncate">{app.job_title}</div>
                      <div className="text-xs text-slate-500">{app.company_name}</div>
                      {app.deadline && (
                        <div className="text-[11px] text-[#F46049]">
                          Deadline: {new Date(app.deadline).toLocaleDateString()}
                        </div>
                      )}
                      <div className="flex items-center gap-2 pt-1">
                        <select
                          className="saas-input py-1.5 text-xs flex-1"
                          value={app.status}
                          onChange={(e) => handleStatusChange(app, e.target.value)}
                        >
                          {STAGES.map((s) => (
                            <option key={s} value={s}>{s}</option>
                          ))}
                        </select>
                        {app.apply_url && (
                          <a href={app.apply_url} target="_blank" rel="noreferrer" className="p-2 rounded-lg border border-slate-200 dark:border-white/10 text-slate-400 hover:text-[#F46049]">
                            <ExternalLink className="h-3.5 w-3.5" />
                          </a>
                        )}
                      </div>
                    </div>
                  ))
                )}
              </div>
            </div>
          );
        })}
      </div>

      {/* Notifications & Reminders Panel */}
      <div className="saas-card p-6 space-y-3">
        <h2 className="font-serif text-xl font-semibold flex items-center gap-2">
          <Bell className="h-5 w-5 text-[#F46049]" /> Application Alerts & Reminders
        </h2>
        {notifs.length === 0 ? (
          <p className="text-xs text-slate-500">Notifications appear automatically as you track applications.</p>
        ) : (
          <div className="grid sm:grid-cols-2 gap-3">
            {notifs.map((n) => (
              <div key={n.id} className="rounded-xl border border-slate-200 dark:border-white/10 p-3.5 text-xs">
                <div className="font-semibold text-sm">{n.title}</div>
                <p className="mt-1 text-slate-500 dark:text-slate-400">{n.message}</p>
              </div>
            ))}
          </div>
        )}
      </div>

      {showAdd && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/65 backdrop-blur-sm p-4">
          <form onSubmit={handleCreate} className="saas-card max-w-md w-full p-6 space-y-3 shadow-2xl">
            <h3 className="font-serif text-xl font-semibold">Add Job Application</h3>
            <input required className="saas-input" placeholder="Company Name" value={form.company_name} onChange={(e) => setForm({ ...form, company_name: e.target.value })} />
            <input required className="saas-input" placeholder="Job Title" value={form.job_title} onChange={(e) => setForm({ ...form, job_title: e.target.value })} />
            <input className="saas-input" placeholder="Original Apply URL" value={form.apply_url} onChange={(e) => setForm({ ...form, apply_url: e.target.value })} />
            <div className="grid grid-cols-2 gap-2">
              <select className="saas-input" value={form.status} onChange={(e) => setForm({ ...form, status: e.target.value })}>
                {STAGES.map((s) => <option key={s} value={s}>{s}</option>)}
              </select>
              <input type="date" className="saas-input" value={form.deadline} onChange={(e) => setForm({ ...form, deadline: e.target.value })} />
            </div>
            <textarea rows={2} className="saas-input" placeholder="Notes (optional)" value={form.notes} onChange={(e) => setForm({ ...form, notes: e.target.value })} />
            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={() => setShowAdd(false)} className="btn-secondary">Cancel</button>
              <button type="submit" className="btn-primary">Save Application</button>
            </div>
          </form>
        </div>
      )}

      <ConfirmModal
        open={Boolean(confirmApplied)}
        title="Confirm External Application Submission"
        message={`Have you officially submitted your application to ${confirmApplied?.app?.company_name} for ${confirmApplied?.app?.job_title}? SmartHire AI requires confirmation before logging an external submission.`}
        confirmLabel="Yes, Mark Applied"
        onCancel={() => setConfirmApplied(null)}
        onConfirm={() => {
          if (!confirmApplied) return;
          const { app, nextStatus } = confirmApplied;
          setConfirmApplied(null);
          handleStatusChange(app, nextStatus, true);
        }}
      />
    </div>
  );
}
