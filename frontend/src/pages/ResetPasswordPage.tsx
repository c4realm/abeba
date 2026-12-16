import { useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import { AbebaLogo, Button, ErrorBanner, SuccessBanner, WeaveBand } from "../components/ui";
import { ApiError, apiRequest } from "../lib/api";

export function ResetPasswordPage() {
  const { t } = useTranslation();
  const [identifier, setIdentifier] = useState("");
  const [token, setToken] = useState("");
  const [password, setPassword] = useState("");
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const requestReset = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setMessage(null);
    setBusy(true);
    try {
      const res = await apiRequest<{ detail: string }>("/api/v1/auth/password-reset/request/", {
        method: "POST",
        skipAuthRefresh: true,
        body: { identifier: identifier.trim() },
      });
      setMessage(res.detail);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t("common.errorGeneric"));
    } finally {
      setBusy(false);
    }
  };

  const confirmReset = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setMessage(null);
    setBusy(true);
    try {
      const res = await apiRequest<{ detail: string }>("/api/v1/auth/password-reset/confirm/", {
        method: "POST",
        skipAuthRefresh: true,
        body: { token: token.trim(), password },
      });
      setMessage(res.detail);
      setToken("");
      setPassword("");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t("common.errorGeneric"));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="mx-auto flex min-h-screen max-w-md flex-col justify-center px-4 py-10">
      <div className="mb-4 flex items-center gap-2.5">
        <AbebaLogo size={38} />
        <div className="font-display text-xl font-semibold">
          {t("app.brandAm")} · {t("app.brand")}
        </div>
      </div>
      <WeaveBand className="mb-5" />

      <section className="patch-card patch-top-terracotta space-y-5 p-6">
        <div>
          <h1 className="font-display text-2xl font-semibold">{t("auth.resetTitle")}</h1>
          <p className="mt-1 text-sm text-[var(--muted)]">{t("auth.resetSub")}</p>
        </div>

        {error && <ErrorBanner message={error} />}
        {message && <SuccessBanner message={message} />}

        <form onSubmit={requestReset} className="space-y-3">
          <label htmlFor="reset-id" className="block text-sm font-semibold">
            {t("auth.phone")} / {t("auth.email")}
          </label>
          <input
            id="reset-id"
            type="text"
            required
            value={identifier}
            onChange={(e) => setIdentifier(e.target.value)}
            placeholder="+251911223344"
            className="min-h-[44px] w-full rounded-md border border-[var(--line)] bg-[var(--bg)]/45 px-3 text-sm"
          />
          <Button type="submit" variant="secondary" disabled={busy} className="w-full">
            {t("auth.requestReset")}
          </Button>
        </form>

        <form onSubmit={confirmReset} className="space-y-3 border-t border-[var(--line)] pt-4">
          <div>
            <label htmlFor="reset-token" className="mb-1 block text-sm font-semibold">
              {t("auth.token")}
            </label>
            <input
              id="reset-token"
              type="text"
              required
              value={token}
              onChange={(e) => setToken(e.target.value)}
              className="min-h-[44px] w-full rounded-md border border-[var(--line)] bg-[var(--bg)]/45 px-3 font-mono text-sm"
            />
          </div>
          <div>
            <label htmlFor="reset-pw" className="mb-1 block text-sm font-semibold">
              {t("auth.newPassword")}
            </label>
            <input
              id="reset-pw"
              type="password"
              required
              minLength={10}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="min-h-[44px] w-full rounded-md border border-[var(--line)] bg-[var(--bg)]/45 px-3 text-sm"
            />
          </div>
          <Button type="submit" disabled={busy} className="w-full">
            {t("auth.confirmReset")}
          </Button>
        </form>

        <div className="border-t border-[var(--line)] pt-3 text-center text-sm">
          <Link to="/login" className="font-semibold text-[var(--indigo)] hover:underline">
            {t("auth.signIn")}
          </Link>
        </div>
      </section>
    </div>
  );
}
