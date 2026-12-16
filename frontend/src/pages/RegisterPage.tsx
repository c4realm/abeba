import { useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import { Link, useNavigate } from "react-router-dom";

import { AbebaLogo, Button, ErrorBanner, WeaveBand } from "../components/ui";
import { useAuth } from "../context/useAuth";
import { ApiError, apiRequest } from "../lib/api";

export function RegisterPage() {
  const { t } = useTranslation();
  const { login } = useAuth();
  const navigate = useNavigate();

  const [phone, setPhone] = useState("");
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [birthDate, setBirthDate] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await apiRequest("/api/v1/auth/register/", {
        method: "POST",
        skipAuthRefresh: true,
        body: {
          phone: phone.trim(),
          full_name: fullName.trim(),
          ...(email.trim() ? { email: email.trim() } : {}),
          ...(birthDate ? { birth_date: birthDate } : {}),
          password,
        },
      });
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
      <div className="mb-4 flex items-center gap-2.5">
        <AbebaLogo size={40} />
        <div>
          <div className="font-display text-xl font-semibold">
            {t("app.brandAm")} · {t("app.brand")}
          </div>
          <div className="text-xs text-[var(--muted)]">{t("app.tagline")}</div>
        </div>
      </div>

      <WeaveBand className="mb-5" />

      <section className="patch-card patch-top-emerald p-6">
        <h1 className="font-display text-2xl font-semibold text-[var(--ink)]">
          {t("auth.registerTitle")}
        </h1>
        <p className="mt-1 text-sm text-[var(--muted)]">{t("auth.registerSub")}</p>

        <form onSubmit={handleSubmit} className="mt-5 space-y-3.5">
          {error && <ErrorBanner message={error} />}

          <div>
            <label htmlFor="reg-phone" className="mb-1 block text-sm font-semibold">
              {t("auth.phone")}
            </label>
            <input
              id="reg-phone"
              type="tel"
              required
              placeholder={t("auth.phonePlaceholder")}
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
              className="min-h-[44px] w-full rounded-md border border-[var(--line)] bg-[var(--bg)]/45 px-3 text-sm"
            />
          </div>

          <div>
            <label htmlFor="reg-name" className="mb-1 block text-sm font-semibold">
              {t("auth.fullName")}
            </label>
            <input
              id="reg-name"
              type="text"
              required
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              className="min-h-[44px] w-full rounded-md border border-[var(--line)] bg-[var(--bg)]/45 px-3 text-sm"
            />
          </div>

          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <label htmlFor="reg-email" className="mb-1 block text-sm font-semibold">
                {t("auth.email")}
              </label>
              <input
                id="reg-email"
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="min-h-[44px] w-full rounded-md border border-[var(--line)] bg-[var(--bg)]/45 px-3 text-sm"
              />
            </div>
            <div>
              <label htmlFor="reg-dob" className="mb-1 block text-sm font-semibold">
                {t("auth.birthDate")}
              </label>
              <input
                id="reg-dob"
                type="date"
                value={birthDate}
                onChange={(e) => setBirthDate(e.target.value)}
                className="min-h-[44px] w-full rounded-md border border-[var(--line)] bg-[var(--bg)]/45 px-3 text-sm"
              />
            </div>
          </div>

          <div>
            <label htmlFor="reg-pw" className="mb-1 block text-sm font-semibold">
              {t("auth.password")}
            </label>
            <input
              id="reg-pw"
              type="password"
              required
              minLength={10}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="min-h-[44px] w-full rounded-md border border-[var(--line)] bg-[var(--bg)]/45 px-3 text-sm"
            />
          </div>

          <Button type="submit" disabled={submitting} className="w-full">
            {submitting ? t("common.loading") : t("auth.createAccount")}
          </Button>
        </form>

        <p className="mt-5 border-t border-[var(--line)] pt-4 text-center text-sm text-[var(--muted)]">
          {t("auth.haveAccount")}{" "}
          <Link to="/login" className="font-semibold text-[var(--indigo)] hover:underline">
            {t("auth.signIn")}
          </Link>
        </p>
      </section>
    </div>
  );
}
