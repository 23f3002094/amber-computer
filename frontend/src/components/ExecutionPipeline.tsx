import React from 'react';
import {
  CheckCircle2,
  Clock,
  ShieldAlert,
  RotateCw,
  ArrowRight,
  Sparkles,
} from 'lucide-react';
import type { PlanStep } from '../types';

interface Props {
  steps: PlanStep[];
  modelName: string;
}

export const ExecutionPipeline: React.FC<Props> = ({ steps, modelName }) => {
  if (!steps.length) return null;

  return (
    <section className="bg-white border border-zinc-200 rounded-lg shadow-xs overflow-hidden">
      <div className="px-4 py-3 border-b border-zinc-200 bg-zinc-50/90 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <div className="w-6 h-6 rounded bg-zinc-900 text-amber-400 flex items-center justify-center">
            <Sparkles className="w-3.5 h-3.5" />
          </div>
          <h2 className="text-sm font-semibold text-zinc-900">
            Live Orchestration DAG ({steps.length} Durable Steps)
          </h2>
        </div>
        <span className="text-[11px] font-mono text-zinc-500">{modelName}</span>
      </div>

      {/* Horizontal Connected Node Graph */}
      <div className="p-4 overflow-x-auto bg-[#FAFAF8] border-b border-zinc-200">
        <div className="flex items-stretch gap-2 min-w-max">
          {steps.map((s, idx) => {
            const done = s.status === 'completed' || s.status === 'skipped_idempotent';
            const gated = s.status === 'waiting_approval';
            return (
              <React.Fragment key={s.step_id}>
                <div
                  className={`w-48 rounded-lg border p-3 flex flex-col justify-between bg-white ${
                    gated
                      ? 'border-amber-400 ring-1 ring-amber-200'
                      : done
                      ? 'border-emerald-300'
                      : 'border-zinc-200'
                  }`}
                >
                  <div>
                    <div className="flex items-center justify-between gap-1 mb-1.5">
                      <span className="font-mono text-[10px] font-bold text-zinc-500">{s.step_id}</span>
                      {done ? (
                        <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" />
                      ) : gated ? (
                        <ShieldAlert className="w-3.5 h-3.5 text-amber-600" />
                      ) : (
                        <Clock className="w-3.5 h-3.5 text-zinc-400" />
                      )}
                    </div>
                    <div className="text-xs font-semibold text-zinc-900 leading-snug line-clamp-2">
                      {s.title}
                    </div>
                  </div>
                  <div className="mt-2.5 pt-2 border-t border-zinc-100 flex items-center justify-between gap-1">
                    <span className="px-1.5 py-0.5 rounded bg-zinc-100 text-zinc-700 font-mono text-[10px] truncate">
                      {s.specialist}
                    </span>
                    {s.retry_count > 0 && (
                      <span
                        className="inline-flex items-center gap-0.5 px-1.5 py-0.5 rounded bg-red-100 text-red-800 font-mono text-[9px] font-semibold"
                        title={s.error || 'Recovered after retry'}
                      >
                        <RotateCw className="w-2.5 h-2.5" /> 503
                      </span>
                    )}
                    {s.irreversible && (
                      <span className="px-1.5 py-0.5 rounded bg-amber-100 text-amber-900 font-mono text-[9px] font-semibold">
                        GATE
                      </span>
                    )}
                  </div>
                </div>
                {idx < steps.length - 1 && (
                  <div className="flex items-center text-zinc-300 shrink-0">
                    <ArrowRight className="w-4 h-4" />
                  </div>
                )}
              </React.Fragment>
            );
          })}
        </div>
      </div>

      {/* Compact Step Details */}
      <div className="divide-y divide-zinc-100">
        {steps.map((s) => (
          <div key={s.step_id} className="px-4 py-2.5 flex items-center justify-between gap-3 text-xs">
            <div className="flex items-center gap-2 min-w-0">
              <span className="font-mono font-semibold text-zinc-400 w-14 shrink-0">{s.step_id}</span>
              <span className="font-medium text-zinc-900 truncate">{s.title}</span>
              {s.retry_count > 0 && (
                <span className="px-1.5 py-0.5 rounded bg-red-50 text-red-700 border border-red-200 font-mono text-[10px] shrink-0">
                  Recovered from P6 503 timeout
                </span>
              )}
            </div>
            <span className="font-mono text-[10px] uppercase text-zinc-500 shrink-0">
              {s.status.replace('_', ' ')}
            </span>
          </div>
        ))}
      </div>
    </section>
  );
};
