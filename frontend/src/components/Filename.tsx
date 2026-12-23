import { cleanFilename } from "@/lib/format";

/** RTL Bidi fix: isolate filenames so ".pdf" never jumps to the opposite edge. */
export function Filename({
  name,
  className = "",
  title,
}: {
  name: string;
  className?: string;
  title?: string;
}) {
  const safe = cleanFilename(name);
  return (
    <span
      dir="auto"
      title={title ?? safe}
      className={`filename-bidi ${className}`}
      style={{ unicodeBidi: "isolate" }}
    >
      {safe}
    </span>
  );
}
