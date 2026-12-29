import { Moon, Sun } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, NavLink } from "react-router-dom";

import { useTheme } from "../context/useTheme";
import { toggleLanguage } from "../i18n";
import { AbebaPetals } from "./AbebaPetals";
import { AbebaLogo, WeaveBand } from "./ui";

export function PublicHeader() {
  const { t, i18n } = useTranslation();
  const { theme, toggleTheme } = useTheme();
  const isAm = i18n.language === "am";
  const [petalBurst, setPetalBurst] = useState(0);

  const linkClass = ({ isActive }: { isActive: boolean }) =>
    `inline-flex h-[40px] shrink-0 items-center whitespace-nowrap rounded-lg px-2.5 text-sm font-medium transition-colors ${
      isActive
        ? "bg-[var(--ink)]/8 text-[var(--ink)] font-semibold"
        : "text-[var(--muted)] hover:bg-[var(--ink)]/5 hover:text-[var(--ink)]"
    }`;

  return (
    <>
      <AbebaPetals burstKey={petalBurst} />
      <header className="sticky top-0 z-30 border-b border-[var(--line)] bg-[var(--card)]/96 backdrop-blur">
        <WeaveBand className="h-[4px] rounded-none" />
        <div className="mx-auto flex h-[64px] max-w-7xl items-center justify-between gap-2 px-3 sm:px-6">
          {/* Left: Clickable logo triggers gentle Adey Abeba snowfall */}
          <div className="flex shrink-0 items-center gap-2">
            <button
              type="button"
              onClick={() => setPetalBurst((n) => n + 1)}
              aria-label="Abeba flower animation"
              title={isAm ? "አበባ ለመበተን ይጫኑ" : "Click to let Abeba flowers fall"}
              className="inline-flex h-[44px] w-[44px] shrink-0 items-center justify-center rounded-full transition-transform hover:scale-105 active:scale-95"
            >
              <AbebaLogo size={36} />
            </button>
            <Link to="/" className="no-underline">
              <div className="font-display text-lg font-semibold leading-tight text-[var(--ink)] whitespace-nowrap">
                {t("app.brandAm")}
                <span className="hidden sm:inline"> · {t("app.brand")}</span>
              </div>
            </Link>
          </div>

          {/* Right: Clean links about the project & Equb next to Sign in */}
          <nav aria-label="Public navigation" className="hidden items-center gap-0.5 md:flex">
            <NavLink to="/about" className={linkClass}>
              {isAm ? "ስለ እኛ" : "About"}
            </NavLink>
            <NavLink to="/history" className={linkClass}>
              {isAm ? "የእቁብ ታሪክ" : "History"}
            </NavLink>
            <NavLink to="/how-equb-works" className={linkClass}>
              {isAm ? "ደንቦች" : "Rules"}
            </NavLink>
            <NavLink to="/support" className={linkClass}>
              {isAm ? "ድጋፍ" : "Support"}
            </NavLink>
            <NavLink to="/contact" className={linkClass}>
              {isAm ? "አግኙን" : "Contact"}
            </NavLink>
          </nav>

          <div className="flex shrink-0 items-center gap-1.5">
            <button
              type="button"
              onClick={() => toggleLanguage()}
              className="inline-flex h-[40px] min-w-[44px] items-center justify-center rounded-lg border border-[var(--line)] px-2 text-xs font-bold text-[var(--ink)] hover:bg-[var(--ink)]/5"
              aria-label={isAm ? "Switch to English" : "ወደ አማርኛ ቀይር"}
            >
              {t("nav.language")}
            </button>
            <button
              type="button"
              onClick={toggleTheme}
              className="inline-flex h-[40px] w-[40px] items-center justify-center rounded-lg border border-[var(--line)] text-[var(--ink)] hover:bg-[var(--ink)]/5"
              aria-label={t("nav.theme")}
            >
              {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>
            <Link
              to="/login"
              className="inline-flex h-[40px] items-center justify-center whitespace-nowrap rounded-lg border border-[var(--indigo)] bg-[var(--indigo)] px-3.5 text-sm font-semibold text-[var(--on-fill)] hover:opacity-92"
            >
              {t("auth.signIn")}
            </Link>
          </div>
        </div>
        {/* Mobile secondary row for public info links */}
        <div className="flex items-center gap-1 overflow-x-auto border-t border-[var(--line)]/60 px-3 py-1.5 md:hidden">
          <NavLink to="/about" className={linkClass}>
            {isAm ? "ስለ እኛ" : "About"}
          </NavLink>
          <NavLink to="/history" className={linkClass}>
            {isAm ? "ታሪክ" : "History"}
          </NavLink>
          <NavLink to="/how-equb-works" className={linkClass}>
            {isAm ? "ደንቦች" : "Rules"}
          </NavLink>
          <NavLink to="/support" className={linkClass}>
            {isAm ? "ድጋፍ" : "Support"}
          </NavLink>
          <NavLink to="/contact" className={linkClass}>
            {isAm ? "አግኙን" : "Contact"}
          </NavLink>
        </div>
      </header>
    </>
  );
}
