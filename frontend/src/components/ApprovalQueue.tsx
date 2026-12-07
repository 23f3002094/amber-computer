import React, { useState } from 'react';
import {
  ShieldAlert,
  CheckCircle2,
  XCircle,
  Mail,
  FileCheck2,
  Lock,
  UserCheck,
  ExternalLink,
} from 'lucide-react';
import type { ApprovalRequest } from '../types';

interface Props {
  approvals: ApprovalRequest[];
  sentEmails: any[];
  issuedPos: any[];
  busy: boolean;
  onDecide: (approvalId: string, decision: 'approve' | 'reject', reviewer: string, note: string) => void;
  onOpenDoc: (path: string) => void;
}

const fmtUsd = (n: number) =>
  new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD', maximumFractionDigits: 0 }).format(n);

export const ApprovalQueue: React.FC<Props> = ({
  approvals,
  sentEmails,
  issuedPos,
  busy,
  onDecide,
  onOpenDoc,
}) => {
  const [notes, setNotes] = useState<Record<string, string>>({});

  return (
    <div className="space-y-6">
      <section className="space-y-3">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <ShieldAlert className="w-4 h-4 text-amber-600" />
            <h2 className="text-sm font-semibold text-zinc-900">Irreversible Action Safety Gates</h2>
          </div>
          <span className="text-xs text-zinc-500 tabular-nums">
            {approvals.filter((a) => a.status === 'pending').length} pending sign-off
          </span>
        </div>

        {approvals.length === 0 ? (
          <div className="bg-white border border-zinc-200 rounded-lg p-8 text-center text-xs text-zinc-500">
            No pending or historical approval gates for this job yet.
          </div>
        ) : (
          <div className="space-y-3">
            {approvals.map((apr) => {
              const isPending = apr.status === 'pending';
              const isApproved = apr.status === 'approved';
              const isPo = apr.action_type === 'RELEASE_PO';
              const isDelegated = apr.approver_name.includes('Delegate');

              return (
                <div
                  key={apr.approval_id}
                  className={`bg-white border rounded-lg overflow-hidden ${
                    isPending ? 'border-amber-300 shadow-xs' : 'border-zinc-200'
                  }`}
                >
                  <div className="px-4 py-3 border-b border-zinc-200 bg-zinc-50/80 flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2 min-w-0">
                      {isPo ? (
                        <FileCheck2 className="w-4 h-4 text-amber-700 shrink-0" />
                      ) : (
                        <Mail className="w-4 h-4 text-amber-700 shrink-0" />
                      )}
                      <span className="text-xs font-semibold text-zinc-900">{apr.title}</span>
                      <span className="px-2 py-0.5 rounded bg-zinc-900 text-white font-mono text-[10px]">
                        {apr.action_type}
                      </span>
                    </div>
                    <div className="flex items-center gap-2">
                      <span
                        className={`px-2 py-0.5 rounded text-[11px] font-semibold uppercase ${
                          isPending
                            ? 'bg-amber-100 text-amber-900'
                            : isApproved
                            ? 'bg-emerald-100 text-emerald-800'
                            : 'bg-zinc-200 text-zinc-700'
                        }`}
                      >
                        {apr.status}
                      </span>
                    </div>
                  </div>

                  <div className="p-4 space-y-3 text-xs">
                    <div className="grid grid-cols-1 md:grid-cols-3 gap-3 bg-zinc-50 border border-zinc-200 rounded p-3">
                      <div>
                        <div className="text-[10px] uppercase tracking-wider text-zinc-500">Approver Authority</div>
                        <div className="font-semibold text-zinc-900 mt-0.5 flex items-center gap-1.5">
                          <UserCheck className="w-3.5 h-3.5 text-emerald-700" />
                          {apr.approver_name}
                        </div>
                        <div className={`text-[11px] ${isDelegated ? 'text-amber-700 font-semibold' : 'text-zinc-500'}`}>
                          {apr.approver_role}
                        </div>
                      </div>
                      <div>
                        <div className="text-[10px] uppercase tracking-wider text-zinc-500">
                          {isPo ? 'Contract Value' : 'Linked Delay Exposure'}
                        </div>
                        <div className="font-mono font-bold text-zinc-900 mt-0.5 tabular-nums text-sm">
                          {fmtUsd(apr.financial_impact_usd)}{!isPo && '/day'}
                        </div>
                        <div className="text-[11px] text-zinc-500 truncate">{apr.recipient_or_target}</div>
                      </div>
                      <div>
                        <div className="text-[10px] uppercase tracking-wider text-zinc-500">Idempotency Guard Key</div>
                        <div className="font-mono text-[11px] text-zinc-800 mt-0.5 break-all flex items-center gap-1">
                          <Lock className="w-3 h-3 text-zinc-400 shrink-0" />
                          {apr.idempotency_key}
                        </div>
                        <div className="text-[11px] text-emerald-700">Guaranteed at-most-once execution</div>
                      </div>
                    </div>

                    <p className="text-zinc-700 leading-relaxed">{apr.rationale}</p>

                    {/* Action payload preview */}
                    {isPo ? (
                      <div className="grid grid-cols-2 md:grid-cols-4 gap-2 bg-[#FAFAF8] border border-zinc-200 rounded p-3 font-mono text-[11px]">
                        <div>
                          <span className="text-zinc-500 block">Package</span>
                          <strong className="text-zinc-900">{apr.payload.package_id}</strong>
                        </div>
                        <div>
                          <span className="text-zinc-500 block">Delivery ETA</span>
                          <strong className="text-emerald-700">{apr.payload.projected_delivery_date}</strong>
                        </div>
                        <div>
                          <span className="text-zinc-500 block">CSI 26 24 13</span>
                          <strong className="text-emerald-700">{apr.payload.spec_compliance_pct}% PASS</strong>
                        </div>
                        <div>
                          <span className="text-zinc-500 block">Schedule Buffer</span>
                          <strong className="text-zinc-900">+{apr.payload.schedule_buffer_days} days</strong>
                        </div>
                      </div>
                    ) : (
                      <div className="bg-[#FAFAF8] border border-zinc-200 rounded p-3 space-y-1.5">
                        <div className="text-[11px] font-mono text-zinc-500">
                          To: <span className="text-zinc-900">{apr.payload.to}</span>
                        </div>
                        <div className="text-xs font-semibold text-zinc-900">{apr.payload.subject}</div>
                        <pre className="text-[11px] text-zinc-700 whitespace-pre-wrap font-sans leading-relaxed pt-1 border-t border-zinc-200">
                          {apr.payload.body}
                        </pre>
                      </div>
                    )}

                    {/* Sources */}
                    <div className="flex flex-wrap items-center gap-1.5">
                      {apr.sources.map((s, i) => (
                        <button
                          key={i}
                          onClick={() => onOpenDoc(s.document)}
                          className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-zinc-100 hover:bg-amber-50 border border-zinc-200 text-[11px] font-mono text-zinc-700 cursor-pointer"
                        >
                          {s.document} · {s.location} <ExternalLink className="w-2.5 h-2.5" />
                        </button>
                      ))}
                    </div>

                    {isPending ? (
                      <div className="pt-2 border-t border-zinc-200 flex flex-wrap items-center gap-2">
                        <input
                          type="text"
                          value={notes[apr.approval_id] || ''}
                          onChange={(e) => setNotes({ ...notes, [apr.approval_id]: e.target.value })}
                          placeholder="Optional sign-off note for audit log..."
                          className="flex-1 min-w-[200px] px-3 py-1.5 rounded border border-zinc-300 text-xs focus:outline-none focus:border-amber-500"
                        />
                        <button
                          disabled={busy}
                          onClick={() => onDecide(apr.approval_id, 'reject', apr.approver_name, notes[apr.approval_id] || '')}
                          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded border border-zinc-300 bg-white hover:bg-red-50 hover:border-red-300 hover:text-red-700 text-xs font-medium text-zinc-700 cursor-pointer disabled:opacity-50"
                        >
                          <XCircle className="w-3.5 h-3.5" /> Reject
                        </button>
                        <button
                          disabled={busy}
                          onClick={() => onDecide(apr.approval_id, 'approve', apr.approver_name, notes[apr.approval_id] || '')}
                          className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded bg-emerald-700 hover:bg-emerald-800 text-white text-xs font-semibold cursor-pointer disabled:opacity-50"
                        >
                          <CheckCircle2 className="w-3.5 h-3.5" /> Approve &amp; Commit
                        </button>
                      </div>
                    ) : (
                      <div className="pt-2 border-t border-zinc-200 text-[11px] text-zinc-500 flex items-center justify-between">
                        <span>Resolution: <strong className="text-zinc-800">{apr.decision_note}</strong></span>
                        <span className="font-mono">{apr.decided_at}</span>
                      </div>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </section>

      {/* Committed Side Effects Ledger */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="bg-white border border-zinc-200 rounded-lg overflow-hidden">
          <div className="px-4 py-2.5 border-b border-zinc-200 bg-zinc-50 flex items-center justify-between">
            <span className="text-xs font-semibold text-zinc-900">Issued Purchase Orders (SQLite Ledger)</span>
            <span className="font-mono text-xs font-semibold text-emerald-700 tabular-nums">{issuedPos.length}</span>
          </div>
          {issuedPos.length === 0 ? (
            <div className="p-4 text-xs text-zinc-500">No POs released yet.</div>
          ) : (
            <div className="divide-y divide-zinc-100">
              {issuedPos.map((po) => (
                <div key={po.po_number} className="p-3 text-xs">
                  <div className="flex items-center justify-between font-mono">
                    <strong className="text-emerald-800">{po.po_number}</strong>
                    <strong className="tabular-nums">{fmtUsd(po.amount_usd)}</strong>
                  </div>
                  <div className="text-zinc-800 font-medium mt-0.5">{po.vendor_name} · ETA {po.delivery_date}</div>
                  <div className="text-[11px] text-zinc-500">Approved by {po.approved_by}</div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="bg-white border border-zinc-200 rounded-lg overflow-hidden">
          <div className="px-4 py-2.5 border-b border-zinc-200 bg-zinc-50 flex items-center justify-between">
            <span className="text-xs font-semibold text-zinc-900">Dispatched Vendor Emails (SQLite Ledger)</span>
            <span className="font-mono text-xs font-semibold text-emerald-700 tabular-nums">{sentEmails.length}</span>
          </div>
          {sentEmails.length === 0 ? (
            <div className="p-4 text-xs text-zinc-500">No outbound emails sent yet.</div>
          ) : (
            <div className="divide-y divide-zinc-100">
              {sentEmails.map((em) => (
                <div key={em.comm_id} className="p-3 text-xs">
                  <div className="flex items-center justify-between font-mono text-[11px]">
                    <strong className="text-zinc-900">{em.comm_id}</strong>
                    <span className="text-zinc-500">{em.recipient}</span>
                  </div>
                  <div className="text-zinc-800 font-medium mt-0.5 truncate">{em.subject}</div>
                  <div className="text-[11px] text-zinc-500">Approved by {em.approved_by}</div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
