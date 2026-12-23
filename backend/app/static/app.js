'use strict';

/* =========================================================================
 * PDF Diff Copilot — frontend (vanilla JS, no build step)
 * ========================================================================= */

const state = {
  docs: [],
  view: 'home',            // home | single | compare
  currentDocId: null,
  currentDoc: null,
  currentTab: 'summary',
  sessionId: null,
  analysis: null,          // { summary, entities } cache
  compareA: null,
  compareB: null,
  comparison: null,
  viewer: { docId: null, page: 1, total: 0 },
};

const $ = (sel) => document.querySelector(sel);
const mainView = $('#mainView');

/* ------------------------------------------------------------------ utils */
function escapeHtml(s) {
  return String(s == null ? '' : s)
    .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
}

function toast(message, ms = 3200) {
  const t = $('#toast');
  t.textContent = message;
  t.classList.remove('hidden');
  clearTimeout(t._timer);
  t._timer = setTimeout(() => t.classList.add('hidden'), ms);
}

async function api(path, opts = {}) {
  const res = await fetch(path, opts);
  const ct = res.headers.get('content-type') || '';
  const data = ct.includes('application/json') ? await res.json() : await res.text();
  if (!res.ok) {
    const msg = data && data.detail
      ? (typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail))
      : (typeof data === 'string' ? data : 'خطأ غير متوقع');
    throw new Error(msg);
  }
  return data;
}

function fmtCost(usd) {
  return '$' + Number(usd || 0).toFixed(4);
}
function fmtTokens(n) {
  const v = Number(n || 0);
  return v >= 1000 ? (v / 1000).toFixed(1) + 'k' : String(v);
}

/* ------------------------------------------------------------ markdown */
const CITE_RE = /\[\[\s*(\d+)\s*\]\]|(?:صفحة|ص|page|p\.?)\s*[:#]?\s*(\d+)/gi;
function inline(s) {
  s = s.replace(CITE_RE, (m, a, b) => {
    const n = a || b;
    return `<span class="page-chip" data-page="${n}" title="فتح الصفحة ${n}">صفحة ${n}</span>`;
  });
  s = s.replace(/«([^»]+)»/g, '<span class="quote-inline">«$1»</span>');
  s = s.replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>');
  s = s.replace(/`([^`]+)`/g, '<code>$1</code>');
  s = s.replace(/\*([^*\n]+)\*/g, '<em>$1</em>');
  return s;
}

function renderMarkdown(md) {
  const lines = escapeHtml(md || '').split('\n');
  let html = '';
  let list = null;
  let para = [];
  let table = [];

  const flushPara = () => { if (para.length) { html += '<p>' + para.join(' ') + '</p>'; para = []; } };
  const closeList = () => { if (list) { html += '</' + list + '>'; list = null; } };
  const flushTable = () => {
    if (table.length) {
      html += '<table><thead>' + table[0] + '</thead><tbody>' + table.slice(1).join('') + '</tbody></table>';
      table = [];
    }
  };

  for (const line of lines) {
    const t = line.trim();
    if (!t) { flushPara(); closeList(); flushTable(); continue; }

    if (t.startsWith('|')) {
      flushPara(); closeList();
      const cells = t.replace(/^\||\|$/g, '').split('|').map(c => c.trim());
      if (cells.every(c => /^:?-{2,}:?$/.test(c))) continue;
      const isHead = table.length === 0;
      table.push('<tr>' + cells.map(c => `<${isHead ? 'th' : 'td'}>${inline(c)}</${isHead ? 'th' : 'td'}>`).join('') + '</tr>');
      continue;
    }
    flushTable();

    if (/^#{1,4}\s/.test(t)) {
      flushPara(); closeList();
      const lvl = t.match(/^#+/)[0].length;
      html += `<h${lvl + 1}>${inline(t.replace(/^#+\s*/, ''))}</h${lvl + 1}>`;
      continue;
    }
    if (/^(\d+[.)]|[-*+])\s/.test(t)) {
      flushPara();
      const kind = /^\d/.test(t) ? 'ol' : 'ul';
      if (list !== kind) { closeList(); list = kind; html += `<${kind}>`; }
      html += `<li>${inline(t.replace(/^(\d+[.)]|[-*+])\s/, ''))}</li>`;
      continue;
    }
    if (t.startsWith('>')) {
      flushPara(); closeList();
      html += `<blockquote>${inline(t.replace(/^>\s?/, ''))}</blockquote>`;
      continue;
    }
    para.push(inline(line));
  }
  flushPara(); closeList(); flushTable();
  return html;
}

