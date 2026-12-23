"use client";

import React from "react";

const CITE_RE = /\[\[\s*(\d+)\s*\]\]|(?:صفحة|ص|page|p\.?)\s*[:#]?\s*(\d+)/gi;
const INLINE_RE = /(\*\*[^*]+\*\*|`[^`]+`|«[^»]+»|\[\[\s*\d+\s*\]\]|(?:صفحة|ص|page|p\.?)\s*[:#]?\s*\d+)/gi;

/**
 * Render inline Markdown as React nodes (never dangerouslySetInnerHTML).
 * Citations [[N]] become clickable page chips.
 */
export function renderInline(
  text: string,
  onPageClick?: (page: number) => void,
  keyPrefix = "i",
): React.ReactNode[] {
  const out: React.ReactNode[] = [];
  let last = 0;
  let idx = 0;
  for (const match of text.matchAll(INLINE_RE)) {
    const start = match.index ?? 0;
    if (start > last) out.push(text.slice(last, start));
    const token = match[0];
    const key = `${keyPrefix}-${idx++}`;
    if (token.startsWith("**") && token.endsWith("**")) {
      out.push(<strong key={key}>{token.slice(2, -2)}</strong>);
    } else if (token.startsWith("`") && token.endsWith("`")) {
      out.push(
        <code key={key} className="rounded bg-slate-100 px-1 py-0.5 text-[0.9em]">
          {token.slice(1, -1)}
        </code>,
      );
    } else if (token.startsWith("«") && token.endsWith("»")) {
      out.push(
        <span key={key} className="text-brand-700">
          {token}
        </span>,
      );
    } else if (onPageClick) {
      CITE_RE.lastIndex = 0;
      const m = CITE_RE.exec(token);
      CITE_RE.lastIndex = 0;
      const page = Number(m?.[1] ?? m?.[2]);
      if (page > 0) {
        out.push(
          <button
            key={key}
            type="button"
            onClick={() => onPageClick(page)}
            className="page-chip mx-0.5 inline-flex items-center rounded-full border border-emerald-200 bg-emerald-50 px-2 py-0.5 text-xs font-semibold text-brand-700 transition hover:bg-emerald-100"
            title={`فتح الصفحة ${page}`}
          >
            صفحة {page}
          </button>,
        );
      } else {
        out.push(token);
      }
    } else {
      out.push(token);
    }
    last = start + token.length;
  }
  if (last < text.length) out.push(text.slice(last));
  return out;
}

export function MarkdownView({
  content,
  onPageClick,
  className = "",
}: {
  content: string;
  onPageClick?: (page: number) => void;
  className?: string;
}) {
  const lines = (content || "").replace(/\r\n/g, "\n").split("\n");
  const blocks: React.ReactNode[] = [];
  let para: string[] = [];
  let list: { kind: "ul" | "ol"; items: string[] } | null = null;

  const flushPara = () => {
    if (para.length) {
      blocks.push(
        <p key={`p-${blocks.length}`} className="my-2 leading-8">
          {renderInline(para.join(" "), onPageClick, `p${blocks.length}`)}
        </p>,
      );
      para = [];
    }
  };
  const flushList = () => {
    if (list) {
      const Tag = list.kind;
      blocks.push(
        <Tag key={`l-${blocks.length}`} className="my-2 space-y-1 pr-5 list-disc marker:text-brand-600">
          {list.items.map((item, i) => (
            <li key={i} className="leading-8">
              {renderInline(item, onPageClick, `l${blocks.length}-${i}`)}
            </li>
          ))}
        </Tag>,
      );
      list = null;
    }
  };

  for (const raw of lines) {
    const line = raw.trimEnd();
    const t = line.trim();
    if (!t) {
      flushPara();
      flushList();
      continue;
    }
    if (/^#{1,4}\s/.test(t)) {
      flushPara();
      flushList();
      const level = Math.min(4, t.match(/^#+/)?.[0].length ?? 1);
      const tag = `h${level}` as "h1" | "h2" | "h3" | "h4";
      blocks.push(
        React.createElement(
          tag,
          { key: `h-${blocks.length}`, className: "mt-5 mb-2 font-bold text-ink" },
          renderInline(t.replace(/^#+\s*/, ""), onPageClick, `h${blocks.length}`),
        ),
      );
      continue;
    }
    const li = t.match(/^([-*+]|\d+[.)])\s+(.*)$/);
    if (li) {
      flushPara();
      const kind: "ul" | "ol" = /^\d/.test(li[1]) ? "ol" : "ul";
      if (!list || list.kind !== kind) {
        flushList();
        list = { kind, items: [] };
      }
      list.items.push(li[2]);
      continue;
    }
    if (t.startsWith(">")) {
      flushPara();
      flushList();
      blocks.push(
        <blockquote
          key={`q-${blocks.length}`}
          className="my-2 border-r-4 border-brand-500 bg-brand-50/60 px-4 py-2 text-slate-700"
        >
          {renderInline(t.replace(/^>\s?/, ""), onPageClick, `q${blocks.length}`)}
        </blockquote>,
      );
      continue;
    }
    flushList();
    para.push(line);
  }
  flushPara();
  flushList();
  return <div className={`text-sm text-slate-800 ${className}`}>{blocks}</div>;
}
