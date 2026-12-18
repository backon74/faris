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
  email: string;
  phone: string;
  location: string;
  helpdesk_url: string;
}

export interface ChatFinal {
  log_id: string;
  path: AnswerPath;
  language: AnswerLanguage;
  answer: string;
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

/**
 * One item of GET /me/conversations. The contract does not give this shape yet,
 * so it follows the conversations and messages tables (Section 4).
 */
export interface SavedConversation {
  id: string;
  created_at: string;
  messages: {
    sender: Sender;
    content: string;
    path: AnswerPath | null;
    sources: Source[] | null;
  }[];
}
