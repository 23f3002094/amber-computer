import React, { useState } from 'react';
import { Terminal, Play, ShieldCheck, History, Copy, Check } from 'lucide-react';
import { api } from '../api';
import type { AuditLogEntry } from '../types';

interface Props {
  auditLogs: AuditLogEntry[];
  activeJobId?: string;
}

const SAMPLE_CALLS = [
  {
    label: 'initialize',
    payload: { jsonrpc: '2.0', id: 1, method: 'initialize' },
  },
  {
    label: 'tools/list',
    payload: { jsonrpc: '2.0', id: 2, method: 'tools/list' },
  },
  {
    label: 'tools/call: bid_leveler',
    payload: {
      jsonrpc: '2.0',
      id: 3,
      method: 'tools/call',
      params: { name: 'specialist_bid_leveler', arguments: {} },
    },
  },
  {
    label: 'tools/call: spec_compliance',
    payload: {
      jsonrpc: '2.0',
      id: 4,
      method: 'tools/call',
      params: { name: 'specialist_spec_compliance', arguments: {} },
    },
  },
  {
    label: 'tools/call: schedule_risk',
    payload: {
      jsonrpc: '2.0',
      id: 5,
      method: 'tools/call',
      params: { name: 'specialist_schedule_risk', arguments: {} },
    },
  },
];

