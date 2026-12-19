import type {
  DayStats,
  Document,
  DocumentFields,
  Fact,
  FactFields,
  IngestReport,
  Office,
  OfficeFields,
  ReviewItem,
  ReviewStatus,
  Settings,
  Term,
} from "@shared/admin";
import { send } from "./api";

// The admin API (design contract, Section 5). Every call sends the staff
// member's token; the backend checks the role on each request.

const json = async <T>(response: Promise<Response>): Promise<T> => (await response).json();
const id = (value: string) => encodeURIComponent(value);
const query = (params: Record<string, string | number | null | undefined>) => {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params))
    if (value !== null && value !== undefined && value !== "") search.set(key, String(value));
  const text = search.toString();
  return text ? `?${text}` : "";
};

export const admin = {
  facts: {
    list: (filters: { status?: string; category?: string } = {}) =>
      json<Fact[]>(send("GET", `/admin/facts${query(filters)}`)),
    create: (body: FactFields) => json<Fact>(send("POST", "/admin/facts", body)),
    update: (factId: string, body: Partial<FactFields>) =>
      json<Fact>(send("PATCH", `/admin/facts/${id(factId)}`, body)),
    remove: (factId: string) => send("DELETE", `/admin/facts/${id(factId)}`),
  },
  documents: {
    list: () => json<Document[]>(send("GET", "/admin/documents")),
    create: (body: DocumentFields) => json<Document>(send("POST", "/admin/documents", body)),
    update: (documentId: string, body: Partial<DocumentFields>) =>
      json<Document>(send("PATCH", `/admin/documents/${id(documentId)}`, body)),
    remove: (documentId: string) => send("DELETE", `/admin/documents/${id(documentId)}`),
  },
  offices: {
    list: () => json<Office[]>(send("GET", "/admin/offices")),
    create: (body: OfficeFields) => json<Office>(send("POST", "/admin/offices", body)),
    update: (officeId: string, body: Partial<OfficeFields>) =>
      json<Office>(send("PATCH", `/admin/offices/${id(officeId)}`, body)),
    remove: (officeId: string) => send("DELETE", `/admin/offices/${id(officeId)}`),
  },
  terms: {
    list: () => json<Term[]>(send("GET", "/admin/terms")),
    create: (body: Omit<Term, "updated_at">) => json<Term>(send("POST", "/admin/terms", body)),
    update: (code: string, body: Partial<Omit<Term, "code" | "updated_at">>) =>
      json<Term>(send("PATCH", `/admin/terms/${id(code)}`, body)),
    remove: (code: string) => send("DELETE", `/admin/terms/${id(code)}`),
  },
  review: {
    list: (status: ReviewStatus, offset = 0) =>
      json<ReviewItem[]>(send("GET", `/admin/review${query({ status, limit: 50, offset })}`)),
    update: (logId: string, review_status: ReviewStatus) =>
      json<ReviewItem>(send("PATCH", `/admin/review/${id(logId)}`, { review_status })),
  },
  stats: (from: string, to: string) => json<DayStats[]>(send("GET", `/admin/stats${query({ from, to })}`)),
  settings: {
    get: () => json<Settings>(send("GET", "/admin/settings")),
    update: (body: Partial<Settings>) => json<Settings>(send("PUT", "/admin/settings", body)),
  },
  ingest: (documentId?: string) =>
    json<IngestReport>(send("POST", `/admin/ingest${query({ document_id: documentId })}`)),
};
