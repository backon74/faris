// Types for the student chat API (design contract, Section 5).
// These will be replaced by types generated from the backend OpenAPI schema.

export type UiLanguage = "en" | "ar";
export type AnswerLanguage = UiLanguage | "mixed";
export type AnswerPath = "fact" | "rag" | "followup" | "referral" | "error";
export type Sender = "student" | "faris";

export interface ChatRequest {
  question: string;
  conversation_id: string | null;
  history: { sender: Sender; content: string }[];
  ui_language: UiLanguage;
}

export interface Source {
  /** "P3" for the marker [P3] on the rag path; null for a fact. */
  ref: string | null;
  kind: "passage" | "fact";
  /** Passage id or fact id. */
  id: string;
  title: string;
  url: string;
  /** YYYY-MM-DD */
  last_verified: string;
  term: string | null;
}

export interface Followup {
  question: string;
  field: "nationality" | "residency" | "major" | "year" | "is_commuter";
}

export interface Referral {
  office: string;
  /** null when the office has not given this detail, as in the backend. */
  email: string | null;
  phone: string | null;
  location: string | null;
  helpdesk_url: string | null;
}

export interface ChatFinal {
  log_id: string;
  /** The conversation this answer was saved in; null for guests. */
  conversation_id: string | null;
  path: AnswerPath;
  language: AnswerLanguage;
  /** On the fact path, the fact's sentence(s) without the headline. */
  answer: string;
  /** The fact's short value (fact path only), null otherwise. */
  headline: string | null;
  sources: Source[];
  followup: Followup | null;
  referral: Referral | null;
  mascot_state: "answering" | "unsure";
}

/** Server-Sent Events of POST /chat, in the order the server sends them. */
export type ChatEvent =
  | { event: "state"; data: { state: "thinking" } }
  | { event: "meta"; data: { path: AnswerPath } }
  | { event: "token"; data: { text: string } }
  | { event: "final"; data: ChatFinal };

export interface RatingRequest {
  log_id: string;
  rating: 1 | -1;
}

/** Multipart POST /speech/transcribe. */
export interface Transcript {
  text: string;
  language: AnswerLanguage;
}

export interface SpeechRequest {
  text: string;
  language: UiLanguage;
}

/** Columns of the profiles table that the student can fill in. */
export interface ProfileFields {
  nationality: string | null;
  residency: "resident" | "non_resident" | null;
  major: string | null;
  /** 1 to 6 */
  year: number | null;
  is_commuter: boolean | null;
  preferred_language: UiLanguage | null;
}

export interface Profile extends ProfileFields {
  consent_at: string;
}

/** Body of PUT /me/profile. consent is needed the first time. */
export interface ProfileRequest extends ProfileFields {
  consent?: true;
}

/** One item of GET /me/conversations, newest first. */
export interface ConversationSummary {
  id: string;
  created_at: string;
  first_question: string;
}

/** One item of GET /me/conversations/{id}, oldest first. Saved answers have no log id (NFR5). */
export interface SavedMessage {
  sender: Sender;
  content: string;
  path: AnswerPath | null;
  headline: string | null;
  sources: Source[] | null;
  followup: Followup | null;
  referral: Referral | null;
  created_at: string;
}
