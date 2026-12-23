"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { DIFF_TYPE_LABEL, downloadBlob, IMPACT_LABEL, openHtmlReport } from "@/lib/format";
import type { CompareResponse, DiffItem } from "@/lib/types";
import { Filename } from "./Filename";
import { MarkdownView } from "./MarkdownView";
import { useWorkspace } from "./WorkspaceProvider";

const IMPACT_BADGE: Record<string, string> = {
  high: "bg-rose-50 text-rose-700",
  medium: "bg-amber-50 text-amber-800",
  low: "bg-emerald-50 text-brand-700",
};

function DiffCard({ d, index }: { d: DiffItem; index: number }) {
  return (
    <div className="card overflow-hidden">
      <div className="flex flex-wrap items-center gap-2 border-b border-slate-100 bg-slate-50/70 px-4 py-2.5 text-xs">
        <strong className="text-ink">{index}.</strong>
        <span className={`badge ${IMPACT_BADGE[d.impact] ?? "bg-slate-100"}`}>
          {IMPACT_LABEL[d.impact] ?? d.impact}
        </span>
        <span className="text-slate-500">{DIFF_TYPE_LABEL[d.type] ?? d.type}</span>
        {d.section && <span className="text-slate-400">· {d.section}</span>}
      </div>
      <div className="grid gap-0 md:grid-cols-2" dir="rtl">
        <div className={`p-4 text-sm leading-7 ${d.old_text ? "bg-rose-50/40 text-slate-700" : "bg-slate-50 text-slate-400"}`}>
          <div className="mb-1 text-[11px] font-bold text-rose-700">قبل</div>
          <div className="whitespace-pre-wrap" dir="auto">{d.old_text || "—"}</div>
        </div>
        <div className={`border-t border-slate-100 p-4 text-sm leading-7 md:border-r md:border-t-0 ${d.new_text ? "bg-emerald-50/40 text-slate-800" : "bg-slate-50 text-slate-400"}`}>
          <div className="mb-1 text-[11px] font-bold text-brand-700">بعد</div>
          <div className="whitespace-pre-wrap" dir="auto">{d.new_text || "—"}</div>
        </div>
      </div>
      <div className="border-t border-slate-100 px-4 py-2 text-xs text-slate-500">💡 {d.reason}</div>
    </div>
  );
}