/* ------------------------------------------------------------- health/cost */
async function refreshHealth() {
  try {
    const h = await api('/api/health');
    const pill = $('#healthPill');
    pill.classList.toggle('ok', h.llm_available);
    pill.classList.toggle('bad', !h.llm_available);
    $('#healthText').textContent = h.llm_available
      ? `النموذج: ${h.model}`
      : 'لا يوجد مفتاح API';
    pill.title = h.llm_available ? `متصل عبر ${h.base_url}` : 'أضِف OPENAI_API_KEY في .env';
  } catch (e) {
    $('#healthText').textContent = 'الخادم غير متاح';
  }
}

async function refreshCost() {
  try {
    const c = await api('/api/cost/summary');
    $('#costText').textContent =
      `${fmtTokens(c.prompt_tokens + c.completion_tokens)} توكن · ${fmtCost(c.cost_usd)}`;
  } catch (e) { /* ignore */ }
}

/* -------------------------------------------------------------- documents */
async function refreshDocs() {
  state.docs = await api('/api/documents');
  renderDocList();
}

function renderDocList() {
  const list = $('#docList');
  if (!state.docs.length) {
    list.innerHTML = '<p class="muted">لا توجد مستندات بعد.</p>';
    return;
  }
  list.innerHTML = state.docs.map((d) => {
    const badge = d.status === 'ready'
      ? '<span class="badge ready">جاهز</span>'
      : d.status === 'error'
        ? '<span class="badge error">خطأ</span>'
        : `<span class="badge processing"><span class="spinner"></span> ${Math.round((d.processed_pages / Math.max(1, d.page_count)) * 100)}%</span>`;
    return `<div class="doc-item ${d.id === state.currentDocId ? 'active' : ''}" data-id="${d.id}">
      <div class="row">
        <span class="name grow" title="${escapeHtml(d.filename)}">${escapeHtml(d.filename)}</span>
        <button class="btn btn-sm btn-ghost" data-del="${d.id}" title="حذف">🗑</button>
      </div>
      <div class="meta">
        <span>${d.page_count || '…'} صفحة</span>
        <span>·</span>
        <span>${d.word_count ? d.word_count + ' كلمة' : ''}</span>
        <span>${d.has_text ? '' : '· ممسوح ضوئياً'}</span>
      </div>
      <div class="row">${badge}</div>
    </div>`;
  }).join('');
}

/* --------------------------------------------------------------- upload */
function updateUploadBar(loaded, total) {
  const pct = total ? Math.round((loaded / total) * 100) : 0;
  $('#uploadBar').style.width = pct + '%';
  $('#uploadLabel').textContent = pct + '%';
}

function uploadFiles(files) {
  const queue = Array.from(files).filter(f => /\.pdf$/i.test(f.name) || f.type === 'application/pdf');
  if (!queue.length) { toast('يُسمح بملفات PDF فقط.'); return; }
  $('#uploadOverlay').classList.remove('hidden');
  const listEl = $('#uploadQueue');
  listEl.innerHTML = '';
  const results = [];

  (async () => {
    for (const file of queue) {
      const li = document.createElement('li');
      li.innerHTML = `<span>${escapeHtml(file.name)}</span><span>…</span>`;
      listEl.appendChild(li);
      try {
        const data = await new Promise((resolve, reject) => {
          const xhr = new XMLHttpRequest();
          xhr.open('POST', '/api/documents/upload');
          xhr.upload.onprogress = (e) => { if (e.lengthComputable) updateUploadBar(e.loaded, e.total); };
          xhr.onload = () => {
            let d; try { d = JSON.parse(xhr.responseText); } catch { d = {}; }
            if (xhr.status >= 200 && xhr.status < 300) resolve(d);
            else reject(new Error((d && d.detail) || 'فشل الرفع'));
          };
          xhr.onerror = () => reject(new Error('تعذر الاتصال بالخادم'));
          const fd = new FormData();
          fd.append('file', file);
          xhr.send(fd);
        });
        results.push(data);
        li.querySelector('span:last-child').textContent = data.duplicate ? 'مكرّر' : 'تم';
        li.querySelector('span:last-child').style.color = data.duplicate ? 'var(--warn)' : 'var(--ok)';
        if (data.duplicate) toast(data.message || 'الملف مرفوع مسبقاً.');
      } catch (err) {
        li.querySelector('span:last-child').textContent = 'فشل';
        li.querySelector('span:last-child').style.color = 'var(--danger)';
        toast(err.message);
      }
    }
    $('#uploadOverlay').classList.add('hidden');
    updateUploadBar(0, 0);
    await refreshDocs();
    for (const r of results) {
      if (r && !r.duplicate && r.document) await waitForReady(r.document.id);
    }
    await refreshDocs();
    await refreshCost();
    // auto-open the last uploaded document
    const last = results.find(r => r && !r.duplicate && r.document);
    if (last && state.view === 'home') openDocument(last.document.id);
  })();
}

