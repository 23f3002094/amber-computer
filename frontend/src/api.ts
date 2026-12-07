import type { DocumentPreview, JobEnvelope, JobRecord, PresetScenario } from './types';

const BASE = '/api';

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: { 'Content-Type': 'application/json' },
    ...init,
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`API ${res.status}: ${text}`);
  }
  return res.json();
}

export const api = {
  health: () => req<{ status: string; llm_mode: string; primary_model: string; mcp_tools_count: number; jobs_persisted: number }>('/health'),
  presets: () => req<{ presets: PresetScenario[] }>('/presets'),
  listJobs: () => req<{ jobs: JobRecord[]; sent_emails: any[]; issued_pos: any[] }>('/jobs'),
  getJob: (jobId: string) => req<JobEnvelope>(`/jobs/${jobId}`),
  createJob: (prompt: string, presetId?: string, injectFailure = false) =>
    req<JobEnvelope>('/jobs', {
      method: 'POST',
      body: JSON.stringify({ prompt, preset_id: presetId ?? null, inject_transient_failure: injectFailure }),
    }),
  decideApproval: (jobId: string, approvalId: string, decision: 'approve' | 'reject', reviewer: string, note = '') =>
    req<JobEnvelope>(`/jobs/${jobId}/approvals/${approvalId}`, {
      method: 'POST',
      body: JSON.stringify({ decision, reviewer, note }),
    }),
  simulateEvent: (jobId: string, scenario = 'day_3_disruption') =>
    req<JobEnvelope>(`/jobs/${jobId}/simulate-event`, {
      method: 'POST',
      body: JSON.stringify({ scenario }),
    }),
  simulateCrashRecover: (jobId: string) =>
    req<JobEnvelope & { recovered: boolean; checkpoint_version: number; idempotent_steps_skipped: number; duplicate_emails_sent: number; duplicate_pos_issued: number }>(
      `/jobs/${jobId}/simulate-crash-recover`,
      { method: 'POST' }
    ),
  workspaceDocuments: () => req<{ project: string; documents: { path: string; category: string; size_bytes: number }[]; submittals: any[]; schedule: any[]; mailbox: any[] }>('/workspace/documents'),
  readDocument: (path: string) => req<DocumentPreview>(`/workspace/document?path=${encodeURIComponent(path)}`),
  callMcp: (payload: Record<string, any>) =>
    req<any>('/mcp', { method: 'POST', body: JSON.stringify(payload) }),
  resetDemo: () => req<{ reset: boolean; message: string }>('/demo/reset', { method: 'POST' }),
};
