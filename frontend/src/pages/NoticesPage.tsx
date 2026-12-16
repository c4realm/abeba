import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check } from "lucide-react";
import { useTranslation } from "react-i18next";

import {
  Button,
  EmptyState,
  ErrorBanner,
  LoadingState,
  StatusBadge,
  WeaveBand,
} from "../components/ui";
import { ApiError, apiRequest } from "../lib/api";
import { formatDateTime } from "../lib/format";
import type { Notice, Paginated } from "../types/api";

export function NoticesPage() {
  const { t } = useTranslation();
  const queryClient = useQueryClient();

  const noticesQuery = useQuery({
    queryKey: ["notices"],
    queryFn: () => apiRequest<Paginated<Notice>>("/api/v1/notices/"),
  });

  const markRead = useMutation({
    mutationFn: (noticeId: string) =>
      apiRequest<Notice>(`/api/v1/notices/${noticeId}/read/`, { method: "POST" }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["notices"] });
    },
  });

  const notices = noticesQuery.data?.results ?? [];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-display text-3xl font-semibold">{t("notices.title")}</h1>
        <p className="mt-1 text-sm text-[var(--muted)]">{t("notices.subtitle")}</p>
      </div>
      <WeaveBand />

      {noticesQuery.isLoading ? (
        <LoadingState label={t("common.loading")} />
      ) : noticesQuery.isError ? (
        <ErrorBanner
          message={
            noticesQuery.error instanceof ApiError
              ? noticesQuery.error.message
              : t("common.errorGeneric")
          }
          onRetry={() => void noticesQuery.refetch()}
        />
      ) : notices.length === 0 ? (
        <EmptyState title={t("notices.title")} body={t("common.noData")} />
      ) : (
        <div className="space-y-3">
          {notices.map((n) => (
            <article
              key={n.id}
              className={`patch-card flex flex-wrap items-start justify-between gap-4 p-4 ${
                n.read_at ? "opacity-75" : "patch-top-ochre"
              }`}
            >
              <div className="space-y-1">
                <div className="flex flex-wrap items-center gap-2">
                  <StatusBadge value={n.kind} />
                  <h2 className="font-display text-base font-semibold">{n.title}</h2>
                </div>
                <p className="text-sm text-[var(--ink)]">{n.body}</p>
                <p className="text-xs text-[var(--muted)]">{formatDateTime(n.created_at)}</p>
              </div>
              {n.read_at ? (
                <span className="inline-flex items-center gap-1 text-xs font-semibold text-[var(--emerald-text)]">
                  <Check className="h-3.5 w-3.5" />
                  {t("notices.read")}
                </span>
              ) : (
                <Button
                  variant="secondary"
                  disabled={markRead.isPending}
                  onClick={() => markRead.mutate(n.id)}
                >
                  {t("notices.markRead")}
                </Button>
              )}
            </article>
          ))}
        </div>
      )}
    </div>
  );
}
