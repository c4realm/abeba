import type { ReactNode } from "react";
import { AlertCircle, CheckCircle2, Loader2, RefreshCw } from "lucide-react";

export function AbebaLogo({ size = 34 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 64 64" aria-hidden="true" className="shrink-0">
      <circle cx="32" cy="32" r="30" fill="var(--indigo)" />
      <circle cx="32" cy="15" r="8" fill="var(--crimson)" />
      <circle cx="48" cy="27" r="8" fill="var(--emerald)" />
      <circle cx="42" cy="46" r="8" fill="var(--straw)" />
      <circle cx="22" cy="46" r="8" fill="var(--terracotta)" />
      <circle cx="16" cy="27" r="8" fill="var(--lilac)" />
      <circle cx="32" cy="32" r="9.5" fill="var(--ochre)" stroke="var(--card)" strokeWidth="2" />
    </svg>
  );
}

export function WeaveBand({ className = "" }: { className?: string }) {
  return <div className={`weave-band-textured ${className}`} aria-hidden="true" />;
}

const BADGE_STYLES: Record<string, string> = {
  paid: "bg-[var(--emerald)]/15 text-[var(--emerald-text)] border-[var(--emerald)]/40",
  confirmed: "bg-[var(--emerald)]/15 text-[var(--emerald-text)] border-[var(--emerald)]/40",
  acknowledged: "bg-[var(--emerald)]/15 text-[var(--emerald-text)] border-[var(--emerald)]/40",
  auto_acknowledged: "bg-[var(--emerald)]/15 text-[var(--emerald-text)] border-[var(--emerald)]/40",
  accepted: "bg-[var(--emerald)]/15 text-[var(--emerald-text)] border-[var(--emerald)]/40",
  resolved: "bg-[var(--emerald)]/15 text-[var(--emerald-text)] border-[var(--emerald)]/40",
  good: "bg-[var(--emerald)]/15 text-[var(--emerald-text)] border-[var(--emerald)]/40",
  active: "bg-[var(--emerald)]/15 text-[var(--emerald-text)] border-[var(--emerald)]/40",
  completed: "bg-[var(--indigo)]/15 text-[var(--indigo)] border-[var(--indigo)]/35",
  due: "bg-[var(--ochre)]/22 text-[var(--ink)] border-[var(--ochre)]/60",
  pending: "bg-[var(--ochre)]/20 text-[var(--ink)] border-[var(--ochre)]/50",
  pending_ack: "bg-[var(--ochre)]/20 text-[var(--ink)] border-[var(--ochre)]/50",
  open: "bg-[var(--ochre)]/20 text-[var(--ink)] border-[var(--ochre)]/50",
  recruiting: "bg-[var(--lilac)]/20 text-[var(--indigo)] border-[var(--lilac)]/50",
  locked: "bg-[var(--indigo)]/15 text-[var(--indigo)] border-[var(--indigo)]/40",
  approved: "bg-[var(--indigo)]/15 text-[var(--indigo)] border-[var(--indigo)]/40",
  covered: "bg-[var(--lilac)]/20 text-[var(--indigo)] border-[var(--lilac)]/50",
  late: "bg-[var(--terracotta)]/20 text-[var(--crimson)] border-[var(--terracotta)]/50",
  cure: "bg-[var(--crimson)]/15 text-[var(--crimson)] border-[var(--crimson)]/45",
  defaulted: "bg-[var(--crimson)] text-[var(--on-fill)] border-[var(--crimson)]",
  restricted: "bg-[var(--crimson)]/15 text-[var(--crimson)] border-[var(--crimson)]/45",
  suspended: "bg-[var(--crimson)] text-[var(--on-fill)] border-[var(--crimson)]",
  rejected: "bg-[var(--crimson)]/15 text-[var(--crimson)] border-[var(--crimson)]/45",
  failed: "bg-[var(--crimson)]/15 text-[var(--crimson)] border-[var(--crimson)]/45",
  dissolved: "bg-[var(--crimson)]/15 text-[var(--crimson)] border-[var(--crimson)]/45",
  removed: "bg-[var(--muted)]/15 text-[var(--muted)] border-[var(--line)]",
  draft: "bg-[var(--muted)]/12 text-[var(--muted)] border-[var(--line)]",
  scheduled: "bg-[var(--muted)]/12 text-[var(--muted)] border-[var(--line)]",
  closed: "bg-[var(--muted)]/15 text-[var(--muted)] border-[var(--line)]",
};

