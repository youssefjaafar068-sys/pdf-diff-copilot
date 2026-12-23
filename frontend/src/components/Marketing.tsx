import Link from "next/link";
import { BrandMark } from "./Brand";

export function MarketingHeader() {
  return (
    <header className="sticky top-0 z-30 border-b border-slate-200/80 bg-white/90 backdrop-blur">
      <div className="mx-auto flex max-w-6xl items-center justify-between px-5 py-3.5">
        <BrandMark />
        <nav className="hidden items-center gap-7 text-sm font-medium text-slate-600 md:flex">
          <Link href="/#features" className="hover:text-brand-700">الميزات</Link>
          <Link href="/#how" className="hover:text-brand-700">كيف يعمل</Link>
          <Link href="/pricing" className="hover:text-brand-700">التسعير</Link>
          <Link href="/#faq" className="hover:text-brand-700">الأسئلة الشائعة</Link>
        </nav>
        <div className="flex items-center gap-2">
          <Link href="/login" className="btn-ghost hidden sm:inline-flex">تسجيل الدخول</Link>
          <Link href="/app" className="btn-primary">ابدأ الآن</Link>
        </div>
      </div>
    </header>
  );
}

export function MarketingFooter() {
  return (
    <footer className="border-t border-slate-200 bg-white">
      <div className="mx-auto grid max-w-6xl gap-8 px-5 py-12 sm:grid-cols-2 md:grid-cols-4">
        <div className="space-y-3">
          <BrandMark />
          <p className="text-sm leading-7 text-slate-500">
            مساحة عمل ذكية لمراجعة العقود والمستندات العربية، مع مقارنة دقيقة واستشهاد بكل صفحة.
          </p>
        </div>
        <div>
          <h4 className="mb-3 text-sm font-bold">المنتج</h4>
          <ul className="space-y-2 text-sm text-slate-500">
            <li><Link href="/#features" className="hover:text-brand-700">الميزات</Link></li>
            <li><Link href="/#how" className="hover:text-brand-700">كيف يعمل</Link></li>
            <li><Link href="/pricing" className="hover:text-brand-700">الباقات والأسعار</Link></li>
            <li><Link href="/app" className="hover:text-brand-700">مساحة العمل</Link></li>
          </ul>
        </div>
        <div>
          <h4 className="mb-3 text-sm font-bold">حالات الاستخدام</h4>
          <ul className="space-y-2 text-sm text-slate-500">
            <li>مراجعة العقود والتعديلات</li>
            <li>مقارنة عروض الأسعار</li>
            <li>فحص المناقصات والشروط</li>
            <li>تلخيص التقارير العربية</li>
          </ul>
        </div>
        <div>
          <h4 className="mb-3 text-sm font-bold">الحساب</h4>
          <ul className="space-y-2 text-sm text-slate-500">
            <li><Link href="/signup" className="hover:text-brand-700">إنشاء حساب</Link></li>
            <li><Link href="/login" className="hover:text-brand-700">تسجيل الدخول</Link></li>
            <li><Link href="/app" className="hover:text-brand-700">الدخول التجريبي</Link></li>
          </ul>
        </div>
      </div>
      <div className="border-t border-slate-100 py-5 text-center text-xs text-slate-400">
        © {new Date().getFullYear()} PDF Diff Copilot — جميع الحقوق محفوظة.
      </div>
    </footer>
  );
}

const FEATURES = [
  {
    icon: "⇄",
    title: "مقارنة جنباً إلى جنب",
    body: "اكتشف الإضافات والحذف وتعديلات الأرقام والتواريخ والشروط بين نسختين، مع تصنيف واضح لأثر كل تغيير: مرتفع، متوسط، أو منخفض.",
  },
  {
    icon: "📑",
    title: "استشهاد بأرقام الصفحات",
    body: "كل إجابة مرتبطة بمصدرها داخل الملف. اضغط على رقم الصفحة لتفتح الصفحة الأصلية وتتحقق من الاقتباس الحرفي بنفسك.",
  },
  {
    icon: "🔒",
    title: "خصوصية ملفاتك أولاً",
    body: "تُعالج ملفاتك محلياً على خادمك ولا تُشارك مع أطراف ثالثة. أنت تملك البيانات ومفاتيح النموذج بالكامل.",
  },
  {
    icon: "📊",
    title: "جداول وصفحات مصوّرة",
    body: "يقرأ الجداول المنظّمة ويتعامل مع الصفحات الممسوحة ضوئياً عبر تحويلها إلى صور وتحليلها بوضوح عربي سليم.",
  },
];

