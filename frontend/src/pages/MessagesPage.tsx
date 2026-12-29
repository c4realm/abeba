import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { MessageCircle, Send, Users } from "lucide-react";
import { useEffect, useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";

import { GroupMessagesPanel } from "../components/GroupMessagesPanel";
import { Button, ErrorBanner, LoadingState, WeaveBand } from "../components/ui";
import { useAuth } from "../context/useAuth";
import { ApiError, apiRequest } from "../lib/api";
import { formatDateTime } from "../lib/format";
import type { Group, Paginated } from "../types/api";

interface ChatContact {
  user_id: string;
  full_name: string;
  role: string;
  unread_count: number;
  last_message: string;
  last_message_at: string | null;
}

interface DirectMessageItem {
  id: string;
  sender_id: string;
  sender_name: string;
  recipient_id: string;
  body: string;
  read_at: string | null;
  created_at: string;
}

interface UnreadSummary {
  total_unread: number;
  dm_unread: number;
  group_unread: number;
  by_peer: Record<string, number>;
  by_group: Record<string, number>;
}

export function MessagesPage() {
  const { i18n } = useTranslation();
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const isAm = i18n.language === "am";

  const [tab, setTab] = useState<"private" | "groups">("private");
  const [selectedPeerId, setSelectedPeerId] = useState<string | null>(null);
  const [selectedGroupId, setSelectedGroupId] = useState<string | null>(null);
  const [draft, setDraft] = useState("");

  const unreadQuery = useQuery({
    queryKey: ["chat-unread"],
    queryFn: () => apiRequest<UnreadSummary>("/api/v1/chats/unread/"),
    refetchInterval: 10_000,
  });

  const contactsQuery = useQuery({
    queryKey: ["chat-contacts"],
    queryFn: () => apiRequest<{ results: ChatContact[] }>("/api/v1/chats/contacts/"),
    refetchInterval: 15_000,
  });

  const groupsQuery = useQuery({
    queryKey: ["groups"],
    queryFn: () => apiRequest<Paginated<Group>>("/api/v1/groups/"),
  });

  const dmThreadQuery = useQuery({
    queryKey: ["dm-thread", selectedPeerId],
    queryFn: () =>
      apiRequest<{ results: DirectMessageItem[] }>(`/api/v1/chats/direct/${selectedPeerId}/`),
    enabled: tab === "private" && Boolean(selectedPeerId),
    refetchInterval: 10_000,
  });

  // Refresh unread badges after opening a thread
  useEffect(() => {
    if (tab === "private" && selectedPeerId && dmThreadQuery.data) {
      void queryClient.invalidateQueries({ queryKey: ["chat-unread"] });
      void queryClient.invalidateQueries({ queryKey: ["chat-contacts"] });
    }
  }, [tab, selectedPeerId, dmThreadQuery.data, queryClient]);

  useEffect(() => {
    if (tab === "groups" && selectedGroupId) {
      void apiRequest(`/api/v1/groups/${selectedGroupId}/messages/read/`, { method: "POST" }).then(
        () => queryClient.invalidateQueries({ queryKey: ["chat-unread"] }),
      );
    }
  }, [tab, selectedGroupId, queryClient]);

  const sendDm = useMutation({
    mutationFn: (e: FormEvent) => {
      e.preventDefault();
      return apiRequest<DirectMessageItem>(`/api/v1/chats/direct/${selectedPeerId}/`, {
        method: "POST",
        body: { body: draft.trim() },
      });
    },
    onSuccess: () => {
      setDraft("");
      void queryClient.invalidateQueries({ queryKey: ["dm-thread", selectedPeerId] });
      void queryClient.invalidateQueries({ queryKey: ["chat-contacts"] });
      void queryClient.invalidateQueries({ queryKey: ["chat-unread"] });
    },
  });

  const contacts = contactsQuery.data?.results ?? [];
  const groups = groupsQuery.data?.results ?? [];
  const selectedGroup = groups.find((g) => g.id === selectedGroupId) ?? null;
  const unread = unreadQuery.data;

  return (
    <div className="space-y-5">
      <div>
        <h1 className="font-display text-3xl font-semibold text-[var(--ink)] sm:text-4xl">
          {isAm ? "መልዕክቶች እና የግል ውይይት" : "Messages & Private Chat"}
        </h1>
        <p className="mt-1 text-base text-[var(--muted)]">
          {isAm
            ? "ከእቁብ አባላት ጋር በግል ወይም በቡድን ይነጋገሩ።"
            : "Talk privately one-on-one with fellow Equb members or inside your group threads."}
        </p>
      </div>

      <WeaveBand />

      {/* Switcher tabs with real unread notification counts */}
      <div className="flex flex-wrap gap-2" role="tablist">
        <button
          type="button"
          role="tab"
          aria-selected={tab === "private"}
          onClick={() => setTab("private")}
          className={`inline-flex min-h-[46px] items-center gap-2 rounded-xl border-2 px-4 text-base font-semibold transition ${
            tab === "private"
              ? "border-[var(--indigo)] bg-[var(--indigo)] text-[var(--on-fill)]"
              : "border-[var(--line)] bg-[var(--card)] text-[var(--ink)] hover:bg-[var(--ink)]/5"
          }`}
        >
          <MessageCircle className="h-5 w-5" />
          <span>{isAm ? "የግል ውይይት" : "Private Chat"}</span>
          {(unread?.dm_unread ?? 0) > 0 && (
            <span className="rounded-full bg-[var(--crimson)] px-2 py-0.5 text-xs font-bold text-[var(--on-fill)] tabular-nums">
              {unread?.dm_unread}
            </span>
          )}
        </button>

        <button
          type="button"
          role="tab"
          aria-selected={tab === "groups"}
          onClick={() => setTab("groups")}
          className={`inline-flex min-h-[46px] items-center gap-2 rounded-xl border-2 px-4 text-base font-semibold transition ${
            tab === "groups"
              ? "border-[var(--indigo)] bg-[var(--indigo)] text-[var(--on-fill)]"
              : "border-[var(--line)] bg-[var(--card)] text-[var(--ink)] hover:bg-[var(--ink)]/5"
          }`}
        >
          <Users className="h-5 w-5" />
          <span>{isAm ? "የቡድን ውይይት" : "Group Chats"}</span>
          {(unread?.group_unread ?? 0) > 0 && (
            <span className="rounded-full bg-[var(--crimson)] px-2 py-0.5 text-xs font-bold text-[var(--on-fill)] tabular-nums">
              {unread?.group_unread}
            </span>
          )}
        </button>
      </div>

      {/* PRIVATE 1-ON-1 CHAT */}
      {tab === "private" && (
        <div className="grid gap-5 lg:grid-cols-[300px_1fr]">
          <aside className="patch-card patch-top-indigo space-y-2 p-4">
            <h2 className="font-display text-lg font-semibold">
              {isAm ? "የእቁብ አባላት" : "Equb Peers"}
            </h2>
            {contactsQuery.isLoading ? (
              <LoadingState />
            ) : contacts.length === 0 ? (
              <p className="text-sm text-[var(--muted)]">
                {isAm
                  ? "እቁብ ሲቀላቀሉ የቡድን አባላት እዚህ ይታያሉ።"
                  : "Once you share an Equb group with other members, you can message them privately here."}
              </p>
            ) : (
              <ul className="space-y-1.5">
                {contacts.map((c) => {
                  const active = selectedPeerId === c.user_id;
                  return (
                    <li key={c.user_id}>
                      <button
                        type="button"
                        onClick={() => setSelectedPeerId(c.user_id)}
                        className={`flex min-h-[54px] w-full items-center justify-between gap-2 rounded-xl border px-3.5 py-2.5 text-left transition ${
                          active
                            ? "border-[var(--indigo)] bg-[var(--indigo)] text-[var(--on-fill)]"
                            : "border-[var(--line)] bg-[var(--bg)]/40 text-[var(--ink)] hover:bg-[var(--ink)]/6"
                        }`}
                      >
                        <div className="min-w-0 flex-1">
                          <div className="truncate text-base font-semibold">{c.full_name}</div>
                          {c.last_message && (
                            <div className="truncate text-xs opacity-75">{c.last_message}</div>
                          )}
                        </div>
                        {c.unread_count > 0 && (
                          <span className="inline-flex min-w-[22px] shrink-0 items-center justify-center rounded-full bg-[var(--crimson)] px-1.5 py-0.5 text-xs font-bold text-[var(--on-fill)] tabular-nums">
                            {c.unread_count}
                          </span>
                        )}
                      </button>
                    </li>
                  );
                })}
              </ul>
            )}
          </aside>

          <section className="patch-card patch-top-emerald flex min-h-[380px] flex-col justify-between p-5">
            {!selectedPeerId ? (
              <div className="my-auto text-center text-base text-[var(--muted)]">
                {isAm
                  ? "ውይይት ለመጀመር በግራ በኩል አባል ይምረጡ።"
                  : "Pick an Equb peer to read or start a private conversation."}
              </div>
            ) : dmThreadQuery.isLoading ? (
              <LoadingState />
            ) : (
              <>
                <div className="space-y-3 overflow-y-auto pb-4">
                  {(dmThreadQuery.data?.results.length ?? 0) === 0 ? (
                    <p className="text-center text-sm text-[var(--muted)]">
                      {isAm ? "መልዕክት በመላክ ይጀምሩ!" : "Say Selam to start your private chat!"}
                    </p>
                  ) : (
                    dmThreadQuery.data?.results.map((m) => {
                      const mine = m.sender_id === user?.id;
                      return (
                        <div
                          key={m.id}
                          className={`rounded-2xl px-4 py-3 text-base ${
                            mine
                              ? "ml-8 bg-[var(--indigo)] text-[var(--on-fill)] sm:ml-16"
                              : "mr-8 border border-[var(--line)] bg-[var(--bg)]/55 text-[var(--ink)] sm:mr-16"
                          }`}
                        >
                          <p className="whitespace-pre-wrap">{m.body}</p>
                          <div className="mt-1 text-right text-[11px] opacity-75">
                            {formatDateTime(m.created_at)}
                          </div>
                        </div>
                      );
                    })
                  )}
                </div>

                {sendDm.isError && (
                  <div className="mb-3">
                    <ErrorBanner
                      message={(sendDm.error as ApiError)?.message ?? "Could not send message."}
                    />
                  </div>
                )}

                <form
                  onSubmit={(e) => sendDm.mutate(e)}
                  className="flex flex-col gap-2.5 border-t border-[var(--line)] pt-3 sm:flex-row"
                >
                  <input
                    type="text"
                    required
                    maxLength={2000}
                    value={draft}
                    onChange={(e) => setDraft(e.target.value)}
                    placeholder={isAm ? "የግል መልዕክት ይጻፉ…" : "Write a private message…"}
                    className="min-h-[48px] flex-1 rounded-xl border border-[var(--line)] bg-[var(--bg)]/45 px-4 text-base text-[var(--ink)]"
                  />
                  <Button type="submit" disabled={sendDm.isPending || !draft.trim()}>
                    <Send className="h-4 w-4" />
                    <span>{isAm ? "ላክ" : "Send"}</span>
                  </Button>
                </form>
              </>
            )}
          </section>
        </div>
      )}

      {/* GROUP CHATS */}
      {tab === "groups" && (
        <div className="grid gap-5 lg:grid-cols-[300px_1fr]">
          <aside className="patch-card patch-top-ochre space-y-2 p-4">
            <h2 className="font-display text-lg font-semibold">
              {isAm ? "የእኔ እቁቦች" : "Your Equb Groups"}
            </h2>
            {groups.length === 0 ? (
              <p className="text-sm text-[var(--muted)]">
                {isAm ? "እስካሁን እቁብ የለዎትም።" : "No Equb groups yet."}
              </p>
            ) : (
              <ul className="space-y-1.5">
                {groups.map((g) => {
                  const count = unread?.by_group?.[g.id] ?? 0;
                  const active = selectedGroupId === g.id;
                  return (
                    <li key={g.id}>
                      <button
                        type="button"
                        onClick={() => setSelectedGroupId(g.id)}
                        className={`flex min-h-[54px] w-full items-center justify-between gap-2 rounded-xl border px-3.5 py-2.5 text-left transition ${
                          active
                            ? "border-[var(--indigo)] bg-[var(--indigo)] text-[var(--on-fill)]"
                            : "border-[var(--line)] bg-[var(--bg)]/40 text-[var(--ink)] hover:bg-[var(--ink)]/6"
                        }`}
                      >
                        <span className="truncate text-base font-semibold">{g.name}</span>
                        {count > 0 && (
                          <span className="inline-flex min-w-[22px] shrink-0 items-center justify-center rounded-full bg-[var(--crimson)] px-1.5 py-0.5 text-xs font-bold text-[var(--on-fill)] tabular-nums">
                            {count}
                          </span>
                        )}
                      </button>
                    </li>
                  );
                })}
              </ul>
            )}
          </aside>

          <div>
            {!selectedGroup ? (
              <div className="patch-card p-8 text-center text-base text-[var(--muted)]">
                {isAm
                  ? "የቡድን ውይይት ለመክፈት እቁብ ይምረጡ።"
                  : "Pick an Equb group to open its private discussion thread."}
              </div>
            ) : (
              <GroupMessagesPanel
                groupId={selectedGroup.id}
                isOrganizer={selectedGroup.is_organizer}
              />
            )}
          </div>
        </div>
      )}
    </div>
  );
}