export function CompareView() {
  const { docs, health, showToast, refreshStatus } = useWorkspace();
  const ready = docs.filter((d) => d.status === "ready");
  const [idA, setIdA] = useState("");
  const [idB, setIdB] = useState("");
  const [result, setResult] = useState<CompareResponse | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    const list = docs.filter((d) => d.status === "ready");
    const ids = new Set(list.map((d) => d.id));
    setIdA((prev) => (prev && ids.has(prev) ? prev : list[0]?.id ?? ""));
    setIdB((prev) => {
      if (prev && ids.has(prev) && prev !== idA) return prev;
      return list.find((d) => d.id !== idA)?.id ?? "";
    });
  }, [docs, idA]);

  useEffect(() => {
    setResult(null);
  }, [idA, idB]);

  const run = async () => {
    if (!idA || !idB || idA === idB) {
      showToast("اختر مستندين مختلفين للمقارنة.");
      return;
    }
    setBusy(true);
    try {
      const res = await api.compare(idA, idB);
      setResult(res);
      await refreshStatus();
    } catch (e) {
      showToast(e instanceof Error ? e.message : "تعذّرت المقارنة");
    } finally {
      setBusy(false);
    }
  };

  const exportReport = async (format: "markdown" | "html") => {
    if (!result) return;
    try {
      const res = await api.exportReport({
        kind: "compare",
        document_id: idA,
        document_id_b: idB,
        comparison: result.comparison,
        format,
      });
      if (format === "html") openHtmlReport(res.content);
      else downloadBlob(res.content, res.filename, "text/markdown;charset=utf-8");
    } catch (e) {
      showToast(e instanceof Error ? e.message : "تعذّر التصدير");
    }
  };

  const s = result?.comparison.summary;
  const diffs = result?.comparison.diffs ?? [];
  const tableDiffs = result?.comparison.table_diffs ?? [];
  // Table diffs are also included in `diffs`; show them only in their own section.
  const textDiffs = diffs.filter((d) => d.section !== "الجداول");

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold">مقارنة مستندين جنباً إلى جنب</h1>
          <p className="mt-1 text-sm text-slate-500">تعمل المقارنة البنيوية والجداول محلياً حتى دون مفتاح نموذج.</p>
        </div>
        {result && (
          <div className="flex gap-2">
            <button type="button" onClick={() => void exportReport("markdown")} className="btn-secondary text-xs">⤓ Markdown</button>
            <button type="button" onClick={() => void exportReport("html")} className="btn-secondary text-xs">⤓ HTML للطباعة</button>
          </div>
        )}
      </div>

      <div className="card p-5">
        <div className="grid gap-4 md:grid-cols-2">
          <div>
            <label className="mb-1.5 block text-sm font-semibold">المستند الأصلي (القديم)</label>
            <select value={idA} onChange={(e) => setIdA(e.target.value)} className="field">
              <option value="">— اختر —</option>
              {ready.map((d) => <option key={d.id} value={d.id}>{d.filename}</option>)}
            </select>
          </div>
          <div>
            <label className="mb-1.5 block text-sm font-semibold">المستند المراجَع (الجديد)</label>
            <select value={idB} onChange={(e) => setIdB(e.target.value)} className="field">
              <option value="">— اختر —</option>
              {ready.filter((d) => d.id !== idA).map((d) => <option key={d.id} value={d.id}>{d.filename}</option>)}
            </select>
          </div>
        </div>
        <div className="mt-4 flex flex-wrap items-center gap-3">
          <button type="button" disabled={busy || ready.length < 2} onClick={() => void run()} className="btn-primary">
            {busy ? "جارٍ المقارنة…" : "⇄ تشغيل المقارنة"}
          </button>
          {!health?.llm_available && (
            <span className="text-xs text-amber-700">التحليل الدلالي متوقف حتى تفعيل مفتاح API</span>
          )}
        </div>
      </div>

      {result && s && (
        <>
          <div className="card flex flex-wrap items-center gap-3 p-5">
            <div className="flex items-center gap-2 text-sm"><Filename name={result.document_a.filename} className="font-semibold" />
              <span className="text-slate-400">← مقابل →</span>
              <Filename name={result.document_b.filename} className="font-semibold" />
            </div>
            <span className="flex-1" />
            <span className="badge bg-rose-50 text-rose-700">مرتفع: {s.impact_high}</span>
            <span className="badge bg-amber-50 text-amber-800">متوسط: {s.impact_medium}</span>
            <span className="badge bg-emerald-50 text-brand-700">منخفض: {s.impact_low}</span>
            <span className="text-xs text-slate-500">إجمالي: {s.changes_total} · جداول: {s.table_changes}</span>
          </div>

          {result.semantic_summary && (
            <div className="card p-5">
              <h2 className="mb-2 text-sm font-bold text-brand-700">تحليل الأثر الدلالي</h2>
              <MarkdownView content={result.semantic_summary} />
            </div>
          )}

          <h2 className="text-base font-bold">تفاصيل الفروقات</h2>
          {textDiffs.length ? (
            <div className="space-y-3">{textDiffs.map((d, i) => <DiffCard key={i} d={d} index={i + 1} />)}</div>
          ) : (
            <div className="card p-8 text-center text-sm text-slate-500">
              {tableDiffs.length ? "لا توجد فروقات نصية — راجع فروقات الجداول أدناه." : "لا توجد فروقات بين المستندين."}
            </div>
          )}

          {tableDiffs.length > 0 && (
            <>
              <h2 className="pt-3 text-base font-bold">فروقات الجداول المنظّمة</h2>
              <div className="space-y-3">{tableDiffs.map((d, i) => <DiffCard key={`t-${i}`} d={d} index={i + 1} />)}</div>
            </>
          )}
        </>
      )}
    </div>
  );
}
