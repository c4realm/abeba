import { Database, HeartHandshake, Server, Sparkles } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import { LiveClockCorner } from "../components/LiveClockCorner";
import { PublicHeader } from "../components/PublicHeader";
import { Button, WeaveBand } from "../components/ui";

export function SupportPage() {
  const { i18n } = useTranslation();
  const isAm = i18n.language === "am";

  return (
    <div className="min-h-screen bg-[var(--bg)] text-[var(--ink)]">
      <PublicHeader />
      <main className="mx-auto max-w-4xl space-y-8 px-4 py-10 sm:px-6">
        <div className="space-y-2">
          <h1 className="font-display text-3xl font-semibold sm:text-4xl">
            {isAm ? "የሰርቨር እና የAPI ወጪ ድጋፍ" : "Support Server & API Costs"}
          </h1>
          <p className="max-w-prose text-base leading-relaxed text-[var(--muted)]">
            {isAm
              ? "አበባ እቁብ በዩኒቨርሲቲ ተማሪዎች የተሠራ ነፃ የመመረቂያ ፕሮጀክት ነው። ሰርቨሩ፣ ዳታቤዙ እና Addis AI በሥራ ላይ እንዲቆዩ የእርስዎ ድጋፍ ይረዳል።"
              : "Abeba Equb is built by four Computer Science seniors at St. Mary's University. Keeping hosting, databases, and Addis AI voice services running carries modest monthly cloud costs."}
          </p>
        </div>

        <WeaveBand />

        <div className="grid gap-4 sm:grid-cols-3">
          <div className="patch-card space-y-2 p-5">
            <Server className="h-5 w-5 text-[var(--indigo)]" />
            <h2 className="font-display text-lg font-semibold">
              {isAm ? "ሰርቨር እና ማስተናገጃ" : "Hosting & TLS"}
            </h2>
            <p className="text-sm text-[var(--muted)]">
              {isAm
                ? "የDjango API እና የReact ድረ-ገጽ ደህንነቱ የተጠበቀ 24/7 ማስተናገጃ።"
                : "Backend API hosting, frontend deployment, domain, and HTTPS security."}
            </p>
          </div>
          <div className="patch-card space-y-2 p-5">
            <Database className="h-5 w-5 text-[var(--emerald-text)]" />
            <h2 className="font-display text-lg font-semibold">
              {isAm ? "PostgreSQL ዳታቤዝ" : "PostgreSQL Database"}
            </h2>
            <p className="text-sm text-[var(--muted)]">
              {isAm
                ? "የማይቀየሩ የመዝገብ እና የኦዲት ሰንጠረዦች ደህንነቱ የተጠበቀ ማከማቻ።"
                : "Managed Postgres storage, backups, and append-only audit triggers."}
            </p>
          </div>
          <div className="patch-card space-y-2 p-5">
            <Sparkles className="h-5 w-5 text-[var(--terracotta)]" />
            <h2 className="font-display text-lg font-semibold">
              {isAm ? "የAddis AI እና የድምፅ API" : "Addis AI & Voice API"}
            </h2>
            <p className="text-sm text-[var(--muted)]">
              {isAm
                ? "በአማርኛ፣ ኦሮምኛ፣ ትግርኛ እና ሌሎች ቋንቋዎች የድምፅ እና የጽሑፍ ረዳት።"
                : "Text, speech-to-text, and voice generation usage across Ethiopian languages."}
            </p>
          </div>
        </div>

        <section className="patch-card space-y-3 p-6">
          <div className="flex items-center gap-2">
            <HeartHandshake className="h-5 w-5 text-[var(--indigo)]" />
            <h2 className="font-display text-xl font-semibold">
              {isAm ? "እንዴት መደገፍ ይቻላል?" : "How to help"}
            </h2>
          </div>
          <p className="text-sm text-[var(--muted)]">
            {isAm
              ? "በአሁኑ ጊዜ የትምህርት ሙከራ ስለሆነ ምንም ቀጥተኛ የኦንላይን ክፍያ መሰብሰቢያ አልተከፈተም። በአገልግሎት ክሬዲት፣ በአስተያየት ወይም በፕሮጀክቱ ላይ በመተባበር መደገፍ ከፈለጉ እባክዎ በአግኙን ገጽ ያነጋግሩን።"
              : "Because this is an academic capstone prototype, no live online donation or payment collection is turned on here. If you would like to contribute cloud credits, API sponsorship, testing feedback, or mentorship, please reach out to our team directly."}
          </p>
          <div className="pt-1">
            <Link to="/contact">
              <Button>{isAm ? "ቡድኑን ያግኙ" : "Reach out to support"}</Button>
            </Link>
          </div>
        </section>

        <div className="pt-4">
          <LiveClockCorner />
        </div>
      </main>
    </div>
  );
}
