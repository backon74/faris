import { useEffect, useRef, useState } from "react";
import type { ChatFinal, ChatRequest, SavedConversation, UiLanguage } from "@shared/api";
import type { MascotEvent } from "@shared/mascot";
import { askFaris } from "./api";
import { detectTextLanguage } from "./format";

/** One question and its answer. */
export interface Turn {
  id: string;
  question: string;
  /** "reading" starts with the meta event, "writing" with the first token. */
  status: "thinking" | "reading" | "writing" | "done" | "failed";
  /** The text that has been streamed so far (path "rag" only). */
  text: string;
  final: ChatFinal | null;
  /** From GET /me/conversations. A saved answer has no log id (NFR5). */
  saved: boolean;
}

export interface Chat {
  id: string;
  /** null until the server knows the chat. */
  conversationId: string | null;
  turns: Turn[];
}

const HISTORY_TURNS = 4;

const newId = () => crypto.randomUUID();
const emptyChat = (): Chat => ({ id: newId(), conversationId: null, turns: [] });

export const isWaiting = (turn?: Turn) => turn?.status === "thinking" || turn?.status === "reading";
const isRunning = (turn?: Turn) => isWaiting(turn) || turn?.status === "writing";

/** The last turns, as POST /chat expects them. Failed turns are left out. */
function toHistory(turns: Turn[]): ChatRequest["history"] {
  return turns
    .filter(({ final }) => final && final.path !== "error")
    .slice(-HISTORY_TURNS)
    .flatMap(({ question, final }) => [
      { sender: "student" as const, content: question },
      {
        sender: "faris" as const,
        content: [final!.answer, final!.followup?.question].filter(Boolean).join("\n"),
      },
    ]);
}

/** Turns one item of GET /me/conversations into a chat. */
export function fromSaved({ id, messages }: SavedConversation): Chat {
  const turns: Turn[] = [];
  for (const { sender, content, path, sources } of messages) {
    if (sender === "student") {
      turns.push({ id: newId(), question: content, status: "failed", text: "", final: null, saved: true });
      continue;
    }
    const turn = turns.at(-1);
    if (!turn) continue;
    turn.status = "done";
    turn.final = {
      log_id: "",
      path: path ?? "rag",
      language: detectTextLanguage(content),
      answer: content,
      sources: sources ?? [],
      followup: null,
      referral: null,
      mascot_state: "answering",
    };
  }
  return { id, conversationId: id, turns };
}

export function useChat(language: UiLanguage, send: (event: MascotEvent) => void) {
  const [chat, setChat] = useState(emptyChat);
  const request = useRef<AbortController>(undefined);
  useEffect(() => () => request.current?.abort(), []);

  const last = chat.turns.at(-1);
  const busy = isRunning(last);

  function open(next: Chat = emptyChat()) {
    request.current?.abort();
    setChat(next);
    send({ type: "app_opened" });
  }

  /** Removes a failed question, so the student can change it. */
  function remove(id: string) {
    setChat((now) => ({ ...now, turns: now.turns.filter((turn) => turn.id !== id) }));
    send({ type: "app_opened" });
  }

  async function ask(question: string, replaces?: string) {
    const turns = chat.turns.filter((turn) => turn.id !== replaces);
    const id = newId();
    const update = (change: Partial<Turn> | ((turn: Turn) => Partial<Turn>)) =>
      setChat((now) => ({
        ...now,
        turns: now.turns.map((turn) =>
          turn.id === id ? { ...turn, ...(typeof change === "function" ? change(turn) : change) } : turn,
        ),
      }));

    const turn: Turn = { id, question, status: "thinking", text: "", final: null, saved: false };
    setChat({ ...chat, turns: [...turns, turn] });
    send({ type: "question_sent" });

    const controller = new AbortController();
    request.current = controller;
    try {
      let writing = false;
      let finished = false;
      const events = askFaris(
        {
          question,
          conversation_id: chat.conversationId,
          history: toHistory(turns),
          ui_language: language,
        },
        controller.signal,
      );
      for await (const event of events) {
        if (controller.signal.aborted) return;
        if (event.event === "meta" && event.data.path === "rag") {
          update({ status: "reading" });
        } else if (event.event === "token") {
          if (!writing) send({ type: "first_token" });
          writing = true;
          update(({ text }) => ({ status: "writing", text: text + event.data.text }));
        } else if (event.event === "final") {
          // The final path decides. It can differ from the path in "meta"
          // when the Citation Checker stops an answer halfway.
          finished = true;
          const final = event.data;
          update({ status: final.path === "error" ? "failed" : "done", final });
          send({ type: "final", state: final.mascot_state });
        }
      }
      if (!finished) throw new Error("The stream ended without a final event");
    } catch {
      if (controller.signal.aborted) return;
      update({ status: "failed" });
      send({ type: "failed" });
    }
  }

  return { chat, busy, open, ask, remove };
}
