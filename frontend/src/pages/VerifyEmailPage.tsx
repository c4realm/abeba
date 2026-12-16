import { useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import { AbebaLogo, Button, ErrorBanner, SuccessBanner, WeaveBand } from "../components/ui";
import { useAuth } from "../context/useAuth";
import { ApiError, apiRequest } from "../lib/api";

export function VerifyEmailPage() {
  const { t } = useTranslation();
  const { user, refreshProfile } = useAuth();
  const [token, setToken] = useState("");
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const handleConfirm = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setMessage(null);
    setBusy(true);
    try {
      const res = await apiRequest<{ detail: string }>("/api/v1/auth/verify-email/confirm/", {
        method: "POST",
        skipAuthRefresh: true,
        body: { token: token.trim() },
      });
      setMessage(res.detail);
      setToken("");
      if (user) await refreshProfile();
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

      <section className="patch-card patch-top-emerald p-6">
        <h1 className="font-display text-2xl font-semibold">{t("auth.verifyEmailTitle")}</h1>
        <p className="mt-1 text-sm text-[var(--muted)]">{t("auth.verifyEmailSub")}</p>

        <form onSubmit={handleConfirm} className="mt-4 space-y-4">
          {error && <ErrorBanner message={error} />}
          {message && <SuccessBanner message={message} />}
          <div>
            <label htmlFor="verify-token" className="mb-1 block text-sm font-semibold">
              {t("auth.token")}
            </label>
            <input
              id="verify-token"
              type="text"
              required
              value={token}
              onChange={(e) => setToken(e.target.value)}
              className="min-h-[44px] w-full rounded-md border border-[var(--line)] bg-[var(--bg)]/45 px-3 font-mono text-sm"
            />
          </div>
          <Button type="submit" disabled={busy} className="w-full">
            {t("auth.confirmEmail")}
          </Button>
        </form>

        <div className="mt-4 border-t border-[var(--line)] pt-3 text-center text-sm">
          <Link
            to={user ? "/profile" : "/login"}
            className="font-semibold text-[var(--indigo)] hover:underline"
          >
            {user ? t("nav.profile") : t("auth.signIn")}
          </Link>
        </div>
      </section>
    </div>
  );
}
