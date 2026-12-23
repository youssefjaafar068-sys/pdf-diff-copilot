# PDF Diff Copilot — Monorepo (المرحلة 1)

منصة تحليل ومقارنة ملفات PDF عربية (عقود، عروض أسعار، مناقصات، تقارير) تتكون من واجهتين: API مبني بـ FastAPI، وتطبيق ويب تجاري مبني بـ Next.js (App Router + TypeScript + Tailwind CSS) بواجهة عربية RTL كاملة.

## هيكل المشروع

```
pdf-diff-copilot/
├── backend/                 # FastAPI + SQLite + محرك PDF + عميل النموذج
│   ├── app/                 # main.py, config.py, db.py, pdf_engine.py, llm_client.py,
│   │                        # llm.py, comparator.py, reports.py, utils.py, static/
│   ├── scripts/             # generate_sample_pdfs.py
│   ├── tests/               # 31 اختبار pytest مع Mocking للنموذج
│   ├── data/                # SQLite + الملفات المرفوعة + صور الصفحات (تُنشأ تلقائياً)
│   ├── Dockerfile
│   ├── .dockerignore
│   ├── .env.example
│   ├── requirements.txt
│   └── pytest.ini
├── frontend/                # Next.js 15 + TypeScript + Tailwind CSS (جاهز لـ Vercel)
│   ├── src/app/             # /, /pricing, /login, /signup, /app, /app/compare
│   ├── src/components/      # Workspace, MarkdownView, ChatPanel, CompareView, ...
│   ├── src/lib/             # api.ts, types.ts, format.ts
│   ├── public/favicon.ico
│   ├── .env.example
│   ├── vercel.json
│   └── package.json
└── README.md
```

## التشغيل المحلي

### 1) الـ Backend (`http://127.0.0.1:8000`)

```powershell
cd E:\pdf-diff-copilot\backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
# أضف OPENAI_API_KEY في .env (اختياري للمقارنة المحلية، إلزامي للتحليل والمحادثة)
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

التوثيق التفاعلي: `http://127.0.0.1:8000/docs`

متغيرات مهمة في `backend/.env`:
- `LLM_PROVIDER=openai|google|anthropic`، `OPENAI_API_KEY`، `OPENAI_BASE_URL`، `MODEL_NAME`، `VISION_MODEL_NAME`، `VISION_BASE_URL`
- `ALLOWED_ORIGINS=http://localhost:3000,http://127.0.0.1:3000` (يُقرأ ديناميكياً في CORS؛ أضف رابط Vercel عند النشر)

### إدخال مفتاح API من الواجهة (OpenAI / Google Gemini / Anthropic Claude)
في الشريط العلوي لـ `/app` يوجد حقل سريع: اختر المزوّد ثم الصق المفتاح واضغط Enter (أو انتقل لحقل آخر) للحفظ؛ اضغط ✓ لمسحه.
يُحفظ المفتاح في متصفحك (`localStorage`) فقط ويُرسل في ترويسات `X-API-Key` و`X-LLM-Provider` و`X-LLM-Model` مع كل طلب إلى الـ Backend، ولا يُخزَّن في SQLite أو على الخادم. يدعم Google عبر نقطة OpenAI المتوافقة، وAnthropic عبر Messages API الأصلية (بما فيها البث الحي والصور).

اختبارات الـ backend:

```powershell
cd E:\pdf-diff-copilot\backend
python -m pytest
```

توليد ملفات PDF تجريبية: `python scripts/generate_sample_pdfs.py`

### 2) الـ Frontend (`http://127.0.0.1:3000`)

```powershell
cd E:\pdf-diff-copilot\frontend
npm install
Copy-Item .env.example .env.local   # BACKEND_URL=http://127.0.0.1:8000
npm run dev
```

