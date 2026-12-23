"use client";

import Link from "next/link";
import { useState } from "react";
import { BrandMark } from "./Brand";

export function AuthForm({ mode }: { mode: "login" | "signup" }) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [notice, setNotice] = useState(false);
  const isLogin = mode === "login";

  return (
    <div className="grid min-h-screen lg:grid-cols-2">
      {/* Brand panel */}
      <div className="hidden flex-col justify-between bg-brand-900 p-12 text-white lg:flex">
        <BrandMark />
        <div>
          <h2 className="text-3xl font-bold leading-relaxed">
            مراجعة العقود والمستندات العربية، بوضوح وثقة.
          </h2>
          <p className="mt-4 max-w-md leading-8 text-brand-100">
            مقارنة جنباً إلى جنب، استشهاد برقم الصفحة، واستخراج للجداول والكيانات — كل ذلك في مساحة عمل واحدة.
          </p>
          <ul className="mt-8 space-y-3 text-sm text-brand-50">
            <li>✓ مقارنة دقيقة للتعديلات مرتفعة الأثر</li>
            <li>✓ روابط مباشرة إلى الصفحة الأصلية</li>
            <li>✓ تصدير تقارير Markdown وHTML</li>
          </ul>
        </div>
        <p className="text-xs text-brand-200">PDF Diff Copilot · المرحلة 1</p>
      </div>

      {/* Form panel */}
      <div className="flex flex-col items-center justify-center px-5 py-12">
        <div className="w-full max-w-md">
          <div className="mb-8 lg:hidden">
            <BrandMark />
          </div>
          <h1 className="text-2xl font-bold">{isLogin ? "تسجيل الدخول" : "إنشاء حساب جديد"}</h1>
          <p className="mt-2 text-sm text-slate-500">
            {isLogin ? "مرحباً بعودتك إلى مساحة العمل" : "ابدأ بمراجعة مستنداتك بخطوات بسيطة"}
          </p>

          <form
            className="card mt-8 space-y-4 p-6"
            onSubmit={(e) => {
              e.preventDefault();
              setNotice(true);
            }}
          >
            <div>
              <label htmlFor="email" className="mb-1.5 block text-sm font-medium">البريد الإلكتروني</label>
              <input
                id="email"
                type="email"
                required
                dir="ltr"
                autoComplete="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="name@company.com"
                className="field text-left"
              />
            </div>
            <div>
              <label htmlFor="password" className="mb-1.5 block text-sm font-medium">كلمة المرور</label>
              <input
                id="password"
                type="password"
                required
                minLength={6}
                autoComplete={isLogin ? "current-password" : "new-password"}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••••••"
                className="field"
              />
            </div>
            <button type="submit" className="btn-primary w-full">
              {isLogin ? "دخول" : "إنشاء الحساب"}
            </button>

            {notice && (
              <div className="rounded-xl border border-brand-200 bg-brand-50 p-3 text-sm leading-7 text-brand-900">
                <strong>المصادقة قريباً:</strong> سيُربط تسجيل الدخول بـ Supabase Auth في المرحلة 2.
                يمكنك الآن الدخول التجريبي إلى مساحة العمل دون حساب.
                <div className="mt-2">
                  <Link href="/app" className="font-bold text-brand-700 underline">
                    الدخول التجريبي إلى /app ←
                  </Link>
                </div>
              </div>
            )}
          </form>

          <div className="mt-5 rounded-xl border border-slate-200 bg-white p-4 text-center text-sm text-slate-600">
            {isLogin ? "ليس لديك حساب بعد؟" : "لديك حساب بالفعل؟"}{" "}
            <Link href={isLogin ? "/signup" : "/login"} className="font-bold text-brand-700 hover:underline">
              {isLogin ? "أنشئ حساباً" : "سجّل الدخول"}
            </Link>
          </div>
          <div className="mt-4 text-center">
            <Link href="/app" className="text-sm font-semibold text-brand-700 hover:underline">
              أو تخطَّ التسجيل وجرّب /app مباشرة ←
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}
