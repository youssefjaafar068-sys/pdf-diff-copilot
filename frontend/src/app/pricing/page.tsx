import Link from "next/link";
import {
  FaqSection,
  MarketingFooter,
  MarketingHeader,
  PricingCards,
} from "@/components/Marketing";

export default function PricingPage() {
  return (
    <div className="flex min-h-screen flex-col">
      <MarketingHeader />
      <main className="flex-1">
        <section className="bg-gradient-to-b from-brand-50/70 to-white py-16 text-center">
          <div className="mx-auto max-w-3xl px-5">
            <span className="badge bg-white text-brand-700">خطط مرنة</span>
            <h1 className="mt-4 text-4xl font-bold tracking-tight">التسعير</h1>
            <p className="mt-3 text-slate-600">
              اختر الباقة التي تناسب حجم مراجعاتك، وابدأ بالخطة المجانية دون التزام.
            </p>
            <Link href="/app" className="btn-secondary mt-6">
              جرّب مساحة العمل أولاً ←
            </Link>
          </div>
        </section>
        <PricingCards />
        <FaqSection />
      </main>
      <MarketingFooter />
    </div>
  );
}
