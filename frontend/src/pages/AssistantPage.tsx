import { useMutation, useQuery } from "@tanstack/react-query";
import { Loader2, Mic, MicOff, Send, Volume2, VolumeX } from "lucide-react";
import { useEffect, useRef, useState, type FormEvent } from "react";

import { Button, ErrorBanner, StatusBadge, WeaveBand } from "../components/ui";
import { getAccessToken, ApiError, apiRequest } from "../lib/api";
import type { AssistantStatus } from "../types/api";

interface LanguageOption {
  code: string;
  name: string;
}

interface ExtendedAssistantStatus extends AssistantStatus {
  name?: string;
  voice_enabled?: boolean;
  languages?: LanguageOption[];
}

interface ChatTurn {
  role: "user" | "assistant";
  text: string;
}

const DEFAULT_LANGS: LanguageOption[] = [
  { code: "am", name: "አማርኛ (Amharic)" },
  { code: "en", name: "English" },
  { code: "om", name: "Afaan Oromoo" },
  { code: "ti", name: "ትግርኛ (Tigrinya)" },
  { code: "so", name: "Soomaali" },
  { code: "sid", name: "Sidaamu Afoo" },
  { code: "wal", name: "Wolayttatto" },
];

const QUICK_PROMPTS: Record<string, string[]> = {
  am: ["እቁብ እንዴት ይሰራል?", "መዋጮ እንዴት እከፍላለሁ?", "የመያዣ (holdback) ሕግ ምንድን ነው?", "ክፍያ ቢዘገይ ምን ይሆናል?"],
  en: [
    "How does Abeba Equb work?",
    "How do I pay my contribution?",
    "How do holdbacks and guarantors work?",
    "What happens if I pay late?",
  ],
};

function speakWithBrowserFallback(text: string, lang: string) {
  if (typeof window === "undefined" || !("speechSynthesis" in window)) return;
  try {
    window.speechSynthesis.cancel();
    const utter = new SpeechSynthesisUtterance(text);
    utter.lang = lang === "am" ? "am-ET" : lang === "en" ? "en-US" : lang;
    utter.rate = 0.95;
    window.speechSynthesis.speak(utter);
  } catch {
    // Ignore browser TTS failures gracefully.
  }
}