export function StatusBadge({ value, label }: { value: string; label?: string }) {
  const cls =
    BADGE_STYLES[value] ?? "bg-[var(--muted)]/12 text-[var(--muted)] border-[var(--line)]";
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-semibold capitalize ${cls}`}
    >
      {label ?? value.replace(/_/g, " ")}
    </span>
  );
}

export function LoadingState({ label = "Loading…" }: { label?: string }) {
  return (
    <div
      className="patch-card flex items-center justify-center gap-3 p-8 text-sm font-medium text-[var(--muted)]"
      role="status"
      aria-live="polite"
    >
      <Loader2 className="h-5 w-5 animate-spin text-[var(--indigo)]" />
      <span>{label}</span>
    </div>
  );
}

export function ErrorBanner({
  message,
  onRetry,
  retryLabel = "Try again",
}: {
  message: string;
  onRetry?: () => void;
  retryLabel?: string;
}) {
  return (
    <div
      className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-[var(--crimson)]/50 bg-[var(--crimson)]/10 px-4 py-3 text-sm text-[var(--crimson)]"
      role="alert"
    >
      <div className="flex items-center gap-2.5 font-medium">
        <AlertCircle className="h-4 w-4 shrink-0" />
        <span>{message}</span>
      </div>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="inline-flex min-h-[36px] items-center gap-1.5 rounded border border-[var(--crimson)] px-3 py-1 text-xs font-semibold text-[var(--crimson)] hover:bg-[var(--crimson)]/10"
        >
          <RefreshCw className="h-3.5 w-3.5" />
          {retryLabel}
        </button>
      )}
    </div>
  );
}

export function SuccessBanner({ message }: { message: string }) {
  return (
    <div
      className="flex items-center gap-2.5 rounded-lg border border-[var(--emerald)]/45 bg-[var(--emerald)]/12 px-4 py-3 text-sm font-medium text-[var(--emerald-text)]"
      role="status"
      aria-live="polite"
    >
      <CheckCircle2 className="h-4 w-4 shrink-0" />
      <span>{message}</span>
    </div>
  );
}

export function EmptyState({
  title,
  body,
  action,
}: {
  title: string;
  body: string;
  action?: ReactNode;
}) {
  return (
    <div className="patch-card patch-top-ochre flex flex-col items-start gap-3 p-6 sm:p-8">
      <h2 className="font-display text-xl font-semibold text-[var(--ink)]">{title}</h2>
      <p className="max-w-prose text-sm text-[var(--muted)]">{body}</p>
      {action && <div className="pt-1">{action}</div>}
    </div>
  );
}

export function Button({
  variant = "primary",
  className = "",
  children,
  ...props
}: React.ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: "primary" | "secondary" | "danger" | "ghost";
}) {
  const variants = {
    primary: "bg-[var(--indigo)] text-[var(--on-fill)] border-[var(--indigo)] hover:opacity-92",
    secondary: "bg-transparent text-[var(--ink)] border-[var(--ink)]/50 hover:bg-[var(--ink)]/5",
    danger: "bg-[var(--crimson)] text-[var(--on-fill)] border-[var(--crimson)] hover:opacity-92",
    ghost:
      "bg-transparent text-[var(--muted)] border-transparent hover:text-[var(--ink)] hover:bg-[var(--ink)]/5",
  };
  return (
    <button
      {...props}
      className={`inline-flex min-h-[44px] items-center justify-center gap-2 rounded-md border-2 px-4 py-2 text-sm font-semibold transition-colors disabled:cursor-not-allowed disabled:opacity-45 ${variants[variant]} ${className}`}
    >
      {children}
    </button>
  );
}
