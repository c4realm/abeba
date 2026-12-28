import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Copy, Check } from "lucide-react";
import { useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import { Link, useParams } from "react-router-dom";

import { GroupMessagesPanel } from "../components/GroupMessagesPanel";
import { PayObligationModal } from "../components/PayObligationModal";
import { RingAndPot3D } from "../components/RingAndPot3D";
import {
  Button,
  ErrorBanner,
  LoadingState,
  StatusBadge,
  SuccessBanner,
  WeaveBand,
} from "../components/ui";
import { useAuth } from "../context/useAuth";
import { ApiError, apiRequest } from "../lib/api";
import { formatBirr, formatDate, formatDateTime, shortHash } from "../lib/format";
import type {
  Cycle,
  Dispute,
  Group,
  GroupTerms,
  Guarantor,
  LedgerResponse,
  LotteryVerifyResponse,
  Membership,
  Obligation,
  Paginated,
  Payment,
  Payout,
} from "../types/api";

type WorkspaceTab = "overview" | "members" | "obligations" | "ledger" | "guarantors" | "messages";

export function GroupWorkspacePage() {
  const { id = "" } = useParams();
  const { t } = useTranslation();
  const { user } = useAuth();
  const queryClient = useQueryClient();

  const [tab, setTab] = useState<WorkspaceTab>("overview");
  const [copiedCode, setCopiedCode] = useState(false);
  const [startDateInput, setStartDateInput] = useState("");
  const [actionMsg, setActionMsg] = useState<string | null>(null);
  const [actionErr, setActionErr] = useState<string | null>(null);
  const [payingObligation, setPayingObligation] = useState<Obligation | null>(null);
  const [disputingObligation, setDisputingObligation] = useState<Obligation | null>(null);
  const [disputeReason, setDisputeReason] = useState("");
  const [guarantorPhone, setGuarantorPhone] = useState("");

  const invalidateAll = () => queryClient.invalidateQueries({ queryKey: ["group", id] });

  const groupQuery = useQuery({
    queryKey: ["group", id, "detail"],
    queryFn: () => apiRequest<Group>(`/api/v1/groups/${id}/`),
  });

  const termsQuery = useQuery({
    queryKey: ["group", id, "terms"],
    queryFn: () => apiRequest<GroupTerms>(`/api/v1/groups/${id}/terms/`),
    enabled: Boolean(groupQuery.data),
  });

  const membersQuery = useQuery({
    queryKey: ["group", id, "members"],
    queryFn: () => apiRequest<Paginated<Membership>>(`/api/v1/groups/${id}/members/`),
    enabled: Boolean(groupQuery.data),
    retry: false,
  });

  const cyclesQuery = useQuery({
    queryKey: ["group", id, "cycles"],
    queryFn: () => apiRequest<Paginated<Cycle>>(`/api/v1/groups/${id}/cycles/`),
    enabled: Boolean(groupQuery.data),
    retry: false,
  });

  const obligationsQuery = useQuery({
    queryKey: ["group", id, "obligations"],
    queryFn: () => apiRequest<Paginated<Obligation>>(`/api/v1/groups/${id}/obligations/`),
    enabled: Boolean(groupQuery.data),
    retry: false,
  });

  const paymentsQuery = useQuery({
    queryKey: ["group", id, "payments"],
    queryFn: () => apiRequest<Paginated<Payment>>(`/api/v1/groups/${id}/payments/`),
    enabled: Boolean(groupQuery.data),
    retry: false,
  });

  const ledgerQuery = useQuery({
    queryKey: ["group", id, "ledger"],
    queryFn: () => apiRequest<LedgerResponse>(`/api/v1/groups/${id}/ledger/`),
    enabled: Boolean(groupQuery.data),
    retry: false,
  });

  const payoutsQuery = useQuery({
    queryKey: ["group", id, "payouts"],
    queryFn: () => apiRequest<Paginated<Payout>>(`/api/v1/groups/${id}/payouts/`),
    enabled: Boolean(groupQuery.data),
    retry: false,
  });

  const guarantorsQuery = useQuery({
    queryKey: ["group", id, "guarantors"],
    queryFn: () => apiRequest<Guarantor[]>(`/api/v1/groups/${id}/guarantors/`),
    enabled: Boolean(groupQuery.data),
    retry: false,
  });

  const disputesQuery = useQuery({
    queryKey: ["group", id, "disputes"],
    queryFn: () => apiRequest<Paginated<Dispute>>(`/api/v1/groups/${id}/disputes/`),
    enabled: Boolean(groupQuery.data),
    retry: false,
  });

  const lotteryVerifyQuery = useQuery({
    queryKey: ["group", id, "lottery-verify"],
    queryFn: () => apiRequest<LotteryVerifyResponse>(`/api/v1/groups/${id}/lottery-verify/`),
    enabled: Boolean(groupQuery.data?.payout_model === "lottery" && groupQuery.data?.lottery_seed),
    retry: false,
  });

  const runAction = useMutation({
    mutationFn: ({ path, body }: { path: string; body?: unknown }) =>
      apiRequest(path, { method: "POST", body }),
    onMutate: () => {
      setActionErr(null);
      setActionMsg(null);
    },
    onSuccess: async () => {
      await invalidateAll();
      setActionMsg("Updated successfully.");
    },
    onError: (err) => {
      setActionErr(err instanceof ApiError ? err.message : t("common.errorGeneric"));
    },
  });

  const disputeMutation = useMutation({
    mutationFn: () =>
      apiRequest<Dispute>(`/api/v1/obligations/${disputingObligation?.id}/disputes/`, {
        method: "POST",
        body: { reason: disputeReason.trim() },
      }),
    onSuccess: async () => {
      setDisputingObligation(null);
      setDisputeReason("");
      await invalidateAll();
      setActionMsg("Dispute submitted; penalty clock paused.");
    },
    onError: (err) => {
      setActionErr(err instanceof ApiError ? err.message : t("common.errorGeneric"));
    },
  });

  const nominateMutation = useMutation({
    mutationFn: (e: FormEvent) => {
      e.preventDefault();
      return apiRequest<Guarantor>(`/api/v1/groups/${id}/guarantors/`, {
        method: "POST",
        body: { phone: guarantorPhone.trim() },
      });
    },
    onSuccess: async () => {
      setGuarantorPhone("");
      await invalidateAll();
      setActionMsg("Guarantor nominated.");
    },
    onError: (err) => {
      setActionErr(err instanceof ApiError ? err.message : t("common.errorGeneric"));
    },
  });

  if (groupQuery.isLoading) return <LoadingState label={t("common.loading")} />;
  if (groupQuery.isError || !groupQuery.data) {
    return (
      <div className="space-y-4">
        <ErrorBanner
          message={
            groupQuery.error instanceof ApiError
              ? groupQuery.error.message
              : t("common.errorGeneric")
          }
          onRetry={() => void groupQuery.refetch()}
        />
        <Link to="/" className="text-sm font-semibold text-[var(--indigo)] hover:underline">
          {t("common.back")}
        </Link>
      </div>
    );
  }

  const group = groupQuery.data;
  const members = membersQuery.data?.results ?? [];
  const cycles = cyclesQuery.data?.results ?? [];
  const obligations = obligationsQuery.data?.results ?? [];
  const payments = paymentsQuery.data?.results ?? [];
  const payouts = payoutsQuery.data?.results ?? [];
  const guarantors = guarantorsQuery.data ?? [];
  const disputes = disputesQuery.data?.results ?? [];

  const openCycle = cycles.find((c) => c.status === "open") ?? cycles[0] ?? null;
  const myMembership = members.find((m) => m.user_id === user?.id) ?? null;
  const pendingCashPayments = payments.filter((p) => p.status === "pending_ack");

  const copyInviteCode = async () => {
    if (!group.invite_code) return;
    await navigator.clipboard.writeText(group.invite_code);
    setCopiedCode(true);
    window.setTimeout(() => setCopiedCode(false), 1800);
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="font-display text-3xl font-semibold">{group.name}</h1>
            <StatusBadge value={group.status} label={t(`status.${group.status}`)} />
            <StatusBadge value={group.payout_model} label={t(`status.${group.payout_model}`)} />
          </div>
          <p className="mt-1 text-sm text-[var(--muted)] tabular-nums">
            {formatBirr(group.contribution)} · {t(`status.${group.frequency}`)} ·{" "}
            {group.member_count} {t("dashboard.membersLabel")}
            {group.lottery_seed ? ` · Seed ${shortHash(group.lottery_seed, 10)}` : ""}
          </p>
        </div>

        {group.invite_code && (
          <div className="flex items-center gap-2 rounded-md border border-[var(--line)] bg-[var(--card)] px-3 py-2 text-xs">
            <span className="text-[var(--muted)]">{t("workspace.lifecycle.inviteCode")}:</span>
            <code className="font-mono font-bold text-[var(--indigo)]">{group.invite_code}</code>
            <button
              type="button"
              onClick={() => void copyInviteCode()}
              className="inline-flex min-h-[28px] items-center gap-1 rounded border border-[var(--line)] px-2 text-xs font-semibold hover:bg-[var(--ink)]/5"
            >
              {copiedCode ? <Check className="h-3.5 w-3.5" /> : <Copy className="h-3.5 w-3.5" />}
              {copiedCode ? t("common.copied") : t("common.copy")}
            </button>
          </div>
        )}
      </div>

      <WeaveBand />

      {actionErr && <ErrorBanner message={actionErr} />}
      {actionMsg && <SuccessBanner message={actionMsg} />}

      {/* Organizer lifecycle controls */}
      {group.is_organizer && (
        <div className="patch-card patch-top-terracotta flex flex-wrap items-center gap-3 p-4">
          {group.status === "draft" && (
            <Button
              disabled={runAction.isPending}
              onClick={() =>
                runAction.mutate({ path: `/api/v1/groups/${group.id}/open-recruiting/` })
              }
            >
              {t("workspace.lifecycle.openRecruiting")}
            </Button>
          )}
          {group.status === "recruiting" && (
            <Button
              disabled={runAction.isPending}
              onClick={() => runAction.mutate({ path: `/api/v1/groups/${group.id}/lock/` })}
            >
              {t("workspace.lifecycle.lockGroup")}
            </Button>
          )}
          {group.status === "locked" && (
            <div className="flex flex-wrap items-center gap-2">
              <input
                type="date"
                value={startDateInput}
                onChange={(e) => setStartDateInput(e.target.value)}
                aria-label={t("workspace.lifecycle.startDateOptional")}
                className="min-h-[44px] rounded-md border border-[var(--line)] bg-[var(--bg)]/45 px-3 text-sm"
              />
              <Button
                disabled={runAction.isPending}
                onClick={() =>
                  runAction.mutate({
                    path: `/api/v1/groups/${group.id}/start/`,
                    body: startDateInput ? { start_date: startDateInput } : {},
                  })
                }
              >
                {t("workspace.lifecycle.startGroup")}
              </Button>
            </div>
          )}
          {group.status === "active" && openCycle && (
            <Button
              disabled={runAction.isPending}
              onClick={() => runAction.mutate({ path: `/api/v1/cycles/${openCycle.id}/close/` })}
            >
              {t("workspace.lifecycle.closeCycle")} (#{openCycle.number})
            </Button>
          )}
          <span className="ml-auto text-xs text-[var(--muted)]">
            {t("dashboard.organizerBadge")}
          </span>
        </div>
      )}

      {/* Navigation Tabs */}
      <div className="flex flex-wrap gap-1.5 border-b border-[var(--line)] pb-2" role="tablist">
        {(
          [
            ["overview", t("workspace.tabs.overview")],
            ["members", t("workspace.tabs.members")],
            ["obligations", t("workspace.tabs.obligations")],
            ["ledger", t("workspace.tabs.ledger")],
            ["guarantors", t("workspace.tabs.guarantors")],
            ["messages", "Messages"],
          ] as [WorkspaceTab, string][]
        ).map(([key, label]) => (
          <button
            key={key}
            type="button"
            role="tab"
            aria-selected={tab === key}
            onClick={() => setTab(key)}
            className={`min-h-[40px] rounded-md px-3.5 text-sm font-semibold transition-colors ${
              tab === key
                ? "bg-[var(--indigo)] text-[var(--on-fill)]"
                : "text-[var(--ink)] hover:bg-[var(--ink)]/5"
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {/* TAB 1: Ring & Pot */}
      {tab === "overview" && (
        <div className="space-y-6">
          <RingAndPot3D
            memberCount={group.member_count}
            contribution={group.contribution}
            memberships={members}
            activeCycle={openCycle}
            obligations={obligations}
          />
          {group.payout_model === "lottery" && lotteryVerifyQuery.data?.applicable && (
            <section className="patch-card patch-top-emerald flex flex-wrap items-center justify-between gap-3 p-4 text-sm">
              <div>
                <h2 className="font-display text-base font-semibold">
                  Auditable Lottery Verification
                </h2>
                <p className="text-xs text-[var(--muted)]">
                  Seed{" "}
                  <code className="font-mono">
                    {shortHash(lotteryVerifyQuery.data.lottery_seed, 16)}
                  </code>{" "}
                  · Audit seq #{lotteryVerifyQuery.data.draw_event_seq ?? "—"} · Replay match:{" "}
                  {lotteryVerifyQuery.data.matches_seed_replay ? "Yes" : "No"}
                </p>
              </div>
              <StatusBadge
                value={lotteryVerifyQuery.data.verified ? "confirmed" : "failed"}
                label={lotteryVerifyQuery.data.verified ? "Draw verified" : "Check required"}
              />
            </section>
          )}
          {cycles.length > 0 && (
            <section className="patch-card p-5">
              <h2 className="mb-3 font-display text-lg font-semibold">Cycles</h2>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead className="border-b border-[var(--line)] text-xs text-[var(--muted)]">
                    <tr>
                      <th className="py-2 pr-3">#</th>
                      <th className="py-2 pr-3">Due date</th>
                      <th className="py-2 pr-3">Recipient</th>
                      <th className="py-2 pr-3">Progress</th>
                      <th className="py-2">Status</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[var(--line)]/60">
                    {cycles.map((c) => (
                      <tr key={c.id}>
                        <td className="py-2.5 pr-3 font-semibold tabular-nums">{c.number}</td>
                        <td className="py-2.5 pr-3 tabular-nums">{formatDate(c.due_date)}</td>
                        <td className="py-2.5 pr-3">
                          {c.recipient_name ?? "—"}
                          {c.recipient_slot ? ` (#${c.recipient_slot})` : ""}
                        </td>
                        <td className="py-2.5 pr-3 tabular-nums">
                          {c.paid_count} / {c.total_count}
                        </td>
                        <td className="py-2.5">
                          <StatusBadge value={c.status} label={t(`status.${c.status}`)} />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          )}
        </div>
      )}

      {/* TAB 2: Members & Terms */}
      {tab === "members" && (
        <div className="grid gap-6 lg:grid-cols-[1.2fr_0.9fr]">
          <section className="patch-card patch-top-indigo p-5">
            <h2 className="mb-3 font-display text-lg font-semibold">
              {t("workspace.tabs.members")}
            </h2>
            <div className="space-y-2.5">
              {members.map((m) => (
                <div
                  key={m.id}
                  className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-[var(--line)] bg-[var(--bg)]/40 p-3 text-sm"
                >
                  <div>
                    <div className="font-semibold text-[var(--ink)]">
                      {m.full_name}
                      {m.slot ? ` · Slot #${m.slot}` : ""}
                    </div>
                    <div className="text-xs text-[var(--muted)]">
                      {m.tier
                        ? `Tier: ${m.tier}`
                        : m.tier_request
                          ? `Requested: ${m.tier_request}`
                          : "No tier"}
                      {m.accepted_at ? ` · ${t("workspace.terms.accepted")}` : ""}
                    </div>
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    <StatusBadge value={m.status} />
                    {group.is_organizer &&
                      (group.status === "draft" || group.status === "recruiting") &&
                      m.status === "pending" && (
                        <Button
                          variant="secondary"
                          onClick={() =>
                            runAction.mutate({
                              path: `/api/v1/groups/${group.id}/members/${m.id}/approve/`,
                              body: {},
                            })
                          }
                        >
                          Approve
                        </Button>
                      )}
                    {group.is_organizer &&
                      (group.status === "draft" || group.status === "recruiting") &&
                      m.user_id !== user?.id &&
                      (m.status === "pending" || m.status === "approved") && (
                        <Button
                          variant="danger"
                          onClick={() =>
                            runAction.mutate({
                              path: `/api/v1/groups/${group.id}/members/${m.id}/remove/`,
                            })
                          }
                        >
                          Remove
                        </Button>
                      )}
                  </div>
                </div>
              ))}
            </div>
          </section>

          <section className="patch-card patch-top-ochre space-y-4 p-5">
            <h2 className="font-display text-lg font-semibold">{t("workspace.terms.title")}</h2>
            {termsQuery.data ? (
              <>
                <div className="space-y-1 text-xs">
                  <div className="text-[var(--muted)]">{t("workspace.terms.hashLabel")}</div>
                  <code className="block break-all rounded bg-[var(--bg)] p-2 font-mono text-[11px]">
                    {termsQuery.data.terms_hash}
                  </code>
                  <div className="pt-1 text-[var(--muted)]">
                    {t("workspace.terms.frozenAt")}:{" "}
                    {termsQuery.data.frozen_at
                      ? formatDateTime(termsQuery.data.frozen_at)
                      : t("workspace.terms.notFrozen")}
                  </div>
                </div>
                <pre className="overflow-x-auto rounded border border-[var(--line)] bg-[var(--bg)]/50 p-3 text-xs">
                  {JSON.stringify(termsQuery.data.terms_json, null, 2)}
                </pre>
                {myMembership &&
                  myMembership.status === "approved" &&
                  myMembership.accepted_terms_hash !== termsQuery.data.terms_hash && (
                    <Button
                      className="w-full"
                      disabled={runAction.isPending}
                      onClick={() =>
                        runAction.mutate({
                          path: `/api/v1/groups/${group.id}/accept-terms/`,
                          body: { terms_hash: termsQuery.data?.terms_hash },
                        })
                      }
                    >
                      {t("workspace.terms.acceptCta")}
                    </Button>
                  )}
                {myMembership &&
                  myMembership.accepted_terms_hash === termsQuery.data.terms_hash && (
                    <SuccessBanner message={t("workspace.terms.accepted")} />
                  )}
              </>
            ) : (
              <LoadingState label={t("common.loading")} />
            )}
          </section>
        </div>
      )}

      {/* TAB 3: Obligations, Cash Ack & Disputes */}
      {tab === "obligations" && (
        <div className="space-y-6">
          {pendingCashPayments.length > 0 && (
            <section className="patch-card patch-top-ochre space-y-3 p-5">
              <h2 className="font-display text-lg font-semibold">Pending Cash Acknowledgements</h2>
              {pendingCashPayments.map((p) => (
                <div
                  key={p.id}
                  className="flex flex-wrap items-center justify-between gap-3 rounded border border-[var(--line)] bg-[var(--bg)]/45 p-3 text-sm"
                >
                  <div>
                    <div className="font-semibold">
                      {p.member_name} · {formatBirr(p.amount)}
                    </div>
                    <div className="text-xs text-[var(--muted)]">
                      Ref {p.reference} · Deadline {formatDateTime(p.ack_deadline_at)}
                    </div>
                  </div>
                  {p.membership !== myMembership?.id && (
                    <div className="flex gap-2">
                      <Button
                        variant="secondary"
                        onClick={() =>
                          runAction.mutate({
                            path: `/api/v1/payments/${p.id}/acknowledge/`,
                            body: { approve: false },
                          })
                        }
                      >
                        Reject
                      </Button>
                      <Button
                        onClick={() =>
                          runAction.mutate({
                            path: `/api/v1/payments/${p.id}/acknowledge/`,
                            body: { approve: true },
                          })
                        }
                      >
                        Confirm Cash
                      </Button>
                    </div>
                  )}
                </div>
              ))}
            </section>
          )}

          <section className="patch-card patch-top-emerald p-5">
            <h2 className="mb-3 font-display text-lg font-semibold">
              {t("workspace.tabs.obligations")}
            </h2>
            <div className="space-y-2.5">
              {obligations.map((ob) => {
                const isMine = myMembership?.id === ob.membership;
                const payable =
                  isMine &&
                  ["scheduled", "due", "late", "cure", "defaulted", "covered"].includes(ob.status);
                const canDispute =
                  isMine && ["due", "late", "cure"].includes(ob.status) && !ob.dispute_open;
                const canExtend =
                  group.is_organizer &&
                  ["scheduled", "due", "late"].includes(ob.status) &&
                  ob.extension_days < 3;

                return (
                  <div
                    key={ob.id}
                    className="flex flex-wrap items-center justify-between gap-3 rounded-md border border-[var(--line)] bg-[var(--bg)]/40 p-3 text-sm"
                  >
                    <div>
                      <div className="font-semibold">
                        Cycle {ob.cycle_number} · {ob.member_name}
                      </div>
                      <div className="text-xs text-[var(--muted)] tabular-nums">
                        Due {formatDate(ob.due_date)} · {formatBirr(ob.amount)}
                        {Number(ob.fee_applied) > 0 ? ` + fee ${formatBirr(ob.fee_applied)}` : ""}
                        {ob.extension_days > 0 ? ` · +${ob.extension_days}d ext` : ""}
                        {ob.dispute_open ? " · Dispute open (paused)" : ""}
                      </div>
                    </div>

                    <div className="flex flex-wrap items-center gap-2">
                      <StatusBadge value={ob.status} label={t(`status.${ob.status}`)} />
                      {payable && ob.status !== "paid" && (
                        <Button onClick={() => setPayingObligation(ob)}>Pay</Button>
                      )}
                      {canDispute && (
                        <Button variant="secondary" onClick={() => setDisputingObligation(ob)}>
                          {t("workspace.dispute.openCta")}
                        </Button>
                      )}
                      {canExtend && (
                        <Button
                          variant="secondary"
                          onClick={() =>
                            runAction.mutate({
                              path: `/api/v1/obligations/${ob.id}/extend/`,
                              body: { days: 1 },
                            })
                          }
                        >
                          {t("workspace.extend.cta")} +1d
                        </Button>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          </section>

          {disputes.length > 0 && (
            <section className="patch-card patch-top-crimson p-5">
              <h2 className="mb-3 font-display text-lg font-semibold">Disputes</h2>
              <div className="space-y-2">
                {disputes.map((d) => (
                  <div key={d.id} className="rounded border border-[var(--line)] p-3 text-sm">
                    <div className="flex items-center justify-between">
                      <span className="font-semibold">{d.reason}</span>
                      <StatusBadge value={d.status} />
                    </div>
                    {d.resolution_note && (
                      <p className="mt-1 text-xs text-[var(--muted)]">
                        Resolution: {d.resolution_note}
                      </p>
                    )}
                  </div>
                ))}
              </div>
            </section>
          )}
        </div>
      )}

      {/* TAB 4: Ledger & Payouts */}
      {tab === "ledger" && (
        <div className="space-y-6">
          {ledgerQuery.data && (
            <div className="grid gap-4 sm:grid-cols-4">
              {[
                ["Pot balance", ledgerQuery.data.summary.pot_balance, "patch-top-indigo"],
                ["Contributions", ledgerQuery.data.summary.contributions, "patch-top-emerald"],
                ["Fees", ledgerQuery.data.summary.fees, "patch-top-crimson"],
                ["Premium pool", ledgerQuery.data.summary.premium_pool, "patch-top-ochre"],
              ].map(([label, val, accent]) => (
                <div key={label} className={`patch-card ${accent} p-4`}>
                  <div className="text-xs font-semibold text-[var(--muted)]">{label}</div>
                  <div className="mt-1 font-display text-xl font-semibold tabular-nums">
                    {formatBirr(val)}
                  </div>
                </div>
              ))}
            </div>
          )}

          {payouts.length > 0 && (
            <section className="patch-card patch-top-ochre p-5">
              <h2 className="mb-3 font-display text-lg font-semibold">Payouts</h2>
              <div className="space-y-3">
                {payouts.map((p) => (
                  <div
                    key={p.id}
                    className="flex flex-wrap items-center justify-between gap-3 rounded border border-[var(--line)] bg-[var(--bg)]/45 p-3 text-sm"
                  >
                    <div>
                      <div className="font-semibold">
                        Cycle {p.cycle_number} · {p.recipient_name} · {p.receipt_no}
                      </div>
                      <div className="text-xs text-[var(--muted)] tabular-nums">
                        Gross {formatBirr(p.gross)} · Premium {formatBirr(p.premium)} · Holdback{" "}
                        {formatBirr(p.holdback)} · Set-off {formatBirr(p.setoff)} ·{" "}
                        <strong className="text-[var(--emerald-text)]">
                          Net {formatBirr(p.net)}
                        </strong>
                      </div>
                    </div>
                    <div className="flex items-center gap-2">
                      <StatusBadge value={p.status} />
                      {p.status === "paid" && p.recipient === myMembership?.id && (
                        <Button
                          onClick={() =>
                            runAction.mutate({ path: `/api/v1/payouts/${p.id}/acknowledge/` })
                          }
                        >
                          Acknowledge Receipt
                        </Button>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </section>
          )}

          {ledgerQuery.data && (
            <section className="patch-card p-5">
              <h2 className="mb-3 font-display text-lg font-semibold">Immutable Ledger</h2>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead className="border-b border-[var(--line)] text-xs text-[var(--muted)]">
                    <tr>
                      <th className="py-2 pr-3">Kind</th>
                      <th className="py-2 pr-3">Amount</th>
                      <th className="py-2">Timestamp</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[var(--line)]/60">
                    {ledgerQuery.data.entries.map((entry) => (
                      <tr key={entry.id}>
                        <td className="py-2 pr-3 font-semibold capitalize">{entry.kind}</td>
                        <td className="py-2 pr-3 font-mono tabular-nums">
                          {formatBirr(entry.amount)}
                        </td>
                        <td className="py-2 text-xs text-[var(--muted)]">
                          {formatDateTime(entry.created_at)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          )}
        </div>
      )}

      {/* TAB 5: Guarantors */}
      {tab === "guarantors" && (
        <div className="grid gap-6 lg:grid-cols-[0.9fr_1.2fr]">
          <form
            onSubmit={(e) => nominateMutation.mutate(e)}
            className="patch-card patch-top-lilac space-y-4 p-5"
          >
            <h2 className="font-display text-lg font-semibold">Nominate Guarantor</h2>
            <p className="text-xs text-[var(--muted)]">
              An accepted guarantor replaces payout holdback and covers defaults up to the full pot.
            </p>
            <div>
              <label htmlFor="guar-phone" className="mb-1 block text-sm font-semibold">
                {t("auth.phone")}
              </label>
              <input
                id="guar-phone"
                type="tel"
                required
                placeholder="+251911223344"
                value={guarantorPhone}
                onChange={(e) => setGuarantorPhone(e.target.value)}
                className="min-h-[44px] w-full rounded-md border border-[var(--line)] bg-[var(--bg)]/45 px-3 text-sm"
              />
            </div>
            <Button type="submit" disabled={nominateMutation.isPending} className="w-full">
              Nominate
            </Button>
          </form>

          <section className="patch-card patch-top-indigo space-y-3 p-5">
            <h2 className="font-display text-lg font-semibold">Guarantor Agreements</h2>
            {guarantors.length === 0 ? (
              <p className="text-sm text-[var(--muted)]">{t("common.noData")}</p>
            ) : (
              guarantors.map((g) => (
                <div
                  key={g.id}
                  className="flex flex-wrap items-center justify-between gap-3 rounded border border-[var(--line)] p-3 text-sm"
                >
                  <div>
                    <div className="font-semibold">
                      {g.guarantor_name} → {g.guaranteed_name}
                    </div>
                    <div className="text-xs text-[var(--muted)] tabular-nums">
                      Max liability: {formatBirr(g.max_liability)}
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    <StatusBadge value={g.status} />
                    {g.status === "pending" && g.guarantor_user === user?.id && (
                      <>
                        <Button
                          variant="secondary"
                          onClick={() =>
                            runAction.mutate({
                              path: `/api/v1/groups/guarantors/${g.id}/respond/`,
                              body: { accept: false },
                            })
                          }
                        >
                          Reject
                        </Button>
                        <Button
                          onClick={() =>
                            runAction.mutate({
                              path: `/api/v1/groups/guarantors/${g.id}/respond/`,
                              body: { accept: true },
                            })
                          }
                        >
                          Accept
                        </Button>
                      </>
                    )}
                  </div>
                </div>
              ))
            )}
          </section>
        </div>
      )}

      {tab === "messages" && (
        <GroupMessagesPanel groupId={group.id} isOrganizer={group.is_organizer} />
      )}

      {payingObligation && (
        <PayObligationModal
          groupId={group.id}
          obligation={payingObligation}
          onClose={() => setPayingObligation(null)}
        />
      )}

      {disputingObligation && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-[var(--ink)]/55 p-4"
          role="dialog"
          aria-modal="true"
        >
          <form
            onSubmit={(e) => {
              e.preventDefault();
              disputeMutation.mutate();
            }}
            className="patch-card patch-top-crimson w-full max-w-md space-y-4 p-6"
          >
            <h2 className="font-display text-xl font-semibold">{t("workspace.dispute.title")}</h2>
            <textarea
              required
              minLength={5}
              maxLength={500}
              rows={3}
              value={disputeReason}
              onChange={(e) => setDisputeReason(e.target.value)}
              placeholder={t("workspace.dispute.reason")}
              className="w-full rounded-md border border-[var(--line)] bg-[var(--bg)]/45 p-3 text-sm"
            />
            <div className="flex justify-end gap-2">
              <Button
                type="button"
                variant="secondary"
                onClick={() => setDisputingObligation(null)}
              >
                {t("common.cancel")}
              </Button>
              <Button type="submit" disabled={disputeMutation.isPending}>
                {t("workspace.dispute.submit")}
              </Button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