> الواجهة ترسل طلباتها إلى `/api/*` على نفس الأصل، ويحوّلها `next.config.ts` إلى `BACKEND_URL` (الافتراضي `http://127.0.0.1:8000`)، لذا لا حاجة لـ CORS في التطوير. يمكن بدلاً من ذلك ضبط `NEXT_PUBLIC_API_URL` للاتصال بالـ Backend مباشرة من المتصفح.

افتح `http://127.0.0.1:3000`. تحقق الجودة:

```powershell
npm run typecheck
npm run lint
npm run build
```

> ملاحظة لبيئة هذا الجهاز: محرك `E:` سعة 32 ميجابايت بنظام FAT ولا يدعم Junctions، لذا لا تتسع له `node_modules`/`.next`. تم التحقق من `npm run build` على نسخة مطابقة من المصدر في مجلد على `C:`، وبنية `frontend/` على `E:` جاهزة للرفع مباشرة على Vercel (أو انسخها إلى أي مسار على `C:` للتطوير المحلي).
> يتطلب `next/font/google` اتصالاً بالإنترنت أثناء البناء لجلب خط `IBM Plex Sans Arabic`.

## الرفع على السحابة

### Frontend على Vercel
1. اربط المستودع واختر **Root Directory = `frontend`** (أو استورد مجلد `frontend/` مباشرة).
2. أضف متغير البيئة: `BACKEND_URL=https://<your-backend-url>` (يُمرَّر عبر Rewrite من Next.js إلى الـ API).
3. ارفع — يكشف `vercel.json` إعداد Next.js تلقائياً ويشغّل `npm run build`.

### Backend على Railway / Render / Fly.io
1. اضبط **Root Directory = `backend`** واستخدم `Dockerfile` المرفق (يقرأ `PORT` الذي توفره المنصة).
2. أضف متغيرات البيئة: `OPENAI_API_KEY`، `OPENAI_BASE_URL`، `MODEL_NAME`، و`ALLOWED_ORIGINS=https://<your-vercel-app>.vercel.app`.
3. لتخزين دائم على Render/Fly، اربط وحدة تخزين بـ `/app/data` (وإلا يُعاد إنشاء SQLite عند كل نشر).

### Backend على Vercel (للتجربة السريعة)
- يستخدم النظامان تلقائياً `DATA_DIR=/tmp/pdfdiff-data` و`SYNC_PROCESSING=1` عند وجود `VERCEL`، لأن حزمة الدالة للقراءة فقط وتُجمَّد بعد إرسال الرد.
- تنبيه: `/tmp` مؤقت — تُفقد المستندات عند بدء تشغيل بارد (Cold Start) جديد، لذا استخدم Railway/Render للإنتاج الفعلي.

## مزايا الواجهة

- `/` صفحة هبوط تجارية: هيرو لمراجعة العقود وعروض الأسعار والمناقصات، ميزات، 3 خطوات، 3 باقات، FAQ، وتذييل.
- `/pricing` صفحة تسعير مستقلة متناسقة مع الصفحة الرئيسية.
- `/login` و`/signup` واجهات جاهزة لربط Supabase Auth في المرحلة 2 مع دخول تجريبي إلى `/app` (لا يوجد auth وهمي).
- `/app` مساحة عمل مربوطة بالـ API: حالة الخادم والمفتاح وعدّاد التوكنات/التكلفة، رفع بالسحب والإفلات، حذف، الملخص، الكيانات مع تصدير JSON/CSV، محادثة بالبث الحي مع تحويل `[[رقم]]` إلى أزرار تفتح الصفحة، وعارض صفحات RTL مع نص عربي وجداول وOCR.
- `/app/compare` مقارنة جنباً إلى جنب مع تصنيف الأثر وفروقات الجداول وتصدير Markdown/HTML.
- تعقيم كامل: تُعرض نصوص Markdown كعقد React آمنة دون `dangerouslySetInnerHTML`، وتُفتح تقارير HTML عبر Blob URL، مع `dir="auto"` + `unicode-bidi: isolate` لأسماء ملفات `.pdf`.