async function waitForReady(docId) {
  for (let i = 0; i < 120; i++) {
    const docs = await api('/api/documents');
    const d = docs.find(x => x.id === docId);
    if (!d) return;
    if (d.status === 'ready') { renderDocList(); return; }
    if (d.status === 'error') { toast('خطأ في المعالجة: ' + (d.error || '')); renderDocList(); return; }
    renderDocList();
    await new Promise(r => setTimeout(r, 600));
  }
}

/* --------------------------------------------------------------- viewer */
function openViewer(docId, page) {
  const doc = state.docs.find(d => d.id === docId);
  state.viewer = { docId, page, total: doc ? doc.page_count : 1 };
  $('#viewerModal').classList.remove('hidden');
  updateViewer();
}
function updateViewer() {
  const v = state.viewer;
  $('#viewerLabel').textContent = `صفحة ${v.page} من ${v.total}`;
  $('#viewerImg').src = `/api/documents/${v.docId}/page/${v.page}/image?dpi=150&t=${Date.now()}`;
  $('#viewerPrev').disabled = v.page <= 1;
  $('#viewerNext').disabled = v.page >= v.total;
  $('#viewerOcr').dataset.page = v.page;
}
function closeViewer() {
  $('#viewerModal').classList.add('hidden');
}

/* ---------------------------------------------------------- single view */
async function openDocument(docId) {
  state.currentDocId = docId;
  state.view = 'single';
  state.currentTab = 'summary';
  state.analysis = null;
  state.sessionId = null;
  state.currentDoc = await api(`/api/documents/${docId}`);
  renderDocList();
  render();
  // create a chat session lazily
  try {
    const s = await api('/api/sessions', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ document_id: docId, mode: 'single', title: state.currentDoc.filename }),
    });
    state.sessionId = s.session_id;
  } catch (e) { /* session is created again on demand */ }
}

function render() {
  if (state.view === 'home') renderHome();
  else if (state.view === 'single') renderSingle();
  else if (state.view === 'compare') renderCompare();
}

function renderHome() {
  mainView.innerHTML = `
    <div class="dropzone" id="dropzone">
      <div class="big">📄</div>
      <h2>أسقط ملفات PDF هنا أو انقر للاختيار</h2>
      <p>عقود، فواتير، مذكرات، تقارير — معالجة محلية بالكامل. بحد أقصى 50 ميجابايت.</p>
    </div>
    <div style="margin-top:20px" class="card pad">
      <h3 class="section-title">كيف تبدأ؟</h3>
      <ul class="markdown">
        <li><strong>تحليل مستند واحد:</strong> ارفع ملفاً ثم اطّلع على الملخص التنفيذي والكيانات واطرح أسئلة عليه.</li>
        <li><strong>مقارنة نسختين:</strong> ارفع النسخة القديمة والجديدة واضغط «مقارنة مستندين».</li>
        <li><strong>الخصوصية:</strong> كل شيء يُخزَّن على جهازك، والمفاتيح تُقرأ من ملف <code>.env</code>.</li>
      </ul>
    </div>`;
  const dz = $('#dropzone');
  dz.addEventListener('click', () => $('#fileInput').click());
  dz.addEventListener('dragover', (e) => { e.preventDefault(); dz.classList.add('drag'); });
  dz.addEventListener('dragleave', () => dz.classList.remove('drag'));
  dz.addEventListener('drop', (e) => { e.preventDefault(); dz.classList.remove('drag'); uploadFiles(e.dataTransfer.files); });
}

