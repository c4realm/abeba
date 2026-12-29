import { useMutation } from "@tanstack/react-query";
import { Phone } from "lucide-react";
import { useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";

import { LiveClockCorner } from "../components/LiveClockCorner";
import { PublicHeader } from "../components/PublicHeader";
import { Button, ErrorBanner, SuccessBanner, WeaveBand } from "../components/ui";
import { ApiError, apiRequest } from "../lib/api";

// Team names from README.md with clearly generated placeholder contact numbers.
const TEAM_CONTACTS = [
  { name: "Amar Abdulmejid", phone: "+251 900 100 001", note: "Team member (demo number)" },
  { name: "Kaleab Dejene", phone: "+251 900 100 002", note: "Team member (demo number)" },
  { name: "Kidus Kibrom", phone: "+251 900 100 003", note: "Team member (demo number)" },
  { name: "Yonas Ajanew", phone: "+251 900 100 004", note: "Team member (demo number)" },
];

export function ContactPage() {
  const { i18n } = useTranslation();
  const isAm = i18n.language === "am";

  const [name, setName] = useState("");
  const [phone, setPhone] = useState("");
  const [email, setEmail] = useState("");
  const [category, setCategory] = useState("complaint");
  const [message, setMessage] = useState("");
  const [doneMsg, setDoneMsg] = useState<string | null>(null);

  const submitMutation = useMutation({
    mutationFn: (e: FormEvent) => {
      e.preventDefault();
      return apiRequest<{ detail: string }>("/api/v1/public/contact/", {
        method: "POST",
        skipAuthRefresh: true,
        body: {
          name: name.trim(),
          phone: phone.trim(),
          email: email.trim(),
          category,
          message: message.trim(),
        },
      });
    },
    onSuccess: (res) => {
      setDoneMsg(res.detail);
      setName("");
      setPhone("");
      setEmail("");
      setMessage("");
    },
  });

  return (
    <div className="min-h-screen bg-[var(--bg)] text-[var(--ink)]">
      <PublicHeader />
      <main className="mx-auto max-w-5xl space-y-8 px-4 py-10 sm:px-6">
        <div className="space-y-2">
          <h1 className="font-display text-3xl font-semibold sm:text-4xl">
            {isAm ? "አግኙን / ቅሬታ ያቅርቡ" : "Contact Us & Complaints"}
          </h1>
          <p className="max-w-prose text-base text-[var(--muted)]">
            {isAm
              ? "ጥያቄ፣ ቅሬታ፣ አስተያየት ወይም የትብብር ሀሳብ ካለዎት ይጻፉልን — ቡድናችን በአክብሮት ይመልሳል።"
              : "Have a complaint, question, bug report, or idea to share? Send a message straight to the student team — we read every note."}
          </p>
        </div>

        <WeaveBand />

        <div className="grid gap-6 lg:grid-cols-[1.2fr_0.9fr]">
          <form onSubmit={(e) => submitMutation.mutate(e)} className="patch-card space-y-4 p-6">
            {doneMsg && <SuccessBanner message={doneMsg} />}
            {submitMutation.isError && (
              <ErrorBanner
                message={
                  submitMutation.error instanceof ApiError
                    ? submitMutation.error.message
                    : "Could not send your message. Please try again."
                }
              />
            )}

            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label htmlFor="c-name" className="mb-1 block text-sm font-semibold">
                  {isAm ? "ሙሉ ስም" : "Your name"}
                </label>
                <input
                  id="c-name"
                  type="text"
                  required
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  className="min-h-[44px] w-full rounded-lg border border-[var(--line)] bg-[var(--bg)]/45 px-3 text-base"
                />
              </div>
              <div>
                <label htmlFor="c-cat" className="mb-1 block text-sm font-semibold">
                  {isAm ? "ጉዳይ" : "Topic"}
                </label>
                <select
                  id="c-cat"
                  value={category}
                  onChange={(e) => setCategory(e.target.value)}
                  className="min-h-[44px] w-full rounded-lg border border-[var(--line)] bg-[var(--bg)]/45 px-3 text-base"
                >
                  <option value="complaint">{isAm ? "ቅሬታ" : "Complaint"}</option>
                  <option value="question">{isAm ? "ጥያቄ" : "Question"}</option>
                  <option value="support">{isAm ? "የድጋፍ ጥያቄ" : "Support / Server & API"}</option>
                  <option value="partnership">{isAm ? "ትብብር" : "Partnership"}</option>
                  <option value="technical">{isAm ? "ቴክኒካዊ ችግር" : "Technical issue"}</option>
                </select>
              </div>
            </div>

            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label htmlFor="c-phone" className="mb-1 block text-sm font-semibold">
                  {isAm ? "ስልክ (አማራጭ)" : "Phone (optional)"}
                </label>
                <input
                  id="c-phone"
                  type="tel"
                  placeholder="+2519…"
                  value={phone}
                  onChange={(e) => setPhone(e.target.value)}
                  className="min-h-[44px] w-full rounded-lg border border-[var(--line)] bg-[var(--bg)]/45 px-3 text-base"
                />
              </div>
              <div>
                <label htmlFor="c-email" className="mb-1 block text-sm font-semibold">
                  {isAm ? "ኢሜይል (አማራጭ)" : "Email (optional)"}
                </label>
                <input
                  id="c-email"
                  type="email"
                  placeholder="you@example.com"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="min-h-[44px] w-full rounded-lg border border-[var(--line)] bg-[var(--bg)]/45 px-3 text-base"
                />
              </div>
            </div>

            <div>
              <label htmlFor="c-msg" className="mb-1 block text-sm font-semibold">
                {isAm ? "መልዕክትዎ" : "Message"}
              </label>
              <textarea
                id="c-msg"
                rows={4}
                required
                minLength={5}
                maxLength={2000}
                value={message}
                onChange={(e) => setMessage(e.target.value)}
                placeholder={isAm ? "ዝርዝሩን እዚህ ይጻፉ…" : "Tell us how we can help…"}
                className="w-full rounded-lg border border-[var(--line)] bg-[var(--bg)]/45 p-3 text-base"
              />
            </div>

            <Button type="submit" disabled={submitMutation.isPending} className="w-full sm:w-auto">
              {submitMutation.isPending
                ? isAm
                  ? "በመላክ ላይ…"
                  : "Sending…"
                : isAm
                  ? "መልዕክት ላክ"
                  : "Send message"}
            </Button>
          </form>

          <aside className="space-y-4">
            <div className="patch-card space-y-3 p-6">
              <h2 className="font-display text-xl font-semibold">
                {isAm ? "የቡድናችን አባላት" : "Reach our team"}
              </h2>
              <p className="text-xs text-[var(--muted)]">
                St. Mary&apos;s University · Computer Science (2025–2026) · Advisor: Mr. Eshetu
                Tadesse. Phone numbers below are placeholder demo numbers.
              </p>
              <ul className="space-y-2.5">
                {TEAM_CONTACTS.map((member) => (
                  <li
                    key={member.name}
                    className="flex items-center justify-between gap-2 rounded-lg border border-[var(--line)] bg-[var(--bg)]/40 px-3.5 py-2.5 text-sm"
                  >
                    <div>
                      <div className="font-semibold text-[var(--ink)]">{member.name}</div>
                      <div className="text-xs text-[var(--muted)]">{member.note}</div>
                    </div>
                    <span className="inline-flex items-center gap-1 font-mono text-xs font-semibold text-[var(--ink)]">
                      <Phone className="h-3.5 w-3.5 text-[var(--muted)]" />
                      {member.phone}
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          </aside>
        </div>

        <div className="pt-4">
          <LiveClockCorner />
        </div>
      </main>
    </div>
  );
}
