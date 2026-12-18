import type { UiLanguage } from "../api";
import ar from "./ar.json";
import en from "./en.json";

export type Strings = typeof en;

// The type check fails here if a key is missing in Arabic.
export const strings: Record<UiLanguage, Strings> = { en, ar };

export const direction = (language: UiLanguage) =>
  language === "ar" ? "rtl" : "ltr";
