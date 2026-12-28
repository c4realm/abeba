import { useQuery } from "@tanstack/react-query";
import {
  Bell,
  BookOpen,
  Bot,
  LogOut,
  Moon,
  PlusCircle,
  Shield,
  Sun,
  User as UserIcon,
  UserPlus,
} from "lucide-react";
import { useTranslation } from "react-i18next";
import { Link, NavLink, Outlet, useNavigate } from "react-router-dom";

import { useAuth } from "../context/useAuth";
import { useTheme } from "../context/useTheme";
import { toggleLanguage } from "../i18n";
import { apiRequest } from "../lib/api";
import type { Notice, Paginated } from "../types/api";
import { AbebaLogo, StatusBadge, WeaveBand } from "./ui";

export function Layout() {
  const { t } = useTranslation();
  const { user, logout } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const navigate = useNavigate();

  const { data: noticesData } = useQuery({
    queryKey: ["notices"],
    queryFn: () => apiRequest<Paginated<Notice>>("/api/v1/notices/"),
    enabled: Boolean(user),
    staleTime: 30_000,
  });

  const unreadCount = noticesData?.results.filter((n) => n.read_at === null).length ?? 0;

  const handleLogout = async () => {
    await logout();
    navigate("/login");
  };

  const navLinkClass = ({ isActive }: { isActive: boolean }) =>
    `inline-flex min-h-[40px] items-center gap-1.5 rounded-md px-3 py-1.5 text-sm font-semibold transition-colors ${
      isActive
        ? "bg-[var(--indigo)] text-[var(--on-fill)]"
        : "text-[var(--ink)] hover:bg-[var(--ink)]/5"
    }`;

  return (
    <div className="min-h-screen flex flex-col">
      <header className="sticky top-0 z-30 border-b border-[var(--line)] bg-[var(--card)]/95 backdrop-blur">
        <WeaveBand className="rounded-none h-[6px]" />
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-4 py-2.5">
          <Link to="/" className="flex items-center gap-2.5 no-underline">
            <AbebaLogo size={36} />
            <div>
              <div className="font-display text-lg font-semibold leading-tight text-[var(--ink)]">
                {t("app.brandAm")} · {t("app.brand")}
              </div>
              <div className="text-[11px] font-medium text-[var(--muted)]">
                {t("app.sandboxBanner")}
              </div>
            </div>
          </Link>

          <nav className="flex flex-wrap items-center gap-1" aria-label="Primary">
            <NavLink to="/" end className={navLinkClass}>
              {t("nav.dashboard")}
            </NavLink>
            <NavLink to="/groups/new" className={navLinkClass}>
              <PlusCircle className="h-4 w-4" />
              <span className="hidden sm:inline">{t("nav.create")}</span>
            </NavLink>
            <NavLink to="/join" className={navLinkClass}>
              <UserPlus className="h-4 w-4" />
              <span className="hidden sm:inline">{t("nav.join")}</span>
            </NavLink>
            <NavLink to="/notices" className={navLinkClass}>
              <Bell className="h-4 w-4" />
              <span className="hidden sm:inline">{t("nav.notices")}</span>
              {unreadCount > 0 && (
                <span className="ml-0.5 inline-flex min-w-[20px] items-center justify-center rounded-full bg-[var(--crimson)] px-1.5 py-0.5 text-[11px] font-bold text-[var(--on-fill)] tabular-nums">
                  {unreadCount}
                </span>
              )}
            </NavLink>
            <NavLink to="/assistant" className={navLinkClass}>
              <Bot className="h-4 w-4" />
              <span className="hidden lg:inline">AI</span>
            </NavLink>
            <NavLink to="/rules-and-regulations" className={navLinkClass}>
              <BookOpen className="h-4 w-4" />
              <span className="hidden lg:inline">Rules</span>
            </NavLink>
            {user &&
              ["admin", "compliance", "support", "finance_reviewer", "security_admin"].includes(
                user.role,
              ) && (
                <NavLink to="/admin" className={navLinkClass}>
                  <Shield className="h-4 w-4" />
                  <span className="hidden sm:inline">{t("nav.admin")}</span>
                </NavLink>
              )}
            <NavLink to="/profile" className={navLinkClass}>
              <UserIcon className="h-4 w-4" />
              <span className="hidden md:inline">{user?.full_name || t("nav.profile")}</span>
            </NavLink>
          </nav>

          <div className="flex items-center gap-1.5">
            {user && user.standing !== "good" && <StatusBadge value={user.standing} />}
            <button
              type="button"
              onClick={() => toggleLanguage()}
              className="inline-flex min-h-[38px] min-w-[44px] items-center justify-center rounded border border-[var(--line)] px-2.5 text-xs font-bold text-[var(--ink)] hover:bg-[var(--ink)]/5"
              aria-label="Toggle language"
            >
              {t("nav.language")}
            </button>
            <button
              type="button"
              onClick={toggleTheme}
              className="inline-flex min-h-[38px] min-w-[38px] items-center justify-center rounded border border-[var(--line)] text-[var(--ink)] hover:bg-[var(--ink)]/5"
              aria-label={t("nav.theme")}
            >
              {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>
            <button
              type="button"
              onClick={handleLogout}
              className="inline-flex min-h-[38px] items-center gap-1 rounded border border-[var(--line)] px-2.5 text-xs font-semibold text-[var(--muted)] hover:text-[var(--crimson)]"
              aria-label={t("nav.signOut")}
            >
              <LogOut className="h-4 w-4" />
              <span className="hidden lg:inline">{t("nav.signOut")}</span>
            </button>
          </div>
        </div>
      </header>

      <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-6 sm:py-8">
        <Outlet />
      </main>
    </div>
  );
}
