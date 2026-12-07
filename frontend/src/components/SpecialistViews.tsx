import React from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  XCircle,
  Clock,
  FileText,
  Scale,
  ShieldCheck,
  CalendarClock,
  MailWarning,
  ExternalLink,
} from 'lucide-react';
import type { SpecialistResult } from '../types';

interface Props {
  results: Record<string, SpecialistResult>;
  onOpenDoc: (path: string, highlight?: string) => void;
}

const fmtUsd = (n: number) =>
  new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD', maximumFractionDigits: 0 }).format(n);

export const SpecialistViews: React.FC<Props> = ({ results, onOpenDoc }) => {
  const bid = results.bid_leveler;
  const spec = results.spec_compliance;
  const sched = results.schedule_risk;
  const sub = results.submittal_chaser;

  if (!bid && !spec && !sched && !sub) return null;

  const bidRows: any[] = bid?.structured_data.comparison_table || [];
  const budgetCap: number = bid?.structured_data.budget_usd || 1850000;
  const maxVal = Math.max(budgetCap * 1.12, ...bidRows.map((r) => r.leveled_tco_usd || 0), 1);

  return (
    <div className="space-y-5">
      {/* 1. BID LEVELING MATRIX + VISUAL STACKED BAR CHART */}
      {bid && (
        <section className="bg-white border border-zinc-200 rounded-lg shadow-xs overflow-hidden">
          <div className="px-4 py-3 border-b border-zinc-200 bg-zinc-50/90 flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <div className="w-6 h-6 rounded bg-amber-100 text-amber-700 flex items-center justify-center">
                <Scale className="w-3.5 h-3.5" />
              </div>
              <h3 className="text-sm font-semibold text-zinc-900">Bid Leveling Matrix — PKG-EL-480V-01</h3>
              {bid.structured_data.bid_trap_detected && (
                <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-xs font-semibold bg-red-50 text-red-700 border border-red-200">
                  <AlertTriangle className="w-3 h-3" /> Low-Bid Trap Caught
                </span>
              )}
            </div>
            <div className="flex items-center gap-3 text-xs text-zinc-500 tabular-nums">
              <span>Cap: <strong className="text-zinc-900">{fmtUsd(budgetCap)}</strong></span>
              <span>Confidence: <strong className="text-emerald-700">{Math.round(bid.confidence.score * 100)}%</strong></span>
              <button
                onClick={() => onOpenDoc('bids/switchgear_bids.json')}
                className="inline-flex items-center gap-1 text-amber-700 hover:text-amber-900 font-medium cursor-pointer"
              >
                <FileText className="w-3.5 h-3.5" /> bids.json <ExternalLink className="w-3 h-3" />
              </button>
            </div>
          </div>

          {/* Visual Stacked Comparison Bars */}
          <div className="px-4 py-4 border-b border-zinc-200 bg-[#FAFAF8] space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-zinc-600">
              <span className="font-semibold uppercase tracking-wider text-zinc-500">
                Raw Quote vs. Hidden Exclusions (Normalized TCO)
              </span>
              <div className="flex items-center gap-4">
                <span className="inline-flex items-center gap-1.5">
                  <span className="w-2.5 h-2.5 rounded-xs bg-zinc-800 inline-block" /> Raw Base Quote
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <span className="w-2.5 h-2.5 rounded-xs bg-red-500 inline-block" /> Hidden Exclusions Add-Back
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <span className="w-2.5 h-2.5 rounded-xs bg-emerald-600 inline-block" /> Optimal Award
                </span>
              </div>
            </div>
            <div className="space-y-2.5 relative">
              {bidRows.map((row) => {
                const isWinner = row.vendor_name.includes('Siemens');
                const basePct = Math.min(100, (row.quoted_base_usd / maxVal) * 100);
                const addPct = Math.min(100 - basePct, (row.total_addback_usd / maxVal) * 100);
                const capPct = Math.min(100, (budgetCap / maxVal) * 100);
                return (
                  <div key={row.bid_id} className="space-y-1">
                    <div className="flex items-center justify-between text-xs">
                      <span className="font-semibold text-zinc-900 flex items-center gap-1.5">
                        {row.vendor_name}
                        {isWinner && (
                          <span className="px-1.5 py-0.5 rounded bg-emerald-100 text-emerald-800 text-[10px] font-semibold">
                            BEST VALUE
                          </span>
                        )}
                      </span>
                      <span className="font-mono tabular-nums text-xs">
                        <span className="text-zinc-500">{fmtUsd(row.quoted_base_usd)}</span>
                        {row.total_addback_usd > 0 && (
                          <span className="text-red-600 font-semibold"> + {fmtUsd(row.total_addback_usd)}</span>
                        )}
                        <span className="text-zinc-400"> = </span>
                        <strong className={row.within_budget ? 'text-zinc-900' : 'text-red-700'}>
                          {fmtUsd(row.leveled_tco_usd)}
                        </strong>
                      </span>
                    </div>
                    <div className="h-5 w-full bg-zinc-200/70 rounded overflow-hidden relative flex">
                      <div
                        style={{ width: `${basePct}%` }}
                        className={`h-full transition-all duration-500 ${isWinner ? 'bg-emerald-600' : 'bg-zinc-800'}`}
                      />
                      {addPct > 0 && (
                        <div
                          style={{ width: `${addPct}%` }}
                          className="h-full bg-red-500 transition-all duration-500"
                        />
                      )}
                      <div
                        style={{ left: `${capPct}%` }}
                        className="absolute top-0 bottom-0 w-0.5 bg-amber-600"
                        title={`Budget Cap: ${fmtUsd(budgetCap)}`}
                      />
                    </div>
                  </div>
                );
              })}
            </div>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-xs">
              <thead>
                <tr className="border-b border-zinc-200 bg-zinc-50 text-zinc-500 uppercase tracking-wider text-[11px]">
                  <th className="py-2.5 px-4 font-medium">Vendor</th>
                  <th className="py-2.5 px-3 font-medium text-right">Raw Quote</th>
                  <th className="py-2.5 px-3 font-medium text-right">Hidden Exclusions</th>
                  <th className="py-2.5 px-3 font-medium text-right">Leveled TCO</th>
                  <th className="py-2.5 px-3 font-medium text-right">vs Budget</th>
                  <th className="py-2.5 px-3 font-medium text-center">Delivery</th>
                  <th className="py-2.5 px-4 font-medium">Commercial Notes</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-zinc-100">
                {bidRows.map((row: any) => {
                  const isWinner = row.vendor_name.includes('Siemens');
                  return (
                    <tr key={row.bid_id} className={isWinner ? 'bg-emerald-50/40' : ''}>
                      <td className="py-3 px-4">
                        <div className="font-semibold text-zinc-900 flex items-center gap-1.5">
                          {row.vendor_name}
                          {isWinner && (
                            <span className="px-1.5 py-0.5 rounded bg-emerald-100 text-emerald-800 text-[10px] font-semibold">
                              RECOMMENDED
                            </span>
                          )}
                        </div>
                        <div className="text-[11px] font-mono text-zinc-500">{row.bid_id}</div>
                      </td>
                      <td className="py-3 px-3 text-right font-mono tabular-nums text-zinc-700">
                        {fmtUsd(row.quoted_base_usd)}
                        {row.price_adjustment_usd > 0 && (
                          <div className="text-[10px] text-amber-700">incl. +{fmtUsd(row.price_adjustment_usd)} surcharge</div>
                        )}
                      </td>
                      <td className="py-3 px-3 text-right font-mono tabular-nums">
                        {row.total_addback_usd > 0 ? (
                          <span className="text-red-700 font-semibold">+{fmtUsd(row.total_addback_usd)} ({row.hidden_exclusions_count})</span>
                        ) : (
                          <span className="text-emerald-700">$0 (Complete)</span>
                        )}
                      </td>
                      <td className="py-3 px-3 text-right font-mono tabular-nums font-bold text-zinc-900">
                        {fmtUsd(row.leveled_tco_usd)}
                      </td>
                      <td className="py-3 px-3 text-right font-mono tabular-nums">
                        <span className={row.within_budget ? 'text-emerald-700 font-medium' : 'text-red-700 font-semibold'}>
                          {row.budget_variance_usd <= 0
                            ? `-${fmtUsd(Math.abs(row.budget_variance_usd))}`
                            : `+${fmtUsd(row.budget_variance_usd)} OVER`}
                        </span>
                      </td>
                      <td className="py-3 px-3 text-center font-mono tabular-nums">
                        <div className="text-zinc-900">{row.projected_delivery_date}</div>
                        <div className="text-[10px] text-zinc-500">{row.lead_time_weeks}w ARO</div>
                      </td>
                      <td className="py-3 px-4 text-zinc-600 max-w-xs">
                        {row.hidden_exclusions_count > 0 ? (
                          <div className="space-y-0.5">
                            {row.exclusion_addbacks.slice(0, 3).map((ex: any) => (
                              <div key={ex.code} className="text-[11px] text-red-700">
                                • {ex.item} (+{fmtUsd(ex.addback_usd)})
                              </div>
                            ))}
                            {row.exclusion_addbacks.length > 3 && (
                              <div className="text-[11px] text-zinc-500">+{row.exclusion_addbacks.length - 3} more exclusions</div>
                            )}
                          </div>
                        ) : (
                          <span className="text-[11px]">{row.commercial_terms}</span>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {/* 2. SPEC & SUBMITTAL COMPLIANCE MATRIX */}
      {spec && (
        <section className="bg-white border border-zinc-200 rounded-lg shadow-xs overflow-hidden">
          <div className="px-4 py-3 border-b border-zinc-200 bg-zinc-50/90 flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <div className="w-6 h-6 rounded bg-emerald-100 text-emerald-700 flex items-center justify-center">
                <ShieldCheck className="w-3.5 h-3.5" />
              </div>
              <h3 className="text-sm font-semibold text-zinc-900">CSI 26 24 13 Spec Compliance Audit</h3>
            </div>
            <div className="flex items-center gap-3 text-xs text-zinc-500">
              <span>Confidence: <strong className="text-emerald-700">{Math.round(spec.confidence.score * 100)}%</strong></span>
              <button
                onClick={() => onOpenDoc('specs/div26_480v_switchgear_spec.md')}
                className="inline-flex items-center gap-1 text-amber-700 hover:text-amber-900 font-medium cursor-pointer"
              >
                <FileText className="w-3.5 h-3.5" /> CSI 26 24 13 Spec <ExternalLink className="w-3 h-3" />
              </button>
            </div>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-3 divide-y md:divide-y-0 md:divide-x divide-zinc-200">
            {(spec.structured_data.vendor_compliance || []).map((v: any) => {
              const pass = v.verdict === 'COMPLIANT';
              return (
                <div key={v.vendor_name} className={`p-4 flex flex-col justify-between gap-3 ${!pass ? 'bg-red-50/20' : ''}`}>
                  <div>
                    <div className="flex items-start justify-between gap-2 mb-2">
                      <div>
                        <div className="text-xs font-semibold text-zinc-900">{v.vendor_name}</div>
                        <button
                          onClick={() => onOpenDoc(v.datasheet)}
                          className="text-[11px] font-mono text-amber-700 hover:underline cursor-pointer"
                        >
                          {v.datasheet}
                        </button>
                      </div>
                      <span
                        className={`px-2 py-0.5 rounded text-[11px] font-semibold tabular-nums ${
                          pass ? 'bg-emerald-100 text-emerald-800' : 'bg-red-100 text-red-800'
                        }`}
                      >
                        {v.passed_count}/{v.total_checks} {pass ? 'PASS' : 'FAIL'}
                      </span>
                    </div>
                    <div className="space-y-1.5 mt-2">
                      {v.checks.map((c: any) => (
                        <div key={c.req_id} className="flex items-start gap-1.5 text-[11px]">
                          {c.status === 'PASS' ? (
                            <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600 shrink-0 mt-0.5" />
                          ) : (
                            <XCircle className="w-3.5 h-3.5 text-red-600 shrink-0 mt-0.5" />
                          )}
                          <div className="min-w-0">
                            <span className="font-mono font-semibold text-zinc-700">{c.req_id}</span>{' '}
                            <span className={c.status === 'PASS' ? 'text-zinc-600' : 'text-red-700 font-medium'}>
                              {c.status === 'PASS' ? c.requirement : c.detail}
                            </span>
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        </section>
      )}

      {/* 3. SCHEDULE & CRITICAL PATH RISK */}
      {sched && (
        <section className="bg-white border border-zinc-200 rounded-lg shadow-xs overflow-hidden">
          <div className="px-4 py-3 border-b border-zinc-200 bg-zinc-50/90 flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <div className="w-6 h-6 rounded bg-amber-100 text-amber-700 flex items-center justify-center">
                <CalendarClock className="w-3.5 h-3.5" />
              </div>
              <h3 className="text-sm font-semibold text-zinc-900">
                P6 Critical Path Schedule Risk ({sched.structured_data.critical_activity_id} — Need-By {sched.structured_data.need_by_date})
              </h3>
            </div>
            <div className="flex items-center gap-3 text-xs text-zinc-500">
              <span>Delay Rate: <strong className="text-red-700">{fmtUsd(sched.structured_data.daily_delay_cost_usd)}/day</strong></span>
              <button
                onClick={() => onOpenDoc('schedule/master_schedule.csv')}
                className="inline-flex items-center gap-1 text-amber-700 hover:text-amber-900 font-medium cursor-pointer"
              >
                <FileText className="w-3.5 h-3.5" /> master_schedule.csv <ExternalLink className="w-3 h-3" />
              </button>
            </div>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-3 divide-y md:divide-y-0 md:divide-x divide-zinc-200">
            {(sched.structured_data.vendor_schedule_evaluation || []).map((v: any) => (
              <div key={v.vendor_name} className={`p-4 ${!v.on_time ? 'bg-red-50/30' : ''}`}>
                <div className="flex items-center justify-between gap-2 mb-1">
                  <span className="text-xs font-semibold text-zinc-900">{v.vendor_name}</span>
                  <span
                    className={`px-2 py-0.5 rounded text-[10px] font-semibold ${
                      v.on_time ? 'bg-emerald-100 text-emerald-800' : 'bg-red-100 text-red-800'
                    }`}
                  >
                    {v.on_time ? `${Math.abs(v.days_vs_need_by)}d EARLY` : `${v.days_vs_need_by}d LATE`}
                  </span>
                </div>
                <div className="text-xs font-mono text-zinc-600 tabular-nums mb-1.5">
                  ETA: {v.projected_delivery_date} | Exposure: <strong className={v.delay_cost_exposure_usd > 0 ? 'text-red-700' : 'text-emerald-700'}>{fmtUsd(v.delay_cost_exposure_usd)}</strong>
                </div>
                <p className="text-[11px] text-zinc-600 leading-relaxed">{v.mitigation}</p>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* 4. OVERDUE SUBMITTALS BOARD */}
      {sub && (
        <section className="bg-white border border-zinc-200 rounded-lg shadow-xs overflow-hidden">
          <div className="px-4 py-3 border-b border-zinc-200 bg-zinc-50/90 flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <div className="w-6 h-6 rounded bg-amber-100 text-amber-700 flex items-center justify-center">
                <MailWarning className="w-3.5 h-3.5" />
              </div>
              <h3 className="text-sm font-semibold text-zinc-900">
                Overdue Submittals (&gt;{sub.structured_data.overdue_threshold_days}d) Linked to Critical Path
              </h3>
            </div>
            <button
              onClick={() => onOpenDoc('submittals/submittal_log.csv')}
              className="inline-flex items-center gap-1 text-xs text-amber-700 hover:text-amber-900 font-medium cursor-pointer"
            >
              <FileText className="w-3.5 h-3.5" /> submittal_log.csv <ExternalLink className="w-3 h-3" />
            </button>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-xs">
              <thead>
                <tr className="border-b border-zinc-200 bg-zinc-50 text-zinc-500 uppercase tracking-wider text-[11px]">
                  <th className="py-2 px-4 font-medium">Submittal</th>
                  <th className="py-2 px-3 font-medium">Vendor</th>
                  <th className="py-2 px-3 font-medium text-center">Overdue</th>
                  <th className="py-2 px-3 font-medium">Schedule Link</th>
                  <th className="py-2 px-4 font-medium text-right">Delay Risk</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-zinc-100">
                {(sub.structured_data.submittals_to_chase || []).map((item: any) => (
                  <tr key={item.submittal_id} className={item.is_critical_path ? 'bg-red-50/30' : ''}>
                    <td className="py-2.5 px-4">
                      <div className="font-mono font-semibold text-zinc-900">{item.submittal_id}</div>
                      <div className="text-[11px] text-zinc-600">{item.title}</div>
                    </td>
                    <td className="py-2.5 px-3">
                      <div className="font-medium text-zinc-800">{item.vendor_name}</div>
                      <div className="text-[11px] font-mono text-zinc-500">{item.vendor_email}</div>
                    </td>
                    <td className="py-2.5 px-3 text-center">
                      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-amber-100 text-amber-900 font-mono font-semibold tabular-nums">
                        <Clock className="w-3 h-3" /> {item.days_overdue}d
                      </span>
                    </td>
                    <td className="py-2.5 px-3">
                      <div className="flex items-center gap-1.5">
                        <span className="font-mono font-semibold text-zinc-800">{item.linked_activity_id}</span>
                        {item.is_critical_path ? (
                          <span className="px-1.5 py-0.5 rounded bg-red-100 text-red-800 text-[10px] font-semibold">CRITICAL PATH</span>
                        ) : (
                          <span className="px-1.5 py-0.5 rounded bg-zinc-100 text-zinc-600 text-[10px] font-medium">Float {item.total_float_days}d</span>
                        )}
                      </div>
                      <div className="text-[11px] text-zinc-500">{item.activity_name}</div>
                    </td>
                    <td className="py-2.5 px-4 text-right font-mono tabular-nums font-semibold text-red-700">
                      {fmtUsd(item.daily_delay_cost_usd)}/day
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </div>
  );
};
