"use client";

import { useEffect, useRef, useState } from "react";
import { api } from "@/lib/api";
import type { ChatMessage, SessionDetail } from "@/lib/types";
import { ApiKeyCard } from "./ApiKeyCard";
import { MarkdownView } from "./MarkdownView";
import { useWorkspace } from "./WorkspaceProvider";

export function ChatPanel({
  docId,
  onPageClick,
}: {
  docId: string;
  onPageClick: (page: number) => void;
}) {
  const { health, refreshStatus } = useWorkspace();
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [vision, setVision] = useState(false);
  const [streaming, setStreaming] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const logRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    let active = true;
    setSessionId(null);
    setMessages([]);
    setError(null);
    (async () => {
      try {
        const sessions = await api.listSessions(docId);
        if (!active) return;
        if (sessions.length) {
          const detail = await api.getSession(sessions[0].id);
          if (!active) return;
          setSessionId(detail.id);
          setMessages(
            detail.messages.map((m) => ({
              role: m.role,
              content: m.content,
              citations: m.citations,
            })),
          );
          return;
        }
        const s = await api.createSession(docId);
        if (active) setSessionId(s.session_id);
      } catch (e) {
        if (active) setError(e instanceof Error ? e.message : "تعذّر إنشاء الجلسة");
      }
    })();
    return () => { active = false; };
  }, [docId]);

  useEffect(() => {
    if (logRef.current) logRef.current.scrollTop = logRef.current.scrollHeight;
  }, [messages]);

  const send = async () => {
    const content = input.trim();
    if (!content || streaming) return;
    setInput("");
    setError(null);
    let sid = sessionId;
    if (!sid) {
      try {
        sid = (await api.createSession(docId)).session_id;
        setSessionId(sid);
      } catch (e) {
        setError(e instanceof Error ? e.message : "تعذّر إنشاء الجلسة");
        return;
      }
    }
    setMessages((cur) => [...cur, { role: "user", content }, { role: "assistant", content: "" }]);
    setStreaming(true);
    const dropEmptyReply = () => {
      setMessages((cur) => {
        const last = cur[cur.length - 1];
        if (last && last.role === "assistant" && !last.content) return cur.slice(0, -1);
        return cur;
      });
    };
    try {
      await api.chatStream(sid, content, {
        onDelta: (delta) => {
          setMessages((cur) => {
            const copy = [...cur];
            const last = copy[copy.length - 1];
            if (last && last.role === "assistant") copy[copy.length - 1] = { ...last, content: last.content + delta };
            return copy;
          });
        },
        onDone: (done) => {
          setMessages((cur) => {
            const copy = [...cur];
            const last = copy[copy.length - 1];
            if (last && last.role === "assistant") {
              copy[copy.length - 1] = { ...last, content: done.content, citations: done.citations };
            }
            return copy;
          });
          void refreshStatus();
        },
        onError: (msg) => {
          setError(msg);
          dropEmptyReply();
        },
      }, { vision });
    } catch (e) {
      if (e instanceof DOMException && e.name === "AbortError") return;
      setError(e instanceof Error ? e.message : "تعذّر الاتصال بالخادم");
      dropEmptyReply();
    } finally {
      setStreaming(false);
    }
  };

  return (
    <div className="flex h-[70vh] min-h-[420px] flex-col card overflow-hidden">
      <div ref={logRef} className="flex-1 space-y-4 overflow-y-auto p-5">
        {!health?.llm_available && <ApiKeyCard feature="المحادثة الذكية" />}
        {error && (
          <div className="rounded-xl bg-rose-50 p-3 text-sm text-rose-700">{error}</div>
        )}
        {!messages.length && (
          <div className="flex h-full flex-col items-center justify-center text-center text-slate-400">
            <div className="text-4xl">💬</div>
            <p className="mt-3 text-sm">اسأل عن أي بند، مبلغ، تاريخ، أو مخاطرة في المستند</p>
            <p className="mt-1 text-xs">ستُربط كل إجابة برقم الصفحة الأصلية</p>
          </div>
        )}
        {messages.map((m, i) => (
          <div key={i} className={`flex ${m.role === "user" ? "justify-start" : "justify-end"}`}>
            <div
              className={`max-w-[85%] rounded-2xl px-4 py-3 ${
                m.role === "user" ? "bg-brand-600 text-white" : "border border-slate-200 bg-slate-50"
              }`}
            >
              {m.role === "user" ? (
                <p className="whitespace-pre-wrap text-sm leading-7">{m.content}</p>
              ) : (
                <>
                  <MarkdownView content={m.content} onPageClick={onPageClick} />
                  {!!m.citations?.length && (
                    <div className="mt-2 flex flex-wrap gap-1 border-t border-slate-200 pt-2 text-[11px] text-slate-500">
                      <span>الصفحات:</span>
                      {m.citations.map((p) => (
                        <button key={p} type="button" onClick={() => onPageClick(p)} className="font-bold text-brand-700 hover:underline">
                          {p}
                        </button>
                      ))}
                    </div>
                  )}
                </>
              )}
            </div>
          </div>
        ))}
      </div>

      <div className="border-t border-slate-200 bg-white p-4">
        <label className="mb-2 flex items-center gap-2 text-xs text-slate-500">
          <input type="checkbox" checked={vision} onChange={(e) => setVision(e.target.checked)} className="accent-brand-600" />
          تفعيل رؤية الصفحات المصوّرة
        </label>
        <div className="flex items-end gap-2">
          <textarea
            dir="rtl"
            rows={2}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing && e.keyCode !== 229) {
                e.preventDefault();
                void send();
              }
            }}
            placeholder="اسأل عن المستند… (Enter للإرسال، Shift+Enter لسطر جديد)"
            className="field flex-1 resize-none"
            disabled={!health?.llm_available || streaming}
          />
          <button
            type="button"
            disabled={!health?.llm_available || streaming || !input.trim()}
            onClick={() => void send()}
            className="btn-primary"
          >
            {streaming ? "يكتب…" : "إرسال"}
          </button>
        </div>
      </div>
    </div>
  );
}

export type { SessionDetail };
