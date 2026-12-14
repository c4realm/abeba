import { useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import { Link, useNavigate } from "react-router-dom";

import { AbebaLogo, Button, ErrorBanner, WeaveBand } from "../components/ui";
import { useAuth } from "../context/useAuth";
import { useTheme } from "../context/useTheme";
import { toggleLanguage } from "../i18n";
import { ApiError } from "../lib/api";

export function LoginPage() {
  const { t } = useTranslation();
  const { login } = useAuth();
  const { toggleTheme } = useTheme();
  const navigate = useNavigate();

  const [phone, setPhone] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await login(phone.trim(), password);
      navigate("/");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t("common.errorGeneric"));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="mx-auto flex min-h-screen max-w-md flex-col justify-center px-4 py-10">
      <div className="mb-4 flex items-center justify-between">
        <div className="flex items-center gap-2.5">
          <AbebaLogo size={40} />
          <div>
            <div className="font-display text-xl font-semibold">
              {t("app.brandAm")} · {t("app.brand")}
            </div>
            <div className="text-xs text-[var(--muted)]">{t("app.tagline")}</div>
          </div>
        </div>
        <div className="flex gap-1.5">
          <button
            type="button"
            onClick={() => toggleLanguage()}
            className="min-h-[36px] rounded border border-[var(--line)] bg-[var(--card)] px-2.5 text-xs font-bold"
          >
            {t("nav.language")}
          </button>
          <button
            type="button"
            onClick={toggleTheme}
            className="min-h-[36px] rounded border border-[var(--line)] bg-[var(--card)] px-2.5 text-xs font-semibold"
          >
            {t("nav.theme")}
          </button>
        </div>
      </div>

      <WeaveBand className="mb-5" />

      <section className="patch-card patch-top-indigo p-6">
        <h1 className="font-display text-2xl font-semibold text-[var(--ink)]">
          {t("auth.loginTitle")}
        </h1>
        <p className="mt-1 text-sm text-[var(--muted)]">{t("auth.loginSub")}</p>

        <form onSubmit={handleSubmit} className="mt-5 space-y-4">
          {error && <ErrorBanner message={error} />}

          <div>
            <label htmlFor="login-phone" className="mb-1 block text-sm font-semibold">
              {t("auth.phone")}
            </label>
            <input
              id="login-phone"
              type="tel"
              required
              autoComplete="tel"
              placeholder={t("auth.phonePlaceholder")}
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
              className="min-h-[44px] w-full rounded-md border border-[var(--line)] bg-[var(--bg)]/45 px-3 text-sm"
            />
          </div>

          <div>
            <label htmlFor="login-password" className="mb-1 block text-sm font-semibold">
              {t("auth.password")}
            </label>
            <input
              id="login-password"
              type="password"
              required
              autoComplete="current-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="min-h-[44px] w-full rounded-md border border-[var(--line)] bg-[var(--bg)]/45 px-3 text-sm"
            />
          </div>

          <Button type="submit" disabled={submitting} className="w-full">
            {submitting ? t("common.loading") : t("auth.signIn")}
          </Button>
        </form>

        <div className="mt-5 flex flex-wrap items-center justify-between gap-2 border-t border-[var(--line)] pt-4 text-sm">
          <Link to="/reset-password" className="font-medium text-[var(--indigo)] hover:underline">
            {t("auth.forgotPassword")}
          </Link>
          <span className="text-[var(--muted)]">
            {t("auth.needAccount")}{" "}
            <Link to="/register" className="font-semibold text-[var(--indigo)] hover:underline">
              {t("auth.createAccount")}
            </Link>
          </span>
        </div>
      </section>
    </div>
  );
}
