import i18n from "i18next";
import { initReactI18next } from "react-i18next";

import { safeGetItem, safeSetItem } from "../lib/storage";
import { am } from "./am";
import { en } from "./en";

const saved = safeGetItem("abeba_lang");
const initialLng = saved === "am" ? "am" : "en";

void i18n.use(initReactI18next).init({
  resources: {
    en: { translation: en },
    am: { translation: am },
  },
  lng: initialLng,
  fallbackLng: "en",
  interpolation: { escapeValue: false },
});

if (typeof document !== "undefined") {
  document.documentElement.lang = initialLng;
}

export function toggleLanguage(): string {
  const next = i18n.language === "am" ? "en" : "am";
  void i18n.changeLanguage(next);
  safeSetItem("abeba_lang", next);
  if (typeof document !== "undefined") {
    document.documentElement.lang = next;
  }
  return next;
}

export default i18n;
