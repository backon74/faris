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

/** "28 March" never breaks between the number and the month. */
export const keepDateTogether = (text: string) =>
  text.replace(/(\p{Nd}+) (?=\p{L})/gu, "$1\u00a0");

const CITATION = /\[(P\d+)\]/g;

/** A citation marker in the text, such as { ref: "P3" } for [P3]. */
export interface Citation {
  ref: string;
}

/** Splits "word.[P1][P3]" into text and citations. */
export function splitCitations(text: string): (string | Citation)[] {
  const parts: (string | Citation)[] = [];
  let end = 0;
  for (const match of text.matchAll(CITATION)) {
    if (match.index > end) parts.push(text.slice(end, match.index));
    parts.push({ ref: match[1] });
    end = match.index + match[0].length;
  }
  if (end < text.length) parts.push(text.slice(end));
  return parts;
}

/**
 * The number shown for each marker: 1, 2, 3 in the order the markers first
 * appear, which is also the order of final.sources (design contract,
 * Section 5). So [P1] and [P3] show as 1 and 2.
 */
export function citationNumbers(text: string): Map<string, number> {
  const numbers = new Map<string, number>();
  for (const match of text.matchAll(CITATION)) {
    if (!numbers.has(match[1])) numbers.set(match[1], numbers.size + 1);
  }
  return numbers;
}

/** The answer without source numbers and list marks, for the voice and the clipboard. */
export const plainText = (answer: string) =>
  answer.replace(/ ?\[P\d+\]/g, "").replace(/^- /gm, "");

/** A date as "2026-12-20" in this computer's time zone (toISOString gives UTC). */
export function localDay(date = new Date()) {
  const pad = (value: number) => String(value).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
}
