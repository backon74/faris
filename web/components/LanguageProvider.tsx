"use client";

import { createContext, useContext, useState, type ReactNode } from "react";
import { LANGUAGE_COOKIE } from "@/lib/config";
import type { UiLanguage } from "@shared/api";
import { direction, strings, type Strings } from "@shared/i18n";

interface LanguageValue {
  language: UiLanguage;
  t: Strings;
  switchLanguage: () => void;
}

const LanguageContext = createContext<LanguageValue | null>(null);

/** Changes the language in place, so an open chat is not lost. */
export function LanguageProvider({
  initialLanguage,
  children,
}: {
  initialLanguage: UiLanguage;
  children: ReactNode;
}) {
  const [language, setLanguage] = useState(initialLanguage);

  function switchLanguage() {
    const next: UiLanguage = language === "en" ? "ar" : "en";
    const t = strings[next];
    // The server reads the cookie on the next visit.
    document.cookie = `${LANGUAGE_COOKIE}=${next}; path=/; max-age=31536000; samesite=lax`;
    document.documentElement.lang = next;
    document.documentElement.dir = direction(next);
    document.title = `${t.appName} | ${t.tagline}`;
    setLanguage(next);
  }

  return (
    <LanguageContext value={{ language, t: strings[language], switchLanguage }}>
      {children}
    </LanguageContext>
  );
}

export function useLanguage() {
  const value = useContext(LanguageContext);
  if (!value) throw new Error("useLanguage needs a LanguageProvider");
  return value;
}
