// Faris state machine (design contract, Section 7).
// Pure logic only: how Faris is drawn belongs to MascotSlot in each client.

export type MascotState =
  | "idle"
  | "listening"
  | "thinking"
  | "answering"
  | "unsure";

export type MascotEvent =
  | { type: "app_opened" }
  | { type: "input_started" } // the question box has text
  | { type: "input_cleared" }
  | { type: "talk_started" } // push-to-talk held
  | { type: "talk_ended" }
  | { type: "question_sent" }
  | { type: "first_token" }
  | { type: "final"; state: "answering" | "unsure" } // final.mascot_state
  | { type: "speech_started" } // text-to-speech
  | { type: "failed" }
  | { type: "answer_timeout" }; // IDLE_AFTER_MS after an answer finishes

/** Faris goes back to idle this long after an answer finishes. */
export const IDLE_AFTER_MS = 10_000;

export function nextState(
  current: MascotState,
  event: MascotEvent,
): MascotState {
  switch (event.type) {
    case "app_opened":
      return "idle";
    case "question_sent":
      return "thinking";
    case "first_token":
    case "speech_started":
      return "answering";
    case "final":
      return event.state;
    case "failed":
      return "unsure";
    case "input_started":
    case "talk_started":
      // The student can type the next question while Faris works on this one.
      return current === "thinking" ? current : "listening";
    case "input_cleared":
    case "talk_ended":
      return current === "listening" ? "idle" : current;
    case "answer_timeout":
      return current === "answering" ? "idle" : current;
  }
}
