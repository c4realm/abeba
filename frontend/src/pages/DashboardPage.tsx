import { useQuery } from "@tanstack/react-query";
import { ArrowRight, PlusCircle, UserPlus } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import {
  Button,
  EmptyState,
  ErrorBanner,
  LoadingState,
  StatusBadge,
  WeaveBand,
} from "../components/ui";
import { useAuth } from "../context/useAuth";
import { ApiError, apiRequest } from "../lib/api";
import { formatBirr, formatDate } from "../lib/format";
import type { Group, Notice, Paginated, ProviderStatus } from "../types/api";

const TOP_ACCENTS = [
  "patch-top-indigo",
  "patch-top-emerald",
  "patch-top-ochre",
  "patch-top-terracotta",
  "patch-top-lilac",
];

export function DashboardPage() {
  const { t, i18n } = useTranslation();
  const { user } = useAuth();
  const isAm = i18n.language === "am";
  const hour = new Date().getHours();
  const warmGreeting = isAm
    ? hour < 12
      ? "እንደምን አደሩ"
      : hour < 18
        ? "እንደምን ዋሉ"
        : "እንደምን አመሹ"
    : hour < 12
      ? "Good morning"
      : hour < 18
        ? "Good afternoon"
        : "Good evening";
  const firstName = user?.full_name?.trim().split(/\s+/)[0] || "";

  const groupsQuery = useQuery({
    queryKey: ["groups"],
    queryFn: () => apiRequest<Paginated<Group>>("/api/v1/groups/"),
  });

  const noticesQuery = useQuery({
    queryKey: ["notices"],
    queryFn: () => apiRequest<Paginated<Notice>>("/api/v1/notices/"),
  });

  const providersQuery = useQuery({
    queryKey: ["payment-providers"],
    queryFn: () => apiRequest<{ providers: ProviderStatus[] }>("/api/v1/payments/providers/"),
  });

  const groups = groupsQuery.data?.results ?? [];
  const unreadCount = noticesQuery.data?.results.filter((n) => n.read_at === null).length ?? 0;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="font-display text-3xl font-semibold text-[var(--ink)] sm:text-4xl">
            {firstName ? `${warmGreeting}, ${firstName}` : t("dashboard.title")}
          </h1>
          <p className="mt-1 text-base text-[var(--muted)]">{t("dashboard.subtitle")}</p>
        </div>
        <div className="flex flex-wrap gap-2.5">
          <Link to="/join">
            <Button variant="secondary">
              <UserPlus className="h-4 w-4" />
              {t("dashboard.joinGroupCta")}
            </Button>
          </Link>
          <Link to="/groups/new">
            <Button>
              <PlusCircle className="h-4 w-4" />
              {t("dashboard.newGroupCta")}
            </Button>
          </Link>
        </div>
      </div>

      <WeaveBand />

      {providersQuery.data?.providers && (
        <div className="flex flex-wrap items-center gap-2 rounded-lg border border-[var(--line)] bg-[var(--card)] px-4 py-2.5 text-xs">
          <span className="font-semibold text-[var(--muted)]">Payment gateways:</span>
          {providersQuery.data.providers.map((p) => (
            <StatusBadge
              key={p.provider}
              value={p.credentials_configured ? "due" : "draft"}
              label={`${p.provider}: ${p.status.replace(/_/g, " ")}`}
            />
          ))}
        </div>
      )}

      {user && (!user.email_verified_at || !user.birth_date) && (
        <div className="patch-card patch-top-ochre flex flex-wrap items-center justify-between gap-3 p-4 text-sm">
          <div>
            <p className="font-semibold text-[var(--ink)]">{t("profile.title")}</p>
            <p className="text-[var(--muted)]">{t("profile.subtitle")}</p>
          </div>
          <Link to="/profile">
            <Button variant="secondary">{t("nav.profile")}</Button>
          </Link>
        </div>
      )}

      <div className="grid gap-4 sm:grid-cols-3">
        <div className="patch-card patch-top-indigo p-4">
          <div className="text-xs font-semibold uppercase tracking-wide text-[var(--muted)]">
            {t("dashboard.activeGroupsLabel")}
          </div>
          <div className="mt-1 font-display text-3xl font-semibold tabular-nums">
            {groups.length}
          </div>
        </div>
        <div className="patch-card patch-top-emerald p-4">
          <div className="text-xs font-semibold uppercase tracking-wide text-[var(--muted)]">
            {t("dashboard.standingLabel")}
          </div>
          <div className="mt-2">
            {user && <StatusBadge value={user.standing} label={t(`status.${user.standing}`)} />}
          </div>
        </div>
        <Link
          to="/notices"
          className="patch-card patch-top-crimson block p-4 no-underline hover:opacity-95"
        >
          <div className="text-xs font-semibold uppercase tracking-wide text-[var(--muted)]">
            {t("dashboard.unreadNoticesLabel")}
          </div>
          <div className="mt-1 font-display text-3xl font-semibold text-[var(--ink)] tabular-nums">
            {unreadCount}
          </div>
        </Link>
      </div>

      {groupsQuery.isLoading ? (
        <LoadingState label={t("common.loading")} />
      ) : groupsQuery.isError ? (
        <ErrorBanner
          message={
            groupsQuery.error instanceof ApiError
              ? groupsQuery.error.message
              : t("common.errorGeneric")
          }
          onRetry={() => void groupsQuery.refetch()}
          retryLabel={t("common.retry")}
        />
      ) : groups.length === 0 ? (
        <EmptyState
          title={t("dashboard.emptyTitle")}
          body={t("dashboard.emptyBody")}
          action={
            <div className="flex flex-wrap gap-2">
              <Link to="/groups/new">
                <Button>{t("dashboard.newGroupCta")}</Button>
              </Link>
              <Link to="/join">
                <Button variant="secondary">{t("dashboard.joinGroupCta")}</Button>
              </Link>
            </div>
          }
        />
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {groups.map((group, idx) => (
            <article
              key={group.id}
              className={`patch-card ${TOP_ACCENTS[idx % TOP_ACCENTS.length]} flex flex-col justify-between p-5`}
            >
              <div>
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <h2 className="font-display text-xl font-semibold text-[var(--ink)]">
                      {group.name}
                    </h2>
                    <p className="mt-0.5 text-xs text-[var(--muted)]">
                      {group.organizer} · {t(`status.${group.frequency}`)} ·{" "}
                      {t(`status.${group.payout_model}`)}
                    </p>
                  </div>
                  <div className="flex items-center gap-1.5">
                    {group.is_organizer && (
                      <span className="rounded bg-[var(--ochre)]/25 px-2 py-0.5 text-[11px] font-semibold text-[var(--ink)]">
                        {t("dashboard.organizerBadge")}
                      </span>
                    )}
                    <StatusBadge value={group.status} label={t(`status.${group.status}`)} />
                  </div>
                </div>

                <dl className="mt-4 grid grid-cols-3 gap-2 rounded-md border border-[var(--line)] bg-[var(--bg)]/45 p-3 text-xs">
                  <div>
                    <dt className="text-[var(--muted)]">{t("dashboard.perCycle")}</dt>
                    <dd className="mt-0.5 font-semibold text-[var(--ink)] tabular-nums">
                      {formatBirr(group.contribution)}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-[var(--muted)]">{t("dashboard.membersLabel")}</dt>
                    <dd className="mt-0.5 font-semibold text-[var(--ink)] tabular-nums">
                      {group.member_count}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-[var(--muted)]">{t("createGroup.previewPot")}</dt>
                    <dd className="mt-0.5 font-semibold text-[var(--emerald-text)] tabular-nums">
                      {formatBirr(Number(group.contribution) * group.member_count)}
                    </dd>
                  </div>
                </dl>
              </div>

              <div className="mt-4 flex items-center justify-between border-t border-[var(--line)] pt-3 text-xs text-[var(--muted)]">
                <span>
                  {group.start_date ? formatDate(group.start_date) : formatDate(group.created_at)}
                </span>
                <Link
                  to={`/groups/${group.id}`}
                  className="inline-flex items-center gap-1 font-semibold text-[var(--indigo)] hover:underline"
                >
                  {t("dashboard.openWorkspace")}
                  <ArrowRight className="h-3.5 w-3.5" />
                </Link>
              </div>
            </article>
          ))}
        </div>
      )}
    </div>
  );
}