function renderSingle() {
  const d = state.currentDoc;
  const scanned = !d.has_text;
  const banner = scanned
    ? `<div class="card pad" style="margin-bottom:16px;border-color:var(--warn)">
         <strong>⚠ هذا المستند يبدو ممسوحاً ضوئياً (بدون طبقة نصية).</strong>
         <p class="muted" style="margin:4px 0 10px">فعّل «تحليل الصفحات كصور» لاستخراج النص عبر الرؤية الحاسوبية.</p>
         <button class="btn" id="btnOcrAll">🖼 تحليل الصفحات كصور (OCR)</button>
       </div>` : '';

  mainView.innerHTML = `
    <div class="toolbar">
      <h1 style="margin:0;font-size:1.2rem" title="${escapeHtml(d.filename)}">${escapeHtml(d.filename)}</h1>
      <span class="badge ${d.status}">${d.status === 'ready' ? 'جاهز' : d.status}</span>
      <span class="muted">${d.page_count} صفحة · ${d.word_count} كلمة</span>
      <span class="grow"></span>
      <button class="btn" id="btnCompare">⇄ مقارنة</button>
      <button class="btn" id="btnExport">⤓ تصدير التقرير</button>
    </div>
    ${banner}
    <div class="tabs">
      <button class="tab ${state.currentTab === 'summary' ? 'active' : ''}" data-tab="summary">الملخص التنفيذي</button>
      <button class="tab ${state.currentTab === 'entities' ? 'active' : ''}" data-tab="entities">الكيانات</button>
      <button class="tab ${state.currentTab === 'chat' ? 'active' : ''}" data-tab="chat">المحادثة</button>
      <button class="tab ${state.currentTab === 'pages' ? 'active' : ''}" data-tab="pages">الصفحات</button>
    </div>
    <div id="tabContent"></div>`;

  document.querySelectorAll('.tab').forEach(t => t.addEventListener('click', () => {
    state.currentTab = t.dataset.tab;
    renderSingle();
  }));
  $('#btnCompare').addEventListener('click', () => startCompare(d.id));
  $('#btnExport').addEventListener('click', () => exportSingle());
  const btnOcrAll = $('#btnOcrAll');
  if (btnOcrAll) btnOcrAll.addEventListener('click', () => runOcrAll());

  renderTabContent();
}

function renderTabContent() {
  const c = $('#tabContent');
  const d = state.currentDoc;
  if (state.currentTab === 'summary') {
    c.innerHTML = state.analysis
      ? `<div class="markdown">${renderMarkdown(state.analysis.summary)}</div>`
      : `<div class="empty-state">
           <div class="big">🧠</div>
           <p>شغّل التحليل لإنشاء ملخص تنفيذي واستخراج الكيانات.</p>
           <button class="btn btn-primary" id="btnAnalyze">تشغيل التحليل</button>
         </div>`;
    const b = $('#btnAnalyze');
    if (b) b.addEventListener('click', runAnalyze);
    if (state.analysis) attachPageChips(c);
  } else if (state.currentTab === 'entities') {
    if (state.analysis) {
      c.innerHTML = renderEntities(state.analysis.entities);
      $('#btnExportJson').addEventListener('click', () => exportEntities('json'));
      $('#btnExportCsv').addEventListener('click', () => exportEntities('csv'));
    } else {
      c.innerHTML = `<div class="empty-state"><div class="big">🏷</div>
        <p>استخرج الكيانات أولاً عبر «تشغيل التحليل».</p>
        <button class="btn btn-primary" id="btnAnalyze2">تشغيل التحليل</button></div>`;
      $('#btnAnalyze2').addEventListener('click', runAnalyze);
    }
  } else if (state.currentTab === 'chat') {
    renderChat(c);
  } else if (state.currentTab === 'pages') {
    c.innerHTML = `<div class="entities-grid" id="pageGrid">${
      Array.from({ length: d.page_count }, (_, i) => i + 1).map(p =>
        `<div class="card" style="cursor:pointer" data-page="${p}">
           <img src="/api/documents/${d.id}/page/${p}/image?dpi=72" loading="lazy" style="width:100%;display:block" alt="صفحة ${p}">
           <div style="padding:6px 10px;font-size:.8rem;color:var(--muted)">صفحة ${p}</div>
         </div>`).join('')
    }</div>`;
    c.querySelectorAll('[data-page]').forEach(el => el.addEventListener('click', () => openViewer(d.id, +el.dataset.page)));
  }
}

