import { useRef, useState } from "react";
import { SmallStar } from "@/components/stage/SmallStar";
import { Button } from "@/components/ui/Button";
import { Icon } from "@/components/ui/Icon";
import { groupSources, detectTextLanguage, displayLanguage, formatDate, formatNumber } from "@/lib/format";
import { useSteadyText } from "@/lib/useSteadyText";
import type { Turn } from "@/lib/useChat";
import type { Speech } from "@/lib/useSpeech";
import type { Referral, Source, UiLanguage } from "@shared/api";
import { direction, strings } from "@shared/i18n";
import styles from "./Answer.module.css";
import { AnswerActions } from "./AnswerActions";
import { FactCard } from "./FactCard";
import { FollowupChoices } from "./FollowupChoices";
import { RichText } from "./RichText";

interface AnswerProps {
  turn: Turn;
  newest: boolean;
  speech: Speech;
  onAsk: (question: string) => void;
  onCopied: () => void;
}

/**
 * The whole text of an answer. After the final event it is final.answer, which
 * equals the streamed text, also when the Citation Checker stops an answer
 * halfway (design contract, Section 5).
 */
const fullText = ({ text, final }: Turn) => final?.answer ?? text;

/** An answer is shown in its own language, which can differ from the interface. */
export function Answer({ turn, newest, speech, onAsk, onCopied }: AnswerProps) {
  const { final } = turn;
  const card = useRef<HTMLDivElement>(null);
  // Saved answers, and answers without streaming, are there at once.
  const [live] = useState(turn.status === "writing");
  const text = fullText(turn);
  const steady = useSteadyText(text, final !== null, live);
  const { documents, numbers } = groupSources(final?.sources ?? []);

  const language = final ? displayLanguage(final.language, text) : detectTextLanguage(text);
  const t = strings[language].answer;
  const frame = { lang: language, dir: direction(language) };
  const actions = final && steady.finished && (
    <AnswerActions final={final} text={text} turnId={turn.id} canRate={!turn.saved} speech={speech} />
  );

  // A reply about Faris himself has no source, so it is an ordinary answer.
  if (final?.path === "fact" && final.sources.length > 0) {
    return (
      <div className={styles.answer}>
        <FactCard final={final} live={newest} />
        {actions}
      </div>
    );
  }

  return (
    <div className={styles.answer}>
      <div ref={card} className={`glass arrive ${styles.card}`} {...frame}>
        <div className={styles.plate}>
          <SmallStar live={newest} className={styles.star} />
        </div>
        <div className={styles.text}>
          {final?.followup && <h2>{final.followup.question}</h2>}
          <RichText
            text={steady.text}
            live={live}
            citeLabel={t.source}
            numbers={numbers}
            formatNumber={(value) => formatNumber(value, language)}
            onCite={(number) =>
              card.current?.querySelector<HTMLElement>(`[data-source="${number}"]`)?.focus()
            }
          />
        </div>
        {steady.finished && final && (
          <>
            {final.followup && newest && (
              <FollowupChoices field={final.followup.field} language={language} onAsk={onAsk} />
            )}
            {final.referral && (
              <ReferralDetails
                referral={final.referral}
                partial={turn.text.trim() !== ""}
                question={turn.question}
                language={language}
                onCopied={onCopied}
              />
            )}
            {documents.length > 0 && <Sources sources={documents} language={language} />}
          </>
        )}
      </div>
      {!final?.followup && actions}
    </div>
  );
}

/**
 * Passages are English pages (design contract, Section 5). In an Arabic
 * answer their titles are Arabic, so each one is labeled as an English source.
 */
function Sources({ sources, language }: { sources: Source[]; language: UiLanguage }) {
  const t = strings[language].answer;
  const englishSource = strings[language].sources.english_source;
  return (
    <section className={`arrive ${styles.sources}`}>
      <h3>{sources.length > 1 ? t.sources : t.source}</h3>
      <ol>
        {sources.map((source, index) => (
          <li key={source.id}>
            {sources.length > 1 && (
              <span className={styles.number}>{formatNumber(index + 1, language)}</span>
            )}
            <div>
              <a
                href={source.url}
                target="_blank"
                rel="noopener noreferrer"
                hrefLang={source.kind === "passage" ? "en" : undefined}
                data-source={index + 1}
              >
                {source.title}
              </a>
              {language === "ar" && source.kind === "passage" && (
                <p className={styles.englishSource}>{englishSource}</p>
              )}
              <p>
                {t.lastVerified}{" "}
                <time dateTime={source.last_verified}>{formatDate(source.last_verified, language)}</time>
                {source.term && ` (${source.term})`}
              </p>
            </div>
          </li>
        ))}
      </ol>
    </section>
  );
}

function ReferralDetails({
  referral,
  partial,
  question,
  language,
  onCopied,
}: {
  referral: Referral;
  /** True when the Citation Checker stopped an answer after some sentences. */
  partial: boolean;
  question: string;
  language: UiLanguage;
  onCopied: () => void;
}) {
  const t = strings[language].referral;

  async function copyQuestion() {
    try {
      await navigator.clipboard.writeText(question);
      onCopied();
    } catch {
      // The browser blocked the clipboard. The question can still be selected.
    }
  }

  return (
    <section className={`arrive ${styles.referral}`}>
      {partial && <p>{t.partial_intro}</p>}
      <h3>{referral.office}</h3>
      {/* An office may have no phone, email, location or form yet. */}
      <dl>
        {referral.email && (
          <div>
            <dt>{t.email}</dt>
            <dd>
              <a href={`mailto:${referral.email}`}>{referral.email}</a>
            </dd>
          </div>
        )}
        {referral.phone && (
          <div>
            <dt>{t.phone}</dt>
            <dd>
              <a href={`tel:${referral.phone.replace(/\s/g, "")}`} className={styles.phone}>
                {referral.phone}
              </a>
            </dd>
          </div>
        )}
        {referral.location && (
          <div>
            <dt>{t.location}</dt>
            <dd>{referral.location}</dd>
          </div>
        )}
      </dl>
      <div className={styles.buttons}>
        {referral.helpdesk_url && (
          <a className={styles.helpdesk} href={referral.helpdesk_url} target="_blank" rel="noopener noreferrer">
            {t.helpdesk}
          </a>
        )}
        <Button onClick={copyQuestion}>
          <Icon name="copy" />
          {t.copyQuestion}
        </Button>
      </div>
    </section>
  );
}
