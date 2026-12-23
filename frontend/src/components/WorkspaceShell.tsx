"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import React, { useEffect, useRef, useState } from "react";
import { getModelSettings } from "@/lib/api";
import { fmtCost, fmtTokens } from "@/lib/format";
import { BrandMark } from "./Brand";
import { Filename } from "./Filename";
import { ModelSettingsModal } from "./ModelSettingsModal";
import { useWorkspace } from "./WorkspaceProvider";

export function WorkspaceShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const {
    docs, health, cost, loadingDocs, uploading, uploadProgress,
    selectedDocId, setSelectedDocId, uploadFiles, deleteDoc, refreshStatus,
  } = useWorkspace();
  const inputRef = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [activeProvider, setActiveProvider] = useState<string | null>(null);

  useEffect(() => {
    const saved = getModelSettings();
    setActiveProvider(saved ? saved.provider : null);
  }, [settingsOpen]);

  return (
    <div className="flex min-h-screen flex-col">
      {/* Top bar */}
      <header className="sticky top-0 z-30 flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 bg-white px-5 py-3">
        <div className="flex items-center gap-5">
          <BrandMark compact />
          <nav className="flex items-center gap-1 rounded-xl bg-slate-100 p-1 text-sm">
            <Link
              href="/app"
              className={`rounded-lg px-3 py-1.5 font-medium transition ${
                pathname === "/app" ? "bg-white text-brand-700 shadow-sm" : "text-slate-600 hover:text-ink"
              }`}
            >
              مساحة العمل
            </Link>
            <Link
              href="/app/compare"
              className={`rounded-lg px-3 py-1.5 font-medium transition ${
                pathname === "/app/compare" ? "bg-white text-brand-700 shadow-sm" : "text-slate-600 hover:text-ink"
              }`}
            >
              ⇄ المقارنة
            </Link>
          </nav>
        </div>

        <div className="flex flex-wrap items-center gap-2 text-xs">
          <span
            className={`badge ${
              health?.llm_available
                ? "bg-emerald-50 text-brand-700"
                : "bg-amber-50 text-amber-800"
            }`}
            title={health ? `${health.model} · ${health.base_url}` : "تعذّر الاتصال بالخادم"}
          >
            <span className={`h-2 w-2 rounded-full ${health?.llm_available ? "bg-emerald-500" : "bg-amber-500"}`} />
            {!health
              ? "الخادم غير متاح"
              : health.llm_available
                ? `${health.provider === "google" ? "Gemini" : health.provider === "anthropic" ? "Claude" : "OpenAI"}: ${health.model}`
                : "مفتاح API غير مُفعّل"}
          </span>
          <span className="badge bg-slate-100 text-slate-700" title="إجمالي التوكنات والتكلفة">
            {fmtTokens((cost?.prompt_tokens ?? 0) + (cost?.completion_tokens ?? 0))} توكن · {fmtCost(cost?.cost_usd)}
          </span>
          <button
            type="button"
            onClick={() => setSettingsOpen(true)}
            className={`btn-secondary px-3 py-1.5 text-xs ${activeProvider ? "border-brand-500 text-brand-700" : ""}`}
            title="إعداد مفتاح OpenAI / Google Gemini / Anthropic Claude"
          >
            ⚙ إعدادات النموذج{activeProvider ? " ✓" : ""}
          </button>
          <Link href="/" className="btn-ghost px-2 py-1 text-xs">الرئيسية</Link>
        </div>
      </header>

      <div className="flex flex-1 flex-col md:flex-row">
        {/* Sidebar */}
        <aside className="w-full shrink-0 border-b border-slate-200 bg-white p-4 md:w-72 md:border-b-0 md:border-l">
          <button
            type="button"
            onClick={() => inputRef.current?.click()}
            disabled={uploading}
            className="btn-primary w-full"
          >
            ＋ رفع مستند PDF
          </button>
          <input
            ref={inputRef}
            type="file"
            accept=".pdf,application/pdf"
            multiple
            hidden
            onChange={(e) => {
              if (e.target.files) void uploadFiles(e.target.files);
              e.target.value = "";
            }}
          />

          <div
            onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
            onDragLeave={() => setDragging(false)}
            onDrop={(e) => {
              e.preventDefault();
              setDragging(false);
              if (e.dataTransfer.files) void uploadFiles(e.dataTransfer.files);
            }}
            onClick={() => inputRef.current?.click()}
            className={`mt-3 cursor-pointer rounded-xl border-2 border-dashed p-3 text-center text-xs transition ${
              dragging ? "border-brand-500 bg-brand-50" : "border-slate-200 text-slate-500 hover:border-brand-300"
            }`}
          >
            {uploading ? `جارٍ الرفع… ${uploadProgress}%` : "اسحب ملفات PDF وأفلتها هنا"}
          </div>

          <h2 className="mt-6 mb-2 text-xs font-bold text-slate-400">المستندات ({docs.length})</h2>
          <div className="space-y-2">
            {loadingDocs && <p className="text-xs text-slate-400">جارٍ التحميل…</p>}
            {!loadingDocs && !docs.length && (
              <p className="rounded-xl bg-slate-50 p-3 text-xs text-slate-500">لا توجد مستندات بعد. ارفع أول ملف للبدء.</p>
            )}
            {docs.map((d) => {
              const active = d.id === selectedDocId && pathname === "/app";
              return (
                <div
                  key={d.id}
                  className={`rounded-xl border p-3 transition ${
                    active ? "border-brand-500 bg-brand-50/60" : "border-slate-200 bg-white hover:border-brand-300"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <button
                      type="button"
                      onClick={() => { setSelectedDocId(d.id); if (pathname !== "/app") router.push("/app"); }}
                      className="min-w-0 flex-1 text-right text-sm font-semibold text-ink hover:text-brand-700"
                    >
                      <Filename name={d.filename} />
                    </button>
                    <button
                      type="button"
                      onClick={() => void deleteDoc(d.id)}
                      className="rounded-lg px-1.5 py-1 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                      title="حذف المستند"
                      aria-label={`حذف ${d.filename}`}
                    >
                      🗑
                    </button>
                  </div>
                  <div className="mt-1.5 flex items-center gap-2 text-[11px] text-slate-500">
                    {d.status === "ready" ? (
                      <span className="badge bg-emerald-50 text-brand-700">جاهز</span>
                    ) : d.status === "error" ? (
                      <span className="badge bg-rose-50 text-rose-700">خطأ</span>
                    ) : (
                      <span className="badge bg-sky-50 text-sky-700">قيد المعالجة</span>
                    )}
                    <span>{d.page_count || "…"} صفحة</span>
                    {!!d.word_count && <span>· {d.word_count} كلمة</span>}
                  </div>
                </div>
              );
            })}
          </div>

          <Link href="/app/compare" className="btn-secondary mt-5 w-full text-sm">
            ⇄ مقارنة مستندين
          </Link>
        </aside>

        <main className="min-w-0 flex-1 p-5 md:p-7">{children}</main>
      </div>

      <ModelSettingsModal
        open={settingsOpen}
        onClose={() => setSettingsOpen(false)}
        onSaved={() => void refreshStatus()}
      />
    </div>
  );
}
