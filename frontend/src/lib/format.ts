export function fmtCost(usd: number | undefined | null): string {
  return `$${Number(usd || 0).toFixed(4)}`;
}

export function fmtTokens(n: number | undefined | null): string {
  const v = Number(n || 0);
  return v >= 1000 ? `${(v / 1000).toFixed(1)}k` : String(v);
}

export function fmtSize(bytes: number | undefined | null): string {
  const v = Number(bytes || 0);
  if (v < 1024) return `${v} B`;
  if (v < 1024 * 1024) return `${(v / 1024).toFixed(0)} KB`;
  return `${(v / (1024 * 1024)).toFixed(1)} MB`;
}

/** Strip path components and control characters before displaying any filename. */
export function cleanFilename(name: string): string {
  return String(name || "document.pdf")
    .split(/[\\/]/)
    .pop()!
    .replace(/[\u0000-\u001f\u007f]/g, "")
    .trim() || "document.pdf";
}

export const IMPACT_LABEL: Record<string, string> = {
  high: "مرتفع",
  medium: "متوسط",
  low: "منخفض",
};

export const DIFF_TYPE_LABEL: Record<string, string> = {
  added: "إضافة",
  removed: "حذف",
  modified: "تعديل",
};

export function downloadBlob(content: string, filename: string, mime: string): void {
  const blob = new Blob([content], { type: mime });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = cleanFilename(filename);
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

/** Open print-ready HTML in a new tab from a Blob URL (never injects HTML into the DOM). */
export function openHtmlReport(html: string): void {
  const blob = new Blob([html], { type: "text/html;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const w = window.open(url, "_blank");
  if (!w) downloadBlob(html, "report.html", "text/html;charset=utf-8");
  window.setTimeout(() => URL.revokeObjectURL(url), 60_000);
}
