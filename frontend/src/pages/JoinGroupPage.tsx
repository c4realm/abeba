import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import { Button, ErrorBanner, SuccessBanner, WeaveBand } from "../components/ui";
import { ApiError, apiRequest } from "../lib/api";
import type { Membership, Tier } from "../types/api";

export function JoinGroupPage() {
  const { t } = useTranslation();
  const queryClient = useQueryClient();

  const [inviteCode, setInviteCode] = useState("");
  const [tierRequest, setTierRequest] = useState<Tier>("");
  const [studentId, setStudentId] = useState("");
  const [joined, setJoined] = useState<Membership | null>(null);

  const mutation = useMutation({
    mutationFn: () =>
      apiRequest<Membership>("/api/v1/groups/join/", {
        method: "POST",
        body: {
          invite_code: inviteCode.trim(),
          tier_request: tierRequest,
          ...(studentId.trim() ? { student_id: studentId.trim() } : {}),
        },
      }),
    onSuccess: (membership) => {
      setJoined(membership);
      void queryClient.invalidateQueries({ queryKey: ["groups"] });
    },
  });

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    setJoined(null);
    mutation.mutate();
  };

  return (
    <div className="mx-auto max-w-lg space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="font-display text-3xl font-semibold">{t("joinGroup.title")}</h1>
          <p className="mt-1 text-sm text-[var(--muted)]">{t("joinGroup.subtitle")}</p>
        </div>
        <Link to="/" className="text-sm font-semibold text-[var(--indigo)] hover:underline">
          {t("common.back")}
        </Link>
      </div>

      <WeaveBand />

      <form onSubmit={handleSubmit} className="patch-card patch-top-lilac space-y-4 p-6">
        {mutation.isError && (
          <ErrorBanner
            message={
              mutation.error instanceof ApiError ? mutation.error.message : t("common.errorGeneric")
            }
          />
        )}

        {joined && (
          <SuccessBanner
            message={`${t("joinGroup.successTitle")}: ${t("joinGroup.successBody")}`}
          />
        )}

        <div>
          <label htmlFor="join-code" className="mb-1 block text-sm font-semibold">
            {t("joinGroup.inviteCode")}
          </label>
          <input
            id="join-code"
            type="text"
            required
            maxLength={16}
            value={inviteCode}
            onChange={(e) => setInviteCode(e.target.value)}
            placeholder="aB3dE5gH7j"
            className="min-h-[44px] w-full rounded-md border border-[var(--line)] bg-[var(--bg)]/45 px-3 font-mono text-sm"
          />
        </div>

        <div>
          <label htmlFor="join-tier" className="mb-1 block text-sm font-semibold">
            {t("joinGroup.tierRequest")}
          </label>
          <select
            id="join-tier"
            value={tierRequest}
            onChange={(e) => setTierRequest(e.target.value as Tier)}
            className="min-h-[44px] w-full rounded-md border border-[var(--line)] bg-[var(--bg)]/45 px-3 text-sm"
          >
            <option value="">No preference</option>
            <option value="early">{t("status.early")}</option>
            <option value="middle">{t("status.middle")}</option>
            <option value="late">{t("status.lateTier")}</option>
          </select>
        </div>

        <div>
          <label htmlFor="join-sid" className="mb-1 block text-sm font-semibold">
            {t("joinGroup.studentId")}
          </label>
          <input
            id="join-sid"
            type="text"
            maxLength={32}
            value={studentId}
            onChange={(e) => setStudentId(e.target.value)}
            placeholder="AAU-001"
            className="min-h-[44px] w-full rounded-md border border-[var(--line)] bg-[var(--bg)]/45 px-3 text-sm"
          />
        </div>

        <Button type="submit" disabled={mutation.isPending} className="w-full">
          {mutation.isPending ? t("common.loading") : t("joinGroup.submit")}
        </Button>
      </form>
    </div>
  );
}
