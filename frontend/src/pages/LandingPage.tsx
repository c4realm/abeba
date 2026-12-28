import {
  ArrowRight,
  BookOpen,
  Lock,
  Mic,
  Moon,
  Pause,
  Play,
  Scale,
  ShieldCheck,
  Sun,
} from "lucide-react";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import { AbebaLogo, Button, WeaveBand } from "../components/ui";
import { useTheme } from "../context/useTheme";
import { toggleLanguage } from "../i18n";

const HERO_SLIDES = [
  {
    src: "/assets/adey-abeba.jpg",
    alt: "Golden Adey Abeba flowers (Bidens macroptera) blooming in Ethiopia",
    captionEn: "Adey Abeba · A season of renewal and shared growth",
    captionAm: "አደይ አበባ · የአዲስ ጅምር እና የጋራ ዕድገት ምልክት",
  },
  {
    src: "/assets/mesob.jpg",
    alt: "Traditional hand-woven Ethiopian mesob basket",
    captionEn: "The woven mesob · Every member holds a trusted place",
    captionAm: "ባህላዊ መሶብ · እያንዳንዱ አባል የራሱ የታመነ ቦታ አለው",
  },
  {
    src: "/assets/equb-gathering.jpg",
    alt: "Traditional Ethiopian community artwork gathered around a mesob",
    captionEn: "Built on centuries of Ethiopian community trust",
    captionAm: "በዘመናት በተገነባ የኢትዮጵያ ማህበረሰብ መተማመን ላይ የቆመ",
  },
  {
    src: "/assets/community-market.jpg",
    alt: "Ethiopian women gathered in a vibrant local market",
    captionEn: "Simple enough for everyone, transparent for every round",
    captionAm: "ለሁሉም ሰው ቀላል፣ በየዙሩ ግልጽ",
  },
  {
    src: "/assets/heritage-smile.jpg",
    alt: "Warm Ethiopian heritage portrait showing community joy",
    captionEn: "Together we save, together we bloom",
    captionAm: "አብረን እንቆጥብ፣ አብረን እናብብ",
  },
  {
    src: "/assets/birr-savings.webp",
    alt: "Hands counting Ethiopian Birr savings",
    captionEn: "Every Birr recorded in an append-only ledger",
    captionAm: "እያንዳንዱ ብር በማይቀየር መዝገብ ይመዘገባል",
  },
];

