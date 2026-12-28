import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Flag, Megaphone, MessageSquare, Send } from "lucide-react";
import { useEffect, useState, type FormEvent } from "react";

import { ApiError, apiRequest } from "../lib/api";
import { formatDateTime } from "../lib/format";
import type { GroupMessage } from "../types/api";
import { Button, ErrorBanner, LoadingState, StatusBadge, SuccessBanner } from "./ui";

export function GroupMessagesPanel({
  groupId,
  isOrganizer,
}: {
  groupId: string;
  isOrganizer: boolean;
}) {
  const queryClient = useQueryClient();
  const [body, setBody] = useState("");
  const [isAnnouncement, setIsAnnouncement] = useState(false);
  const [reportTargetId, setReportTargetId] = useState<string | null>(null);
  const [reportReason, setReportReason] = useState("");
  const [feedback, setFeedback] = useState<string | null>(null);

  const messagesQuery = useQuery({
    queryKey: ["group", groupId, "messages"],
    queryFn: () => apiRequest<GroupMessage[]>(`/api/v1/groups/${groupId}/messages/`),
    refetchInterval: 15_000,
  });

  useEffect(() => {
    void apiRequest(`/api/v1/groups/${groupId}/messages/read/`, { method: "POST" }).then(() =>
      queryClient.invalidateQueries({ queryKey: ["chat-unread"] }),
    );
  }, [groupId, queryClient]);

  const postMutation = useMutation({
    mutationFn: (e: FormEvent) => {
      e.preventDefault();
      return apiRequest<GroupMessage>(`/api/v1/groups/${groupId}/messages/`, {
        method: "POST",
        body: { body: body.trim(), is_announcement: isOrganizer ? isAnnouncement : false },
      });
    },
    onSuccess: () => {
      setBody("");
      setIsAnnouncement(false);
      setFeedback("Message posted.");
      void queryClient.invalidateQueries({ queryKey: ["group", groupId, "messages"] });
    },
  });

  const reportMutation = useMutation({
    mutationFn: (e: FormEvent) => {
      e.preventDefault();
      return apiRequest(`/api/v1/groups/${groupId}/messages/${reportTargetId}/report/`, {
        method: "POST",
        body: { reason: reportReason.trim() },
      });
    },
    onSuccess: () => {
      setReportTargetId(null);
      setReportReason("");
      setFeedback("Report submitted for moderation review.");
    },
  });

  const messages = messagesQuery.data ?? [];

  return (
    <div className="space-y-4">
      <section className="patch-card patch-top-indigo space-y-4 p-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="flex items-center gap-2 font-display text-lg font-semibold">
            <MessageSquare className="h-5 w-5 text-[var(--indigo)]" />
            Private Group Discussion
          </h2>
          <span className="text-xs text-[var(--muted)]">
            Members only · Server-enforced authorization
          </span>
        </div>

        {feedback && <SuccessBanner message={feedback} />}
        {(postMutation.isError || reportMutation.isError) && (
          <ErrorBanner
            message={
              ((postMutation.error || reportMutation.error) as ApiError)?.message ??
              "Action failed."
            }
          />
        )}

        {messagesQuery.isLoading ? (
          <LoadingState />
        ) : messages.length === 0 ? (
          <p className="rounded-md border border-[var(--line)] bg-[var(--bg)]/40 p-4 text-sm text-[var(--muted)]">
            No messages yet. Start the conversation with your group.
          </p>
        ) : (
          <div className="space-y-2.5">
            {messages.map((m) => (
              <article
                key={m.id}
                className={`rounded-md border p-3.5 text-sm ${
                  m.is_announcement
                    ? "border-[var(--ochre)]/70 bg-[var(--ochre)]/14"
                    : "border-[var(--line)] bg-[var(--bg)]/40"
                }`}
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="font-semibold text-[var(--ink)]">
                      {m.sender_name || "Member"}
                    </span>
                    {m.is_announcement && <StatusBadge value="due" label="Announcement" />}
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="text-xs text-[var(--muted)]">
                      {formatDateTime(m.created_at)}
                    </span>
                    <button
                      type="button"
                      onClick={() => setReportTargetId(m.id)}
                      className="inline-flex min-h-[32px] items-center gap-1 rounded border border-[var(--line)] px-2 text-xs text-[var(--muted)] hover:text-[var(--crimson)]"
                      aria-label="Report message"
                    >
                      <Flag className="h-3.5 w-3.5" />
                      Report
                    </button>
                  </div>
                </div>
                <p className="mt-1.5 whitespace-pre-wrap text-[var(--ink)]">{m.body}</p>
              </article>
            ))}
          </div>
        )}

        <form
          onSubmit={(e) => postMutation.mutate(e)}
          className="space-y-3 border-t border-[var(--line)] pt-4"
        >
          <textarea
            rows={2}
            required
            maxLength={2000}
            value={body}
            onChange={(e) => setBody(e.target.value)}
            placeholder="Write a message to your group…"
            className="w-full rounded-md border border-[var(--line)] bg-[var(--bg)]/45 p-3 text-sm"
          />
          <div className="flex flex-wrap items-center justify-between gap-2">
            {isOrganizer ? (
              <label className="flex min-h-[40px] cursor-pointer items-center gap-2 text-xs font-semibold text-[var(--ink)]">
                <input
                  type="checkbox"
                  checked={isAnnouncement}
                  onChange={(e) => setIsAnnouncement(e.target.checked)}
                  className="accent-[var(--indigo)]"
                />
                <Megaphone className="h-4 w-4 text-[var(--ochre)]" />
                Post as organizer announcement
              </label>
            ) : (
              <span />
            )}
            <Button type="submit" disabled={postMutation.isPending || !body.trim()}>
              <Send className="h-4 w-4" />
              Send
            </Button>
          </div>
        </form>
      </section>

      {reportTargetId && (
        <form
          onSubmit={(e) => reportMutation.mutate(e)}
          className="patch-card patch-top-crimson space-y-3 p-4"
        >
          <h3 className="font-display text-base font-semibold">Report message for review</h3>
          <input
            type="text"
            required
            minLength={5}
            maxLength={500}
            value={reportReason}
            onChange={(e) => setReportReason(e.target.value)}
            placeholder="Describe why this message violates group rules…"
            className="min-h-[44px] w-full rounded-md border border-[var(--line)] bg-[var(--bg)]/45 px-3 text-sm"
          />
          <div className="flex justify-end gap-2">
            <Button type="button" variant="secondary" onClick={() => setReportTargetId(null)}>
              Cancel
            </Button>
            <Button type="submit" variant="danger" disabled={reportMutation.isPending}>
              Submit report
            </Button>
          </div>
        </form>
      )}
    </div>
  );
}
