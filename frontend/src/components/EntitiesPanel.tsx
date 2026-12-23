"use client";

import { entitiesToCsv } from "@/lib/api";
import { downloadBlob } from "@/lib/format";
import type { Entities } from "@/lib/types";

const GROUPS: Array<[keyof Entities, string]> = [
  ["names", "الأسماء / الأشخاص"],
  ["organizations", "الجهات / المنظمات"],
  ["amounts", "المبالغ"],
  ["dates", "التواريخ"],
  ["clauses", "أرقام البنود"],
];

export function EntitiesPanel({ entities }: { entities: Entities }) {
  const exportJson = () => downloadBlob(JSON.stringify(entities, null, 2), "entities.json", "application/json");
  const exportCsv = () => downloadBlob(entitiesToCsv(entities), "entities.csv", "text/csv;charset=utf-8");

  return (
    <div>
      <div className="mb-5 flex flex-wrap items-center gap-2">
        <button type="button" onClick={exportJson} className="btn-secondary text-xs">⤓ تصدير JSON</button>
        <button type="button" onClick={exportCsv} className="btn-secondary text-xs">⤓ تصدير CSV</button>
      </div>
      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        {GROUPS.map(([key, label]) => {
          const raw = entities?.[key] ?? [];
          const values = Array.isArray(raw) ? raw : [String(raw)];
          return (
            <div key={key} className="card p-5">
              <h3 className="mb-3 text-sm font-bold text-brand-700">{label}</h3>
              {values.length ? (
                <ul className="space-y-2 text-sm text-slate-700" dir="auto">
                  {values.map((v, i) => <li key={i} className="rounded-lg bg-slate-50 px-3 py-1.5">{String(v)}</li>)}
                </ul>
              ) : (
                <p className="text-xs text-slate-400">لا توجد قيم</p>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}
