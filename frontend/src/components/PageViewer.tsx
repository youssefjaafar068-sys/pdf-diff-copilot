"use client";

/* eslint-disable @next/next/no-img-element */
import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";
import type { PageTextResponse } from "@/lib/types";
import { useWorkspace } from "./WorkspaceProvider";

export function PageViewer({
  docId,
  page,
  totalPages,
  onClose,
  onPageChange,
  onChanged,
}: {
  docId: string;
  page: number;
  totalPages: number;
  onClose: () => void;
  onPageChange: (p: number) => void;
  onChanged?: () => void;
}) {
  const { health, refreshDocs, refreshStatus, showToast } = useWorkspace();
  const [textData, setTextData] = useState<PageTextResponse | null>(null);
  const [loadingText, setLoadingText] = useState(true);
  const [ocrBusy, setOcrBusy] = useState(false);

  const loadText = useCallback(async () => {
    setLoadingText(true);
    try {
      setTextData(await api.getPageText(docId, page));
    } catch {
      setTextData(null);
    } finally {
      setLoadingText(false);
    }
  }, [docId, page]);

  useEffect(() => { void loadText(); }, [loadText]);

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [onClose]);

  const runOcr = async () => {
    setOcrBusy(true);
    try {
      await api.ocr(docId, [page]);
      await loadText();
      await refreshDocs();
      await refreshStatus();
      onChanged?.();
      showToast(`تم تحليل الصفحة ${page} كصورة.`);
    } catch (e) {
      showToast(e instanceof Error ? e.message : "تعذّر تحليل الصفحة");
    } finally {
      setOcrBusy(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-3 md:p-6"
      role="dialog"
      aria-modal="true"
      aria-label={`عارض الصفحة ${page}`}
    >
      <div className="flex max-h-[92vh] w-full max-w-5xl flex-col overflow-hidden rounded-2xl bg-white shadow-2xl">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 bg-slate-50 px-4 py-3">
          <div className="flex items-center gap-2">
            <button type="button" className="btn-secondary px-3 py-1.5 text-xs" disabled={page <= 1} onClick={() => onPageChange(page - 1)}>
              ‹ السابق
            </button>
            <span className="text-sm font-bold">صفحة {page} من {totalPages}</span>
            <button type="button" className="btn-secondary px-3 py-1.5 text-xs" disabled={page >= totalPages} onClick={() => onPageChange(page + 1)}>
              التالي ›
            </button>
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              disabled={ocrBusy || !health?.llm_available}
              onClick={() => void runOcr()}
              className="btn-secondary px-3 py-1.5 text-xs"
              title={health?.llm_available ? "تحليل الصفحة كصورة (OCR)" : "يتطلب مفتاح API"}
            >
              {ocrBusy ? "جارٍ التحليل…" : "🖼 تحليل كصورة"}
            </button>
            <button type="button" onClick={onClose} className="btn-ghost px-3 py-1.5 text-xs">✕ إغلاق</button>
          </div>
        </div>

        <div className="grid flex-1 gap-0 overflow-y-auto md:grid-cols-2">
          <div className="border-b border-slate-200 bg-slate-100 p-4 md:border-b-0 md:border-l">
            <img
              src={api.pageImageUrl(docId, page, 130)}
              alt={`صفحة ${page}`}
              className="mx-auto max-w-full rounded-lg bg-white shadow"
            />
          </div>
          <div className="p-5" dir="rtl">
            <h3 className="mb-3 text-sm font-bold text-brand-700">النص المستخرج (صفحة {page})</h3>
            {loadingText ? (
              <p className="text-sm text-slate-400">جارٍ تحميل النص…</p>
            ) : textData?.text || textData?.ocr_text ? (
              <div className="whitespace-pre-wrap text-sm leading-8 text-slate-800">
                {textData.text || textData.ocr_text}
              </div>
            ) : (
              <p className="text-sm text-amber-700">
                لا توجد طبقة نصية في هذه الصفحة. فعّل «تحليل كصورة» بعد إعداد مفتاح النموذج.
              </p>
            )}
            {!!textData?.tables?.length && (
              <div className="mt-6">
                <h4 className="mb-2 text-xs font-bold text-slate-500">الجداول المستخرجة</h4>
                {textData.tables.map((t, i) => (
                  <div key={i} className="mb-3 overflow-x-auto rounded-lg border border-slate-200">
                    <table className="w-full text-xs">
                      <thead className="bg-slate-50"><tr>{t.header.map((h, j) => <th key={j} className="p-2 text-right">{h}</th>)}</tr></thead>
                      <tbody>
                        {t.rows.map((r, j) => (
                          <tr key={j} className="border-t border-slate-100">{r.map((c, k) => <td key={k} className="p-2" dir="auto">{c}</td>)}</tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
