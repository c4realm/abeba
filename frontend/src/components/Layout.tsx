import { useQuery } from "@tanstack/react-query";
import {
  Bell,
  BookOpen,
  Home,
  LogOut,
  MessageCircle,
  Mic,
  Moon,
  Shield,
  Sun,
  User as UserIcon,
} from "lucide-react";
import { useTranslation } from "react-i18next";
import { Link, NavLink, Outlet, useNavigate } from "react-router-dom";

import { useAuth } from "../context/useAuth";
import { useTheme } from "../context/useTheme";
import { toggleLanguage } from "../i18n";
import { apiRequest } from "../lib/api";
import type { Notice, Paginated } from "../types/api";
import { AbebaLogo, StatusBadge, WeaveBand } from "./ui";

const OPS_ROLES = new Set(["admin", "compliance", "support", "finance_reviewer", "security_admin"]);

interface ChatUnreadResponse {
  total_unread: number;
  dm_unread: number;
  group_unread: number;
}

export function Layout() {
  const { t, i18n } = useTranslation();
  const { user, logout } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const navigate = useNavigate();
  const isAm = i18n.language === "am";

  const { data: noticesData } = useQuery({
    queryKey: ["notices"],
    queryFn: () => apiRequest<Paginated<Notice>>("/api/v1/notices/"),
    enabled: Boolean(user),
    refetchInterval: 30_000,
  });

  const { data: chatUnreadData } = useQuery({
    queryKey: ["chat-unread"],
    queryFn: () => apiRequest<ChatUnreadResponse>("/api/v1/chats/unread/"),
    enabled: Boolean(user),
    refetchInterval: 15_000,
  });

  const unreadNotices = noticesData?.results.filter((n) => n.read_at === null).length ?? 0;
  const unreadChats = chatUnreadData?.total_unread ?? 0;

  const handleLogout = async () => {
    await logout();
    navigate("/welcome");
  };

  const isOps = Boolean(user && OPS_ROLES.has(user.role));

  const desktopLink = ({ isActive }: { isActive: boolean }) =>
    `inline-flex h-[44px] shrink-0 items-center gap-2 whitespace-nowrap rounded-lg px-3.5 text-[15px] font-semibold transition-colors ${
      isActive
        ? "bg-[var(--indigo)] text-[var(--on-fill)]"
        : "text-[var(--ink)] hover:bg-[var(--ink)]/6"
    }`;

  const mobileTab = ({ isActive }: { isActive: boolean }) =>
    `relative flex min-h-[58px] flex-1 flex-col items-center justify-center gap-0.5 px-1 text-[12px] font-semibold leading-tight transition-colors ${
      isActive ? "text-[var(--indigo)]" : "text-[var(--muted)] hover:text-[var(--ink)]"
    }`;

  return (
    <div className="flex min-h-screen flex-col bg-[var(--bg)] text-[var(--ink)]">
      {/* Reconstructed single-row, crisp-aligned Header */}
      <header className="sticky top-0 z-30 border-b border-[var(--line)] bg-[var(--card)]/96 backdrop-blur">
        <WeaveBand className="h-[5px] rounded-none" />
        <div className="mx-auto flex h-[64px] max-w-7xl items-center justify-between gap-3 px-3 sm:px-6">
          {/* Left: Brand */}
          <Link
            to="/"
            className="flex min-h-[44px] shrink-0 items-center gap-2.5 no-underline"
            aria-label={t("app.brand")}
          >
            <AbebaLogo size={38} />
            <div className="leading-tight">
              <div className="font-display text-lg font-semibold text-[var(--ink)] whitespace-nowrap">
                {t("app.brandAm")}
                <span className="hidden sm:inline"> · {t("app.brand")}</span>
              </div>
              <div className="hidden text-[11px] font-medium text-[var(--muted)] xl:block">
                {isAm ? "የሙከራ ሁኔታ" : "Sandbox Mode"}
              </div>
            </div>
          </Link>

          {/* Center: Clean aligned Desktop Nav (single row, never wraps) */}
          <nav
            className="hidden items-center gap-1 lg:flex"
            aria-label={isAm ? "ዋና ማውጫ" : "Primary navigation"}
          >
            <NavLink to="/" end className={desktopLink}>
              <Home className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>{isAm ? "መነሻ" : "Home"}</span>
            </NavLink>

            <NavLink to="/messages" className={desktopLink}>
              <MessageCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>{isAm ? "መልዕክት" : "Messages"}</span>
              {unreadChats > 0 && (
                <span
                  aria-label={`${unreadChats} unread messages`}
                  className="inline-flex min-w-[20px] items-center justify-center rounded-full bg-[var(--crimson)] px-1.5 py-0.5 text-[11px] font-bold text-[var(--on-fill)] tabular-nums"
                >
                  {unreadChats}
                </span>
              )}
            </NavLink>

            <NavLink to="/notices" className={desktopLink}>
              <Bell className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>{t("nav.notices")}</span>
              {unreadNotices > 0 && (
                <span
                  aria-label={`${unreadNotices} unread notices`}
                  className="inline-flex min-w-[20px] items-center justify-center rounded-full bg-[var(--terracotta)] px-1.5 py-0.5 text-[11px] font-bold text-[var(--on-fill)] tabular-nums"
                >
                  {unreadNotices}
                </span>
              )}
            </NavLink>

            <NavLink
              to="/assistant"
              className={({ isActive }) =>
                `inline-flex h-[44px] shrink-0 items-center gap-2 whitespace-nowrap rounded-lg border px-3.5 text-[15px] font-semibold transition-colors ${
                  isActive
                    ? "border-[var(--indigo)] bg-[var(--indigo)] text-[var(--on-fill)]"
                    : "border-[var(--ochre)]/70 bg-[var(--ochre)]/16 text-[var(--ink)] hover:bg-[var(--ochre)]/26"
                }`
              }
            >
              <Mic className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>Addis AI</span>
            </NavLink>

            <NavLink to="/rules-and-regulations" className={desktopLink}>
              <BookOpen className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>{isAm ? "ደንብ" : "Rules"}</span>
            </NavLink>

            {isOps && (
              <NavLink to="/admin" className={desktopLink}>
                <Shield className="h-4 w-4 shrink-0" aria-hidden="true" />
                <span>{t("nav.admin")}</span>
              </NavLink>
            )}
          </nav>

          {/* Right: Consistent 44px Utility Controls */}
          <div className="flex shrink-0 items-center gap-1.5">
            {user && user.standing !== "good" && (
              <span className="hidden sm:inline-flex">
                <StatusBadge value={user.standing} label={t(`status.${user.standing}`)} />
              </span>
            )}

            <NavLink
              to="/profile"
              className={({ isActive }) =>
                `hidden h-[44px] items-center gap-2 rounded-lg border px-3 text-sm font-semibold lg:inline-flex ${
                  isActive
                    ? "border-[var(--indigo)] bg-[var(--indigo)] text-[var(--on-fill)]"
                    : "border-[var(--line)] bg-[var(--bg)]/45 text-[var(--ink)] hover:bg-[var(--ink)]/6"
                }`
              }
              aria-label={t("nav.profile")}
            >
              <UserIcon className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span className="max-w-[110px] truncate">
                {user?.full_name?.trim().split(/\s+/)[0] || t("nav.profile")}
              </span>
            </NavLink>

            {isOps && (
              <NavLink
                to="/admin"
                aria-label={t("nav.admin")}
                className="inline-flex h-[44px] w-[44px] items-center justify-center rounded-lg border border-[var(--line)] bg-[var(--bg)]/45 text-[var(--ink)] hover:bg-[var(--ink)]/6 lg:hidden"
              >
                <Shield className="h-5 w-5" aria-hidden="true" />
              </NavLink>
            )}

            <button
              type="button"
              onClick={() => toggleLanguage()}
              className="inline-flex h-[44px] min-w-[48px] items-center justify-center rounded-lg border border-[var(--line)] bg-[var(--bg)]/45 px-2.5 text-sm font-bold text-[var(--ink)] hover:bg-[var(--ink)]/6"
              aria-label={isAm ? "Switch to English" : "ወደ አማርኛ ቀይር"}
            >
              {t("nav.language")}
            </button>

            <button
              type="button"
              onClick={toggleTheme}
              className="inline-flex h-[44px] w-[44px] items-center justify-center rounded-lg border border-[var(--line)] bg-[var(--bg)]/45 text-[var(--ink)] hover:bg-[var(--ink)]/6"
              aria-label={t("nav.theme")}
            >
              {theme === "dark" ? (
                <Sun className="h-5 w-5" aria-hidden="true" />
              ) : (
                <Moon className="h-5 w-5" aria-hidden="true" />
              )}
            </button>

            <button
              type="button"
              onClick={handleLogout}
              className="inline-flex h-[44px] w-[44px] items-center justify-center rounded-lg border border-[var(--line)] bg-[var(--bg)]/45 text-[var(--muted)] hover:text-[var(--crimson)]"
              aria-label={t("nav.signOut")}
              title={t("nav.signOut")}
            >
              <LogOut className="h-5 w-5" aria-hidden="true" />
            </button>
          </div>
        </div>
      </header>

      <main className="main-bottom-pad mx-auto w-full max-w-7xl flex-1 px-4 py-6 sm:px-6 sm:py-8">
        <Outlet />
      </main>

      {/* Thumb-friendly Phone/Tablet Bottom Bar with highlighted Addis AI Voice button */}
      <nav
        aria-label={isAm ? "የስልክ ማውጫ" : "Mobile navigation"}
        className="bottom-nav-safe fixed inset-x-0 bottom-0 z-30 border-t border-[var(--line)] bg-[var(--card)]/98 backdrop-blur lg:hidden"
      >
        <div className="mx-auto flex max-w-lg items-stretch justify-around px-1">
          <NavLink to="/" end className={mobileTab}>
            {({ isActive }) => (
              <>
                <span
                  className={`flex h-8 w-11 items-center justify-center rounded-full ${
                    isActive ? "bg-[var(--indigo)]/15" : ""
                  }`}
                >
                  <Home className="h-5 w-5" aria-hidden="true" />
                </span>
                <span>{isAm ? "መነሻ" : "Home"}</span>
              </>
            )}
          </NavLink>

          <NavLink to="/messages" className={mobileTab}>
            {({ isActive }) => (
              <>
                <span
                  className={`relative flex h-8 w-11 items-center justify-center rounded-full ${
                    isActive ? "bg-[var(--indigo)]/15" : ""
                  }`}
                >
                  <MessageCircle className="h-5 w-5" aria-hidden="true" />
                  {unreadChats > 0 && (
                    <span className="absolute -top-0.5 right-0.5 inline-flex min-w-[18px] items-center justify-center rounded-full bg-[var(--crimson)] px-1 text-[10px] font-bold text-[var(--on-fill)] tabular-nums">
                      {unreadChats}
                    </span>
                  )}
                </span>
                <span>{isAm ? "መልዕክት" : "Chat"}</span>
              </>
            )}
          </NavLink>

          <NavLink to="/assistant" className={mobileTab}>
            {({ isActive }) => (
              <>
                <span
                  className={`flex h-9 w-12 items-center justify-center rounded-full border ${
                    isActive
                      ? "border-[var(--indigo)] bg-[var(--indigo)] text-[var(--on-fill)]"
                      : "border-[var(--ochre)] bg-[var(--ochre)]/25 text-[var(--ink)]"
                  }`}
                >
                  <Mic className="h-5 w-5" aria-hidden="true" />
                </span>
                <span>Addis AI</span>
              </>
            )}
          </NavLink>

          <NavLink to="/notices" className={mobileTab}>
            {({ isActive }) => (
              <>
                <span
                  className={`relative flex h-8 w-11 items-center justify-center rounded-full ${
                    isActive ? "bg-[var(--indigo)]/15" : ""
                  }`}
                >
                  <Bell className="h-5 w-5" aria-hidden="true" />
                  {unreadNotices > 0 && (
                    <span className="absolute -top-0.5 right-0.5 inline-flex min-w-[18px] items-center justify-center rounded-full bg-[var(--terracotta)] px-1 text-[10px] font-bold text-[var(--on-fill)] tabular-nums">
                      {unreadNotices}
                    </span>
                  )}
                </span>
                <span>{isAm ? "ማሳወቂያ" : "Notices"}</span>
              </>
            )}
          </NavLink>

          <NavLink to="/profile" className={mobileTab}>
            {({ isActive }) => (
              <>
                <span
                  className={`flex h-8 w-11 items-center justify-center rounded-full ${
                    isActive ? "bg-[var(--indigo)]/15" : ""
                  }`}
                >
                  <UserIcon className="h-5 w-5" aria-hidden="true" />
                </span>
                <span>{isAm ? "እኔ" : "Me"}</span>
              </>
            )}
          </NavLink>
        </div>
      </nav>
    </div>
  );
}
