import { useMutation, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, X } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { ApiError, apiRequest } from "../lib/api";
import { formatBirr } from "../lib/format";
import type { Obligation, Payment, PaymentMethod } from "../types/api";
import { Button, ErrorBanner, StatusBadge } from "./ui";

export function PayObligationModal({
  groupId,
  obligation,
  onClose,
}: {
  groupId: string;
  obligation: Obligation;
  onClose: () => void;
}) {
  const { t } = useTranslation();
  const queryClient = useQueryClient();

  const [step, setStep] = useState<1 | 2 | 3>(1);
  const [method, setMethod] = useState<PaymentMethod>("sandbox");
  const [simulateFailure, setSimulateFailure] = useState(false);
  const [idempotencyKey] = useState(() =>
    typeof crypto !== "undefined" && "randomUUID" in crypto
      ? `pay-${crypto.randomUUID()}`
      : `pay-${Date.now()}-${Math.random().toString(36).slice(2)}`,
  );
  const [receipt, setReceipt] = useState<Payment | null>(null);

  const payMutation = useMutation({
    mutationFn: () =>
      apiRequest<Payment>(`/api/v1/obligations/${obligation.id}/pay/`, {
        method: "POST",
        headers: { "Idempotency-Key": idempotencyKey },
        body: {
          method,
          simulate_failure: method === "sandbox" ? simulateFailure : false,
        },
      }),
    onSuccess: (payment) => {
      setReceipt(payment);
      setStep(3);
      void queryClient.invalidateQueries({ queryKey: ["group", groupId] });
    },
  });

  const totalDue = Number(obligation.amount) + Number(obligation.fee_applied || 0);

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-[var(--ink)]/55 p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="pay-modal-title"
    >
      <div className="patch-card patch-top-indigo w-full max-w-md p-6">
        <div className="flex items-start justify-between gap-3">
          <div>
            <h2 id="pay-modal-title" className="font-display text-xl font-semibold">
              {t("workspace.payModal.title")}
            </h2>
            <p className="text-xs text-[var(--muted)]">
              Cycle {obligation.cycle_number} · Due {obligation.due_date}
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="inline-flex min-h-[36px] min-w-[36px] items-center justify-center rounded border border-[var(--line)] hover:bg-[var(--ink)]/5"
            aria-label={t("common.close")}
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <ol className="my-4 grid grid-cols-3 gap-2 text-center text-xs font-semibold">
          {[
            [1, t("workspace.payModal.step1")],
            [2, t("workspace.payModal.step2")],
            [3, t("workspace.payModal.step3")],
          ].map(([num, label]) => (
            <li
              key={num}
              className={`rounded border px-2 py-1.5 ${
                step === num
                  ? "border-[var(--indigo)] bg-[var(--indigo)] text-[var(--on-fill)]"
                  : "border-[var(--line)] text-[var(--muted)]"
              }`}
            >
              {num}. {label}
            </li>
          ))}
        </ol>

        {payMutation.isError && (
          <div className="mb-4">
            <ErrorBanner
              message={
                payMutation.error instanceof ApiError
                  ? payMutation.error.message
                  : t("common.errorGeneric")
              }
            />
          </div>
        )}

        {step === 1 && (
          <div className="space-y-4">
            <dl className="space-y-2 rounded-md border border-[var(--line)] bg-[var(--bg)]/45 p-4 text-sm">
              <div className="flex justify-between">
                <dt className="text-[var(--muted)]">{t("workspace.payModal.principal")}</dt>
                <dd className="font-semibold tabular-nums">{formatBirr(obligation.amount)}</dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-[var(--muted)]">{t("workspace.payModal.lateFee")}</dt>
                <dd className="font-semibold tabular-nums">{formatBirr(obligation.fee_applied)}</dd>
              </div>
              <div className="flex justify-between border-t border-[var(--line)] pt-2 text-base font-bold">
                <dt>{t("workspace.payModal.totalDue")}</dt>
                <dd className="text-[var(--indigo)] tabular-nums">{formatBirr(totalDue)}</dd>
              </div>
            </dl>
            <div className="flex justify-end gap-2">
              <Button variant="secondary" onClick={onClose}>
                {t("common.cancel")}
              </Button>
              <Button onClick={() => setStep(2)}>{t("workspace.payModal.continue")}</Button>
            </div>
          </div>
        )}

        {step === 2 && (
          <div className="space-y-4">
            <div className="space-y-2.5">
              <label className="flex cursor-pointer items-start gap-3 rounded-md border border-[var(--line)] bg-[var(--bg)]/45 p-3">
                <input
                  type="radio"
                  name="pay-method"
                  checked={method === "sandbox"}
                  onChange={() => setMethod("sandbox")}
                  className="mt-1 accent-[var(--indigo)]"
                />
                <div className="text-sm">
                  <div className="font-semibold">{t("workspace.payModal.methodSandbox")}</div>
                  <div className="text-xs text-[var(--muted)]">
                    {t("workspace.payModal.methodSandboxDesc")}
                  </div>
                </div>
              </label>

              <label className="flex cursor-pointer items-start gap-3 rounded-md border border-[var(--line)] bg-[var(--bg)]/45 p-3">
                <input
                  type="radio"
                  name="pay-method"
                  checked={method === "cash"}
                  onChange={() => setMethod("cash")}
                  className="mt-1 accent-[var(--indigo)]"
                />
                <div className="text-sm">
                  <div className="font-semibold">{t("workspace.payModal.methodCash")}</div>
                  <div className="text-xs text-[var(--muted)]">
                    {t("workspace.payModal.methodCashDesc")}
                  </div>
                </div>
              </label>
            </div>

            {method === "sandbox" && (
              <label className="flex min-h-[40px] cursor-pointer items-center gap-2 text-xs text-[var(--muted)]">
                <input
                  type="checkbox"
                  checked={simulateFailure}
                  onChange={(e) => setSimulateFailure(e.target.checked)}
                  className="accent-[var(--crimson)]"
                />
                <span>{t("workspace.payModal.simulateFailure")}</span>
              </label>
            )}

            <div className="flex justify-between gap-2">
              <Button variant="secondary" onClick={() => setStep(1)}>
                {t("common.back")}
              </Button>
              <Button disabled={payMutation.isPending} onClick={() => payMutation.mutate()}>
                {payMutation.isPending ? t("common.loading") : t("workspace.payModal.confirmPay")}
              </Button>
            </div>
          </div>
        )}

        {step === 3 && receipt && (
          <div className="space-y-4">
            <div className="rounded-md border border-[var(--emerald)]/40 bg-[var(--emerald)]/10 p-4 text-sm">
              <div className="flex items-center gap-2 font-semibold text-[var(--emerald-text)]">
                <CheckCircle2 className="h-4 w-4" />
                <span>{t("workspace.payModal.doneTitle")}</span>
                <span className="ml-auto">
                  <StatusBadge value={receipt.status} />
                </span>
              </div>
              <dl className="mt-3 space-y-1 text-xs">
                <div className="flex justify-between">
                  <dt className="text-[var(--muted)]">{t("workspace.payModal.reference")}</dt>
                  <dd className="font-mono font-semibold">{receipt.reference}</dd>
                </div>
                <div className="flex justify-between">
                  <dt className="text-[var(--muted)]">{t("workspace.payModal.totalDue")}</dt>
                  <dd className="font-semibold tabular-nums">{formatBirr(receipt.amount)}</dd>
                </div>
              </dl>
            </div>
            <Button onClick={onClose} className="w-full">
              {t("common.close")}
            </Button>
          </div>
        )}
      </div>
    </div>
  );
}
