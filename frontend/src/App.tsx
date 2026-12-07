import { useEffect, useState } from 'react';
import {
  Cpu, Play, RotateCcw, FastForward, Zap, ShieldAlert,
  Clock, AlertTriangle, FolderOpen, Terminal, Layers, FileJson,
  ExternalLink, RefreshCw, Database, Check, Copy,
} from 'lucide-react';
import { api } from './api';
import type { AuditLogEntry, DocumentPreview, JobRecord, PresetScenario } from './types';
import { SpecialistViews } from './components/SpecialistViews';
import { ExecutionPipeline } from './components/ExecutionPipeline';
import { ApprovalQueue } from './components/ApprovalQueue';
import { McpAuditLab } from './components/McpAuditLab';
import { DataRoomView, SourceDrawer } from './components/SourceDrawer';

type TabId = 'mission' | 'approvals' | 'dataroom' | 'mcp';

export default function App() {
  const [tab, setTab] = useState<TabId>('mission');
  const [presets, setPresets] = useState<PresetScenario[]>([]);
  const [jobs, setJobs] = useState<JobRecord[]>([]);
  const [activeJob, setActiveJob] = useState<JobRecord | null>(null);
  const [auditLogs, setAuditLogs] = useState<AuditLogEntry[]>([]);
  const [sentEmails, setSentEmails] = useState<any[]>([]);
  const [issuedPos, setIssuedPos] = useState<any[]>([]);
  const [prompt, setPrompt] = useState('');
  const [injectFailure, setInjectFailure] = useState(true);
  const [busy, setBusy] = useState(false);
  const [banner, setBanner] = useState<{ tone: 'emerald' | 'amber' | 'red'; text: string } | null>(null);
  const [workspaceDocs, setWorkspaceDocs] = useState<{ path: string; category: string; size_bytes: number }[]>([]);
  const [mailbox, setMailbox] = useState<any[]>([]);
  const [drawerDoc, setDrawerDoc] = useState<DocumentPreview | null>(null);
  const [drawerLoading, setDrawerLoading] = useState(false);
  const [showJson, setShowJson] = useState(false);
  const [copiedJson, setCopiedJson] = useState(false);

  const loadWorkspace = async () => {
    const [pRes, jRes, wRes] = await Promise.all([api.presets(), api.listJobs(), api.workspaceDocuments()]);
    setPresets(pRes.presets);
    setJobs(jRes.jobs);
    setSentEmails(jRes.sent_emails);
    setIssuedPos(jRes.issued_pos);
    setWorkspaceDocs(wRes.documents);
    setMailbox(wRes.mailbox);
    if (jRes.jobs.length > 0 && !activeJob) {
      await selectJob(jRes.jobs[0].job_id);
    } else if (!prompt && pRes.presets.length > 0) {
      setPrompt(pRes.presets[0].prompt);
    }
  };

  useEffect(() => {
    loadWorkspace().catch(console.error);
  }, []);

  const selectJob = async (jobId: string) => {
    const env = await api.getJob(jobId);
    setActiveJob(env.job);
    setAuditLogs(env.audit_logs);
    setSentEmails(env.sent_emails);
    setIssuedPos(env.issued_pos);
  };

  const runJob = async (customPrompt?: string, presetId?: string, failFlag?: boolean) => {
    const text = (customPrompt ?? prompt).trim();
    if (!text) return;
    setBusy(true);
    setBanner(null);
    try {
      const env = await api.createJob(text, presetId, failFlag ?? injectFailure);
      setActiveJob(env.job);
      setAuditLogs(env.audit_logs);
      setSentEmails(env.sent_emails);
      setIssuedPos(env.issued_pos);
      const list = await api.listJobs();
      setJobs(list.jobs);
      setTab('mission');
    } catch (e: any) {
      setBanner({ tone: 'red', text: e.message });
    } finally {
      setBusy(false);
    }
  };

  const handleDecide = async (approvalId: string, decision: 'approve' | 'reject', reviewer: string, note: string) => {
    if (!activeJob) return;
    setBusy(true);
    try {
      const env = await api.decideApproval(activeJob.job_id, approvalId, decision, reviewer, note);
      setActiveJob(env.job);
      setAuditLogs(env.audit_logs);
      setSentEmails(env.sent_emails);
      setIssuedPos(env.issued_pos);
      const list = await api.listJobs();
      setJobs(list.jobs);
      setBanner({
        tone: decision === 'approve' ? 'emerald' : 'amber',
        text: `Action ${decision}d by ${reviewer} and committed to SQLite ledger.`,
      });
    } finally {
      setBusy(false);
    }
  };

  const handleSimEvent = async () => {
    if (!activeJob) return;
    setBusy(true);
    try {
      const env = await api.simulateEvent(activeJob.job_id, 'day_3_disruption');
      setActiveJob(env.job);
      setAuditLogs(env.audit_logs);
      const wRes = await api.workspaceDocuments();
      setMailbox(wRes.mailbox);
      setBanner({
        tone: 'amber',
        text: `Advanced to Day ${env.job.sim_day} (${env.job.sim_date}): Trane reply logged, Arjun OOO auto-delegated to Ananya Sen, Siemens +$65k copper surcharge re-leveled.`,
      });
    } finally {
      setBusy(false);
    }
  };

  const handleCrashRecover = async () => {
    if (!activeJob) return;
    setBusy(true);
    try {
      const res = await api.simulateCrashRecover(activeJob.job_id);
      setActiveJob(res.job);
      setAuditLogs(res.audit_logs);
      setBanner({
        tone: 'emerald',
        text: `Cold-restart recovery complete (Checkpoint v${res.checkpoint_version}): ${res.idempotent_steps_skipped} steps skipped via idempotency keys · ${res.duplicate_emails_sent} duplicate emails · ${res.duplicate_pos_issued} duplicate POs.`,
      });
    } finally {
      setBusy(false);
    }
  };

  const handleReset = async () => {
    setBusy(true);
    try {
      await api.resetDemo();
      setActiveJob(null);
      setAuditLogs([]);
      setSentEmails([]);
      setIssuedPos([]);
      setJobs([]);
      setBanner({ tone: 'emerald', text: 'Demo reset to Day 1 clean Project Alpha seed.' });
      await loadWorkspace();
    } finally {
      setBusy(false);
    }
  };

  const openDoc = async (path: string) => {
    setDrawerLoading(true);
    setDrawerDoc(null);
    try {
      const d = await api.readDocument(path);
      setDrawerDoc(d);
    } finally {
      setDrawerLoading(false);
    }
  };

  const pendingApprovals = activeJob?.approvals.filter((a) => a.status === 'pending').length ?? 0;

  return (
    <div className="min-h-screen flex flex-col bg-[#F5F6F3] text-[#14171A]">
      {/* Top Bar */}
      <header className="h-14 bg-white border-b border-zinc-200 px-4 lg:px-6 flex items-center justify-between sticky top-0 z-30">
        <div className="flex items-center gap-3 min-w-0">
          <div className="w-8 h-8 rounded bg-zinc-900 text-amber-400 flex items-center justify-center shrink-0">
            <Cpu className="w-4 h-4" />
          </div>
          <div className="min-w-0">
            <div className="flex items-center gap-2">
              <span className="text-sm font-bold tracking-tight text-zinc-900">AMBER COMPUTER</span>
              <span className="hidden sm:inline-block px-1.5 py-0.5 rounded bg-amber-100 text-amber-900 font-mono text-[10px] font-semibold">
                TRACK 01 · AGI
              </span>
            </div>
            <div className="text-[11px] text-zinc-500 truncate">
              Project Alpha · 40MW Hyperscale Data Center (Navi Mumbai)
            </div>
          </div>
        </div>

        <div className="flex items-center gap-2.5">
          {activeJob && (
            <div className="hidden md:flex items-center gap-2 px-2.5 py-1 rounded bg-zinc-100 border border-zinc-200 text-xs font-mono tabular-nums">
              <Clock className="w-3.5 h-3.5 text-amber-600" />
              <span>Day {activeJob.sim_day} · {activeJob.sim_date}</span>
              <span className="text-zinc-300">|</span>
              <Database className="w-3.5 h-3.5 text-emerald-700" />
              <span>v{activeJob.checkpoint_version}</span>
            </div>
          )}
          <button
            disabled={busy}
            onClick={handleReset}
            className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded border border-zinc-300 bg-white hover:bg-zinc-50 text-xs font-medium text-zinc-700 cursor-pointer"
            title="Reset SQLite & Project Alpha workspace to Day 1"
          >
            <RotateCcw className="w-3.5 h-3.5" /> Reset Demo
          </button>
        </div>
      </header>

      <div className="flex-1 flex flex-col lg:flex-row max-w-[1600px] w-full mx-auto">
        {/* Left Navigation & Jobs Rail */}
        <aside className="w-full lg:w-64 bg-white border-b lg:border-b-0 lg:border-r border-zinc-200 p-3 flex flex-col gap-4 shrink-0">
          <nav className="flex lg:flex-col gap-1 overflow-x-auto">
            {[
              { id: 'mission', label: 'Mission Control', icon: Layers },
              { id: 'approvals', label: 'Approval Queue', icon: ShieldAlert, badge: pendingApprovals },
              { id: 'dataroom', label: 'Project Data Room', icon: FolderOpen },
              { id: 'mcp', label: 'MCP & Audit Lab', icon: Terminal },
            ].map((item) => {
              const Icon = item.icon;
              const active = tab === item.id;
              return (
                <button
                  key={item.id}
                  onClick={() => setTab(item.id as TabId)}
                  className={`flex items-center justify-between gap-2 px-3 py-2 rounded text-xs font-medium whitespace-nowrap cursor-pointer ${
                    active ? 'bg-zinc-900 text-white' : 'text-zinc-700 hover:bg-zinc-100'
                  }`}
                >
                  <span className="flex items-center gap-2">
                    <Icon className="w-4 h-4" />
                    {item.label}
                  </span>
                  {item.badge ? (
                    <span className="px-1.5 py-0.5 rounded bg-amber-500 text-zinc-950 font-mono text-[10px] font-bold tabular-nums">
                      {item.badge}
                    </span>
                  ) : null}
                </button>
              );
            })}
          </nav>

          {/* Telemetry Summary */}
          <div className="grid grid-cols-3 lg:grid-cols-1 gap-2 border-t border-zinc-200 pt-3">
            <div className="bg-zinc-50 border border-zinc-200 rounded p-2.5">
              <div className="text-[10px] uppercase tracking-wider text-zinc-500">POs Issued</div>
              <div className="text-base font-bold font-mono tabular-nums text-zinc-900">{issuedPos.length}</div>
            </div>
            <div className="bg-zinc-50 border border-zinc-200 rounded p-2.5">
              <div className="text-[10px] uppercase tracking-wider text-zinc-500">Emails Sent</div>
              <div className="text-base font-bold font-mono tabular-nums text-zinc-900">{sentEmails.length}</div>
            </div>
            <div className="bg-zinc-50 border border-zinc-200 rounded p-2.5">
              <div className="text-[10px] uppercase tracking-wider text-zinc-500">Idempotent Skips</div>
              <div className="text-base font-bold font-mono tabular-nums text-emerald-700">
                {activeJob?.telemetry.idempotent_skips ?? 0}
              </div>
            </div>
          </div>

          {/* Persisted Jobs */}
          <div className="hidden lg:block border-t border-zinc-200 pt-3 flex-1 overflow-y-auto">
            <div className="text-[10px] font-semibold uppercase tracking-wider text-zinc-500 mb-2 px-1">
              Durable Jobs ({jobs.length})
            </div>
            <div className="space-y-1.5">
              {jobs.map((j) => (
                <button
                  key={j.job_id}
                  onClick={() => selectJob(j.job_id)}
                  className={`w-full text-left p-2 rounded border text-xs cursor-pointer ${
                    activeJob?.job_id === j.job_id
                      ? 'border-amber-400 bg-amber-50/70'
                      : 'border-zinc-200 bg-white hover:bg-zinc-50'
                  }`}
                >
                  <div className="flex items-center justify-between font-mono text-[10px] text-zinc-500">
                    <span>{j.job_id}</span>
                    <span>Day {j.sim_day}</span>
                  </div>
                  <div className="font-medium text-zinc-900 truncate mt-0.5">{j.prompt}</div>
                </button>
              ))}
            </div>
          </div>
        </aside>

        {/* Main Content */}
        <main className="flex-1 p-4 lg:p-6 space-y-5 min-w-0">
          {banner && (
            <div
              className={`px-4 py-2.5 rounded-lg border text-xs font-medium flex items-center justify-between gap-2 ${
                banner.tone === 'emerald'
                  ? 'bg-emerald-50 border-emerald-200 text-emerald-900'
                  : banner.tone === 'amber'
                  ? 'bg-amber-50 border-amber-200 text-amber-950'
                  : 'bg-red-50 border-red-200 text-red-900'
              }`}
            >
              <span>{banner.text}</span>
              <button onClick={() => setBanner(null)} className="text-xs underline cursor-pointer">Dismiss</button>
            </div>
          )}

          {tab === 'mission' && (
            <>
              {/* Plain-English Command Composer */}
              <section className="bg-white border border-zinc-200 rounded-lg p-4 space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-1.5">
                    {presets.map((p) => (
                      <button
                        key={p.id}
                        disabled={busy}
                        onClick={() => {
                          setPrompt(p.prompt);
                          setInjectFailure(p.inject_transient_failure);
                          runJob(p.prompt, p.id, p.inject_transient_failure);
                        }}
                        className="px-2.5 py-1 rounded border border-zinc-300 bg-zinc-50 hover:bg-amber-50 hover:border-amber-400 text-xs font-medium text-zinc-800 cursor-pointer disabled:opacity-50"
                      >
                        <span className="font-mono text-[10px] text-amber-700 mr-1">{p.track_ref}</span>
                        {p.label}
                      </button>
                    ))}
                  </div>
                  <label className="inline-flex items-center gap-1.5 text-xs text-zinc-600 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={injectFailure}
                      onChange={(e) => setInjectFailure(e.target.checked)}
                      className="rounded border-zinc-300"
                    />
                    Inject P6 503 Tool Failure
                  </label>
                </div>

                <div className="flex flex-col sm:flex-row gap-2">
                  <input
                    type="text"
                    value={prompt}
                    onChange={(e) => setPrompt(e.target.value)}
                    onKeyDown={(e) => e.key === 'Enter' && runJob()}
                    placeholder="Give Amber any construction procurement job in plain English..."
                    className="flex-1 px-3.5 py-2.5 rounded border border-zinc-300 text-sm text-zinc-900 focus:outline-none focus:border-amber-500"
                  />
                  <button
                    disabled={busy || !prompt.trim()}
                    onClick={() => runJob()}
                    className="inline-flex items-center justify-center gap-1.5 px-5 py-2.5 rounded bg-zinc-900 hover:bg-zinc-800 text-white text-xs font-semibold cursor-pointer disabled:opacity-50 shrink-0"
                  >
                    <Play className="w-3.5 h-3.5" /> {busy ? 'Running...' : 'Run Amber Computer'}
                  </button>
                </div>
              </section>

              {activeJob && (
                <>
                  {/* Time-Travel & Resilience Controls */}
                  <section className="flex flex-wrap items-center justify-between gap-2 bg-white border border-zinc-200 rounded-lg px-4 py-3">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-xs font-semibold text-zinc-900">{activeJob.job_id}</span>
                      <span
                        className={`px-2 py-0.5 rounded text-[11px] font-semibold uppercase ${
                          activeJob.status === 'completed'
                            ? 'bg-emerald-100 text-emerald-800'
                            : 'bg-amber-100 text-amber-900'
                        }`}
                      >
                        {activeJob.status.replace('_', ' ')}
                      </span>
                      <span className="text-xs text-zinc-500 font-mono tabular-nums">
                        {activeJob.telemetry.total_latency_ms}ms · ${activeJob.telemetry.total_estimated_cost_usd.toFixed(4)} · {activeJob.telemetry.specialist_calls} specialists
                      </span>
                    </div>

                    <div className="flex flex-wrap items-center gap-2">
                      <button
                        disabled={busy}
                        onClick={handleSimEvent}
                        className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded bg-amber-600 hover:bg-amber-700 text-white text-xs font-semibold cursor-pointer disabled:opacity-50"
                      >
                        <FastForward className="w-3.5 h-3.5" /> Advance +3 Days
                      </button>
                      <button
                        disabled={busy}
                        onClick={handleCrashRecover}
                        className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded border border-zinc-300 bg-white hover:bg-zinc-50 text-xs font-semibold text-zinc-800 cursor-pointer disabled:opacity-50"
                      >
                        <Zap className="w-3.5 h-3.5 text-amber-600" /> Crash &amp; Recover
                      </button>
                      {pendingApprovals > 0 && (
                        <button
                          onClick={() => setTab('approvals')}
                          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded bg-emerald-700 hover:bg-emerald-800 text-white text-xs font-semibold cursor-pointer"
                        >
                          <ShieldAlert className="w-3.5 h-3.5" /> Review {pendingApprovals} Gate(s)
                        </button>
                      )}
                      <button
                        onClick={() => setShowJson((v) => !v)}
                        className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded border border-zinc-300 bg-white hover:bg-zinc-50 text-xs font-medium text-zinc-700 cursor-pointer"
                      >
                        <FileJson className="w-3.5 h-3.5" /> JSON
                      </button>
                    </div>
                  </section>

                  {showJson && (
                    <section className="bg-zinc-950 rounded-lg p-4 border border-zinc-800">
                      <div className="flex items-center justify-between mb-2">
                        <span className="text-xs font-mono text-zinc-400">Structured Output Payload (Amber-Ready JSON)</span>
                        <button
                          onClick={() => {
                            navigator.clipboard.writeText(JSON.stringify(activeJob, null, 2));
                            setCopiedJson(true);
                            setTimeout(() => setCopiedJson(false), 1500);
                          }}
                          className="inline-flex items-center gap-1 px-2 py-1 rounded bg-zinc-800 text-zinc-200 text-[11px] cursor-pointer"
                        >
                          {copiedJson ? <Check className="w-3 h-3 text-emerald-400" /> : <Copy className="w-3 h-3" />}
                          {copiedJson ? 'Copied' : 'Copy'}
                        </button>
                      </div>
                      <pre className="max-h-72 overflow-auto text-[11px] font-mono text-emerald-300">
                        {JSON.stringify(activeJob, null, 2)}
                      </pre>
                    </section>
                  )}

                  {/* Executive Brief + Confidence */}
                  {activeJob.final_report && (
                    <section className="bg-white border border-zinc-200 rounded-lg p-4 grid grid-cols-1 lg:grid-cols-4 gap-4">
                      <div className="lg:col-span-3 space-y-1.5">
                        <div className="text-[11px] font-semibold uppercase tracking-wider text-zinc-500">
                          Executive Decision Summary
                        </div>
                        <p className="text-sm text-zinc-900 leading-relaxed">
                          {activeJob.final_report.executive_summary}
                        </p>
                      </div>
                      {activeJob.overall_confidence && (
                        <div className="bg-zinc-50 border border-zinc-200 rounded p-3 flex flex-col justify-between">
                          <div>
                            <div className="text-[10px] uppercase tracking-wider text-zinc-500">Calibrated Confidence</div>
                            <div className="text-2xl font-bold font-mono tabular-nums text-zinc-900 mt-0.5">
                              {Math.round(activeJob.overall_confidence.score * 100)}%
                            </div>
                          </div>
                          <div className="text-[11px] text-zinc-600 mt-2">
                            {activeJob.overall_confidence.requires_human_review ? (
                              <span className="text-amber-800 font-medium">
                                Human Handoff: {activeJob.overall_confidence.handoff_reason}
                              </span>
                            ) : (
                              <span className="text-emerald-700 font-medium">Verified with source citations</span>
                            )}
                          </div>
                        </div>
                      )}
                    </section>
                  )}

                  {/* Cross-Specialist Conflict Adjudication */}
                  {activeJob.conflicts.length > 0 && (
                    <section className="space-y-2.5">
                      <div className="flex items-center gap-2">
                        <AlertTriangle className="w-4 h-4 text-red-600" />
                        <h2 className="text-sm font-semibold text-zinc-900">
                          Cross-Specialist Disagreements Caught &amp; Adjudicated ({activeJob.conflicts.length})
                        </h2>
                      </div>
                      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                        {activeJob.conflicts.map((c) => (
                          <div key={c.conflict_id} className="bg-white border border-red-200 rounded-lg p-4 space-y-2">
                            <div className="flex items-center justify-between gap-2">
                              <span className="text-xs font-semibold text-red-900">{c.title}</span>
                              <span className="px-1.5 py-0.5 rounded bg-red-100 text-red-800 font-mono text-[10px] font-semibold">
                                {c.specialists_involved.join(' vs ')}
                              </span>
                            </div>
                            <p className="text-xs text-zinc-700 leading-relaxed">{c.disagreement_summary}</p>
                            <div className="text-xs font-medium text-emerald-800 bg-emerald-50 border border-emerald-200 rounded px-2.5 py-1.5">
                              Resolution: {c.resolution}
                            </div>
                            <div className="flex flex-wrap gap-1.5">
                              {c.sources.map((s, idx) => (
                                <button
                                  key={idx}
                                  onClick={() => openDoc(s.document)}
                                  className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-zinc-100 hover:bg-amber-50 border border-zinc-200 text-[10px] font-mono text-zinc-700 cursor-pointer"
                                >
                                  {s.document} · {s.location} <ExternalLink className="w-2.5 h-2.5" />
                                </button>
                              ))}
                            </div>
                          </div>
                        ))}
                      </div>
                    </section>
                  )}

                  {/* Multi-Day Events Timeline */}
                  {activeJob.events.length > 0 && (
                    <section className="bg-white border border-amber-200 rounded-lg p-4 space-y-2.5">
                      <div className="flex items-center gap-2 text-xs font-semibold text-amber-900">
                        <RefreshCw className="w-4 h-4 text-amber-600" />
                        Long-Horizon Event Stream &amp; Adaptive Replanning ({activeJob.events.length})
                      </div>
                      <div className="space-y-2">
                        {activeJob.events.map((ev) => (
                          <div key={ev.event_id} className="bg-amber-50/60 border border-amber-200/80 rounded p-3 text-xs">
                            <div className="font-semibold text-zinc-900">{ev.title}</div>
                            <div className="text-zinc-700 mt-0.5">{ev.description}</div>
                          </div>
                        ))}
                      </div>
                    </section>
                  )}

                  {/* High-Impact KPI Strip */}
                  <section className="grid grid-cols-2 lg:grid-cols-4 gap-3">
                    <div className="bg-white border border-zinc-200 rounded-lg p-3.5 shadow-xs">
                      <div className="text-[10px] font-semibold uppercase tracking-wider text-zinc-500">Conflicts Caught</div>
                      <div className="text-xl font-bold font-mono tabular-nums text-red-700 mt-0.5">{activeJob.conflicts.length}</div>
                      <div className="text-[11px] text-zinc-500">Cross-specialist traps</div>
                    </div>
                    <div className="bg-white border border-zinc-200 rounded-lg p-3.5 shadow-xs">
                      <div className="text-[10px] font-semibold uppercase tracking-wider text-zinc-500">Human Gates</div>
                      <div className="text-xl font-bold font-mono tabular-nums text-amber-700 mt-0.5">{pendingApprovals}</div>
                      <div className="text-[11px] text-zinc-500">Irreversible actions held</div>
                    </div>
                    <div className="bg-white border border-zinc-200 rounded-lg p-3.5 shadow-xs">
                      <div className="text-[10px] font-semibold uppercase tracking-wider text-zinc-500">Self-Heal Recoveries</div>
                      <div className="text-xl font-bold font-mono tabular-nums text-emerald-700 mt-0.5">{activeJob.telemetry.recoveries_completed}</div>
                      <div className="text-[11px] text-zinc-500">Zero duplicate actions</div>
                    </div>
                    <div className="bg-white border border-zinc-200 rounded-lg p-3.5 shadow-xs">
                      <div className="text-[10px] font-semibold uppercase tracking-wider text-zinc-500">Run Cost &amp; Speed</div>
                      <div className="text-xl font-bold font-mono tabular-nums text-zinc-900 mt-0.5">{activeJob.telemetry.total_latency_ms}ms</div>
                      <div className="text-[11px] font-mono text-zinc-500">${activeJob.telemetry.total_estimated_cost_usd.toFixed(4)} / run</div>
                    </div>
                  </section>

                  {/* Visual Connected DAG Pipeline */}
                  <ExecutionPipeline steps={activeJob.plan} modelName={activeJob.telemetry.primary_model} />

                  {/* Specialist Deep Views */}
                  <SpecialistViews results={activeJob.specialist_results} onOpenDoc={openDoc} />
                </>
              )}
            </>
          )}

          {tab === 'approvals' && (
            <ApprovalQueue
              approvals={activeJob?.approvals ?? []}
              sentEmails={sentEmails}
              issuedPos={issuedPos}
              busy={busy}
              onDecide={handleDecide}
              onOpenDoc={openDoc}
            />
          )}

          {tab === 'dataroom' && (
            <DataRoomView docs={workspaceDocs} mailbox={mailbox} onOpenDoc={openDoc} />
          )}

          {tab === 'mcp' && (
            <McpAuditLab auditLogs={auditLogs} activeJobId={activeJob?.job_id} />
          )}
        </main>
      </div>

      <SourceDrawer doc={drawerDoc} loading={drawerLoading} onClose={() => setDrawerDoc(null)} />
    </div>
  );
}
