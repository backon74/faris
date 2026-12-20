import type { AnswerLanguage, Source, UiLanguage } from "@shared/api";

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
 * Passages of one document are shown as one source (design contract,
 * Section 5). numbers gives the number of the document for each marker, 1, 2, 3
 * in the order of the answer. It is empty when the whole answer comes from one
 * document, because the same number after every line says nothing.
 */
export function groupSources(sources: Source[]) {
  const documents: Source[] = [];
  const numbers = new Map<string, number>();
  for (const source of sources) {
    let index = documents.findIndex(({ url }) => url === source.url);
    if (index < 0) index = documents.push(source) - 1;
    if (source.ref) numbers.set(source.ref, index + 1);
  }
  if (documents.length < 2) numbers.clear();
  return { documents, numbers };
}

/** The answer without source numbers, list marks and bold marks, for the clipboard. */
export const plainText = (answer: string) =>
  answer.replace(/ ?\[P\d+\]/g, "").replace(/^- /gm, "").replaceAll("**", "");

/** The answer as sentences, for the voice. Every line ends with a stop. */
export const spokenText = (answer: string) =>
  plainText(answer)
    .split(/\n+/)
    .filter(Boolean)
    .map((line) => (/[.!?؟:]$/.test(line) ? line : `${line}.`))
    .join(" ");

/** A date as "2026-12-20" in this computer's time zone (toISOString gives UTC). */
export function localDay(date = new Date()) {
  const pad = (value: number) => String(value).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
}
