import type { ConversationSummary, SavedMessage, UiLanguage } from "@shared/api";
import { answerById, toFinal } from "./answers";

/** Like the backend, the mock accepts /me requests only with a token. */
export const isSignedIn = (request: Request) =>
  /^Bearer \S+$/.test(request.headers.get("authorization") ?? "");

export const unauthorized = () =>
  Response.json({ detail: "Not authenticated" }, { status: 401 });

interface MockConversation extends ConversationSummary {
  messages: SavedMessage[];
}

const chat = (
  number: number,
  created_at: string,
  language: UiLanguage,
  question: string,
  answerId: string,
): MockConversation => {
  const id = `00000000-0000-4000-8000-10000000000${number}`;
  const { answer, path, headline, sources, followup, referral } = toFinal(
    answerById(answerId),
    language,
    "",
    id,
  );
  return {
    id,
    created_at,
    first_question: question,
    messages: [
      {
        sender: "student",
        content: question,
        path: null,
        headline: null,
        sources: null,
        followup: null,
        referral: null,
        created_at,
      },
      { sender: "faris", content: answer, path, headline, sources, followup, referral, created_at },
    ],
  };
};

/** Sample chats of the mock student, newest first. */
const conversations: MockConversation[] = [
  chat(1, "2026-12-18T15:20:00Z", "en", "When is the last day to withdraw from a course?", "withdraw"),
  chat(2, "2026-12-17T09:05:00Z", "ar", "كيف أدفع الرسوم الدراسية؟", "payment"),
  chat(3, "2026-12-15T11:40:00Z", "en", "If I withdraw from a course, does it affect my GPA?", "w-grade"),
];

export const conversationList = (): ConversationSummary[] =>
  conversations.map(({ id, created_at, first_question }) => ({ id, created_at, first_question }));

export const conversationMessages = (id: string) =>
  conversations.find((conversation) => conversation.id === id)?.messages ?? null;
