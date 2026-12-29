import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import { Button, ErrorBanner, StatusBadge, SuccessBanner, WeaveBand } from "../components/ui";
import { useAuth } from "../context/useAuth";
import { ApiError, apiRequest } from "../lib/api";
import { formatBirr } from "../lib/format";
import type { CommissionEstimate, FaydaStatus } from "../types/api";

export function ProfilePage() {
  const { t } = useTranslation();
  const { user, refreshProfile } = useAuth();
  const queryClient = useQueryClient();

  const faydaQuery = useQuery({
    queryKey: ["fayda-status"],
    queryFn: () => apiRequest<FaydaStatus>("/api/v1/auth/fayda/status/"),
    enabled: Boolean(user),
  });

  const commissionQuery = useQuery({
    queryKey: ["my-commission"],
    queryFn: () => apiRequest<{ estimate: CommissionEstimate }>("/api/v1/me/commission/"),
    enabled: Boolean(user),
  });

  const faydaSimMutation = useMutation({
    mutationFn: () =>
      apiRequest("/api/v1/auth/fayda/simulate/", {
        method: "POST",
        body: { consent_accepted: true },
      }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["fayda-status"] });
    },
  });

  const [fullName, setFullName] = useState(user?.full_name ?? "");
  const [email, setEmail] = useState(user?.email ?? "");
  const [birthDate, setBirthDate] = useState(user?.birth_date ?? "");
  const [studentId, setStudentId] = useState(user?.student_id ?? "");
  const [feedback, setFeedback] = useState<string | null>(null);

  const updateMutation = useMutation({
    mutationFn: () =>
      apiRequest("/api/v1/auth/me/", {
        method: "PATCH",
        body: {
          full_name: fullName.trim(),
          email: email.trim() || null,
          birth_date: birthDate || null,
          ...(studentId.trim() ? { student_id: studentId.trim() } : {}),
        },
      }),
    onSuccess: async () => {
      await refreshProfile();
      setFeedback(t("profile.saveSuccess"));
    },
  });

  const verifyMutation = useMutation({
    mutationFn: () =>
      apiRequest<{ detail: string }>("/api/v1/auth/verify-email/request/", { method: "POST" }),
    onSuccess: (res) => {
      setFeedback(res.detail);
    },
  });

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    setFeedback(null);
    updateMutation.mutate();
  };

  if (!user) return null;

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="font-display text-3xl font-semibold">{t("profile.title")}</h1>
          <p className="mt-1 text-sm text-[var(--muted)]">{t("profile.subtitle")}</p>
        </div>
        <div className="flex items-center gap-2">
          <StatusBadge value={user.standing} label={t(`status.${user.standing}`)} />
          <StatusBadge value={user.role} />
        </div>
      </div>

      <WeaveBand />

      <form onSubmit={handleSubmit} className="patch-card patch-top-indigo space-y-4 p-6">
        {(updateMutation.isError || verifyMutation.isError) && (
          <ErrorBanner
            message={
              ((updateMutation.error || verifyMutation.error) as ApiError)?.message ??
              t("common.errorGeneric")
            }
          />
        )}
        {feedback && <SuccessBanner message={feedback} />}

        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label className="mb-1 block text-sm font-semibold">{t("auth.phone")}</label>
            <input
              type="text"
              disabled
              value={user.phone}
              className="min-h-[44px] w-full rounded-md border border-[var(--line)] bg-[var(--muted)]/10 px-3 text-sm opacity-75"
            />
          </div>
          <div>
            <label htmlFor="prof-name" className="mb-1 block text-sm font-semibold">
              {t("auth.fullName")}
            </label>
            <input
              id="prof-name"
              type="text"
              required
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              className="min-h-[44px] w-full rounded-md border border-[var(--line)] bg-[var(--bg)]/45 px-3 text-sm"
            />
          </div>
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <div className="mb-1 flex items-center justify-between">
              <label htmlFor="prof-email" className="text-sm font-semibold">
                {t("auth.email")}
              </label>
              <StatusBadge
                value={user.email_verified_at ? "confirmed" : "due"}
                label={user.email_verified_at ? t("profile.verified") : t("profile.unverified")}
              />
            </div>
            <input
              id="prof-email"
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="min-h-[44px] w-full rounded-md border border-[var(--line)] bg-[var(--bg)]/45 px-3 text-sm"
            />
          </div>

          <div>
            <label htmlFor="prof-dob" className="mb-1 block text-sm font-semibold">
              {t("auth.birthDate")}
            </label>
            <input
              id="prof-dob"
              type="date"
              value={birthDate}
              onChange={(e) => setBirthDate(e.target.value)}
              className="min-h-[44px] w-full rounded-md border border-[var(--line)] bg-[var(--bg)]/45 px-3 text-sm"
            />
          </div>
        </div>

        <div>
          <label htmlFor="prof-sid" className="mb-1 block text-sm font-semibold">
            {t("joinGroup.studentId")}
          </label>
          <input
            id="prof-sid"
            type="text"
            value={studentId}
            onChange={(e) => setStudentId(e.target.value)}
            placeholder="AAU-001"
            className="min-h-[44px] w-full rounded-md border border-[var(--line)] bg-[var(--bg)]/45 px-3 text-sm"
          />
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[var(--line)] pt-4">
          <div className="flex flex-wrap gap-2">
            {user.email && !user.email_verified_at && (
              <Button
                type="button"
                variant="secondary"
                disabled={verifyMutation.isPending}
                onClick={() => verifyMutation.mutate()}
              >
                {t("profile.verifyEmailCta")}
              </Button>
            )}
            {!user.email_verified_at && (
              <Link to="/verify-email">
                <Button type="button" variant="ghost">
                  {t("auth.confirmEmail")}
                </Button>
              </Link>
            )}
          </div>
          <Button type="submit" disabled={updateMutation.isPending}>
            {t("common.save")}
          </Button>
        </div>
      </form>

      {/* Fayda eSignet Identity Verification (distinct from login & clearly flags simulations) */}
      <section className="patch-card patch-top-emerald space-y-3 p-6">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="font-display text-xl font-semibold">Fayda Identity Verification</h2>
          <StatusBadge
            value={
              faydaQuery.data?.user_verification?.status === "verified"
                ? "confirmed"
                : faydaQuery.data?.user_verification?.status === "dev_simulation"
                  ? "due"
                  : "draft"
            }
            label={faydaQuery.data?.user_verification?.label ?? faydaQuery.data?.status ?? "—"}
          />
        </div>
        <p className="text-sm text-[var(--muted)]">
          Uses the official Fayda eSignet OpenID Connect (PKCE S256) boundary. Minimal claims only —
          no biometric data or raw ID images are stored.
        </p>
        {faydaQuery.data && !faydaQuery.data.credentials_configured && (
          <p className="rounded-md border border-[var(--line)] bg-[var(--bg)]/45 p-3 text-xs text-[var(--muted)]">
            Fayda partner credentials are not configured in this environment. Production
            verification stays disabled until organizational onboarding completes.
          </p>
        )}
        {faydaQuery.data?.simulation_allowed && (
          <div className="pt-1">
            <Button
              type="button"
              variant="secondary"
              disabled={faydaSimMutation.isPending}
              onClick={() => faydaSimMutation.mutate()}
            >
              Run development simulation (not Fayda verified)
            </Button>
          </div>
        )}
      </section>

      {/* Annual 2% Platform Commission Estimate (separate from 2% early-recipient premium) */}
      {commissionQuery.data?.estimate && (
        <section className="patch-card patch-top-ochre space-y-3 p-6">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="font-display text-xl font-semibold">
              Annual Platform Service Commission (2%)
            </h2>
            <StatusBadge
              value={commissionQuery.data.estimate.collection_enabled ? "active" : "draft"}
              label={
                commissionQuery.data.estimate.collection_enabled
                  ? "Collection enabled"
                  : "Preview only"
              }
            />
          </div>
          <p className="text-xs text-[var(--muted)]">{commissionQuery.data.estimate.note}</p>
          <dl className="grid gap-3 rounded-md border border-[var(--line)] bg-[var(--bg)]/45 p-4 text-sm sm:grid-cols-3">
            <div>
              <dt className="text-xs text-[var(--muted)]">12-month eligible volume</dt>
              <dd className="mt-1 font-semibold tabular-nums">
                {formatBirr(commissionQuery.data.estimate.eligible_volume)}
              </dd>
            </div>
            <div>
              <dt className="text-xs text-[var(--muted)]">Rate</dt>
              <dd className="mt-1 font-semibold tabular-nums">
                {Number(commissionQuery.data.estimate.rate) * 100}%
              </dd>
            </div>
            <div>
              <dt className="text-xs text-[var(--muted)]">Estimated annual fee</dt>
              <dd className="mt-1 font-semibold text-[var(--indigo)] tabular-nums">
                {formatBirr(commissionQuery.data.estimate.estimated_commission)}
              </dd>
            </div>
          </dl>
        </section>
      )}
    </div>
  );
}
