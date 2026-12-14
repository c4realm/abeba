import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import { Link, useNavigate } from "react-router-dom";

import { Button, ErrorBanner, WeaveBand } from "../components/ui";
import { ApiError, apiRequest } from "../lib/api";
import { computeHoldbackPreview, formatBirr } from "../lib/format";
import type { Group, GroupFrequency, PayoutModel } from "../types/api";

export function CreateGroupPage() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const [name, setName] = useState("");
  const [memberCount, setMemberCount] = useState(10);
  const [contribution, setContribution] = useState("1000.00");
  const [frequency, setFrequency] = useState<GroupFrequency>("monthly");
  const [payoutModel, setPayoutModel] = useState<PayoutModel>("rotational");
  const [studentOnly, setStudentOnly] = useState(false);

  const mutation = useMutation({
    mutationFn: () =>
      apiRequest<Group>("/api/v1/groups/", {
        method: "POST",
        body: {
          name: name.trim(),
          member_count: Number(memberCount),
          contribution,
          frequency,
          payout_model: payoutModel,
          student_only: studentOnly,
        },
      }),
    onSuccess: (created) => {
      void queryClient.invalidateQueries({ queryKey: ["groups"] });
      navigate(`/groups/${created.id}`);
    },
  });

  const contribNum = Math.max(0, Number(contribution) || 0);
  const countNum = Math.min(50, Math.max(3, Number(memberCount) || 3));
  const slot1 = computeHoldbackPreview(contribNum, countNum, 1);
  const lastSlot = computeHoldbackPreview(contribNum, countNum, countNum);

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    mutation.mutate();
  };

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="font-display text-3xl font-semibold">{t("createGroup.title")}</h1>
          <p className="mt-1 text-sm text-[var(--muted)]">{t("createGroup.subtitle")}</p>
        </div>
        <Link to="/" className="text-sm font-semibold text-[var(--indigo)] hover:underline">
          {t("common.back")}
        </Link>
      </div>

      <WeaveBand />

      <div className="grid gap-6 md:grid-cols-[1.2fr_0.9fr]">
        <form onSubmit={handleSubmit} className="patch-card patch-top-indigo space-y-4 p-6">
          {mutation.isError && (
            <ErrorBanner
              message={
                mutation.error instanceof ApiError
                  ? mutation.error.message
                  : t("common.errorGeneric")
              }
            />
          )}

          <div>
            <label htmlFor="grp-name" className="mb-1 block text-sm font-semibold">
              {t("createGroup.name")}
            </label>
            <input
              id="grp-name"
              type="text"
              required
              minLength={3}
              maxLength={80}
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Addis Tech Circle"
              className="min-h-[44px] w-full rounded-md border border-[var(--line)] bg-[var(--bg)]/45 px-3 text-sm"
            />
          </div>

          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <label htmlFor="grp-count" className="mb-1 block text-sm font-semibold">
                {t("createGroup.memberCount")}
              </label>
              <input
                id="grp-count"
                type="number"
                required
                min={3}
                max={50}
                value={memberCount}
                onChange={(e) => setMemberCount(Number(e.target.value))}
                className="min-h-[44px] w-full rounded-md border border-[var(--line)] bg-[var(--bg)]/45 px-3 text-sm tabular-nums"
              />
            </div>

            <div>
              <label htmlFor="grp-contrib" className="mb-1 block text-sm font-semibold">
                {t("createGroup.contribution")}
              </label>
              <input
                id="grp-contrib"
                type="number"
                required
                min={50}
                max={100000}
                step="0.01"
                value={contribution}
                onChange={(e) => setContribution(e.target.value)}
                className="min-h-[44px] w-full rounded-md border border-[var(--line)] bg-[var(--bg)]/45 px-3 text-sm tabular-nums"
              />
            </div>
          </div>

          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <label htmlFor="grp-freq" className="mb-1 block text-sm font-semibold">
                {t("createGroup.frequency")}
              </label>
              <select
                id="grp-freq"
                value={frequency}
                onChange={(e) => setFrequency(e.target.value as GroupFrequency)}
                className="min-h-[44px] w-full rounded-md border border-[var(--line)] bg-[var(--bg)]/45 px-3 text-sm"
              >
                <option value="weekly">{t("status.weekly")}</option>
                <option value="biweekly">{t("status.biweekly")}</option>
                <option value="monthly">{t("status.monthly")}</option>
              </select>
            </div>

            <div>
              <label htmlFor="grp-payout" className="mb-1 block text-sm font-semibold">
                {t("createGroup.payoutModel")}
              </label>
              <select
                id="grp-payout"
                value={payoutModel}
                onChange={(e) => setPayoutModel(e.target.value as PayoutModel)}
                className="min-h-[44px] w-full rounded-md border border-[var(--line)] bg-[var(--bg)]/45 px-3 text-sm"
              >
                <option value="rotational">{t("status.rotational")}</option>
                <option value="lottery">{t("status.lottery")}</option>
              </select>
            </div>
          </div>

          <label className="flex min-h-[44px] cursor-pointer items-center gap-2.5 rounded-md border border-[var(--line)] bg-[var(--bg)]/35 px-3 py-2 text-sm">
            <input
              type="checkbox"
              checked={studentOnly}
              onChange={(e) => setStudentOnly(e.target.checked)}
              className="h-4 w-4 accent-[var(--indigo)]"
            />
            <span>{t("createGroup.studentOnly")}</span>
          </label>

          <p className="text-xs text-[var(--muted)]">{t("createGroup.newOrganizerNote")}</p>

          <Button type="submit" disabled={mutation.isPending} className="w-full">
            {mutation.isPending ? t("common.loading") : t("createGroup.submit")}
          </Button>
        </form>

        <aside className="patch-card patch-top-ochre space-y-4 p-5">
          <h2 className="font-display text-lg font-semibold">{t("createGroup.previewTitle")}</h2>
          <dl className="space-y-3 text-sm">
            <div className="flex justify-between gap-2 border-b border-[var(--line)] pb-2">
              <dt className="text-[var(--muted)]">{t("createGroup.previewPot")}</dt>
              <dd className="font-semibold tabular-nums">{formatBirr(slot1.gross)}</dd>
            </div>
            <div>
              <dt className="text-xs text-[var(--muted)]">{t("createGroup.previewSlot1")}</dt>
              <dd className="mt-1 font-semibold text-[var(--indigo)] tabular-nums">
                {formatBirr(slot1.net)}
              </dd>
              <p className="text-xs text-[var(--muted)] tabular-nums">
                Holdback {formatBirr(slot1.holdback)} · Premium {formatBirr(slot1.premium)}
              </p>
            </div>
            <div>
              <dt className="text-xs text-[var(--muted)]">{t("createGroup.previewLastSlot")}</dt>
              <dd className="mt-1 font-semibold text-[var(--emerald-text)] tabular-nums">
                {formatBirr(lastSlot.net)}
              </dd>
            </div>
          </dl>
        </aside>
      </div>
    </div>
  );
}
