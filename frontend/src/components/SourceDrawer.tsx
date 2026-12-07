import React from 'react';
import { X, FileText, FolderOpen } from 'lucide-react';
import type { DocumentPreview } from '../types';

interface Props {
  doc: DocumentPreview | null;
  loading: boolean;
  onClose: () => void;
}

export const SourceDrawer: React.FC<Props> = ({ doc, loading, onClose }) => {
  if (!doc && !loading) return null;

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-zinc-950/35 backdrop-blur-[1px]">
      <div className="w-full max-w-2xl bg-white h-full shadow-2xl border-l border-zinc-200 flex flex-col">
        <div className="px-5 py-3.5 border-b border-zinc-200 flex items-center justify-between bg-zinc-50">
          <div className="flex items-center gap-2 min-w-0">
            <FileText className="w-4 h-4 text-amber-600 shrink-0" />
            <div className="min-w-0">
              <div className="text-xs font-semibold text-zinc-900 truncate font-mono">
                {doc?.path || 'Loading source document...'}
              </div>
              <div className="text-[11px] text-zinc-500">Project Alpha Verified Ground-Truth Source</div>
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-1.5 rounded hover:bg-zinc-200 text-zinc-600 cursor-pointer"
            title="Close source viewer"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
        <div className="flex-1 overflow-auto p-4 bg-[#FAFAF8] font-mono text-xs leading-relaxed">
          {loading ? (
            <div className="text-zinc-500 p-4">Reading file from workspace...</div>
          ) : (
            <table className="w-full border-collapse">
              <tbody>
                {doc?.lines.map((l) => (
                  <tr key={l.line} className="hover:bg-amber-50/70">
                    <td className="select-none pr-4 text-right text-zinc-400 align-top w-10 tabular-nums">
                      {l.line}
                    </td>
                    <td className="whitespace-pre-wrap break-words text-zinc-800">{l.text || ' '}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </div>
    </div>
  );
};

interface DataRoomProps {
  docs: { path: string; category: string; size_bytes: number }[];
  mailbox: any[];
  onOpenDoc: (path: string) => void;
}

export const DataRoomView: React.FC<DataRoomProps> = ({ docs, mailbox, onOpenDoc }) => (
  <div className="space-y-5">
    <div className="bg-white border border-zinc-200 rounded-lg overflow-hidden">
      <div className="px-4 py-3 border-b border-zinc-200 bg-zinc-50 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <FolderOpen className="w-4 h-4 text-amber-600" />
          <h2 className="text-sm font-semibold text-zinc-900">Project Alpha Ground-Truth Data Room</h2>
        </div>
        <span className="text-xs text-zinc-500 tabular-nums">{docs.length} inspectable source files</span>
      </div>
      <div className="divide-y divide-zinc-100">
        {docs.map((d) => (
          <div key={d.path} className="px-4 py-2.5 flex items-center justify-between hover:bg-zinc-50">
            <div className="flex items-center gap-2.5 min-w-0">
              <span className="px-2 py-0.5 rounded bg-zinc-100 text-zinc-700 font-mono text-[10px] uppercase">
                {d.category}
              </span>
              <span className="font-mono text-xs text-zinc-900 truncate">{d.path}</span>
            </div>
            <div className="flex items-center gap-3 shrink-0">
              <span className="text-[11px] font-mono text-zinc-400 tabular-nums">{(d.size_bytes / 1024).toFixed(1)} KB</span>
              <button
                onClick={() => onOpenDoc(d.path)}
                className="px-2.5 py-1 rounded border border-zinc-300 bg-white hover:bg-zinc-50 text-xs font-medium text-zinc-800 cursor-pointer"
              >
                Inspect
              </button>
            </div>
          </div>
        ))}
      </div>
    </div>

    <div className="bg-white border border-zinc-200 rounded-lg overflow-hidden">
      <div className="px-4 py-3 border-b border-zinc-200 bg-zinc-50">
        <h2 className="text-sm font-semibold text-zinc-900">Project Mailbox Feed (mailbox/inbox.json)</h2>
      </div>
      <div className="divide-y divide-zinc-100">
        {mailbox.map((m) => (
          <div key={m.email_id} className="p-4">
            <div className="flex flex-wrap items-center justify-between gap-2 mb-1">
              <div className="text-xs font-semibold text-zinc-900">
                <span className="font-mono text-amber-700 mr-1.5">{m.email_id}</span>
                {m.subject}
              </div>
              <span className="text-[11px] font-mono text-zinc-500">{m.date}</span>
            </div>
            <div className="text-[11px] font-mono text-zinc-500 mb-1.5">From: {m.from}</div>
            <p className="text-xs text-zinc-700 leading-relaxed">{m.body}</p>
          </div>
        ))}
      </div>
    </div>
  </div>
);
