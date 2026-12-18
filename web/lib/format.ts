import type { AnswerLanguage, UiLanguage } from "@shared/api";

const dateFormats: Record<UiLanguage, Intl.DateTimeFormat> = {
  en: new Intl.DateTimeFormat("en-GB", { dateStyle: "long", timeZone: "UTC" }),
  // "nu-arab" keeps the digits as ٠١٢٣ in every browser.
  ar: new Intl.DateTimeFormat("ar-u-nu-arab", {
    day: "numeric",
    month: "long",
    year: "numeric",
    timeZone: "UTC",
  }),
};

/** "2027-01-20" becomes "20 January 2027" or "٢٠ يناير ٢٠٢٧". */
export function formatDate(isoDate: string, language: UiLanguage) {
  return dateFormats[language].format(new Date(`${isoDate}T00:00:00Z`));
}

const numberFormats: Record<UiLanguage, Intl.NumberFormat> = {
  en: new Intl.NumberFormat("en-GB"),
  ar: new Intl.NumberFormat("ar-u-nu-arab"),
};

export const formatNumber = (value: number, language: UiLanguage) =>
  numberFormats[language].format(value);

export const detectTextLanguage = (text: string): UiLanguage =>
  /[\u0600-\u06FF]/.test(text) ? "ar" : "en";

/** The language to show an answer in. A mixed question gets one or the other. */
export const displayLanguage = (language: AnswerLanguage, answer: string): UiLanguage =>
  language === "mixed" ? detectTextLanguage(answer) : language;

/**
 * A fact answer holds the short answer on the first line and the full
 * sentence below it. An answer with one line has no headline.
 */
export function splitFact(answer: string) {
  const [first, ...rest] = answer.split("\n");
  const body = rest.join("\n").trim();
  return body ? { headline: first, body } : { headline: null, body: first };
}

/** "28 March" never breaks between the number and the month. */
export const keepDateTogether = (text: string) =>
  text.replace(/(\p{Nd}+) (?=\p{L})/gu, "$1\u00a0");

const CITATION = /\[P?(\d+)\]/g;

/** Splits "word.[1][2]" into text and source numbers, which start at 1. */
export function splitCitations(text: string): (string | number)[] {
  const parts: (string | number)[] = [];
  let end = 0;
  for (const match of text.matchAll(CITATION)) {
    if (match.index > end) parts.push(text.slice(end, match.index));
    parts.push(Number(match[1]));
    end = match.index + match[0].length;
  }
  if (end < text.length) parts.push(text.slice(end));
  return parts;
}

/** The answer without source numbers and list marks, for the voice and the clipboard. */
export const plainText = (answer: string) =>
  answer.replace(/ ?\[P?\d+\]/g, "").replace(/^- /gm, "");