function renderEntities(entities) {
  const groups = [
    ['names', 'الأسماء / الأشخاص'],
    ['organizations', 'الجهات / المنظمات'],
    ['amounts', 'المبالغ'],
    ['dates', 'التواريخ'],
    ['clauses', 'أرقام البنود'],
  ];
  const body = groups.map(([key, label]) => {
    let vals = entities[key] || [];
    if (typeof vals === 'string') vals = [vals];
    if (!vals.length) return '';
    return `<div class="entity-group"><h4>${label}</h4><ul>${vals.map(v => `<li>${escapeHtml(v)}</li>`).join('')}</ul></div>`;
  }).join('');
  return `<div class="toolbar">
      <button class="btn" id="btnExportJson">⤓ JSON</button>
      <button class="btn" id="btnExportCsv">⤓ CSV</button>
    </div><div class="entities-grid">${body || '<p class="muted">لا توجد كيانات مستخرجة.</p>'}</div>`;
}

/* ------------------------------------------------------------- analysis */
async function runAnalyze() {
  const btn = $('#btnAnalyze') || $('#btnAnalyze2');
  if (btn) { btn.disabled = true; btn.textContent = 'جارٍ التحليل…'; }
  try {
    const res = await api(`/api/documents/${state.currentDocId}/analyze`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({}),
    });
    state.analysis = { summary: res.summary, entities: res.entities };
    if (res.truncated) toast('المستند كبير — تم توليد فهرس صفحات بدلاً من النص الكامل.');
    renderSingle();
    refreshCost();
  } catch (e) {
    toast(e.message, 4500);
    if (btn) { btn.disabled = false; btn.textContent = 'تشغيل التحليل'; }
  }
}

async function runOcrAll() {
  const btn = $('#btnOcrAll');
  btn.disabled = true; btn.textContent = 'جارٍ تحليل الصفحات…';
  try {
    const res = await api(`/api/documents/${state.currentDocId}/ocr`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({}),
    });
    toast(`تم استخراج النص من ${res.pages.length} صفحة.`);
    state.currentDoc = await api(`/api/documents/${state.currentDocId}`);
    renderSingle();
    refreshCost();
  } catch (e) {
    toast(e.message, 4500);
    btn.disabled = false; btn.textContent = 'تحليل الصفحات كصور (OCR)';
  }
}

function attachPageChips(container) {
  container.querySelectorAll('.page-chip').forEach(chip => {
    chip.addEventListener('click', () => openViewer(state.currentDocId, +chip.dataset.page));
  });
}

