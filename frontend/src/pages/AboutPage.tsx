import { GraduationCap } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import { LiveClockCorner } from "../components/LiveClockCorner";
import { PublicHeader } from "../components/PublicHeader";
import { Button, WeaveBand } from "../components/ui";

const TEAM = [
  { name: "Amar Abdulmejid", role: "Computer Science Senior Student" },
  { name: "Kaleab Dejene", role: "Computer Science Senior Student" },
  { name: "Kidus Kibrom", role: "Computer Science Senior Student" },
  { name: "Yonas Ajanew", role: "Computer Science Senior Student" },
];

export function AboutPage() {
  const { i18n } = useTranslation();
  const isAm = i18n.language === "am";

  return (
    <div className="min-h-screen bg-[var(--bg)] text-[var(--ink)]">
      <PublicHeader />
      <main className="mx-auto max-w-4xl space-y-8 px-4 py-10 sm:px-6">
        <div className="space-y-2">
          <p className="text-sm font-medium text-[var(--muted)]">
            St. Mary&apos;s University · Addis Ababa, Ethiopia
          </p>
          <h1 className="font-display text-3xl font-semibold sm:text-4xl">
            {isAm ? "ስለ አበባ እቁብ" : "About Abeba Equb"}
          </h1>
          <p className="max-w-prose text-base leading-relaxed text-[var(--muted)]">
            {isAm
              ? "አበባ እቁብ በቅድስት ማርያም ዩኒቨርሲቲ የኮምፒውተር ሳይንስ ተማሪዎች ለመመረቂያ ፕሮጀክት (Senior Year Capstone Project) የተሠራ ዲጂታል እቁብ መድረክ ነው።"
              : "Abeba Equb is our Senior Year Capstone Project at St. Mary's University (Department of Computer Science, Sections B and C, Academic Year 2025–2026). We built it to bring clarity, fairness, and ease of use to Ethiopia's centuries-old Equb tradition."}
          </p>
        </div>

        <WeaveBand />

        <section className="patch-card space-y-3 p-6">
          <div className="flex items-center gap-2.5 text-[var(--ink)]">
            <GraduationCap className="h-5 w-5 text-[var(--indigo)]" />
            <h2 className="font-display text-2xl font-semibold">
              {isAm ? "ለምን ይህን ሠራን?" : "Why we built this"}
            </h2>
          </div>
          <p className="text-base leading-relaxed text-[var(--muted)]">
            {isAm
              ? "ብዙ እቁቦች በማስታወሻ ደብተር ወይም በቻት ስለሚመሩ መረጃ ሊጠፋ፣ ክፍያ ሊዘገይ ወይም አለመግባባት ሊፈጠር ይችላል። አበባ እቁብ ግልጽ ደንብ፣ የሚረጋገጥ ዕጣ እና ለስልክ አጠቃቀም አዲስ የሆኑ ሰዎችም በድምፅ የሚረዱበት Addis AI ያቀርባል።"
              : "Too many real Equbs rely on paper notebooks or crowded chat threads where due dates get missed and trust wears thin. Our goal was honest software that keeps the warmth of Ethiopian community savings while making every contribution, holdback, turn order, and payout easy for everyone to verify."}
          </p>
          <p className="rounded-lg border border-[var(--line)] bg-[var(--bg)]/55 p-4 text-sm text-[var(--muted)]">
            {isAm
              ? "ማሳሰቢያ፦ ይህ የትምህርት ፕሮጀክት (academic prototype) ነው። ሁሉም ክፍያዎች የሙከራ (sandbox) ብቻ ናቸው፤ እውነተኛ ገንዘብ አይንቀሳቀስም።"
              : "Academic notice: This is a senior-year university prototype. All payments shown in the app are simulated sandbox transactions — no real money is held, transferred, or collected."}
          </p>
        </section>

        <section className="space-y-4">
          <h2 className="font-display text-2xl font-semibold">
            {isAm ? "የፕሮጀክቱ ቡድን" : "Project Team"}
          </h2>
          <div className="grid gap-4 sm:grid-cols-2">
            {TEAM.map((member) => (
              <div key={member.name} className="patch-card p-5">
                <div className="font-display text-lg font-semibold text-[var(--ink)]">
                  {member.name}
                </div>
                <div className="mt-0.5 text-sm text-[var(--muted)]">{member.role}</div>
              </div>
            ))}
          </div>
          <p className="text-sm text-[var(--muted)]">
            <strong className="text-[var(--ink)]">{isAm ? "አማካሪ፦" : "Project Advisor:"}</strong> Mr.
            Eshetu Tadesse
          </p>
        </section>

        <div className="flex flex-wrap gap-3 pt-2">
          <Link to="/history">
            <Button variant="secondary">
              {isAm ? "የእቁብን ታሪክ ያንብቡ" : "Read the history of Equb"}
            </Button>
          </Link>
          <Link to="/contact">
            <Button>{isAm ? "ቡድኑን ያግኙ" : "Contact our team"}</Button>
          </Link>
        </div>

        <div className="pt-4">
          <LiveClockCorner />
        </div>
      </main>
    </div>
  );
}