export function FeaturesSection() {
  return (
    <section id="features" className="mx-auto max-w-6xl px-5 py-20">
      <div className="mb-12 text-center">
        <span className="badge bg-brand-50 text-brand-700">مصمّم للمستندات العربية</span>
        <h2 className="mt-4 text-3xl font-bold tracking-tight md:text-4xl">
          كل ما تحتاجه لمراجعة احترافية بلا إهدار وقت
        </h2>
        <p className="mx-auto mt-3 max-w-2xl text-slate-600">
          من العقد المُعدَّل إلى عرض السعر الأخير، احصل على إجابات موثّقة ومقارنة لا تفوت فيها بنداً واحداً.
        </p>
      </div>
      <div className="grid gap-5 md:grid-cols-2 lg:grid-cols-4">
        {FEATURES.map((f) => (
          <div key={f.title} className="card p-6 transition hover:-translate-y-0.5 hover:border-brand-200">
            <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-2xl bg-brand-50 text-2xl">
              {f.icon}
            </div>
            <h3 className="mb-2 text-base font-bold">{f.title}</h3>
            <p className="text-sm leading-7 text-slate-600">{f.body}</p>
          </div>
        ))}
      </div>
    </section>
  );
}

const STEPS = [
  { n: "01", title: "ارفع مستندك أو نسختين", body: "اسحب ملفات PDF وأفلتها مباشرة. نتعرف على التكرار تلقائياً ونستخرج النص والجداول وصور الصفحات." },
  { n: "02", title: "اختر التحليل أو المقارنة", body: "اسأل بحرية عن البنود والمبالغ والمخاطر، أو شغّل المقارنة لتظهر الفروقات مرتّبة حسب الأثر." },
  { n: "03", title: "راجع وصدّر تقريرك", body: "اضغط على أي استشهاد لفتح الصفحة الأصلية، ثم صدّر التقرير بصيغة Markdown أو HTML جاهز للطباعة." },
];

