import { ArrowRight, BookOpen, Pause, Play } from "lucide-react";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import { LiveClockCorner } from "../components/LiveClockCorner";
import { PublicHeader } from "../components/PublicHeader";
import { WeaveBand } from "../components/ui";

const HERO_SLIDES = [
  {
    src: "/assets/adey-abeba.jpg",
    alt: "Golden Adey Abeba flowers (Bidens macroptera) blooming in Ethiopia",
    captionEn: "Adey Abeba · A new season of saving together",
    captionAm: "አደይ አበባ · አብሮ የመቆጠብ አዲስ ምዕራፍ",
  },
  {
    src: "/assets/equb-gathering.jpg",
    alt: "Traditional Ethiopian artwork showing a community gathered together",
    captionEn: "Rooted in neighborhood trust across Ethiopia",
    captionAm: "በኢትዮጵያ የማህበረሰብ መተማመን ላይ የቆመ",
  },
  {
    src: "/assets/community-market.jpg",
    alt: "Ethiopian women gathered at a vibrant local market",
    captionEn: "Simple for everyday people, clear for every round",
    captionAm: "ለሁሉም ሰው ቀላል፣ በየዙሩ ግልጽ",
  },
  {
    src: "/assets/heritage-smile.jpg",
    alt: "Warm Ethiopian heritage portrait",
    captionEn: "Save together, bloom together",
    captionAm: "አብረን እንቆጥብ፣ አብረን እናብብ",
  },
  {
    src: "/assets/birr-savings.webp",
    alt: "Hands counting Ethiopian Birr banknotes",
    captionEn: "Every Birr recorded transparently",
    captionAm: "እያንዳንዱ ብር በግልጽ ይመዘገባል",
  },
];

