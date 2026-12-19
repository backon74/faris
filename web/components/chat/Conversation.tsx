import { useEffect, useRef } from "react";
import { useLanguage } from "@/components/LanguageProvider";
import { isWaiting, type Turn } from "@/lib/useChat";
import type { Speech } from "@/lib/useSpeech";
import { Answer } from "./Answer";
import styles from "./Conversation.module.css";
import { Failed } from "./Failed";

interface ConversationProps {
  turns: Turn[];
  speech: Speech;
  onAsk: (question: string) => void;
  onRetry: (turn: Turn) => void;
  onEdit: (turn: Turn) => void;
  onCopied: () => void;
}

export function Conversation({ turns, speech, onAsk, onRetry, onEdit, onCopied }: ConversationProps) {
  const { t } = useLanguage();
  const list = useRef<HTMLDivElement>(null);
  const last = turns.at(-1);

  // A new question moves to the top, so its answer is read from the start.
  useEffect(() => {
    const scroller = list.current;
    const turn = scroller?.lastElementChild as HTMLElement | null;
    if (!scroller || !turn) return;
    const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    scroller.scrollTo({ top: turn.offsetTop, behavior: still ? "instant" : "smooth" });
  }, [last?.id]);

  return (
    // tabIndex lets keyboard users scroll a long chat.
    <div ref={list} className={styles.scroller} tabIndex={0} aria-label={t.answer.log} role="log">
      {turns.map((turn) => {
        const newest = turn === last;
        return (
          <section key={turn.id} className={styles.turn} aria-busy={newest && turn.status !== "done"} data-leaves>
            <p className={`arrive ${styles.question}`} dir="auto">
              {turn.question}
            </p>
            {isWaiting(turn) && (
              // The star in the scene works behind this glass.
              <div className={styles.waiting}>
                <div className={styles.lens} />
                <p key={turn.status}>
                  {turn.status === "reading" ? t.answer.reading : t.answer.thinking}
                </p>
              </div>
            )}
            {(turn.status === "writing" || turn.status === "done") && (
              <Answer turn={turn} newest={newest} speech={speech} onAsk={onAsk} onCopied={onCopied} />
            )}
            {turn.status === "failed" && (
              <Failed live={newest} onRetry={() => onRetry(turn)} onEdit={() => onEdit(turn)} />
            )}
          </section>
        );
      })}
    </div>
  );
}
