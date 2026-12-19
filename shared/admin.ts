// Shapes of the admin API (design contract, Section 5), the same as
// backend/app/models/admin.py.

export type ContentStatus = "draft" | "published" | "archived";
export type FactCategory =
  | "office_hours"
  | "facility_hours"
  | "fees"
  | "deadlines"
  | "admissions"
  | "registration"
  | "advising"
  | "visa_residency"
  | "travel"
  | "general";
export type ReviewStatus = "open" | "resolved" | "dismissed";
export type FormLanguage = "en" | "ar" | "mixed";

export interface QuestionForm {
  language: FormLanguage;
  text: string;
}

export interface FactFields {
  fact_key: string;
  category: FactCategory;
  term_code: string | null;
  headline_en: string | null;
  headline_ar: string | null;
  answer_en: string;
  answer_ar: string;
  event_date: string | null;
  applies_to: Record<string, unknown>;
  office_id: string;
  source_url: string;
  last_verified: string;
  status: ContentStatus;
  question_forms: QuestionForm[];
}

export interface Fact extends FactFields {
  id: string;
  updated_at: string;
}

export interface DocumentFields {
  title_en: string;
  title_ar: string;
  doc_type: string;
  source_url: string;
  office_id: string | null;
  term_code: string | null;
  last_verified: string;
  status: ContentStatus;
}

export interface Document extends DocumentFields {
  id: string;
  passages: number;
  updated_at: string;
}

export interface OfficeFields {
  name_en: string;
  name_ar: string;
  email: string | null;
  phone: string | null;
  location_en: string | null;
  location_ar: string | null;
  hours_en: string | null;
  hours_ar: string | null;
  helpdesk_url: string | null;
}

export interface Office extends OfficeFields {
  id: string;
  updated_at: string;
}

export interface Term {
  code: string;
  name_en: string;
  name_ar: string;
  starts_on: string;
  ends_on: string;
  updated_at: string;
}

export interface ReviewItem {
  id: string;
  log_date: string;
  question_text: string;
  rewritten_question: string | null;
  language: FormLanguage | null;
  answer_text: string | null;
  path: "fact" | "rag" | "followup" | "referral" | "error";
  top_score: number | null;
  rating: 1 | -1 | null;
  citation_failed: boolean;
  referred_office: string | null;
  review_status: ReviewStatus;
}

export interface DayStats {
  day: string;
  questions: number;
  fact: number;
  rag: number;
  followup: number;
  referral: number;
  error: number;
  citation_failed: number;
  helpful: number;
  not_helpful: number;
  median_total_ms: number | null;
  median_first_token_ms: number | null;
}

export interface Settings {
  small_model: string;
  large_model: string;
  embedding_model: string;
  reranker_model: string;
  fact_threshold: number;
  fact_margin: number;
  evidence_threshold: number;
  passages_k: number;
  rrf_k: number;
}

export interface IngestReport {
  documents: number;
  passages_written: number;
  texts_embedded: number;
  failed: Record<string, string>;
}
