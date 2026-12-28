import { ArrowRight, BookOpen, Lock, Moon, Scale, ShieldCheck, Sun } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import { AbebaLogo, Button, WeaveBand } from "../components/ui";
import { useTheme } from "../context/useTheme";
import { toggleLanguage } from "../i18n";

export function LandingPage() {
  const { t, i18n } = useTranslation();
  const { theme, toggleTheme } = useTheme();
  const isAm = i18n.language === "am";

  return (
    <div className="min-h-screen bg-[var(--bg)] text-[var(--ink)]">
      {/* Minimal top header */}
      <header className="sticky top-0 z-30 border-b border-[var(--line)] bg-[var(--card)]/95 backdrop-blur">
        <WeaveBand className="rounded-none h-[6px]" />
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-3 px-4 py-3">
          <Link to="/" className="flex items-center gap-2.5 no-underline">
            <AbebaLogo size={38} />
            <div>
              <div className="font-display text-lg font-semibold leading-tight text-[var(--ink)]">
                {t("app.brandAm")} · {t("app.brand")}
              </div>
              <div className="hidden text-xs text-[var(--muted)] sm:block">
                {t("app.sandboxBanner")}
              </div>
            </div>
          </Link>

          <div className="flex items-center gap-2">
            <Link
              to="/rules-and-regulations"
              className="hidden min-h-[40px] items-center rounded-md px-3 text-sm font-semibold text-[var(--ink)] hover:bg-[var(--ink)]/5 sm:inline-flex"
            >
              {isAm ? "ደንቦች" : "Rules"}
            </Link>
            <button
              type="button"
              onClick={() => toggleLanguage()}
              className="inline-flex min-h-[40px] min-w-[44px] items-center justify-center rounded-md border border-[var(--line)] px-2.5 text-xs font-bold text-[var(--ink)] hover:bg-[var(--ink)]/5"
              aria-label="Toggle language"
            >
              {t("nav.language")}
            </button>
            <button
              type="button"
              onClick={toggleTheme}
              className="inline-flex min-h-[40px] min-w-[40px] items-center justify-center rounded-md border border-[var(--line)] text-[var(--ink)] hover:bg-[var(--ink)]/5"
              aria-label={t("nav.theme")}
            >
              {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>
            <Link to="/login">
              <Button variant="secondary">{t("auth.signIn")}</Button>
            </Link>
          </div>
        </div>
      </header>

      <main>
        {/* Hero anchored by Adey Abeba (Bidens macroptera) */}
        <section className="relative overflow-hidden border-b border-[var(--line)]">
          <img
            src="/assets/adey-abeba.jpg"
            alt="Golden Adey Abeba flowers (Bidens macroptera) blooming in Ethiopia"
            className="h-[460px] w-full object-cover object-center sm:h-[520px]"
          />
          <div
            className="absolute inset-0"
            style={{
              background:
                "linear-gradient(110deg, rgba(26,21,25,0.88) 0%, rgba(26,21,25,0.68) 52%, rgba(43,35,121,0.40) 100%)",
            }}
            aria-hidden="true"
          />
          <div className="absolute inset-0 flex items-center">
            <div className="mx-auto w-full max-w-6xl px-4 py-12 text-[#F9F3E4]">
              <div className="max-w-2xl space-y-5">
                <p className="inline-flex items-center gap-2 rounded-full border border-[#F0BC45]/60 bg-[#1A1519]/65 px-3.5 py-1 text-xs font-semibold tracking-wide text-[#F0BC45]">
                  <span>አደይ አበባ · Adey Abeba (Bidens macroptera)</span>
                </p>
                <h1 className="font-display text-4xl font-semibold leading-tight sm:text-5xl">
                  {isAm
                    ? "ባህላዊ የኢትዮጵያ እቁብ፣ በዘመናዊ ግልጽነት።"
                    : "Ethiopia’s trusted Equb tradition, built for clarity and fairness."}
                </h1>
                <p className="max-w-prose text-base text-[#F3EBD6]/90 sm:text-lg">
                  {isAm
                    ? "ከቤተሰብ፣ ከጓደኞች ወይም ከተማሪዎች ጋር በግል ቡድን ይቆጥቡ። የተቆለፈ ደንብ፣ ግልጽ ዕጣ እና የማይቀየር የክፍያ መዝገብ።"
                    : "Save together in private invitation circles with frozen group rules, verifiable lottery draws, transparent holdbacks, and an append-only financial ledger."}
                </p>
                <div className="flex flex-wrap gap-3 pt-1">
                  <Link to="/register">
                    <Button>
                      {t("auth.createAccount")}
                      <ArrowRight className="h-4 w-4" />
                    </Button>
                  </Link>
                  <Link to="/how-equb-works">
                    <button
                      type="button"
                      className="inline-flex min-h-[44px] items-center gap-2 rounded-md border-2 border-[#F9F3E4]/80 bg-[#1A1519]/45 px-4 py-2 text-sm font-semibold text-[#F9F3E4] hover:bg-[#1A1519]/70"
                    >
                      <BookOpen className="h-4 w-4" />
                      {isAm ? "እቁብ እንዴት ይሰራል?" : "How Equb works"}
                    </button>
                  </Link>
                </div>
              </div>
            </div>
          </div>
        </section>

        <WeaveBand className="rounded-none h-[10px]" />

        {/* Three trust pillars */}
        <section className="mx-auto max-w-6xl px-4 py-12 sm:py-16">
          <div className="grid gap-5 md:grid-cols-3">
            <article className="patch-card patch-top-ochre space-y-2 p-6">
              <Scale className="h-6 w-6 text-[var(--indigo)]" aria-hidden="true" />
              <h2 className="font-display text-xl font-semibold">
                {isAm ? "ፍትሐዊና የሚረጋገጥ ዕጣ" : "Verifiable lottery draws"}
              </h2>
              <p className="text-sm text-[var(--muted)]">
                {isAm
                  ? "የአባላት ዝርዝር ሲቆለፍ ዕጣው በSHA-256 ዘር ይወጣል። ማንም አስተዳዳሪ በድብቅ ሊቀይረው አይችልም።"
                  : "Draws run once on a frozen roster using a logged SHA-256 seed so any member can independently verify the turn order."}
              </p>
            </article>
            <article className="patch-card patch-top-emerald space-y-2 p-6">
              <ShieldCheck className="h-6 w-6 text-[var(--emerald-text)]" aria-hidden="true" />
              <h2 className="font-display text-xl font-semibold">
                {isAm ? "የማይቀየር መዝገብ እና ዋስትና" : "Immutable ledger & holdbacks"}
              </h2>
              <p className="text-sm text-[var(--muted)]">
                {isAm
                  ? "ሁሉም ክፍያዎች በማይቀየር መዝገብ ይመዘገባሉ። ቀደምት ተረኞች 30%፣ መካከለኛ 10%፣ የመጨረሻ 0% መያዣ አላቸው።"
                  : "Every confirmed payment, fee, holdback, and payout is append-only and reconciled mathematically against source records."}
              </p>
            </article>
            <article className="patch-card patch-top-indigo space-y-2 p-6">
              <Lock className="h-6 w-6 text-[var(--indigo)]" aria-hidden="true" />
              <h2 className="font-display text-xl font-semibold">
                {isAm ? "ግልጽ ክፍያ እና ኃላፊነት" : "Honest sandbox & fee disclosure"}
              </h2>
              <p className="text-sm text-[var(--muted)]">
                {isAm
                  ? "በአሁኑ ጊዜ የትምህርት ሙከራ (sandbox) ነው። እውነተኛ ገንዘብ የሚሰበሰበው ፈቃድና ህጋዊ ማረጋገጫ ሲጠናቀቅ ብቻ ነው።"
                  : "Currently running in sandbox mode. Real-money collections (Telebirr, CBE Birr, eBirr) and Fayda verification stay disabled until official approvals complete."}
              </p>
            </article>
          </div>
        </section>

        {/* Cultural grounding section using local non-watermarked assets */}
        <section className="mx-auto max-w-6xl px-4 pb-16">
          <div className="grid gap-6 lg:grid-cols-2">
            <div className="patch-card patch-top-crimson overflow-hidden">
              <img
                src="/assets/mesob.jpg"
                alt="Traditional hand-woven Ethiopian mesob basket"
                loading="lazy"
                className="h-64 w-full object-cover"
              />
              <div className="space-y-2 p-6">
                <h2 className="font-display text-2xl font-semibold">
                  {isAm ? "በመሶብ ዙሪያ ያለው መተማመን" : "Inspired by the woven mesob"}
                </h2>
                <p className="text-sm text-[var(--muted)]">
                  {isAm
                    ? "እንደ ባህላዊ መሶብ፣ እያንዳንዱ አባል በቡድኑ ዙሪያ የራሱ ቦታ አለው። የ3D ቀለበት እይታ የአባላትን ክፍያ በቀላሉ ያሳያል።"
                    : "Just like strands woven into a mesob, every member holds a visible slot around the shared pot — brought to life in the interactive Ring & Pot view."}
                </p>
              </div>
            </div>

            <div className="patch-card patch-top-terracotta overflow-hidden">
              <img
                src="/assets/equb-gathering.jpg"
                alt="Traditional Ethiopian community gathering around a mesob"
                loading="lazy"
                className="h-64 w-full object-cover"
              />
              <div className="space-y-2 p-6">
                <h2 className="font-display text-2xl font-semibold">
                  {isAm ? "ማህበረሰብ እና ግልጽ ደንብ" : "Built for real communities"}
                </h2>
                <p className="text-sm text-[var(--muted)]">
                  {isAm
                    ? "ግልጽ የቡድን ደንቦችን፣ የክፍያ መርሐ ግብርን እና የውይይት መድረክን በአንድ ቦታ ያግኙ።"
                    : "Review versioned rules before joining, track every due date and payout, and communicate privately inside your group."}
                </p>
                <div className="pt-2">
                  <Link
                    to="/rules-and-regulations"
                    className="inline-flex items-center gap-1 text-sm font-semibold text-[var(--indigo)] hover:underline"
                  >
                    {isAm ? "ሙሉ ደንብ እና መመሪያ ያንብቡ" : "Read rules, fees & privacy"}
                    <ArrowRight className="h-4 w-4" />
                  </Link>
                </div>
              </div>
            </div>
          </div>
        </section>
      </main>
    </div>
  );
}
