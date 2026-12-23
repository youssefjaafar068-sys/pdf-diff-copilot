"use client";

import { DocumentWorkspace } from "@/components/DocumentWorkspace";
import { useWorkspace } from "@/components/WorkspaceProvider";

export default function AppPage() {
  const { docs, selectedDocId, loadingDocs, setSelectedDocId } = useWorkspace();
  const ready = docs.filter((d) => d.status === "ready");
  const activeId =
    (selectedDocId && docs.some((d) => d.id === selectedDocId && d.status === "ready")
      ? selectedDocId
      : ready[0]?.id) ?? null;

  if (loadingDocs) {
    return <div className="card p-10 text-center text-sm text-slate-400">جارٍ تحميل المستندات…</div>;
  }

  if (!activeId) {
    const pending = docs.find((d) => d.status === "processing");
    const failed = docs.find((d) => d.status === "error");
    if (pending) {
      return (
        <div className="card flex flex-col items-center justify-center p-14 text-center">
          <div className="text-5xl">⏳</div>
          <h1 className="mt-4 text-xl font-bold">جارٍ استخراج النص والجداول…</h1>
          <p className="mt-2 max-w-md text-sm leading-7 text-slate-500">
            {pending.filename} — قد يستغرق الملف الكبير بعض الوقت، وستظهر النتيجة تلقائياً.
          </p>
        </div>
      );
    }
    if (failed) {
      return (
        <div className="card flex flex-col items-center justify-center p-14 text-center">
          <div className="text-5xl">⚠️</div>
          <h1 className="mt-4 text-xl font-bold">تعذّرت معالجة الملف</h1>
          <p className="mt-2 max-w-md text-sm leading-7 text-rose-700">
            {failed.filename}{failed.error ? ` — ${failed.error}` : ""}
          </p>
          <p className="mt-1 max-w-md text-sm leading-7 text-slate-500">
            احذف الملف من الشريط الجانبي وأعد رفعه، أو جرّب ملف PDF آخر.
          </p>
        </div>
      );
    }
    return (
      <div className="card flex flex-col items-center justify-center p-14 text-center">
        <div className="text-5xl">📄</div>
        <h1 className="mt-4 text-xl font-bold">ابدأ برفع أول مستند PDF</h1>
        <p className="mt-2 max-w-md text-sm leading-7 text-slate-500">
          اسحب ملفاً إلى الشريط الجانبي أو اضغط «رفع مستند PDF» لاستخراج النص والجداول وبدء التحليل.
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {ready.length > 1 && (
        <div className="flex flex-wrap items-center gap-2 text-xs">
          <span className="text-slate-500">المستند النشط:</span>
          {ready.map((d) => (
            <button
              key={d.id}
              type="button"
              onClick={() => setSelectedDocId(d.id)}
              className={`badge transition ${
                d.id === activeId ? "bg-brand-600 text-white" : "bg-white text-slate-600 hover:bg-brand-50"
              }`}
            >
              <span className="filename-bidi" dir="auto" style={{ unicodeBidi: "isolate" }}>{d.filename}</span>
            </button>
          ))}
        </div>
      )}
      <DocumentWorkspace docId={activeId} />
    </div>
  );
}
