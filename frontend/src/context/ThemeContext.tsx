import { useEffect, useState, type ReactNode } from "react";

import { safeGetItem, safeSetItem } from "../lib/storage";
import { ThemeContext, type Theme } from "./useTheme";

function detectInitialTheme(): Theme {
  if (typeof window === "undefined") return "light";
  const stored = safeGetItem("abeba_theme");
  if (stored === "light" || stored === "dark") return stored;
  try {
    return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
  } catch {
    return "light";
  }
}

export function ThemeProvider({ children }: { children: ReactNode }) {
  const [theme, setTheme] = useState<Theme>(detectInitialTheme);

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    safeSetItem("abeba_theme", theme);
  }, [theme]);

  const toggleTheme = () => setTheme((prev) => (prev === "dark" ? "light" : "dark"));

  return <ThemeContext.Provider value={{ theme, toggleTheme }}>{children}</ThemeContext.Provider>;
}