/* ----------------------------------------------------------------- chat */
async function renderChat(container) {
  container.innerHTML = `
    <div class="chat">
      <div class="chat-log" id="chatLog"></div>
      <div class="chat-input">
        <label style="display:flex;align-items:center;gap:5px;font-size:.8rem;color:var(--muted)">
          <input type="checkbox" id="chatVision"> رؤية الصفحات الممسوحة
        </label>
        <textarea id="chatInput" placeholder="اسأل عن المستند… (Enter للإرسال، Shift+Enter لسطر جديد)"></textarea>
        <button class="btn btn-primary" id="btnSend">إرسال</button>
      </div>
    </div>`;

  const log = $('#chatLog');
  const input = $('#chatInput');
  const sendBtn = $('#btnSend');

  // load history
  if (state.sessionId) {
    try {
      const s = await api(`/api/sessions/${state.sessionId}`);
      s.messages.forEach(m => appendMessage(log, m));
    } catch (e) { /* ignore */ }
  }

  async function send() {
    const content = input.value.trim();
    if (!content) return;
    input.value = '';
    sendBtn.disabled = true;

    if (!state.sessionId) {
      const s = await api('/api/sessions', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ document_id: state.currentDocId, mode: 'single', title: state.currentDoc.filename }),
      });
      state.sessionId = s.session_id;
    }

    appendMessage(log, { role: 'user', content });
    const pending = appendMessage(log, { role: 'assistant', content: '' }, true);

    try {
      const vision = $('#chatVision').checked;
      const res = await fetch(`/api/sessions/${state.sessionId}/messages?stream=true`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ content, vision }),
      });
      if (!res.ok) {
        let d = {}; try { d = await res.json(); } catch {}
        throw new Error((d && d.detail) || 'خطأ في الطلب');
      }
      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let buf = '';
      let full = '';
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buf += decoder.decode(value, { stream: true });
        const parts = buf.split('\n\n');
        buf = parts.pop();
        for (const p of parts) {
          const line = p.trim();
          if (!line.startsWith('data:')) continue;
          let ev; try { ev = JSON.parse(line.slice(5).trim()); } catch { continue; }
          if (ev.type === 'delta') {
            full += ev.text;
            pending.querySelector('.content').innerHTML = renderMarkdown(full);
            attachPageChips(pending);
            log.scrollTop = log.scrollHeight;
          } else if (ev.type === 'done') {
            pending.querySelector('.meta').textContent =
              `الإجابة · ${fmtTokens(ev.usage.cached_tokens)} كاش · ${fmtCost(ev.cost_usd)}`;
            refreshCost();
          } else if (ev.type === 'error') {
            pending.querySelector('.content').innerHTML = `<span style="color:var(--danger)">${escapeHtml(ev.message)}</span>`;
          }
        }
      }
    } catch (e) {
      pending.querySelector('.content').innerHTML = `<span style="color:var(--danger)">${escapeHtml(e.message)}</span>`;
    } finally {
      sendBtn.disabled = false;
      input.focus();
    }
  }

  sendBtn.addEventListener('click', send);
  input.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); send(); }
  });

  log.addEventListener('click', (e) => {
    const chip = e.target.closest('.page-chip');
    if (chip) openViewer(state.currentDocId, +chip.dataset.page);
  });
  log.scrollTop = log.scrollHeight;
}

function appendMessage(log, m, pending = false) {
  const div = document.createElement('div');
  div.className = 'msg ' + m.role;
  const cite = (m.citations && m.citations.length) ? ` · صفحات: ${m.citations.join('، ')}` : '';
  div.innerHTML = `<div class="meta">${m.role === 'user' ? 'أنت' : (pending ? '<span class="spinner"></span> يكتب…' : 'الإجابة' + cite)}</div>
    <div class="content">${m.role === 'user' ? escapeHtml(m.content) : renderMarkdown(m.content)}</div>`;
  log.appendChild(div);
  if (m.role === 'assistant') attachPageChips(div);
  log.scrollTop = log.scrollHeight;
  return div;
}

/* -------------------------------------------------------------- compare */
function startCompare(docId) {
  state.compareA = docId;
  state.compareB = null;
  state.comparison = null;
  state.view = 'compare';
  render();
}

function renderCompare() {
  const options = state.docs.map(d =>
    `<option value="${d.id}" ${d.id === state.compareA ? 'selected' : ''}>${escapeHtml(d.filename)}</option>`).join('');
  const optionsB = state.docs.filter(d => d.id !== state.compareA).map(d =>
    `<option value="${d.id}" ${d.id === state.compareB ? 'selected' : ''}>${escapeHtml(d.filename)}</option>`).join('');

  mainView.innerHTML = `
    <h1 style="margin:0 0 16px;font-size:1.2rem">مقارنة مستندين</h1>
    <div class="card pad" style="margin-bottom:16px">
      <div class="row">
        <label>المستند الأصلي (القديم)</label>
        <select id="cmpA" class="grow" style="padding:8px">${options}</select>
      </div>
      <div class="row" style="margin-top:10px">
        <label>المستند المراجَع (الجديد)</label>
        <select id="cmpB" class="grow" style="padding:8px"><option value="">— اختر —</option>${optionsB}</select>
      </div>
      <div class="row" style="margin-top:14px">
        <button class="btn btn-primary" id="btnRunCompare">⇄ تشغيل المقارنة</button>
        <button class="btn" id="btnExportCompare" disabled>⤓ تصدير تقرير المقارنة</button>
      </div>
    </div>
    <div id="compareResult"></div>`;

  $('#cmpA').addEventListener('change', (e) => { state.compareA = e.target.value; state.compareB = null; state.comparison = null; renderCompare(); });
  $('#cmpB').addEventListener('change', (e) => { state.compareB = e.target.value; });
  $('#btnRunCompare').addEventListener('click', runCompare);
  $('#btnExportCompare').addEventListener('click', exportCompare);

  if (state.comparison) renderCompareResult($('#compareResult'));
}

