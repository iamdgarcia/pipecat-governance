import type { ButtonHTMLAttributes, ReactNode } from "react";

export function Panel({
  title,
  right,
  children,
}: {
  title?: ReactNode;
  right?: ReactNode;
  children: ReactNode;
}) {
  return (
    <section className="rounded-lg border border-line bg-panel p-4">
      {(title || right) && (
        <div className="mb-3 flex items-center justify-between gap-2">
          {title && <h2 className="text-sm font-semibold">{title}</h2>}
          {right}
        </div>
      )}
      {children}
    </section>
  );
}

export function Field({ label, children }: { label: string; children: ReactNode }) {
  return (
    <label className="block">
      <span className="mb-1 block text-xs font-medium text-muted-ink">{label}</span>
      {children}
    </label>
  );
}

export const inputCls =
  "w-full rounded-md border border-line bg-panel px-2 py-1.5 text-sm outline-none focus:border-brand";

export function Btn({
  kind = "solid",
  className = "",
  ...p
}: ButtonHTMLAttributes<HTMLButtonElement> & { kind?: "solid" | "ghost" }) {
  const look =
    kind === "solid"
      ? "border border-brand bg-brand text-brand-ink"
      : "border border-brand bg-transparent text-brand";
  return (
    <button
      {...p}
      className={`cursor-pointer rounded-md px-3 py-1.5 text-sm font-medium disabled:cursor-not-allowed disabled:opacity-50 ${look} ${className}`}
    />
  );
}

const badgeTones = {
  ok: "bg-ok/10 text-ok",
  bad: "bg-bad/10 text-bad",
  warn: "bg-warn/10 text-warn",
  info: "bg-brand/10 text-brand",
  muted: "bg-muted-ink/10 text-muted-ink",
} as const;

export function Badge({
  tone,
  children,
}: {
  tone: keyof typeof badgeTones;
  children: ReactNode;
}) {
  return (
    <span
      className={`inline-block shrink-0 rounded-full px-2 py-0.5 text-[11px] font-medium ${badgeTones[tone]}`}
    >
      {children}
    </span>
  );
}

export const fmtTs = (ts: number | null | undefined): string =>
  ts ? new Date(ts * 1000).toLocaleString() : "";

export const ASSERTIONS_TEMPLATE = `[
  { "kind": "contains", "target": "", "scope": "session", "rationale": "" }
]`;

export const slug = (s: string): string =>
  s
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 48) || "scenario";
