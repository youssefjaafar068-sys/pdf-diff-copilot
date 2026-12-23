"use client";

/* eslint-disable @next/next/no-img-element */
import { useEffect, useRef, useState } from "react";
import { api } from "@/lib/api";
import { downloadBlob, openHtmlReport } from "@/lib/format";
import type { AnalysisResponse, DocumentDetail } from "@/lib/types";
import { ApiKeyCard } from "./ApiKeyCard";
import { ChatPanel } from "./ChatPanel";
import { EntitiesPanel } from "./EntitiesPanel";
import { Filename } from "./Filename";
import { MarkdownView } from "./MarkdownView";
import { PageViewer } from "./PageViewer";
import { useWorkspace } from "./WorkspaceProvider";

type Tab = "summary" | "entities" | "chat" | "pages";

export function DocumentWorkspace({ docId }: { docId: string }) {
  const { health, refreshStatus, showToast } = useWorkspace();
  const [doc, setDoc] = useState<DocumentDetail | null>(null);
  const [tab, setTab] = useState<Tab>("summary");
  const [analysis, setAnalysis] = useState<AnalysisResponse | null>(null);
  const [busy, setBusy] = useState(false);
  const [viewerPage, setViewerPage] = useState<number | null>(null);
  const analysisCache = useRef<Record<string, AnalysisResponse>>({});

  useEffect(() => {
    let active = true;
    setDoc(null);
    setViewerPage(null);
    api.getDocument(docId)
      .then((d) => { if (active) setDoc(d); })
      .catch((e) => { if (active) showToast(e instanceof Error ? e.message : "تعذّر تحميل المستند"); });
    const cached = analysisCache.current[docId];
    setAnalysis(cached ?? null);
    return () => { active = false; };
  }, [docId, showToast]);

  const runAnalyze = async () => {
    setBusy(true);
    try {
      const res = await api.analyze(docId);
      analysisCache.current[docId] = res;
      setAnalysis(res);
      await refreshStatus();
    } catch (e) {
      showToast(e instanceof Error ? e.message : "تعذّر التحليل");
    } finally {
      setBusy(false);
    }
  };

  const exportReport = async (format: "markdown" | "html") => {
    try {
      const res = await api.exportReport({ kind: "single", document_id: docId, format });
      if (format === "html") openHtmlReport(res.content);
      else downloadBlob(res.content, res.filename, "text/markdown;charset=utf-8");
    } catch (e) {
      showToast(e instanceof Error ? e.message : "تعذّر التصدير");
    }
  };

  if (!doc) {
    return <div className="card p-10 text-center text-sm text-slate-400">جارٍ تحميل المستند…</div>;
  }

  const tabs: Array<[Tab, string]> = [
    ["summary", "الملخص التنفيذي"],
    ["entities", "الكيانات"],
    ["chat", "المحادثة"],
    ["pages", "الصفحات"],
  ];

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center gap-3">
        <h1 className="max-w-md truncate text-lg font-bold"><Filename name={doc.filename} /></h1>
        <span className="badge bg-emerald-50 text-brand-700">{doc.page_count} صفحة · {doc.word_count} كلمة</span>
        {!doc.has_text && <span className="badge bg-amber-50 text-amber-800">ممسوح ضوئياً</span>}
        <span className="flex-1" />
        <button type="button" className="btn-secondary text-xs" onClick={() => void exportReport("markdown")}>
          ⤓ Markdown
        </button>
        <button type="button" className="btn-secondary text-xs" onClick={() => void exportReport("html")}>
          ⤓ HTML للطباعة
        </button>
      </div>

      <div className="flex flex-wrap gap-1 rounded-xl border border-slate-200 bg-white p-1">
        {tabs.map(([id, label]) => (
          <button
            key={id}
            type="button"
            onClick={() => setTab(id)}
            className={`rounded-lg px-4 py-2 text-sm font-medium transition ${
              tab === id ? "bg-brand-600 text-white" : "text-slate-600 hover:bg-slate-50"
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {tab === "summary" && (
        <div className="card p-6">
          {!health?.llm_available && <div className="mb-5"><ApiKeyCard feature="الملخص التنفيذي" /></div>}
          {analysis ? (
            <>
              {analysis.truncated && (
                <p className="mb-3 rounded-lg bg-amber-50 p-2 text-xs text-amber-800">
                  المستند كبير — تم استخدام فهرس الصفحات بدلاً من النص الكامل.
                </p>
              )}
              <MarkdownView content={analysis.summary} onPageClick={(p) => setViewerPage(p)} />
            </>
          ) : (
            <div className="py-10 text-center">
              <div className="text-4xl">🧠</div>
              <p className="mt-3 text-sm text-slate-600">شغّل التحليل لإنشاء ملخص تنفيذي واستخراج الكيانات</p>
              <button type="button" disabled={busy || !health?.llm_available} onClick={() => void runAnalyze()} className="btn-primary mt-5">
                {busy ? "جارٍ التحليل…" : "تشغيل التحليل"}
              </button>
            </div>
          )}
        </div>
      )}

      {tab === "entities" && (
        <div className="card p-6">
          {!health?.llm_available && <div className="mb-5"><ApiKeyCard feature="استخراج الكيانات" /></div>}
          {analysis ? (
            <EntitiesPanel entities={analysis.entities} />
          ) : (
            <div className="py-10 text-center text-sm text-slate-500">
              استخرج الكيانات أولاً عبر «تشغيل التحليل».
            </div>
          )}
        </div>
      )}

      {tab === "chat" && <ChatPanel docId={docId} onPageClick={(p) => setViewerPage(p)} />}

      {tab === "pages" && (
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4">
          {Array.from({ length: doc.page_count }, (_, i) => i + 1).map((p) => (
            <button
              key={p}
              type="button"
              onClick={() => setViewerPage(p)}
              className="card overflow-hidden text-right transition hover:-translate-y-0.5 hover:border-brand-400"
            >
              <img
                src={api.pageImageUrl(docId, p, 72)}
                alt={`صفحة ${p}`}
                loading="lazy"
                className="mx-auto w-full bg-white"
              />
              <div className="border-t border-slate-100 px-3 py-2 text-xs font-medium text-slate-600">صفحة {p}</div>
            </button>
          ))}
        </div>
      )}

      {viewerPage !== null && (
        <PageViewer
          docId={docId}
          page={viewerPage}
          totalPages={doc.page_count}
          onClose={() => setViewerPage(null)}
          onPageChange={setViewerPage}
        />
      )}
    </div>
  );
}