async function runCompare() {
  const a = $('#cmpA').value;
  const b = $('#cmpB').value;
  if (!a || !b) { toast('اختر مستندين للمقارنة.'); return; }
  const btn = $('#btnRunCompare');
  btn.disabled = true; btn.textContent = 'جارٍ المقارنة…';
  try {
    const res = await api('/api/compare', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ document_id_a: a, document_id_b: b }),
    });
    state.compareA = a; state.compareB = b;
    state.comparison = res;
    renderCompareResult($('#compareResult'));
    $('#btnExportCompare').disabled = false;
    refreshCost();
  } catch (e) {
    toast(e.message, 4500);
  } finally {
    btn.disabled = false; btn.textContent = 'تشغيل المقارنة';
  }
}

function renderCompareResult(container) {
  const res = state.comparison;
  const s = res.comparison.summary;
  const diffs = res.comparison.diffs || [];
  const typeLabel = { added: 'إضافة', removed: 'حذف', modified: 'تعديل' };
  const impactLabel = { high: 'مرتفع', medium: 'متوسط', low: 'منخفض' };

  const semantic = res.semantic_summary
    ? `<div class="card pad" style="margin-bottom:14px"><h3 class="section-title">تحليل الأثر الدلالي</h3>
       <div class="markdown">${renderMarkdown(res.semantic_summary)}</div></div>`
    : '';

  const summary = `<div class="card pad" style="margin-bottom:14px">
    <h3 class="section-title">ملخص المقارنة</h3>
    <div class="row">
      <span class="badge high">مرتفع: ${s.impact_high}</span>
      <span class="badge medium">متوسط: ${s.impact_medium}</span>
      <span class="badge low">منخفض: ${s.impact_low}</span>
      <span class="muted">إجمالي التعديلات: ${s.changes_total}</span>
      <span class="muted">أقسام: +${s.sections_added} −${s.sections_removed} ~${s.sections_modified}</span>
    </div></div>`;

  const diffHtml = diffs.length ? diffs.map((d, i) => `
    <div class="diff-item">
      <div class="diff-head">
        <strong>${i + 1}.</strong>
        <span class="badge ${d.impact}">${impactLabel[d.impact] || d.impact}</span>
        <span class="muted">${typeLabel[d.type] || d.type}</span>
        ${d.section ? `<span class="muted">· ${escapeHtml(d.section)}</span>` : ''}
      </div>
      <div class="side-by-side">
        ${d.old_text ? `<div class="cell old"><span class="label">قبل</span>${escapeHtml(d.old_text)}</div>` : '<div></div>'}
        ${d.new_text ? `<div class="cell new"><span class="label">بعد</span>${escapeHtml(d.new_text)}</div>` : '<div></div>'}
      </div>
      <div class="reason">💡 ${escapeHtml(d.reason || '')}</div>
    </div>`).join('') : '<div class="empty-state">لا توجد فروقات بين المستندين.</div>';

  container.innerHTML = semantic + summary + `<h3 class="section-title">تفاصيل الفروقات</h3>` + diffHtml;
}

/* -------------------------------------------------------------- exports */
function downloadBlob(content, filename, type) {
  const blob = new Blob([content], { type });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url; a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

async function exportSingle() {
  const fmt = prompt('صيغة التصدير؟ اكتب markdown أو html', 'markdown');
  if (!fmt || !['markdown', 'html'].includes(fmt.toLowerCase())) return;
  try {
    const res = await api('/api/reports/export', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ kind: 'single', document_id: state.currentDocId, session_id: state.sessionId, format: fmt.toLowerCase() }),
    });
    deliverReport(res);
  } catch (e) { toast(e.message); }
}

