"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useReducer,
  useRef,
  type ReactNode,
} from "react";
import {
  IDLE_AFTER_MS,
  nextState,
  type MascotEvent,
  type MascotState,
} from "@shared/mascot";

interface MascotValue {
  state: MascotState;
  send: (event: MascotEvent) => void;
}

const MascotContext = createContext<MascotValue | null>(null);

/** Keeps the current mascot state and the 10 second idle timer. */
export function MascotProvider({ children }: { children: ReactNode }) {
  const [state, dispatch] = useReducer(nextState, "idle");
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);

  const send = useCallback((event: MascotEvent) => {
    if (["question_sent", "final", "speech_started"].includes(event.type)) {
      clearTimeout(timer.current);
    }
    if (event.type === "final") {
      timer.current = setTimeout(
        () => dispatch({ type: "answer_timeout" }),
        IDLE_AFTER_MS,
      );
    }
    dispatch(event);
  }, []);

  useEffect(() => () => clearTimeout(timer.current), []);

  return <MascotContext value={{ state, send }}>{children}</MascotContext>;
}

export function useMascot() {
  const value = useContext(MascotContext);
  if (!value) throw new Error("useMascot needs a MascotProvider");
  return value;
}
