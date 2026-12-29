import { BookOpen } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import { LiveClockCorner } from "../components/LiveClockCorner";
import { PublicHeader } from "../components/PublicHeader";
import { Button, WeaveBand } from "../components/ui";

export function HistoryPage() {
  const { i18n } = useTranslation();
  const isAm = i18n.language === "am";

  return (
    <div className="min-h-screen bg-[var(--bg)] text-[var(--ink)]">
      <PublicHeader />
      <main className="mx-auto max-w-4xl space-y-8 px-4 py-10 sm:px-6">
        <div className="space-y-2">
          <h1 className="font-display text-3xl font-semibold sm:text-4xl">
            {isAm ? "የእቁብ ታሪክ እና ለቀጣዩ ትውልድ ትምህርት" : "The History of Equb"}
          </h1>
          <p className="max-w-prose text-base leading-relaxed text-[var(--muted)]">
            {isAm
              ? "እቁብ እንዴት ተፈጠረ? እንዴት የኢትዮጵያን ንግድ እና ቤተሰብ ደገፈ? ወጣቶች ምን ሊማሩበት ይችላሉ?"
              : "Grounded in Ethiopian economic and anthropological scholarship — how a mutual-aid tradition financed generations, and what young people can carry forward."}
          </p>
        </div>

        <WeaveBand />

        <div className="overflow-hidden rounded-2xl border border-[var(--line)] bg-[var(--card)]">
          <img
            src="/assets/equb-gathering.jpg"
            alt="Traditional Ethiopian artwork depicting community gathering and shared trust"
            loading="lazy"
            className="h-64 w-full object-cover sm:h-80"
          />
        </div>

        <article className="space-y-6 text-base leading-relaxed text-[var(--ink)]/90">
          <section className="patch-card space-y-2.5 p-6">
            <h2 className="font-display text-2xl font-semibold">
              {isAm ? "1. የገጠር ሥር እና የጋራ መተጋገዝ" : "1. Rural mutual-aid roots"}
            </h2>
            <p className="text-[var(--muted)]">
              {isAm
                ? "የታሪክ እና የሰብአዊ ጥናት ምሁራን እንደሚያመለክቱት፣ እቁብ በገጠር ከሚገኙ የዝምድና እና የጎረቤት የመተጋገዝ ሥርዓቶች (በተለይ በጉራጌ ማህበረሰብ ውስጥ) መሠረቱን ያደረገ ነው።"
                : "Ethiopian historians and anthropologists trace the institutional roots of Equb (also spelled Iqqub or Ekub) to rural kinship and neighborhood mutual-aid networks — notably documented among the Gurage community — where households pooled labor and resources long before modern banks existed."}
            </p>
          </section>

          <section className="patch-card space-y-2.5 p-6">
            <h2 className="font-display text-2xl font-semibold">
              {isAm
                ? "2. የ19ኛው ክፍለ ዘመን መጨረሻ እና የ1930ዎቹ ከተማ ዕድገት"
                : "2. Urban growth in the late 19th century & 1930s"}
            </h2>
            <p className="text-[var(--muted)]">
              {isAm
                ? "በአፄ ምኒልክ ዘመን ወደ አዲስ አበባ እና ሌሎች ከተሞች የፈለሱ ነጋዴዎችና ሠራተኞች የመነሻ ካፒታል እጥረትን ለመፍታት ይህንን የገጠር ትብብር ወደ ገንዘብ ቁጠባ (እቁብ) ቀየሩት። በ1930ዎቹ በስፋት ተመዝግቦ ተደራጀ።"
                : "As migration to Addis Ababa accelerated in the late 19th century, merchants and workers adapted village cooperative habits into rotating cash pools to overcome capital scarcity. Scholars pinpoint the 1930s as the pivotal decade when Equb became widely documented and systematized in Ethiopian urban life."}
            </p>
          </section>

          <section className="patch-card space-y-2.5 p-6">
            <h2 className="font-display text-2xl font-semibold">
              {isAm
                ? "3. በጣሊያን ወረራ ዘመን (1935–1941) የታየው ጽናት"
                : "3. Resilience during the 1935–1941 occupation"}
            </h2>
            <p className="text-[var(--muted)]">
              {isAm
                ? "በወረራው ወቅት መደበኛ ባንኮች ለአብዛኛው ሕዝብ ተደራሽ ስላልነበሩና ንግድ ከአራዳ ወደ መርካቶ ሲዛወር፣ እቁብ ለኢትዮጵያውያን ነጋዴዎች ዋነኛ የራስ-አገዝ የገንዘብ ምንጭ ሆኖ አገልግሏል።"
                : "During the socio-economic disruption of the Italian occupation (1935–1941) and the shift of commerce from Arada toward Merkato, formal banking remained largely inaccessible to local traders. Equb gave merchants independent, interest-free startup capital built entirely on community trust."}
            </p>
          </section>

          <section className="patch-card space-y-3 p-6">
            <h2 className="font-display text-2xl font-semibold">
              {isAm ? "ቀጣዩ ትውልድ ከእቁብ ምን ይማራል?" : "What the next generation can learn"}
            </h2>
            <ul className="list-disc space-y-2 pl-5 text-[var(--muted)]">
              <li>
                <strong className="text-[var(--ink)]">
                  {isAm ? "የቁጠባ ዲሲፕሊን፦" : "Consistent discipline:"}
                </strong>{" "}
                {isAm
                  ? "ትናንሽ እና ተከታታይ መዋጮዎች በጊዜ ሂደት ትልቅ ካፒታል ይሆናሉ።"
                  : "Small, regular commitments turn into meaningful capital without waiting for luck."}
              </li>
              <li>
                <strong className="text-[var(--ink)]">
                  {isAm ? "ያለ ወለድ መተጋገዝ፦" : "Community over predatory debt:"}
                </strong>{" "}
                {isAm
                  ? "ማህበረሰቡ በራሱ መተማመን እርስ በርሱ መረዳዳት ይችላል።"
                  : "Peers can fund education, small businesses, and life goals together with fairness."}
              </li>
              <li>
                <strong className="text-[var(--ink)]">
                  {isAm ? "ግልጽነት መተማመንን ያጠናክራል፦" : "Transparency protects trust:"}
                </strong>{" "}
                {isAm
                  ? "ጥሩ ባህልን ከዘመናዊ ግልጽ መዝገብ ጋር ማጣመር አለመግባባትን ያስቀራል።"
                  : "Pairing heritage trust with clear, written, tamper-evident records keeps friendships strong."}
              </li>
            </ul>
          </section>

          <section className="rounded-xl border border-[var(--line)] bg-[var(--card)] p-5 text-sm text-[var(--muted)]">
            <h3 className="mb-2 flex items-center gap-2 font-semibold text-[var(--ink)]">
              <BookOpen className="h-4 w-4 text-[var(--indigo)]" />
              {isAm ? "የተረጋገጡ ምንጮች" : "Verified academic references"}
            </h3>
            <ul className="space-y-1.5 pl-4 list-disc">
              <li>
                Pankhurst, R. &amp; Endreas Eshete (1958). &ldquo;Self-help in Ethiopia.&rdquo;{" "}
                <em>Ethiopia Observer</em>.
              </li>
              <li>
                Aredo, D. (1993 / 2004).{" "}
                <em>
                  The Informal and Semi-Formal Financial Sectors in Ethiopia: A Study of the Iqqub,
                  Iddir, and Savings and Credit Co-operatives.
                </em>{" "}
                African Economic Research Consortium (AERC).
              </li>
              <li>
                Schaefer, C. G. H. &amp; Amsalu Aklilu (2005). &ldquo;ʿƎqqub.&rdquo;{" "}
                <em>Encyclopaedia Aethiopica</em>, Vol. 2, Harrassowitz Verlag.
              </li>
              <li>
                Nida, M. (2006 / 2022). Anthropological studies on Gurage migration,
                entrepreneurship, and the transplantation of village cooperative structures into
                Equb networks.
              </li>
            </ul>
          </section>
        </article>

        <div className="flex flex-wrap gap-3">
          <Link to="/about">
            <Button variant="secondary">{isAm ? "ስለ ቡድኑ" : "About our team"}</Button>
          </Link>
          <Link to="/register">
            <Button>{isAm ? "አበባ እቁብን ይቀላቀሉ" : "Start exploring Abeba"}</Button>
          </Link>
        </div>

        <div className="pt-4">
          <LiveClockCorner />
        </div>
      </main>
    </div>
  );
}