export function LandingPage() {
  const { t, i18n } = useTranslation();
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
    }, 6800);
    return () => window.clearInterval(id);
  }, [paused]);

  const currentSlide = HERO_SLIDES[slideIdx];

  return (
    <div className="min-h-screen bg-[var(--bg)] text-[var(--ink)]">
      <PublicHeader />

      <main>
        {/* Clean, warm, full-bleed moving cultural background gallery (mesob image removed) */}
        <section
          className="relative h-[500px] overflow-hidden border-b border-[var(--line)] sm:h-[580px]"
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

          {/* Calm editorial dark scrim so text stays easy to read */}
          <div
            className="absolute inset-0"
            style={{
              background:
                "linear-gradient(108deg, rgba(24,18,22,0.88) 0%, rgba(24,18,22,0.68) 54%, rgba(24,18,22,0.34) 100%)",
            }}
            aria-hidden="true"
          />

          <div className="relative z-10 mx-auto flex h-full max-w-7xl flex-col justify-between px-4 py-10 text-[#F9F3E4] sm:px-6 sm:py-14">
            <div className="my-auto max-w-2xl space-y-5">
              <p className="text-sm font-medium tracking-wide text-[#F3EBD6]/85">
                {isAm
                  ? "ቅድስት ማርያም ዩኒቨርሲቲ · የመመረቂያ ፕሮጀክት"
                  : "St. Mary's University · Senior Year Project"}
              </p>

              <h1 className="font-display text-4xl font-semibold leading-[1.12] sm:text-5xl lg:text-6xl">
                {isAm
                  ? "እንደ ቤትዎ የሚሰማዎት ባህላዊ የኢትዮጵያ እቁብ።"
                  : "Equb the way our families know it — clear, fair, and calm."}
              </h1>

              <p className="max-w-xl text-base leading-relaxed text-[#F3EBD6]/90 sm:text-lg">
                {isAm
                  ? "ከሚያውቋቸው ሰዎች ጋር በግል ቡድን ይቆጥቡ። እያንዳንዱ ደንብ፣ ክፍያ እና ዕጣ ግልጽ ነው፤ Addis AI ደግሞ ከታች በቀኝ ጥግ ዝግጁ ነው።"
                  : "Save together with people you trust. Every rule, contribution, and draw stays visible to the whole circle — with Addis AI quietly ready in the bottom-right corner whenever you need a hand."}
              </p>

              <div className="flex flex-wrap items-center gap-3 pt-2">
                <Link
                  to="/register"
                  className="inline-flex min-h-[48px] items-center gap-2 rounded-lg bg-[#E4A81E] px-6 text-base font-semibold text-[#1A1519] transition hover:brightness-95"
                >
                  {t("auth.createAccount")}
                  <ArrowRight className="h-4 w-4" aria-hidden="true" />
                </Link>
                <Link
                  to="/history"
                  className="inline-flex min-h-[48px] items-center gap-2 rounded-lg border border-[#F9F3E4]/75 bg-[#1A1519]/45 px-5 text-base font-medium text-[#F9F3E4] hover:bg-[#1A1519]/70"
                >
                  <BookOpen className="h-4 w-4" aria-hidden="true" />
                  {isAm ? "የእቁብ ታሪክ" : "History of Equb"}
                </Link>
              </div>
            </div>

            <div className="flex flex-wrap items-center justify-between gap-3 pt-4">
              <p className="text-sm text-[#F3EBD6]/85">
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
                      aria-label={`Slide ${idx + 1}`}
                      onClick={() => setSlideIdx(idx)}
                      className={`h-2.5 rounded-full transition-all ${
                        idx === slideIdx
                          ? "w-7 bg-[#E4A81E]"
                          : "w-2.5 bg-[#F9F3E4]/45 hover:bg-[#F9F3E4]/75"
                      }`}
                    />
                  ))}
                </div>
                <button
                  type="button"
                  onClick={() => setPaused((p) => !p)}
                  aria-label={paused ? "Play background slideshow" : "Pause background slideshow"}
                  className="ml-2 inline-flex h-[38px] w-[38px] items-center justify-center rounded-full border border-[#F9F3E4]/50 bg-[#1A1519]/55 text-[#F9F3E4] hover:bg-[#1A1519]/80"
                >
                  {paused ? <Play className="h-4 w-4" /> : <Pause className="h-4 w-4" />}
                </button>
              </div>
            </div>
          </div>
        </section>

        <WeaveBand className="h-[8px] rounded-none" />

        {/* Understated, warm, non-AI-looking 3-column story strip */}
        <section className="mx-auto max-w-7xl px-4 py-12 sm:px-6 sm:py-16">
          <div className="grid gap-8 md:grid-cols-3">
            <div className="space-y-2 border-t-2 border-[var(--line)] pt-5">
              <h2 className="font-display text-2xl font-semibold text-[var(--ink)]">
                {isAm ? "ለቤተሰብ እና ለጓደኞች" : "Built around real relationships"}
              </h2>
              <p className="text-base leading-relaxed text-[var(--muted)]">
                {isAm
                  ? "ማንም ሰው ያለ ግብዣ ኮድ ወደ እቁብዎ አይገባም። አባላት በግል ወይም በቡድን ይነጋገራሉ።"
                  : "Every circle is invite-only, with clear rules accepted by everyone before the first round starts and private chat built right in."}
              </p>
            </div>
            <div className="space-y-2 border-t-2 border-[var(--line)] pt-5">
              <h2 className="font-display text-2xl font-semibold text-[var(--ink)]">
                {isAm ? "ግልጽ ዕጣ፣ የማይቀየር መዝገብ" : "Honest draws and clear records"}
              </h2>
              <p className="text-base leading-relaxed text-[var(--muted)]">
                {isAm
                  ? "ዕጣው አንድ ጊዜ ብቻ ይወጣል፣ ማንም አባል ሊያረጋግጠው ይችላል። እያንዳንዱ ክፍያ ተመዝግቦ ይቀመጣል።"
                  : "Turn order is drawn once on a frozen member list with a logged seed anyone can verify. Financial history is append-only so nothing vanishes."}
              </p>
            </div>
            <div className="space-y-2 border-t-2 border-[var(--line)] pt-5">
              <h2 className="font-display text-2xl font-semibold text-[var(--ink)]">
                {isAm ? "አዲስ ቢሆንብዎትም ቀላል ነው" : "Welcoming for first-time users"}
              </h2>
              <p className="text-base leading-relaxed text-[var(--muted)]">
                {isAm
                  ? "በድምፅ እና በጽሑፍ የሚረዳ Addis AI ከታች በቀኝ ጥግ አለ — በአማርኛ፣ ኦሮምኛ፣ ትግርኛ እና ሌሎች ቋንቋዎች።"
                  : "Not comfortable typing? Tap the Addis AI button in the bottom-right corner anytime to listen or speak in Amharic, Oromo, Tigrinya, Somali, or English."}
              </p>
            </div>
          </div>
        </section>
      </main>

      <footer className="border-t border-[var(--line)] bg-[var(--card)]/70 py-6">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-4 text-sm text-[var(--muted)] sm:px-6">
          <div className="flex flex-wrap items-center gap-4">
            <LiveClockCorner />
            <span>St. Mary&apos;s University · Computer Science Senior Project (2025–2026)</span>
          </div>
          <div className="flex flex-wrap items-center gap-4">
            <Link to="/about" className="hover:text-[var(--ink)]">
              {isAm ? "ስለ እኛ" : "About"}
            </Link>
            <Link to="/history" className="hover:text-[var(--ink)]">
              {isAm ? "ታሪክ" : "History"}
            </Link>
            <Link to="/how-equb-works" className="hover:text-[var(--ink)]">
              {isAm ? "ደንቦች" : "Rules"}
            </Link>
            <Link to="/support" className="hover:text-[var(--ink)]">
              {isAm ? "ድጋፍ" : "Support"}
            </Link>
            <Link to="/contact" className="hover:text-[var(--ink)]">
              {isAm ? "አግኙን" : "Contact"}
            </Link>
          </div>
        </div>
      </footer>
    </div>
  );
}
