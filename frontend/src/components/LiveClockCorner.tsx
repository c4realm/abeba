import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

function formatAddisDateTime(now: Date, locale: string) {
  try {
    const dateStr = now.toLocaleDateString(locale, {
      timeZone: "Africa/Addis_Ababa",
      weekday: "short",
      month: "short",
      day: "numeric",
      year: "numeric",
    });
    const timeStr = now.toLocaleTimeString(locale, {
      timeZone: "Africa/Addis_Ababa",
      hour: "2-digit",
      minute: "2-digit",
    });
    return { dateStr, timeStr };
  } catch {
    return { dateStr: now.toDateString(), timeStr: now.toTimeString().slice(0, 5) };
  }
}

/**
 * Quiet, honest live Addis Ababa date & time readout placed at the bottom-left corner of the page.
 */
export function LiveClockCorner({ className = "" }: { className?: string }) {
  const { i18n } = useTranslation();
  const [now, setNow] = useState(() => new Date());

  useEffect(() => {
    const id = window.setInterval(() => setNow(new Date()), 30_000);
    return () => window.clearInterval(id);
  }, []);

  const locale = i18n.language === "am" ? "am-ET" : "en-US";
  const { dateStr, timeStr } = formatAddisDateTime(now, locale);

  return (
    <div
      className={`inline-flex items-center gap-2 rounded-lg border border-[var(--line)] bg-[var(--card)]/92 px-3 py-1.5 text-xs font-medium text-[var(--muted)] shadow-sm backdrop-blur tabular-nums ${className}`}
      aria-label="Current date and time in Addis Ababa"
    >
      <span>{dateStr}</span>
      <span aria-hidden="true">·</span>
      <span className="font-semibold text-[var(--ink)]">{timeStr}</span>
    </div>
  );
}
