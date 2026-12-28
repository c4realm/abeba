import { useMutation, useQuery } from "@tanstack/react-query";
import { Bot, Send } from "lucide-react";
import { useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";

import { Button, ErrorBanner, StatusBadge, WeaveBand } from "../components/ui";
import { ApiError, apiRequest } from "../lib/api";
import type { AssistantStatus } from "../types/api";

interface ChatMessage {
  role: "user" | "assistant";
  text: string;
}

export function AssistantPage() {
  const { i18n } = useTranslation();
  const isAm = i18n.language === "am";
  const [prompt, setPrompt] = useState("");
  const [messages, setMessages] = useState<ChatMessage[]>([]);

  const statusQuery = useQuery({
    queryKey: ["assistant-status"],
    queryFn: () => apiRequest<AssistantStatus>("/api/v1/assistant/status/"),
  });

  const chatMutation = useMutation({
    mutationFn: (q: string) =>
      apiRequest<{ reply: string; language: string; provider: string }>("/api/v1/assistant/chat/", {
        method: "POST",
        body: { prompt: q, language: isAm ? "am" : "en" },
      }),
    onSuccess: (res, sent) => {
      setMessages((prev) => [
        ...prev,
        { role: "user", text: sent },
        { role: "assistant", text: res.reply },
      ]);
      setPrompt("");
    },
  });

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (!prompt.trim()) return;
    chatMutation.mutate(prompt.trim());
  };

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="flex items-center gap-2 font-display text-3xl font-semibold">
            <Bot className="h-7 w-7 text-[var(--indigo)]" />
            {isAm ? "አበባ ረዳት (Addis AI)" : "Abeba Assistant (Addis AI)"}
          </h1>
          <p className="mt-1 text-sm text-[var(--muted)]">
            {isAm
              ? "ስለ እቁብ ደንቦች፣ ክፍያዎች እና የመድረክ አጠቃቀም ጥያቄ ይጠይቁ።"
              : "Ask questions about Equb rules, payouts, schedules, and platform fees. Grounded in the Charter."}
          </p>
        </div>
        {statusQuery.data && (
          <StatusBadge
            value={statusQuery.data.configured ? "active" : "pending"}
            label={statusQuery.data.configured ? "Configured" : "Not configured"}
          />
        )}
      </div>

      <WeaveBand />

      {statusQuery.data && !statusQuery.data.configured && (
        <div className="patch-card patch-top-ochre p-4 text-sm text-[var(--ink)]">
          <p className="font-semibold">
            {isAm ? "የAddis AI ቁልፍ ገና አልተሞላም" : "Addis AI backend key not configured yet"}
          </p>
          <p className="mt-1 text-[var(--muted)]">{statusQuery.data.note}</p>
        </div>
      )}

      {chatMutation.isError && (
        <ErrorBanner
          message={
            chatMutation.error instanceof ApiError
              ? chatMutation.error.message
              : "Could not reach assistant."
          }
        />
      )}

      <div className="patch-card space-y-4 p-5">
        <div className="min-h-[220px] space-y-3">
          {messages.length === 0 ? (
            <p className="text-sm text-[var(--muted)]">
              {isAm
                ? "ምሳሌ፦ «የመያዣ መጠኑ ስንት ነው?» ወይም «የ2% ዓመታዊ ክፍያ እንዴት ይሰላል?»"
                : "Try asking: “How do holdbacks work?” or “What is the difference between the 2% early premium and annual commission?”"}
            </p>
          ) : (
            messages.map((m, i) => (
              <div
                key={i}
                className={`rounded-lg p-3.5 text-sm ${
                  m.role === "user"
                    ? "ml-8 bg-[var(--indigo)] text-[var(--on-fill)]"
                    : "mr-8 border border-[var(--line)] bg-[var(--bg)]/50 text-[var(--ink)]"
                }`}
              >
                <div className="mb-1 text-xs font-semibold opacity-75">
                  {m.role === "user" ? "You" : "Abeba Assistant"}
                </div>
                <p className="whitespace-pre-wrap">{m.text}</p>
              </div>
            ))
          )}
        </div>

        <form
          onSubmit={handleSubmit}
          className="flex flex-col gap-2.5 border-t border-[var(--line)] pt-4 sm:flex-row"
        >
          <input
            type="text"
            maxLength={1000}
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
            placeholder={isAm ? "ጥያቄዎን እዚህ ይጻፉ…" : "Ask about Abeba Equb rules…"}
            className="min-h-[44px] flex-1 rounded-md border border-[var(--line)] bg-[var(--bg)]/45 px-3 text-sm"
          />
          <Button
            type="submit"
            disabled={chatMutation.isPending || !prompt.trim() || !statusQuery.data?.configured}
          >
            <Send className="h-4 w-4" />
            {chatMutation.isPending ? "Sending…" : isAm ? "ላክ" : "Ask"}
          </Button>
        </form>
      </div>
    </div>
  );
}
