export function formatBirr(value: string | number | null | undefined): string {
  if (value === null || value === undefined || value === "") return "Br 0.00";
  const num = typeof value === "number" ? value : Number(value);
  if (Number.isNaN(num)) return `Br ${String(value)}`;
  return `Br ${num.toLocaleString("en-US", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}`;
}

export function formatDate(value: string | null | undefined): string {
  if (!value) return "—";
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return value;
  return d.toLocaleDateString("en-US", {
    year: "numeric",
    month: "short",
    day: "numeric",
  });
}

export function formatDateTime(value: string | null | undefined): string {
  if (!value) return "—";
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return value;
  return d.toLocaleString("en-US", {
    year: "numeric",
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function shortHash(hash: string | null | undefined, length = 12): string {
  if (!hash) return "—";
  if (hash.length <= length) return hash;
  return `${hash.slice(0, length)}…`;
}

export function computeTierPreview(memberCount: number) {
  const tierSize = Math.ceil(0.3 * memberCount);
  const gross = memberCount * 1;
  return { tierSize, grossMultiplier: gross };
}

export function computeHoldbackPreview(
  contribution: number,
  memberCount: number,
  slot: number,
): { gross: number; premium: number; holdback: number; net: number } {
  const k = Math.ceil(0.3 * memberCount);
  const tier = slot <= k ? "early" : slot > memberCount - k ? "late" : "middle";
  const gross = contribution * memberCount;
  const premium = tier === "early" ? gross * 0.02 : 0;
  const rate = tier === "early" ? 0.3 : tier === "middle" ? 0.1 : 0;
  const holdback = rate * contribution * (memberCount - slot);
  return {
    gross,
    premium,
    holdback,
    net: gross - premium - holdback,
  };
}