export const McpAuditLab: React.FC<Props> = ({ auditLogs, activeJobId }) => {
  const [reqText, setReqText] = useState(JSON.stringify(SAMPLE_CALLS[1].payload, null, 2));
  const [respText, setRespText] = useState<string>('// Click "Invoke MCP Endpoint" to test live JSON-RPC 2.0 responses');
  const [running, setRunning] = useState(false);
  const [copied, setCopied] = useState(false);

  const runMcp = async (overridePayload?: Record<string, any>) => {
    setRunning(true);
    try {
      const payload = overridePayload ?? JSON.parse(reqText);
      if (overridePayload) setReqText(JSON.stringify(overridePayload, null, 2));
      const res = await api.callMcp(payload);
      setRespText(JSON.stringify(res, null, 2));
    } catch (err: any) {
      setRespText(`Error: ${err.message}`);
    } finally {
      setRunning(false);
    }
  };

  const copyResp = () => {
    navigator.clipboard.writeText(respText);
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  };

  return (
    <div className="space-y-6">
      {/* MCP Live Tester */}
      <section className="bg-white border border-zinc-200 rounded-lg overflow-hidden">
        <div className="px-4 py-3 border-b border-zinc-200 bg-zinc-50 flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Terminal className="w-4 h-4 text-amber-600" />
            <h2 className="text-sm font-semibold text-zinc-900">Native MCP Server (JSON-RPC 2.0 · stdio &amp; HTTP /api/mcp)</h2>
          </div>
          <span className="font-mono text-[11px] px-2 py-0.5 rounded bg-emerald-100 text-emerald-800 font-semibold">
            python -m backend.mcp_server
          </span>
        </div>

        <div className="p-4 space-y-3">
          <div className="flex flex-wrap items-center gap-2">
            {SAMPLE_CALLS.map((s) => (
              <button
                key={s.label}
                onClick={() => runMcp(s.payload)}
                className="px-2.5 py-1 rounded border border-zinc-300 bg-zinc-50 hover:bg-amber-50 hover:border-amber-400 text-xs font-mono text-zinc-800 cursor-pointer"
              >
                {s.label}
              </button>
            ))}
            {activeJobId && (
              <button
                onClick={() =>
                  runMcp({
                    jsonrpc: '2.0',
                    id: 9,
                    method: 'tools/call',
                    params: { name: 'amber_get_job_state', arguments: { job_id: activeJobId } },
                  })
                }
                className="px-2.5 py-1 rounded border border-amber-300 bg-amber-50 hover:bg-amber-100 text-xs font-mono text-amber-900 cursor-pointer"
              >
                amber_get_job_state ({activeJobId})
              </button>
            )}
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <div className="space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-[11px] font-semibold uppercase tracking-wider text-zinc-500">JSON-RPC Request</span>
                <button
                  disabled={running}
                  onClick={() => runMcp()}
                  className="inline-flex items-center gap-1.5 px-3 py-1 rounded bg-zinc-900 hover:bg-zinc-800 text-white text-xs font-semibold cursor-pointer disabled:opacity-50"
                >
                  <Play className="w-3 h-3" /> {running ? 'Calling...' : 'Invoke MCP Endpoint'}
                </button>
              </div>
              <textarea
                value={reqText}
                onChange={(e) => setReqText(e.target.value)}
                rows={12}
                className="w-full p-3 rounded border border-zinc-300 bg-[#FAFAF8] font-mono text-xs text-zinc-900 focus:outline-none focus:border-amber-500"
              />
            </div>

            <div className="space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-[11px] font-semibold uppercase tracking-wider text-zinc-500">Structured MCP Response</span>
                <button
                  onClick={copyResp}
                  className="inline-flex items-center gap-1 px-2 py-1 rounded border border-zinc-300 bg-white hover:bg-zinc-50 text-[11px] font-medium text-zinc-700 cursor-pointer"
                >
                  {copied ? <Check className="w-3 h-3 text-emerald-600" /> : <Copy className="w-3 h-3" />}
                  {copied ? 'Copied' : 'Copy JSON'}
                </button>
              </div>
              <pre className="w-full h-[252px] overflow-auto p-3 rounded border border-zinc-200 bg-zinc-950 text-emerald-300 font-mono text-[11px] leading-relaxed">
                {respText}
              </pre>
            </div>
          </div>
        </div>
      </section>

      {/* Immutable SQLite Audit Trail */}
      <section className="bg-white border border-zinc-200 rounded-lg overflow-hidden">
        <div className="px-4 py-3 border-b border-zinc-200 bg-zinc-50 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <History className="w-4 h-4 text-amber-600" />
            <h2 className="text-sm font-semibold text-zinc-900">Immutable Execution &amp; Idempotency Audit Trail</h2>
          </div>
          <span className="text-xs text-zinc-500 tabular-nums">{auditLogs.length} entries persisted in SQLite</span>
        </div>
        {auditLogs.length === 0 ? (
          <div className="p-6 text-xs text-zinc-500 text-center">Run a job to populate the durable audit trail.</div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-xs">
              <thead>
                <tr className="border-b border-zinc-200 bg-zinc-50 text-zinc-500 uppercase tracking-wider text-[10px]">
                  <th className="py-2 px-3">Day</th>
                  <th className="py-2 px-3">Actor</th>
                  <th className="py-2 px-3">Action</th>
                  <th className="py-2 px-3">Detail</th>
                  <th className="py-2 px-3">Idempotency Key</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-zinc-100">
                {auditLogs.map((log) => (
                  <tr key={log.log_id} className={log.deduplicated ? 'bg-amber-50/50' : ''}>
                    <td className="py-2 px-3 font-mono text-zinc-600 whitespace-nowrap">Day {log.sim_day}</td>
                    <td className="py-2 px-3 font-mono font-medium text-zinc-800 whitespace-nowrap">{log.actor}</td>
                    <td className="py-2 px-3 whitespace-nowrap">
                      <span
                        className={`inline-flex items-center gap-1 px-1.5 py-0.5 rounded font-mono text-[10px] font-semibold ${
                          log.deduplicated
                            ? 'bg-amber-100 text-amber-900'
                            : log.action.includes('FAILED') || log.action.includes('RETRY')
                            ? 'bg-red-100 text-red-800'
                            : 'bg-zinc-100 text-zinc-800'
                        }`}
                      >
                        {log.deduplicated && <ShieldCheck className="w-3 h-3" />}
                        {log.action}
                      </span>
                    </td>
                    <td className="py-2 px-3 text-zinc-700">{log.detail}</td>
                    <td className="py-2 px-3 font-mono text-[10px] text-zinc-500">{log.idempotency_key || '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
};
