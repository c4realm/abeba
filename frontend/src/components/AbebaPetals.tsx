import { useEffect, useMemo, useState, type CSSProperties } from "react";

interface Petal {
  id: number;
  leftPct: number;
  size: number;
  delayMs: number;
  durationMs: number;
  swayPx: number;
}

/**
 * Subtle golden Adey Abeba blossoms drifting down slowly like snow when the user clicks the logo.
 * Automatically clears itself after falling and respects prefers-reduced-motion.
 */
export function AbebaPetals({ burstKey }: { burstKey: number }) {
  const [hiddenBurst, setHiddenBurst] = useState(0);

  const reducedMotion = useMemo(() => {
    if (typeof window === "undefined") return false;
    try {
      return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    } catch {
      return false;
    }
  }, []);

  const petals: Petal[] = useMemo(() => {
    if (burstKey === 0 || reducedMotion) return [];
    return Array.from({ length: 16 }, (_, idx) => ({
      id: burstKey * 100 + idx,
      leftPct: 4 + ((idx * 93) % 92),
      size: 16 + (idx % 3) * 6,
      delayMs: (idx % 8) * 320,
      durationMs: 5200 + (idx % 4) * 900,
      swayPx: (idx % 2 === 0 ? 1 : -1) * (18 + (idx % 4) * 8),
    }));
  }, [burstKey, reducedMotion]);

  useEffect(() => {
    if (burstKey === 0 || reducedMotion) return;
    const timer = window.setTimeout(() => setHiddenBurst(burstKey), 9500);
    return () => window.clearTimeout(timer);
  }, [burstKey, reducedMotion]);

  if (petals.length === 0 || hiddenBurst === burstKey) return null;

  return (
    <div aria-hidden="true" className="pointer-events-none fixed inset-0 z-50 overflow-hidden">
      {petals.map((p) => {
        const style: CSSProperties & Record<string, string> = {
          left: `${p.leftPct}%`,
          width: `${p.size}px`,
          height: `${p.size}px`,
          animationDelay: `${p.delayMs}ms`,
          animationDuration: `${p.durationMs}ms`,
          "--sway": `${p.swayPx}px`,
        };
        return (
          <svg key={p.id} viewBox="0 0 32 32" style={style} className="abeba-petal">
            <g transform="translate(16,16)">
              {[0, 45, 90, 135, 180, 225, 270, 315].map((deg) => (
                <ellipse
                  key={deg}
                  cx="0"
                  cy="-8.5"
                  rx="3.2"
                  ry="5.8"
                  fill="#E4A81E"
                  transform={`rotate(${deg})`}
                />
              ))}
              <circle cx="0" cy="0" r="4.2" fill="#8C4A1F" />
              <circle cx="0" cy="0" r="2.2" fill="#D5AA76" />
            </g>
          </svg>
        );
      })}
    </div>
  );
}