async function exportCompare() {
  const fmt = prompt('صيغة التصدير؟ اكتب markdown أو html', 'markdown');
  if (!fmt || !['markdown', 'html'].includes(fmt.toLowerCase())) return;
  try {
    const res = await api('/api/reports/export', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        kind: 'compare', document_id: state.compareA, document_id_b: state.compareB,
        comparison: state.comparison ? state.comparison.comparison : null, format: fmt.toLowerCase(),
      }),
    });
    deliverReport(res);
  } catch (e) { toast(e.message); }
}

function deliverReport(res) {
  if (res.format === 'html') {
    // print-ready view
    const w = window.open('', '_blank');
    w.document.write(res.content);
    w.document.close();
    setTimeout(() => w.print(), 400);
  } else {
    downloadBlob(res.content, res.filename, 'text/markdown;charset=utf-8');
    toast('تم تنزيل التقرير.');
  }
}

function exportEntities(format) {
  const e = state.analysis.entities;
  if (format === 'json') {
    downloadBlob(JSON.stringify(e, null, 2), 'entities.json', 'application/json');
  } else {
    const rows = [['type', 'value']];
    for (const key of ['names', 'organizations', 'amounts', 'dates', 'clauses']) {
      let vals = e[key] || [];
      if (typeof vals === 'string') vals = [vals];
      vals.forEach(v => rows.push([key, String(v)]));
    }
    const csv = rows.map(r => r.map(c => `"${String(c).replace(/"/g, '""')}"`).join(',')).join('\n');
    downloadBlob(csv, 'entities.csv', 'text/csv;charset=utf-8');
  }
}

/* -------------------------------------------------------------- wiring */
function bindGlobalEvents() {
  $('#btnUpload').addEventListener('click', () => $('#fileInput').click());
  $('#fileInput').addEventListener('change', (e) => { uploadFiles(e.target.files); e.target.value = ''; });
  $('#btnCompareMode').addEventListener('click', () => { state.view = 'compare'; render(); });

  // document list delegation
  $('#docList').addEventListener('click', (e) => {
    const del = e.target.closest('[data-del]');
    if (del) {
      e.stopPropagation();
      const id = del.dataset.del;
      if (!confirm('حذف هذا المستند نهائياً؟')) return;
      api(`/api/documents/${id}`, { method: 'DELETE' })
        .then(() => refreshDocs())
        .catch(err => toast(err.message));
      return;
    }
    const item = e.target.closest('.doc-item');
    if (item) openDocument(item.dataset.id);
  });

  // viewer controls
  $('#viewerPrev').addEventListener('click', () => { if (state.viewer.page > 1) { state.viewer.page--; updateViewer(); } });
  $('#viewerNext').addEventListener('click', () => { if (state.viewer.page < state.viewer.total) { state.viewer.page++; updateViewer(); } });
  $('#viewerOcr').addEventListener('click', async () => {
    const page = state.viewer.page;
    const btn = $('#viewerOcr');
    btn.disabled = true; btn.textContent = 'جارٍ التحليل…';
    try {
      const res = await api(`/api/documents/${state.viewer.docId}/ocr`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ page_range: [page] }),
      });
      toast('تم استخراج النص من الصفحة ' + page);
      btn.textContent = 'تم ✓';
      setTimeout(() => { btn.disabled = false; btn.textContent = 'تحليل كصورة'; }, 1500);
      refreshCost();
    } catch (e) {
      toast(e.message, 4500);
      btn.disabled = false; btn.textContent = 'تحليل كصورة';
    }
  });
  document.querySelectorAll('[data-close-viewer]').forEach(el => el.addEventListener('click', closeViewer));
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && !$('#viewerModal').classList.contains('hidden')) closeViewer();
  });
}

async function init() {
  bindGlobalEvents();
  await refreshHealth();
  await refreshCost();
  try {
    await refreshDocs();
    if (state.docs.length && state.docs.some(d => d.status === 'ready')) {
      // stay on home by default
    }
  } catch (e) {
    toast('تعذر الاتصال بالخادم: ' + e.message);
  }
  renderHome();
  setInterval(refreshCost, 15000);
}

init();