export function AssistantPage() {
  const [lang, setLang] = useState("am");
  const [prompt, setPrompt] = useState("");
  const [turns, setTurns] = useState<ChatTurn[]>([]);
  const [autoSpeak, setAutoSpeak] = useState(true);
  const [recording, setRecording] = useState(false);
  const [transcribing, setTranscribing] = useState(false);
  const [speakingIdx, setSpeakingIdx] = useState<number | null>(null);
  const [voiceError, setVoiceError] = useState<string | null>(null);

  const recorderRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<Blob[]>([]);
  const audioRef = useRef<HTMLAudioElement | null>(null);

  useEffect(() => {
    return () => {
      audioRef.current?.pause();
      if (recorderRef.current && recorderRef.current.state !== "inactive") {
        recorderRef.current.stop();
      }
    };
  }, []);

  const statusQuery = useQuery({
    queryKey: ["assistant-status"],
    queryFn: () => apiRequest<ExtendedAssistantStatus>("/api/v1/assistant/status/"),
  });

  const languages = statusQuery.data?.languages ?? DEFAULT_LANGS;

  const playReplyVoice = async (text: string, index: number) => {
    setVoiceError(null);
    setSpeakingIdx(index);
    try {
      audioRef.current?.pause();
      const res = await apiRequest<{
        available: boolean;
        content_type?: string;
        audio_base64?: string;
      }>("/api/v1/assistant/tts/", {
        method: "POST",
        body: { text, language: lang },
      });
      if (res.available && res.audio_base64) {
        const audio = new Audio(
          `data:${res.content_type || "audio/mpeg"};base64,${res.audio_base64}`,
        );
        audioRef.current = audio;
        audio.onended = () => setSpeakingIdx(null);
        audio.onerror = () => {
          setSpeakingIdx(null);
          speakWithBrowserFallback(text, lang);
        };
        await audio.play();
      } else {
        speakWithBrowserFallback(text, lang);
        setSpeakingIdx(null);
      }
    } catch {
      speakWithBrowserFallback(text, lang);
      setSpeakingIdx(null);
    }
  };

  const chatMutation = useMutation({
    mutationFn: (q: string) =>
      apiRequest<{ reply: string; language: string }>("/api/v1/assistant/chat/", {
        method: "POST",
        body: {
          prompt: q,
          language: lang,
          history: turns.slice(-6).map((t) => ({ role: t.role, content: t.text })),
        },
      }),
    onSuccess: (res, sent) => {
      setTurns((prev) => {
        const next: ChatTurn[] = [
          ...prev,
          { role: "user", text: sent },
          { role: "assistant", text: res.reply },
        ];
        if (autoSpeak) {
          void playReplyVoice(res.reply, next.length - 1);
        }
        return next;
      });
      setPrompt("");
    },
  });

  const sendPrompt = (text: string) => {
    const cleaned = text.trim();
    if (!cleaned || chatMutation.isPending) return;
    setVoiceError(null);
    chatMutation.mutate(cleaned);
  };

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    sendPrompt(prompt);
  };

  const startRecording = async () => {
    setVoiceError(null);
    if (typeof navigator === "undefined" || !navigator.mediaDevices?.getUserMedia) {
      setVoiceError("Your browser does not support microphone recording. You can type instead.");
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const recorder = new MediaRecorder(stream);
      chunksRef.current = [];
      recorder.ondataavailable = (ev) => {
        if (ev.data.size > 0) chunksRef.current.push(ev.data);
      };
      recorder.onstop = async () => {
        stream.getTracks().forEach((tr) => tr.stop());
        const blob = new Blob(chunksRef.current, { type: recorder.mimeType || "audio/webm" });
        if (blob.size < 200) return;
        setTranscribing(true);
        try {
          const form = new FormData();
          form.append("audio", blob, "question.webm");
          form.append("language", lang);
          const headers: Record<string, string> = {};
          const token = getAccessToken();
          if (token) headers.Authorization = `Bearer ${token}`;
          const resp = await fetch("/api/v1/assistant/stt/", {
            method: "POST",
            credentials: "include",
            headers,
            body: form,
          });
          const data = (await resp.json()) as { text?: string; detail?: string };
          if (!resp.ok || !data.text) {
            setVoiceError(data.detail || "Could not hear clearly. Please try again or type.");
          } else {
            setPrompt(data.text);
            sendPrompt(data.text);
          }
        } catch {
          setVoiceError("Could not send audio right now. Please try typing.");
        } finally {
          setTranscribing(false);
        }
      };
      recorderRef.current = recorder;
      recorder.start();
      setRecording(true);
    } catch {
      setVoiceError("Microphone permission was denied. Please allow mic access or type below.");
    }
  };

  const stopRecording = () => {
    if (recorderRef.current && recorderRef.current.state !== "inactive") {
      recorderRef.current.stop();
    }
    setRecording(false);
  };

  const quickList = QUICK_PROMPTS[lang] ?? QUICK_PROMPTS.en;

  return (
    <div className="mx-auto max-w-3xl space-y-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="font-display text-3xl font-semibold text-[var(--ink)] sm:text-4xl">
            Addis AI
          </h1>
          <p className="mt-1 text-base text-[var(--muted)]">
            {lang === "am"
              ? "በድምፅ ወይም በጽሑፍ ይጠይቁ — ስለ እቁብ በቀላል ቋንቋ እንረዳዎታለን።"
              : "Ask by voice or typing — your simple Ethiopian guide to Abeba Equb."}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setAutoSpeak((v) => !v)}
            aria-pressed={autoSpeak}
            className="inline-flex min-h-[44px] items-center gap-1.5 rounded-lg border border-[var(--line)] bg-[var(--card)] px-3 text-sm font-semibold text-[var(--ink)] hover:bg-[var(--ink)]/6"
          >
            {autoSpeak ? (
              <Volume2 className="h-4 w-4 text-[var(--emerald-text)]" />
            ) : (
              <VolumeX className="h-4 w-4 text-[var(--muted)]" />
            )}
            <span>{autoSpeak ? "Voice on" : "Voice off"}</span>
          </button>
          <StatusBadge
            value={statusQuery.data?.configured ? "active" : "pending"}
            label={statusQuery.data?.configured ? "Ready" : "Offline"}
          />
        </div>
      </div>

      <WeaveBand />

      {/* Multi-language selector pills */}
      <div className="flex flex-wrap gap-2" role="group" aria-label="Choose Addis AI language">
        {languages.map((item) => (
          <button
            key={item.code}
            type="button"
            aria-pressed={lang === item.code}
            onClick={() => setLang(item.code)}
            className={`min-h-[42px] rounded-full border px-3.5 text-sm font-semibold transition-colors ${
              lang === item.code
                ? "border-[var(--indigo)] bg-[var(--indigo)] text-[var(--on-fill)]"
                : "border-[var(--line)] bg-[var(--card)] text-[var(--ink)] hover:bg-[var(--ink)]/6"
            }`}
          >
            {item.name}
          </button>
        ))}
      </div>

      {voiceError && <ErrorBanner message={voiceError} />}
      {chatMutation.isError && (
        <ErrorBanner
          message={
            chatMutation.error instanceof ApiError
              ? chatMutation.error.message
              : "Addis AI could not answer right now. Please try again."
          }
        />
      )}

      {/* Conversation Card */}
      <div className="patch-card patch-top-ochre space-y-5 p-4 sm:p-6">
        {/* Tap-to-ask quick buttons for non-technical users */}
        {turns.length === 0 && (
          <div className="space-y-3">
            <p className="text-base font-semibold text-[var(--ink)]">
              {lang === "am" ? "በአንድ ንክኪ ይጠይቁ፦" : "Tap a question to start:"}
            </p>
            <div className="grid gap-2.5 sm:grid-cols-2">
              {quickList.map((q) => (
                <button
                  key={q}
                  type="button"
                  disabled={!statusQuery.data?.configured || chatMutation.isPending}
                  onClick={() => sendPrompt(q)}
                  className="min-h-[48px] rounded-xl border border-[var(--line)] bg-[var(--bg)]/55 px-4 py-3 text-left text-base font-medium text-[var(--ink)] hover:border-[var(--indigo)] hover:bg-[var(--indigo)]/8 disabled:opacity-50"
                >
                  {q}
                </button>
              ))}
            </div>
          </div>
        )}

        {/* Messages */}
        {turns.length > 0 && (
          <div className="space-y-3" aria-live="polite">
            {turns.map((turn, idx) => (
              <div
                key={idx}
                className={`rounded-2xl p-4 text-base ${
                  turn.role === "user"
                    ? "ml-6 bg-[var(--indigo)] text-[var(--on-fill)] sm:ml-14"
                    : "mr-2 border border-[var(--line)] bg-[var(--bg)]/55 text-[var(--ink)] sm:mr-10"
                }`}
              >
                <div className="mb-1 flex items-center justify-between gap-2 text-xs font-bold opacity-80">
                  <span>{turn.role === "user" ? "You" : "Addis AI"}</span>
                  {turn.role === "assistant" && (
                    <button
                      type="button"
                      onClick={() => void playReplyVoice(turn.text, idx)}
                      aria-label="Listen to answer"
                      className="inline-flex min-h-[34px] items-center gap-1 rounded-full border border-[var(--line)] bg-[var(--card)] px-2.5 text-xs font-semibold text-[var(--ink)] hover:bg-[var(--ink)]/6"
                    >
                      <Volume2 className="h-3.5 w-3.5" />
                      {speakingIdx === idx ? "Playing…" : "Listen"}
                    </button>
                  )}
                </div>
                <p className="whitespace-pre-wrap leading-relaxed">{turn.text}</p>
              </div>
            ))}
            {chatMutation.isPending && (
              <div className="flex items-center gap-2 text-base text-[var(--muted)]">
                <Loader2 className="h-5 w-5 animate-spin text-[var(--indigo)]" />
                <span>{lang === "am" ? "Addis AI እያሰበ ነው…" : "Addis AI is thinking…"}</span>
              </div>
            )}
          </div>
        )}

        {/* Voice + Text composer */}
        <form onSubmit={handleSubmit} className="space-y-3 border-t border-[var(--line)] pt-4">
          <div className="flex flex-col items-stretch gap-2.5 sm:flex-row sm:items-center">
            <button
              type="button"
              onClick={recording ? stopRecording : () => void startRecording()}
              disabled={transcribing || !statusQuery.data?.configured}
              aria-label={recording ? "Stop recording and send" : "Tap to speak to Addis AI"}
              className={`inline-flex min-h-[54px] shrink-0 items-center justify-center gap-2 rounded-xl border-2 px-5 text-base font-bold transition ${
                recording
                  ? "mic-recording border-[var(--crimson)] bg-[var(--crimson)] text-[var(--on-fill)]"
                  : "border-[var(--ochre)] bg-[var(--ochre)]/25 text-[var(--ink)] hover:bg-[var(--ochre)]/40"
              } disabled:opacity-45`}
            >
              {transcribing ? (
                <Loader2 className="h-5 w-5 animate-spin" />
              ) : recording ? (
                <MicOff className="h-5 w-5" />
              ) : (
                <Mic className="h-5 w-5" />
              )}
              <span>
                {transcribing
                  ? lang === "am"
                    ? "በማዳመጥ ላይ…"
                    : "Listening…"
                  : recording
                    ? lang === "am"
                      ? "አቁምና ላክ"
                      : "Stop & Send"
                    : lang === "am"
                      ? "በድምፅ ጠይቅ"
                      : "Speak"}
              </span>
            </button>

            <input
              type="text"
              maxLength={1000}
              value={prompt}
              onChange={(e) => setPrompt(e.target.value)}
              placeholder={lang === "am" ? "ወይም ጥያቄዎን እዚህ ይጻፉ…" : "Or type your question here…"}
              className="min-h-[54px] flex-1 rounded-xl border border-[var(--line)] bg-[var(--bg)]/45 px-4 text-base text-[var(--ink)]"
            />

            <Button
              type="submit"
              disabled={chatMutation.isPending || !prompt.trim() || !statusQuery.data?.configured}
              className="min-h-[54px] px-5"
            >
              <Send className="h-5 w-5" />
              <span>{lang === "am" ? "ላክ" : "Send"}</span>
            </Button>
          </div>
        </form>
      </div>
    </div>
  );
}
