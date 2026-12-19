import { randomUUID } from "node:crypto";
import { setTimeout as wait } from "node:timers/promises";
import type { ChatEvent, ChatRequest } from "@shared/api";
import { detectLanguage, findAnswer, toFinal } from "@/mocks/answers";
import { isSignedIn } from "@/mocks/student";

// Mock of POST /chat (design contract, Section 5). It sends the same events in
// the same order as the backend will.

const THINKING_MS = 2400;
const READING_MS = 700;
const WORD_MS = 34;

export async function POST(request: Request) {
  const body = (await request.json().catch(() => null)) as ChatRequest | null;
  const question = typeof body?.question === "string" ? body.question.trim() : "";
  if (!body || !question) {
    return Response.json({ detail: "question is required" }, { status: 422 });
  }

  const lastAnswer = body.history?.findLast(({ sender }) => sender === "faris")?.content;
  const language = detectLanguage(question);
  // Like the backend, a signed-in student's first question starts a conversation.
  const conversationId = isSignedIn(request) ? (body.conversation_id ?? randomUUID()) : null;
  const final = toFinal(findAnswer(question, lastAnswer), language, randomUUID(), conversationId);

  const encoder = new TextEncoder();
  const pause = (ms: number) => wait(ms, undefined, { signal: request.signal });
  const stream = new ReadableStream<Uint8Array>({
    async start(controller) {
      const send = ({ event, data }: ChatEvent) =>
        controller.enqueue(encoder.encode(`event: ${event}\ndata: ${JSON.stringify(data)}\n\n`));
      try {
        send({ event: "state", data: { state: "thinking" } });
        await pause(THINKING_MS);
        send({ event: "meta", data: { path: final.path } });
        if (final.path === "rag") {
          await pause(READING_MS);
          for (const text of final.answer.match(/\S+\s*/g) ?? []) {
            send({ event: "token", data: { text } });
            await pause(WORD_MS);
          }
        }
        send({ event: "final", data: final });
        controller.close();
      } catch {
        // The student closed the page or started a new chat.
      }
    },
  });

  return new Response(stream, {
    headers: {
      "Content-Type": "text/event-stream; charset=utf-8",
      "Cache-Control": "no-cache, no-transform",
    },
  });
}