export function StepsSection() {
  return (
    <section id="how" className="bg-white py-20">
      <div className="mx-auto max-w-6xl px-5">
        <div className="mb-12 text-center">
          <span className="badge bg-slate-100 text-slate-700">ثلاث خطوات فقط</span>
          <h2 className="mt-4 text-3xl font-bold md:text-4xl">كيف يعمل؟</h2>
        </div>
        <div className="grid gap-6 md:grid-cols-3">
          {STEPS.map((s) => (
            <div key={s.n} className="relative rounded-2xl border border-slate-200 bg-slate-50/60 p-7">
              <span className="text-3xl font-bold text-brand-600/25">{s.n}</span>
              <h3 className="mt-2 mb-2 text-lg font-bold">{s.title}</h3>
              <p className="text-sm leading-7 text-slate-600">{s.body}</p>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}

export interface Plan {
  name: string;
  price: string;
  period: string;
  description: string;
  features: string[];
  cta: string;
  highlighted?: boolean;
}

export const PLANS: Plan[] = [
  {
    name: "المجاني",
    price: "0",
    period: "ريال / شهر",
    description: "للتجربة والمراجعات الخفيفة",
    features: [
      "حتى 3 مستندات يومياً",
      "مقارنة نصية وبنيوية بين نسختين",
      "استعراض الصفحات والجداول",
      "تصدير تقرير Markdown",
    ],
    cta: "ابدأ مجاناً",
  },
  {
    name: "الاحترافي",
    price: "99",
    period: "ريال / شهر",
    description: "للمستشارين وفرق المراجعة الفردية",
    features: [
      "مستندات غير محدودة",
      "محادثة ذكية مع استشهاد بأرقام الصفحات",
      "استخراج الكيانات وتصدير JSON / CSV",
      "قراءة الصفحات المصوّرة (OCR)",
      "تصدير تقارير HTML جاهزة للطباعة",
    ],
    cta: "اشترك الآن",
    highlighted: true,
  },
  {
    name: "مكاتب وشركات",
    price: "499",
    period: "ريال / شهر",
    description: "للفرق القانونية والمالية والتنظيمية",
    features: [
      "كل مزايا الباقة الاحترافية",
      "مساحة عمل مشتركة للفريق",
      "أولوية في المعالجة والدعم",
      "ربط API وتكامل مع أنظمتكم",
      "إعدادات خصوصية ومفاتيح مخصّصة",
    ],
    cta: "تواصل معنا",
  },
];

export function PricingCards() {
  return (
    <section id="pricing" className="mx-auto max-w-6xl px-5 py-20">
      <div className="mb-12 text-center">
        <span className="badge bg-brand-50 text-brand-700">تسعير شفاف</span>
        <h2 className="mt-4 text-3xl font-bold md:text-4xl">باقة تناسب حجم عملك</h2>
        <p className="mx-auto mt-3 max-w-xl text-slate-600">
          ابدأ مجاناً، وارتقِ عندما تحتاج إلى مراجعة أعمق وفرق أكبر.
        </p>
      </div>
      <div className="grid gap-6 lg:grid-cols-3">
        {PLANS.map((p) => (
          <div
            key={p.name}
            className={`card relative flex flex-col p-7 ${p.highlighted ? "border-2 border-brand-600 ring-4 ring-brand-50" : ""}`}
          >
            {p.highlighted && (
              <span className="badge absolute -top-3 right-6 bg-brand-600 text-white">الأكثر طلباً</span>
            )}
            <h3 className="text-lg font-bold">{p.name}</h3>
            <p className="mt-1 text-sm text-slate-500">{p.description}</p>
            <div className="my-6 flex items-baseline gap-2">
              <span className="text-4xl font-bold">{p.price}</span>
              <span className="text-sm text-slate-500">{p.period}</span>
            </div>
            <ul className="mb-8 flex-1 space-y-3 text-sm text-slate-700">
              {p.features.map((feat) => (
                <li key={feat} className="flex items-start gap-2">
                  <span className="mt-0.5 text-brand-600">✓</span>
                  <span>{feat}</span>
                </li>
              ))}
            </ul>
            <Link href={p.name === "مكاتب وشركات" ? "/signup" : "/app"} className={p.highlighted ? "btn-primary w-full" : "btn-secondary w-full"}>
              {p.cta}
            </Link>
          </div>
        ))}
      </div>
    </section>
  );
}

const FAQS = [
  {
    q: "هل تُرفع ملفاتي إلى جهات خارجية؟",
    a: "لا. تُعالج الملفات وتُخزّن على خادم التطبيق الذي تشغّله أنت، ولا تُرسل إلا الأجزاء المطلوبة لتحليل النموذج الذي تختاره.",
  },
  {
    q: "هل يدعم الملفات الممسوحة ضوئياً والجداول؟",
    a: "نعم. يتم استخراج الجداول المنظّمة، وتحويل الصفحات التي لا تحتوي طبقة نصية إلى صور لقراءتها عبر وضع الرؤية الحاسوبية عند تفعيل مفتاح النموذج.",
  },
  {
    q: "هل يعمل باللغة الإنجليزية أيضاً؟",
    a: "نعم، يقرأ المستندات العربية والإنجليزية ويرد بنفس لغة سؤالك، مع الحفاظ على الاقتباس الدقيق وأرقام الصفحات.",
  },
  {
    q: "هل أحتاج إلى مفتاح API لاستخدام المقارنة؟",
    a: "لا. المقارنة البنيوية والنصية للجداول والفروقات تعمل محلياً بدون مفتاح. المفتاح مطلوب فقط للملخص والمحادثة والتحليل الدلالي.",
  },
  {
    q: "ما صيغ التصدير المتاحة؟",
    a: "يمكنك تصدير الكيانات بصيغة JSON أو CSV، وتصدير تقارير التحليل والمقارنة بصيغة Markdown أو HTML جاهز للطباعة.",
  },
];

export function FaqSection() {
  return (
    <section id="faq" className="bg-white py-20">
      <div className="mx-auto max-w-3xl px-5">
        <div className="mb-10 text-center">
          <h2 className="text-3xl font-bold">أسئلة شائعة</h2>
          <p className="mt-2 text-slate-600">إجابات سريعة قبل أن تبدأ</p>
        </div>
        <div className="space-y-3">
          {FAQS.map((item) => (
            <details key={item.q} className="card group p-5">
              <summary className="cursor-pointer list-none font-bold text-ink marker:hidden">
                <span className="flex items-center justify-between gap-4">
                  {item.q}
                  <span className="text-brand-600 transition group-open:rotate-45">＋</span>
                </span>
              </summary>
              <p className="mt-3 text-sm leading-7 text-slate-600">{item.a}</p>
            </details>
          ))}
        </div>
      </div>
    </section>
  );
}
