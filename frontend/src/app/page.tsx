import Link from "next/link";
import {
  FaqSection,
  FeaturesSection,
  MarketingFooter,
  MarketingHeader,
  PricingCards,
  StepsSection,
} from "@/components/Marketing";

export default function LandingPage() {
  return (
    <div className="flex min-h-screen flex-col">
      <MarketingHeader />
      <main className="flex-1">
        {/* Hero */}
        <section className="relative overflow-hidden bg-gradient-to-b from-brand-50/70 via-white to-slate-50">
          <div className="mx-auto grid max-w-6xl items-center gap-12 px-5 py-20 lg:grid-cols-2 lg:py-28">
            <div>
              <span className="badge border border-brand-200 bg-white text-brand-700">
                ✨ مصمّم خصيصاً للعقود والمستندات العربية
              </span>
              <h1 className="mt-6 text-4xl font-bold leading-[1.35] tracking-tight text-ink md:text-5xl">
                راجع عقودك وعروض أسعارك
                <span className="text-brand-600"> بثقة… في دقائق لا في ساعات</span>
              </h1>
              <p className="mt-5 max-w-xl text-base leading-8 text-slate-600">
                ارفع نسختين من أي عقد أو مناقصة أو تقرير، واعرف بالضبط ما تغيّر: الأرقام، التواريخ،
                البنود، والجداول — مع تصنيف الأثر واستشهاد مباشر برقم الصفحة لكل معلومة.
              </p>
              <div className="mt-8 flex flex-wrap items-center gap-3">
                <Link href="/app" className="btn-primary px-6 py-3 text-base">
                  جرّب مساحة العمل الآن ←
                </Link>
                <Link href="/pricing" className="btn-secondary px-6 py-3 text-base">
                  استكشف الباقات
                </Link>
              </div>
              <div className="mt-9 flex flex-wrap gap-x-6 gap-y-2 text-xs font-medium text-slate-500">
                <span>✓ لا بطاقة ائتمان للتجربة</span>
                <span>✓ معالجة محلية لملفاتك</span>
                <span>✓ تصدير تقارير جاهزة للطباعة</span>
              </div>
            </div>

            {/* Product preview card */}
            <div className="card overflow-hidden p-0">
              <div className="flex items-center justify-between border-b border-slate-100 bg-slate-50/80 px-5 py-3 text-xs text-slate-500">
                <span className="font-semibold text-ink">مقارنة نسختين · عقد خدمات استشارية</span>
                <span className="badge bg-rose-50 text-rose-700">5 تغييرات مرتفعة الأثر</span>
              </div>
              <div className="space-y-3 p-5">
                <div className="rounded-xl border border-rose-100 bg-rose-50/50 p-4">
                  <div className="mb-2 flex items-center gap-2 text-xs font-bold text-rose-700">
                    <span className="badge bg-rose-100 text-rose-700">مرتفع</span> تعديل مبلغ العقد
                  </div>
                  <div className="grid gap-2 sm:grid-cols-2" dir="rtl">
                    <div className="rounded-lg bg-white p-3 text-sm text-slate-500 line-through" dir="auto">
                      100,000 ريال سعودي
                    </div>
                    <div className="rounded-lg bg-emerald-50 p-3 text-sm font-semibold text-brand-700" dir="auto">
                      150,000 ريال سعودي
                    </div>
                  </div>
                  <div className="mt-2 text-xs text-slate-500">السبب: تعديل قيمة أو مبلغ أو التزام جوهري · صفحة 1</div>
                </div>
                <div className="rounded-xl border border-amber-100 bg-amber-50/50 p-4">
                  <div className="mb-1 flex items-center gap-2 text-xs font-bold text-amber-800">
                    <span className="badge bg-amber-100 text-amber-800">متوسط</span> تعديل تاريخ البدء
                  </div>
                  <p className="text-sm text-slate-600" dir="auto">2025-01-15 ← 2025-03-01</p>
                </div>
                <div className="rounded-xl border border-emerald-100 bg-emerald-50/50 p-4">
                  <div className="mb-1 flex items-center gap-2 text-xs font-bold text-brand-700">
                    <span className="badge bg-emerald-100 text-brand-700">مرتفع</span> إضافة بند السرية
                  </div>
                  <p className="text-sm text-slate-600">«يلتزم الطرفان بالحفاظ على سرية المعلومات…» [[1]]</p>
                </div>
              </div>
            </div>
          </div>

          {/* Use cases strip */}
          <div className="border-y border-slate-200/70 bg-white/70 py-5">
            <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-center gap-x-9 gap-y-2 px-5 text-sm font-semibold text-slate-500">
              <span>عقود الخدمات والعمل</span>
              <span>•</span>
              <span>عروض الأسعار</span>
              <span>•</span>
              <span>المناقصات والترسيات</span>
              <span>•</span>
              <span>التقارير المالية والفنية</span>
              <span>•</span>
              <span>المذكرات والاتفاقيات</span>
            </div>
          </div>
        </section>

        <FeaturesSection />
        <StepsSection />
        <PricingCards />
        <FaqSection />

        {/* Final CTA */}
        <section className="bg-brand-900 py-16 text-white">
          <div className="mx-auto max-w-3xl px-5 text-center">
            <h2 className="text-3xl font-bold">ابدأ مراجعة مستندك الأول خلال دقيقة</h2>
            <p className="mt-3 text-brand-100">لا إعداد معقّد، ولا خطوات إضافية — ارفع ملفك وشغّل المقارنة مباشرة.</p>
            <Link href="/app" className="mt-7 inline-flex items-center justify-center rounded-xl bg-white px-7 py-3 text-sm font-bold text-brand-900 transition hover:bg-brand-50">
              افتح مساحة العمل
            </Link>
          </div>
        </section>
      </main>
      <MarketingFooter />
    </div>
  );
}
