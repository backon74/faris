import type { SavedConversation, UiLanguage } from "@shared/api";
import { answerById, sourcesOf } from "./answers";

/** Like the backend, the mock accepts /me requests only with a token. */
export const isSignedIn = (request: Request) =>
  /^Bearer \S+$/.test(request.headers.get("authorization") ?? "");

export const unauthorized = () =>
  Response.json({ detail: "Not authenticated" }, { status: 401 });

const chat = (
  number: number,
  created_at: string,
  language: UiLanguage,
  question: string,
  answerId: string,
): SavedConversation => {
  const item = answerById(answerId);
  return {
    id: `00000000-0000-4000-8000-00000000000${number}`,
    created_at,
    messages: [
      { sender: "student", content: question, path: null, sources: null },
      {
        sender: "faris",
        content: item.answer[language],
        path: item.path,
        sources: sourcesOf(item, language),
      },
    ],
  };
};

/** Sample chats of the mock student, newest first. */
export const savedConversations: SavedConversation[] = [
  chat(1, "2026-12-18T15:20:00Z", "en", "When is the last day to withdraw from a course?", "withdraw"),
  chat(2, "2026-12-17T09:05:00Z", "ar", "كيف أدفع الرسوم الدراسية؟", "payment"),
  chat(3, "2026-12-15T11:40:00Z", "en", "If I withdraw from a course, does it affect my GPA?", "w-grade"),
];
