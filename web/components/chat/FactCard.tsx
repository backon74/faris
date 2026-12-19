import { SmallStar } from "@/components/stage/SmallStar";
import { displayLanguage, formatDate, keepDateTogether, splitFact } from "@/lib/format";
import type { ChatFinal } from "@shared/api";
import { direction, strings } from "@shared/i18n";
import styles from "./FactCard.module.css";

/** A verified fact: the short answer in large type, then where it comes from. */
export function FactCard({ final, live }: { final: ChatFinal; live: boolean }) {
  const language = displayLanguage(final.language, final.answer);
  const t = strings[language].answer;
  const { headline, body } = splitFact(final.answer);

  return (
    <section className={`glass arrive ${styles.card}`} lang={language} dir={direction(language)}>
      <SmallStar live={live} className={styles.star} />
      <div className={`arrive ${styles.answer}`}>
        {headline && <h2>{keepDateTogether(headline)}</h2>}
        <p>{body}</p>
      </div>
      {final.sources.map((source) => (
        <dl key={source.url} className={`arrive ${styles.details}`}>
          <div>
            <dt>{t.source}</dt>
            <dd>
              <a href={source.url} target="_blank" rel="noopener noreferrer">
                {source.title}
              </a>
            </dd>
          </div>
          <div>
            <dt>{t.lastVerified}</dt>
            <dd>
              <time dateTime={source.last_verified}>{formatDate(source.last_verified, language)}</time>
            </dd>
          </div>
          {source.term && (
            <div>
              <dt>{t.term}</dt>
              <dd>{source.term}</dd>
            </div>
          )}
        </dl>
      ))}
    </section>
  );
}
