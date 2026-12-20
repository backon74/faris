import { useState } from "react";
import { useLanguage } from "@/components/LanguageProvider";
import { Button } from "@/components/ui/Button";
import { Icon } from "@/components/ui/Icon";
import { rateAnswer } from "@/lib/api";
import { displayLanguage, groupSources, plainText, spokenText } from "@/lib/format";
import type { Speech } from "@/lib/useSpeech";
import type { ChatFinal, RatingRequest } from "@shared/api";
import styles from "./AnswerActions.module.css";

export function AnswerActions({
  final,
  text,
  turnId,
  canRate,
  speech,
}: {
  final: ChatFinal;
  text: string;
  turnId: string;
  /** Saved answers have no log id, so they cannot be rated (NFR5). */
  canRate: boolean;
  speech: Speech;
}) {
  const { t } = useLanguage();
  const [rating, setRating] = useState<RatingRequest["rating"] | null>(null);
  const [copied, setCopied] = useState(false);
  const speaking = speech.id === turnId;

  async function copy() {
    const sources = groupSources(final.sources).documents.map(({ title, url }) => `${title}: ${url}`);
    try {
      await navigator.clipboard.writeText([plainText(text), ...sources].join("\n"));
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      // The browser blocked the clipboard. The answer can still be selected.
    }
  }

  async function rate(next: RatingRequest["rating"]) {
    if (next === rating) return;
    const previous = rating;
    setRating(next);
    try {
      await rateAnswer({ log_id: final.log_id, rating: next });
    } catch {
      setRating(previous);
    }
  }

  return (
    <div className={`arrive ${styles.actions}`}>
      <Button
        aria-pressed={speaking}
        onClick={() =>
          speech.toggle(turnId, spokenText(text), displayLanguage(final.language, text))
        }
      >
        <Icon name={speaking ? "stop" : "listen"} />
        {speaking ? (speech.playing ? t.answer.stop : t.answer.loading) : t.answer.listen}
      </Button>
      <Button onClick={copy}>
        <Icon name={copied ? "check" : "copy"} />
        <span aria-live="polite">{copied ? t.answer.copied : t.answer.copy}</span>
      </Button>
      {canRate && (
        <div className={styles.rating}>
          <Button aria-pressed={rating === 1} onClick={() => rate(1)}>
            <Icon name="helpful" />
            {t.answer.helpful}
          </Button>
          <Button aria-pressed={rating === -1} onClick={() => rate(-1)}>
            <Icon name="notHelpful" />
            {t.answer.notHelpful}
          </Button>
        </div>
      )}
    </div>
  );
}
