"use client";

export function ApiKeyCard({ feature }: { feature: string }) {
  return (
    <div className="rounded-2xl border border-amber-200 bg-amber-50 p-5 text-sm text-amber-950">
      <div className="mb-1 flex items-center gap-2 font-bold">
        <span className="text-lg">🔑</span>
        <span>مفتاح النموذج غير مُفعّل بعد</span>
      </div>
      <p className="leading-7 text-amber-900">
        ميزة «{feature}» تحتاج إلى <code className="rounded bg-amber-100 px-1">OPENAI_API_KEY</code> في ملف{" "}
        <code className="rounded bg-amber-100 px-1">backend/.env</code> ثم إعادة تشغيل الخادم.
        يمكنك في هذه الأثناء تصفّح صفحات المستند وتشغيل المقارنة المحلية بشكل كامل دون مفتاح.
      </p>
    </div>
  );
}