export function LandingPage() {
  const { t, i18n } = useTranslation();
  const { theme, toggleTheme } = useTheme();
  const isAm = i18n.language === "am";

  const [slideIdx, setSlideIdx] = useState(0);
  const [paused, setPaused] = useState(() => {
    if (typeof window === "undefined") return false;
    try {
      return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    } catch {
      return false;
    }
  });

  useEffect(() => {
    if (paused) return;
    const id = window.setInterval(() => {
      setSlideIdx((prev) => (prev + 1) % HERO_SLIDES.length);
    }, 6500);
    return () => window.clearInterval(id);
  }, [paused]);

  const currentSlide = HERO_SLIDES[slideIdx];

  return (
    <div className="min-h-screen bg-[var(--bg)] text-[var(--ink)]">
      {/* Crisp single-row header */}
      <header className="sticky top-0 z-30 border-b border-[var(--line)] bg-[var(--card)]/96 backdrop-blur">
        <WeaveBand className="h-[5px] rounded-none" />
        <div className="mx-auto flex h-[64px] max-w-7xl items-center justify-between gap-3 px-4 sm:px-6">
          <Link to="/" className="flex shrink-0 items-center gap-2.5 no-underline">
            <AbebaLogo size={38} />
            <div className="leading-tight">
              <div className="font-display text-lg font-semibold text-[var(--ink)] whitespace-nowrap">
                {t("app.brandAm")}
                <span className="hidden sm:inline"> · {t("app.brand")}</span>
              </div>
              <div className="hidden text-[11px] font-medium text-[var(--muted)] md:block">
                {t("app.sandboxBanner")}
              </div>
            </div>
          </Link>

          <div className="flex items-center gap-2">
            <Link
              to="/how-equb-works"
              className="hidden h-[44px] items-center rounded-lg px-3.5 text-sm font-semibold text-[var(--ink)] hover:bg-[var(--ink)]/6 sm:inline-flex"
            >
              {isAm ? "ደንቦች" : "Rules"}
            </Link>
            <button
              type="button"
              onClick={() => toggleLanguage()}
              className="inline-flex h-[44px] min-w-[48px] items-center justify-center rounded-lg border border-[var(--line)] bg-[var(--bg)]/45 px-2.5 text-sm font-bold text-[var(--ink)] hover:bg-[var(--ink)]/6"
              aria-label={isAm ? "Switch to English" : "ወደ አማርኛ ቀይር"}
            >
              {t("nav.language")}
            </button>
            <button
              type="button"
              onClick={toggleTheme}
              className="inline-flex h-[44px] w-[44px] items-center justify-center rounded-lg border border-[var(--line)] bg-[var(--bg)]/45 text-[var(--ink)] hover:bg-[var(--ink)]/6"
              aria-label={t("nav.theme")}
            >
              {theme === "dark" ? <Sun className="h-5 w-5" /> : <Moon className="h-5 w-5" />}
            </button>
            <Link to="/login">
              <Button variant="secondary">{t("auth.signIn")}</Button>
            </Link>
          </div>
        </div>
      </header>

      <main>
        {/* Interactive moving cultural background gallery */}
        <section
          className="relative h-[540px] overflow-hidden border-b border-[var(--line)] sm:h-[600px]"
          aria-roledescription="carousel"
          aria-label="Ethiopian Equb heritage gallery"
        >
          {HERO_SLIDES.map((slide, idx) => (
            <img
              key={slide.src}
              src={slide.src}
              alt={slide.alt}
              loading={idx === 0 ? "eager" : "lazy"}
              aria-hidden={idx !== slideIdx}
              className={`absolute inset-0 h-full w-full object-cover object-center transition-opacity duration-1000 ${
                idx === slideIdx ? "opacity-100 hero-slide-active" : "opacity-0"
              }`}
            />
          ))}

          {/* Rich readable scrim for WCAG AA contrast on every photo */}
          <div
            className="absolute inset-0"
            style={{
              background:
                "linear-gradient(108deg, rgba(22,16,22,0.90) 0%, rgba(22,16,22,0.72) 52%, rgba(43,35,121,0.46) 100%)",
            }}
            aria-hidden="true"
          />

          <div className="relative z-10 mx-auto flex h-full max-w-7xl flex-col justify-between px-4 py-10 text-[#F9F3E4] sm:px-6 sm:py-14">
            <div className="my-auto max-w-2xl space-y-5">
              <p className="inline-flex items-center gap-2 rounded-full border border-[#F0BC45]/60 bg-[#1A1519]/70 px-3.5 py-1.5 text-xs font-semibold tracking-wide text-[#F0BC45]">
                <span>አደይ አበባ · Abeba Digital Equb</span>
              </p>

              <h1 className="font-display text-4xl font-semibold leading-[1.12] sm:text-5xl lg:text-6xl">
                {isAm
                  ? "ባህላዊ የኢትዮጵያ እቁብ፣ በዘመናዊ ግልጽነት።"
                  : "Ethiopia’s trusted Equb tradition, made simple for everyone."}
              </h1>

              <p className="max-w-xl text-base leading-relaxed text-[#F3EBD6]/92 sm:text-lg">
                {isAm
                  ? "ከቤተሰብ እና ጓደኞች ጋር በግል ቡድን ይቆጥቡ። በድምፅ የሚረዳ Addis AI፣ ግልጽ ዕጣ እና የማይቀየር የክፍያ መዝገብ።"
                  : "Save together with family and friends in private circles. Guided step-by-step by Addis AI in Amharic, Oromo, Tigrinya, Somali, and English — by voice or text."}
              </p>

              <div className="flex flex-wrap items-center gap-3 pt-2">
                <Link to="/register">
                  <button
                    type="button"
                    className="inline-flex min-h-[50px] items-center gap-2 rounded-lg border-2 border-[#E4A81E] bg-[#E4A81E] px-6 py-2.5 text-base font-bold text-[#1A1519] shadow-sm transition hover:brightness-95"
                  >
                    {t("auth.createAccount")}
                    <ArrowRight className="h-5 w-5" aria-hidden="true" />
                  </button>
                </Link>
                <Link to="/how-equb-works">
                  <button
                    type="button"
                    className="inline-flex min-h-[50px] items-center gap-2 rounded-lg border-2 border-[#F9F3E4]/85 bg-[#1A1519]/50 px-5 py-2.5 text-base font-semibold text-[#F9F3E4] hover:bg-[#1A1519]/75"
                  >
                    <BookOpen className="h-5 w-5" aria-hidden="true" />
                    {isAm ? "እቁብ እንዴት ይሰራል?" : "How Equb works"}
                  </button>
                </Link>
              </div>
            </div>

            {/* Bottom accessible carousel controls */}
            <div className="flex flex-wrap items-center justify-between gap-3 pt-4">
              <p className="text-sm font-medium text-[#F3EBD6]/90">
                {isAm ? currentSlide.captionAm : currentSlide.captionEn}
              </p>
              <div className="flex items-center gap-2">
                <div
                  className="flex items-center gap-1.5"
                  role="tablist"
                  aria-label="Gallery slides"
                >
                  {HERO_SLIDES.map((s, idx) => (
                    <button
                      key={s.src}
                      type="button"
                      role="tab"
                      aria-selected={idx === slideIdx}
                      aria-label={`Show slide ${idx + 1}`}
                      onClick={() => setSlideIdx(idx)}
                      className={`h-3 rounded-full transition-all ${
                        idx === slideIdx
                          ? "w-8 bg-[#F0BC45]"
                          : "w-3 bg-[#F9F3E4]/50 hover:bg-[#F9F3E4]/80"
                      }`}
                    />
                  ))}
                </div>
                <button
                  type="button"
                  onClick={() => setPaused((p) => !p)}
                  aria-label={paused ? "Play background slideshow" : "Pause background slideshow"}
                  className="ml-2 inline-flex h-[40px] w-[40px] items-center justify-center rounded-full border border-[#F9F3E4]/60 bg-[#1A1519]/60 text-[#F9F3E4] hover:bg-[#1A1519]/85"
                >
                  {paused ? <Play className="h-4 w-4" /> : <Pause className="h-4 w-4" />}
                </button>
              </div>
            </div>
          </div>
        </section>

        <WeaveBand className="h-[10px] rounded-none" />

        {/* Friendly 4-pillar overview for new users */}
        <section className="mx-auto max-w-7xl px-4 py-12 sm:px-6 sm:py-16">
          <div className="mb-8 max-w-2xl">
            <h2 className="font-display text-3xl font-semibold text-[var(--ink)]">
              {isAm ? "ለመጀመር ቀላል፣ ለማመን ጠንካራ" : "Simple to use, built to be trusted"}
            </h2>
            <p className="mt-2 text-base text-[var(--muted)]">
              {isAm
                ? "ቴክኖሎጂ አዲስ ቢሆንብዎትም እንኳ Addis AI በድምፅ እና በጽሑፍ እያንዳንዱን እርምጃ ያሳይዎታል።"
                : "Even if you are brand new to smartphone apps, Addis AI walks you through every step by voice and text."}
            </p>
          </div>

          <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
            <article className="patch-card patch-top-ochre space-y-2.5 p-6">
              <Mic className="h-6 w-6 text-[var(--indigo)]" aria-hidden="true" />
              <h3 className="font-display text-xl font-semibold">Addis AI</h3>
              <p className="text-sm text-[var(--muted)]">
                {isAm
                  ? "በአማርኛ፣ ኦሮምኛ፣ ትግርኛ፣ ሶማልኛ እና እንግሊዝኛ በድምፅ ይጠይቁ።"
                  : "Voice & text guidance in Amharic, Afaan Oromo, Tigrinya, Somali, and English."}
              </p>
            </article>
            <article className="patch-card patch-top-emerald space-y-2.5 p-6">
              <Scale className="h-6 w-6 text-[var(--emerald-text)]" aria-hidden="true" />
              <h3 className="font-display text-xl font-semibold">
                {isAm ? "ፍትሐዊ ዕጣ" : "Verifiable lottery"}
              </h3>
              <p className="text-sm text-[var(--muted)]">
                {isAm
                  ? "የተቆለፈ ዝርዝር እና የሚረጋገጥ SHA-256 ዘር።"
                  : "Drawn once on a frozen roster with an auditable seed anyone can replay."}
              </p>
            </article>
            <article className="patch-card patch-top-indigo space-y-2.5 p-6">
              <ShieldCheck className="h-6 w-6 text-[var(--indigo)]" aria-hidden="true" />
              <h3 className="font-display text-xl font-semibold">
                {isAm ? "የማይቀየር መዝገብ" : "Append-only ledger"}
              </h3>
              <p className="text-sm text-[var(--muted)]">
                {isAm
                  ? "እያንዳንዱ ክፍያ እና ዕጣ በማይቀየር መዝገብ ይቀመጣል።"
                  : "Every payment, holdback, and payout is append-only and reconciled mathematically."}
              </p>
            </article>
            <article className="patch-card patch-top-crimson space-y-2.5 p-6">
              <Lock className="h-6 w-6 text-[var(--crimson)]" aria-hidden="true" />
              <h3 className="font-display text-xl font-semibold">
                {isAm ? "የግል ውይይት" : "Private chat"}
              </h3>
              <p className="text-sm text-[var(--muted)]">
                {isAm
                  ? "ከቡድን አባላት ጋር በግል ወይም በቡድን ይነጋገሩ፣ ማሳወቂያም ይድረስዎት።"
                  : "Direct peer messaging, group threads, announcements, and instant unread badges."}
              </p>
            </article>
          </div>
        </section>
      </main>
    </div>
  );
}
