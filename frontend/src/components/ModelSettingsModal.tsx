"use client";

import { useEffect, useState } from "react";
import { clearModelSettings, getModelSettings, setModelSettings } from "@/lib/api";
import type { ModelSettings, ProviderId } from "@/lib/types";

const PROVIDERS: Array<{
  id: ProviderId;
  name: string;
  hint: string;
  keyPrefix: string;
  baseUrl: string;
  defaultModel: string;
  keyUrl: string;
}> = [
  {
    id: "openai",
    name: "OpenAI",
    hint: "GPT / نماذج OpenAI المتوافقة",
    keyPrefix: "sk-",
    baseUrl: "https://api.openai.com/v1",
    defaultModel: "gpt-4o-mini",
    keyUrl: "https://platform.openai.com/api-keys",
  },
  {
    id: "google",
    name: "Google Gemini",
    hint: "عبر نقطة OpenAI المتوافقة من Google",
    keyPrefix: "AIza",
    baseUrl: "https://generativelanguage.googleapis.com/v1beta/openai/",
    defaultModel: "gemini-2.5-flash",
    keyUrl: "https://aistudio.google.com/apikey",
  },
  {
    id: "anthropic",
    name: "Anthropic Claude",
    hint: "واجهة Messages الأصلية",
    keyPrefix: "sk-ant-",
    baseUrl: "https://api.anthropic.com/v1",
    defaultModel: "claude-3-5-haiku-latest",
    keyUrl: "https://console.anthropic.com/settings/keys",
  },
];

export function ModelSettingsModal({
  open,
  onClose,
  onSaved,
}: {
  open: boolean;
  onClose: () => void;
  onSaved: () => void;
}) {
  const [provider, setProvider] = useState<ProviderId>("openai");
  const [apiKey, setApiKey] = useState("");
  const [model, setModel] = useState("");
  const [baseUrl, setBaseUrl] = useState("");
  const [showKey, setShowKey] = useState(false);
  const [savedMsg, setSavedMsg] = useState(false);

  useEffect(() => {
    if (!open) return;
    const current = getModelSettings();
    if (current) {
      setProvider(current.provider);
      setApiKey(current.apiKey);
      setModel(current.model);
      setBaseUrl(current.baseUrl);
    } else {
      setApiKey("");
      setModel("");
      setBaseUrl("");
    }
    setShowKey(false);
    setSavedMsg(false);
  }, [open]);

  if (!open) return null;
  const preset = PROVIDERS.find((p) => p.id === provider)!;

  const pickProvider = (id: ProviderId) => {
    setProvider(id);
    const next = PROVIDERS.find((p) => p.id === id)!;
    if (!model || PROVIDERS.some((p) => p.defaultModel === model)) setModel(next.defaultModel);
    if (!baseUrl || PROVIDERS.some((p) => p.baseUrl === baseUrl)) setBaseUrl(next.baseUrl);
  };

  const save = () => {
    const settings: ModelSettings = {
      provider,
      apiKey: apiKey.trim(),
      model: model.trim() || preset.defaultModel,
      baseUrl: baseUrl.trim() || preset.baseUrl,
    };
    setModelSettings(settings);
    setSavedMsg(true);
    onSaved();
  };

  const remove = () => {
    clearModelSettings();
    setApiKey("");
    setSavedMsg(false);
    onSaved();
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4" role="dialog" aria-modal="true">
      <div className="max-h-[92vh] w-full max-w-xl overflow-y-auto rounded-2xl bg-white p-6 shadow-2xl">
        <div className="mb-5 flex items-start justify-between gap-4">
          <div>
            <h2 className="text-lg font-bold">⚙ إعدادات النموذج والمفتاح</h2>
            <p className="mt-1 text-xs text-slate-500">
              اختر مزوّداً وأدخل مفتاحه لاستخدام التحليل والمحادثة وOCR مباشرة من متصفحك.
            </p>
          </div>
          <button type="button" onClick={onClose} className="btn-ghost px-2 py-1 text-sm">✕</button>
        </div>

        {/* Provider cards */}
        <div className="mb-5 grid gap-2 sm:grid-cols-3">
          {PROVIDERS.map((p) => (
            <button
              key={p.id}
              type="button"
              onClick={() => pickProvider(p.id)}
              className={`rounded-xl border p-3 text-right transition ${
                provider === p.id
                  ? "border-brand-600 bg-brand-50/70 ring-2 ring-brand-100"
                  : "border-slate-200 hover:border-brand-300"
              }`}
            >
              <div className="text-sm font-bold">{p.name}</div>
              <div className="mt-1 text-[11px] leading-5 text-slate-500">{p.hint}</div>
            </button>
          ))}
        </div>

        <div className="space-y-4">
          <div>
            <label htmlFor="apiKeyInput" className="mb-1.5 block text-sm font-semibold">
              مفتاح API ({preset.name})
            </label>
            <div className="flex gap-2">
              <input
                id="apiKeyInput"
                type={showKey ? "text" : "password"}
                dir="ltr"
                autoComplete="off"
                value={apiKey}
                onChange={(e) => { setApiKey(e.target.value); setSavedMsg(false); }}
                placeholder={`${preset.keyPrefix}...`}
                className="field flex-1 text-left"
              />
              <button type="button" onClick={() => setShowKey((v) => !v)} className="btn-secondary px-3 text-xs">
                {showKey ? "إخفاء" : "إظهار"}
              </button>
            </div>
            <p className="mt-1 text-[11px] text-slate-400">
              يمكن الحصول على المفتاح من{" "}
              <a href={preset.keyUrl} target="_blank" rel="noreferrer" className="text-brand-700 underline">
                لوحة {preset.name}
              </a>
            </p>
          </div>

          <div>
            <label htmlFor="modelInput" className="mb-1.5 block text-sm font-semibold">اسم النموذج (اختياري)</label>
            <input
              id="modelInput"
              dir="ltr"
              value={model}
              onChange={(e) => setModel(e.target.value)}
              placeholder={preset.defaultModel}
              className="field text-left"
            />
          </div>

          <div>
            <label htmlFor="baseUrlInput" className="mb-1.5 block text-sm font-semibold">Base URL (اختياري للـ proxy/OpenRouter)</label>
            <input
              id="baseUrlInput"
              dir="ltr"
              value={baseUrl}
              onChange={(e) => setBaseUrl(e.target.value)}
              placeholder={preset.baseUrl}
              className="field text-left"
            />
          </div>

          <div className="rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs leading-6 text-slate-600">
            🔒 يُحفظ المفتاح في <strong>متصفحك فقط</strong> (localStorage) ويُرسل ضمن ترويسة كل طلب إلى خادم الـ Backend عبر HTTPS؛ لا يُخزَّن في قاعدة البيانات ولا في ملفات المشروع.
            بديل ذلك إعداد <code className="rounded bg-white px-1">OPENAI_API_KEY</code> على الخادم.
          </div>

          {savedMsg && (
            <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-sm text-brand-700">
              ✓ تم حفظ الإعدادات. يمكنك الآن تشغيل التحليل والمحادثة.
            </div>
          )}

          <div className="flex flex-wrap items-center gap-2 pt-1">
            <button type="button" disabled={!apiKey.trim()} onClick={save} className="btn-primary">
              حفظ المفتاح
            </button>
            <button type="button" onClick={remove} className="btn-secondary text-xs">
              مسح المفتاح المحفوظ
            </button>
            <span className="flex-1" />
            <button type="button" onClick={onClose} className="btn-ghost text-xs">إغلاق</button>
          </div>
        </div>
      </div>
    </div>
  );
}
