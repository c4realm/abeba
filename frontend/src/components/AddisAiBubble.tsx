import { ArrowUpRight, Loader2, MessageSquareText, Mic, Send, X } from "lucide-react";
import { useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import { useAuth } from "../context/useAuth";
import { ApiError, apiRequest } from "../lib/api";

interface QuickTurn {
  role: "user" | "assistant";
  text: string;
}

/**
 * Floating bottom-right Addis AI button (just like modern support assistants).
 * Keeps the header calm and uncluttered while staying one tap away for new users.
 */
export function AddisAiBubble() {
  const { i18n } = useTranslation();
  const { user } = useAuth();
  const isAm = i18n.language === "am";

  const [open, setOpen] = useState(false);
  const [prompt, setPrompt] = useState("");
  const [turns, setTurns] = useState<QuickTurn[]>([]);
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const handleSend = async (e: FormEvent) => {
    e.preventDefault();
    const cleaned = prompt.trim();
    if (!cleaned || loading) return;
    setErr(null);
    setLoading(true);
    try {
      const res = await apiRequest<{ reply: string }>("/api/v1/assistant/chat/", {
        method: "POST",
        body: {
          prompt: cleaned,
          language: isAm ? "am" : "en",
          history: turns.slice(-4).map((t) => ({ role: t.role, content: t.text })),
        },
      });
      setTurns((prev) => [
        ...prev,
        { role: "user", text: cleaned },
        { role: "assistant", text: res.reply },
      ]);
      setPrompt("");
    } catch (error) {
      setErr(error instanceof ApiError ? error.message : "Could not reach Addis AI right now.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="fixed bottom-20 right-4 z-40 flex flex-col items-end gap-2 lg:bottom-5 lg:right-5">
      {open && (
        <div
          role="dialog"
          aria-label="Addis AI assistant"
          className="patch-card flex w-[calc(100vw-2rem)] max-w-[350px] flex-col overflow-hidden border-[var(--line)] shadow-xl"
        >
          <div className="flex items-center justify-between border-b border-[var(--line)] bg-[var(--indigo)] px-4 py-3 text-[var(--on-fill)]">
            <div className="min-w-0">
              <div className="font-display text-base font-semibold leading-tight">Addis AI</div>
              <div className="text-[11px] opacity-85">
                {isAm ? "በአማርኛ፣ ኦሮምኛ፣ ትግርኛ እና ሌሎችም" : "Voice & text guide"}
              </div>
            </div>
            <button
              type="button"
              onClick={() => setOpen(false)}
              aria-label="Close Addis AI"
              className="inline-flex h-[36px] w-[36px] items-center justify-center rounded-md hover:bg-white/15"
            >
              <X className="h-4 w-4" />
            </button>
          </div>

          {!user ? (
            <div className="space-y-3 p-4 text-sm text-[var(--ink)]">
              <p className="text-[var(--muted)]">
                {isAm
                  ? "በድምፅ እና በጽሑፍ Addis AIን ለመጠቀም እባክዎ ይግቡ።"
                  : "Sign in to talk with Addis AI by voice or text in Amharic, Afaan Oromo, Tigrinya, Somali, or English."}
              </p>
              <Link
                to="/login"
                onClick={() => setOpen(false)}
                className="inline-flex min-h-[44px] w-full items-center justify-center rounded-lg bg-[var(--indigo)] px-4 text-sm font-semibold text-[var(--on-fill)]"
              >
                {isAm ? "ግባ" : "Sign in"}
              </Link>
            </div>
          ) : (
            <>
              <div className="max-h-[260px] space-y-2.5 overflow-y-auto p-3.5 text-sm">
                {turns.length === 0 ? (
                  <p className="text-[var(--muted)]">
                    {isAm
                      ? "ሰላም! ስለ እቁብ ማንኛውንም ጥያቄ ይጠይቁ።"
                      : "Selam! Ask anything about Abeba Equb — payments, lottery, or rules."}
                  </p>
                ) : (
                  turns.map((turn, i) => (
                    <div
                      key={i}
                      className={`rounded-xl px-3 py-2 ${
                        turn.role === "user"
                          ? "ml-6 bg-[var(--indigo)] text-[var(--on-fill)]"
                          : "mr-4 border border-[var(--line)] bg-[var(--bg)]/55 text-[var(--ink)]"
                      }`}
                    >
                      {turn.text}
                    </div>
                  ))
                )}
                {loading && (
                  <div className="flex items-center gap-1.5 text-xs text-[var(--muted)]">
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                    {isAm ? "በማሰብ ላይ…" : "Thinking…"}
                  </div>
                )}
                {err && <p className="text-xs text-[var(--crimson)]">{err}</p>}
              </div>

              <form
                onSubmit={(e) => void handleSend(e)}
                className="flex items-center gap-2 border-t border-[var(--line)] p-2.5"
              >
                <input
                  type="text"
                  value={prompt}
                  onChange={(e) => setPrompt(e.target.value)}
                  placeholder={isAm ? "ጥያቄዎን ይጻፉ…" : "Ask Addis AI…"}
                  className="min-h-[42px] flex-1 rounded-lg border border-[var(--line)] bg-[var(--bg)]/45 px-3 text-sm"
                />
                <button
                  type="submit"
                  disabled={loading || !prompt.trim()}
                  aria-label="Send message to Addis AI"
                  className="inline-flex h-[42px] w-[42px] shrink-0 items-center justify-center rounded-lg bg-[var(--indigo)] text-[var(--on-fill)] disabled:opacity-45"
                >
                  <Send className="h-4 w-4" />
                </button>
              </form>

              <div className="flex items-center justify-between border-t border-[var(--line)] bg-[var(--bg)]/40 px-3 py-2 text-xs">
                <Link
                  to="/assistant"
                  onClick={() => setOpen(false)}
                  className="inline-flex items-center gap-1 font-semibold text-[var(--indigo)] hover:underline"
                >
                  <Mic className="h-3.5 w-3.5" />
                  {isAm ? "ሙሉ የድምፅ ገጽ ክፈት" : "Open voice & languages"}
                  <ArrowUpRight className="h-3.5 w-3.5" />
                </Link>
              </div>
            </>
          )}
        </div>
      )}

      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        aria-expanded={open}
        aria-label={open ? "Close Addis AI" : "Ask Addis AI"}
        className="inline-flex h-[54px] items-center gap-2 rounded-full border border-[var(--line)] bg-[var(--indigo)] px-4 text-sm font-semibold text-[var(--on-fill)] shadow-lg transition hover:opacity-95"
      >
        {open ? <X className="h-5 w-5" /> : <MessageSquareText className="h-5 w-5" />}
        <span className="hidden sm:inline">Addis AI</span>
      </button>
    </div>
  );
}
