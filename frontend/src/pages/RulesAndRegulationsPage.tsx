import { useQuery } from "@tanstack/react-query";
import { ArrowLeft, BookOpen, Lock, Scale, ShieldCheck } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import { AbebaLogo, WeaveBand } from "../components/ui";
import { apiRequest } from "../lib/api";

interface PublicRulesResponse {
  charter: {
    grace_days: number;
    cure_days: number;
    fee_rate: string;
    fee_cap: string;
    premium_rate: string;
    holdback_rates: { early: string; middle: string; late: string };
  };
  eligibility: { min_age: number; verified_email_required: boolean };
  platform_commission: {
    annual_rate: string;
    collection_enabled: boolean;
    note: string;
  };
}

export function RulesAndRegulationsPage() {
  const { i18n } = useTranslation();
  const isAm = i18n.language === "am";

  const rulesQuery = useQuery({
    queryKey: ["public-rules"],
    queryFn: () => apiRequest<PublicRulesResponse>("/api/v1/public/rules/"),
  });

  const rules = rulesQuery.data?.charter;
  const comm = rulesQuery.data?.platform_commission;

  return (
    <div className="min-h-screen bg-[var(--bg)] text-[var(--ink)]">
      <header className="sticky top-0 z-20 border-b border-[var(--line)] bg-[var(--card)]/95 backdrop-blur">
        <WeaveBand className="rounded-none h-[6px]" />
        <div className="mx-auto flex max-w-4xl items-center justify-between gap-3 px-4 py-3">
          <Link to="/" className="flex items-center gap-2 no-underline">
            <AbebaLogo size={32} />
            <span className="font-display text-lg font-semibold text-[var(--ink)]">
              አበባ · Abeba Equb
            </span>
          </Link>
          <Link
            to="/"
            className="inline-flex min-h-[40px] items-center gap-1.5 text-sm font-semibold text-[var(--indigo)] hover:underline"
          >
            <ArrowLeft className="h-4 w-4" />
            {isAm ? "ተመለስ" : "Back"}
          </Link>
        </div>
      </header>

      <main className="mx-auto max-w-4xl space-y-6 px-4 py-8">
        <div>
          <h1 className="font-display text-3xl font-semibold sm:text-4xl">
            {isAm ? "እቁብ እንዴት ይሰራል — ደንቦች እና ግልጽነት" : "How Abeba Equb Works & Rules"}
          </h1>
          <p className="mt-2 text-base text-[var(--muted)]">
            {isAm
              ? "እቁብ ከመቀላቀልዎ በፊት ሁሉንም ህጎች፣ ክፍያዎች እና የግላዊነት መብቶች በግልጽ ይረዱ።"
              : "Plain-language guide to eligibility, payouts, late payments, platform fees, and privacy before you join any group."}
          </p>
        </div>

        <WeaveBand />

        <div className="grid gap-5 md:grid-cols-2">
          <section className="patch-card patch-top-indigo space-y-2 p-5">
            <h2 className="flex items-center gap-2 font-display text-xl font-semibold">
              <BookOpen className="h-5 w-5 text-[var(--indigo)]" />
              {isAm ? "እቁብ ምንድን ነው?" : "What is Equb?"}
            </h2>
            <p className="text-sm text-[var(--muted)]">
              {isAm
                ? "እቁብ አባላት በተወሰነ ጊዜ እኩል ገንዘብ የሚያዋጡበትና በየዙሩ አንድ አባል ጠቅላላውን ገንዘብ የሚወስድበት ባህላዊ የኢትዮጵያ የቁጠባ ሥርዓት ነው።"
                : "Equb is Ethiopia’s traditional rotating savings circle. Every member contributes an equal amount on a schedule (weekly, biweekly, or monthly), and one member receives the pooled pot each round."}
            </p>
          </section>

          <section className="patch-card patch-top-emerald space-y-2 p-5">
            <h2 className="flex items-center gap-2 font-display text-xl font-semibold">
              <ShieldCheck className="h-5 w-5 text-[var(--emerald-text)]" />
              {isAm ? "ብቁነት እና ደንብ መቀበል" : "Eligibility & Frozen Rules"}
            </h2>
            <ul className="list-disc space-y-1 pl-5 text-sm text-[var(--muted)]">
              <li>
                {isAm
                  ? "ቢያንስ 18 ዓመት ዕድሜ እና የተረጋገጠ ኢሜይል ያስፈልጋል።"
                  : "Minimum age 18+ and a verified email address."}
              </li>
              <li>
                {isAm
                  ? "እያንዳንዱ የቡድን ደንብ በSHA-256 ተቆልፎ በአባላት ይቀበላል።"
                  : "Group terms are versioned, hashed (SHA-256), and frozen when the group locks."}
              </li>
              <li>
                {isAm
                  ? "አዲስ አደራጆች እስከ 10 አባላት እና 3 ክፍት እቁቦች መፍጠር ይችላሉ።"
                  : "New organizers can create groups up to 10 members and keep up to 3 open groups."}
              </li>
            </ul>
          </section>
        </div>

        <section className="patch-card patch-top-ochre space-y-3 p-6">
          <h2 className="flex items-center gap-2 font-display text-2xl font-semibold">
            <Scale className="h-5 w-5 text-[var(--indigo)]" />
            {isAm ? "ተራ፣ መያዣ እና የዘገየ ክፍያ" : "Payout Turns, Holdbacks & Late Payments"}
          </h2>
          <dl className="grid gap-3 text-sm sm:grid-cols-2">
            <div className="rounded-lg border border-[var(--line)] bg-[var(--bg)]/45 p-3.5">
              <dt className="font-semibold text-[var(--ink)]">
                {isAm ? "የመያዣ መጠን (Holdback)" : "Holdback by tier"}
              </dt>
              <dd className="mt-1 text-[var(--muted)]">
                {rules
                  ? `Early: ${Number(rules.holdback_rates.early) * 100}% · Middle: ${Number(rules.holdback_rates.middle) * 100}% · Late: ${Number(rules.holdback_rates.late) * 100}%`
                  : "Early: 30% · Middle: 10% · Late: 0%"}{" "}
                ({isAm ? "በዋስ ሊተካ ይችላል" : "can be replaced by an accepted guarantor"}).
              </dd>
            </div>
            <div className="rounded-lg border border-[var(--line)] bg-[var(--bg)]/45 p-3.5">
              <dt className="font-semibold text-[var(--ink)]">
                {isAm ? "የእፎይታ እና የማስተካከያ ጊዜ" : "Grace & overdue policy"}
              </dt>
              <dd className="mt-1 text-[var(--muted)]">
                {rules
                  ? `${rules.grace_days}-day grace (no fee) · One-time fee ${Number(rules.fee_rate) * 100}% (cap ${Number(rules.fee_cap) * 100}%) · ${rules.cure_days}-day cure notice.`
                  : "2-day grace (no fee) · One-time 5% overdue fee (10% cap) · 3-day cure window."}
              </dd>
            </div>
            <div className="rounded-lg border border-[var(--line)] bg-[var(--bg)]/45 p-3.5">
              <dt className="font-semibold text-[var(--ink)]">
                {isAm ? "የቀደመ ተረኛ 2% ፕሪሚየም" : "2% Early-Recipient Equb Premium"}
              </dt>
              <dd className="mt-1 text-[var(--muted)]">
                {isAm
                  ? "ቀደም ብለው የሚወስዱ አባላት ከጠቅላላው ገንዘብ 2% ለዘግይተው ለሚወስዱ አባላት (ያልተከፈለ ዕዳ ለሌላቸው) ይጋራል።"
                  : "Paid inside the group pot by Early-tier recipients and shared among Late-tier members with no uncured default."}
              </dd>
            </div>
            <div className="rounded-lg border border-[var(--line)] bg-[var(--bg)]/45 p-3.5">
              <dt className="font-semibold text-[var(--ink)]">
                {isAm ? "ዓመታዊ 2% የመድረክ አገልግሎት ክፍያ" : "2% Annual Platform Service Commission"}
              </dt>
              <dd className="mt-1 text-[var(--muted)]">
                {isAm
                  ? "ይህ ከቀደመ ተረኛ ፕሪሚየም የተለየ ነው። በ12 ወር ውስጥ ከተከፈሉ ትክክለኛ መዋጮዎች ብቻ ይሰላል። አሁን ላይ ክፍያ መሰብሰቡ ቆሟል።"
                  : `Separate from the 2% early-recipient premium. Calculated strictly on settled, unreversed member contributions over 12 months. Current status: ${comm?.collection_enabled ? "Enabled" : "Preview only (collection disabled pending legal review)"}.`}
              </dd>
            </div>
          </dl>
        </section>

        <section className="patch-card patch-top-crimson space-y-2 p-5">
          <h2 className="flex items-center gap-2 font-display text-xl font-semibold">
            <Lock className="h-5 w-5 text-[var(--crimson)]" />
            {isAm ? "የግል መረጃ ጥበቃ እና ቅሬታ" : "Data Protection, Privacy & Disputes"}
          </h2>
          <p className="text-sm text-[var(--muted)]">
            {isAm
              ? "አበባ አስፈላጊውን መረጃ ብቻ ይይዛል፣ የውል ስምምነትንና የመረጃ ፈቃድን ይለያል። ማንኛውም ቅሬታ የቅጣት ሰዓቱን ያቆማል እና በገለልተኛ አስተዳዳሪ ይፈታል።"
              : "Abeba minimizes personal data collection (aligned with Personal Data Protection Proclamation No. 1321/2024 principles; formal legal review pending). Terms acceptance is kept distinct from identity consent. Opening a dispute pauses the overdue clock until an admin resolves it with a recorded reason."}
          </p>
        </section>
      </main>
    </div>
  );
}
