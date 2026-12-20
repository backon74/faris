"use client";

import { useState } from "react";
import { useLanguage } from "@/components/LanguageProvider";
import { Button } from "@/components/ui/Button";
import { admin } from "@/lib/adminApi";
import { formatDate, formatNumber } from "@/lib/format";
import type { ReviewItem, ReviewStatus } from "@shared/admin";
import { Badge, Loaded, SectionTop, problemText, useLoad } from "./parts";
import styles from "./Admin.module.css";

const STATUSES: ReviewStatus[] = ["open", "resolved", "dismissed"];

/** The review queue (FR9). */
export function ReviewSection({ notify }: { notify: (text: string) => void }) {
  const { language, t } = useLanguage();
  const r = t.admin.review;
  const [status, setStatus] = useState<ReviewStatus>("open");
  const [more, setMore] = useState<ReviewItem[]>([]);
  const [hasMore, setHasMore] = useState(true);
  const state = useLoad(async () => {
    const items = await admin.review.list(status);
    setMore([]);
    setHasMore(items.length === 50);
    return items;
  }, [status]);

  async function loadMore() {
    const next = await admin.review.list(status, (state.data?.length ?? 0) + more.length);
    setMore((items) => [...items, ...next]);
    setHasMore(next.length === 50);
  }

  async function mark(item: ReviewItem, next: ReviewStatus) {
    try {
      await admin.review.update(item.id, next);
      state.setData((items) => items?.filter(({ id }) => id !== item.id));
      setMore((items) => items.filter(({ id }) => id !== item.id));
      notify(t.admin.saved);
    } catch (error) {
      notify(problemText(error, t.admin.common.saveFailed));
    }
  }

  return (
    <>
      <SectionTop title={t.admin.sections.review} lead={r.lead} />
      <div className={styles.filters} role="group" aria-label={t.admin.common.status}>
        {STATUSES.map((value) => (
          <button
            type="button"
            className={styles.tab}
            key={value}
            aria-pressed={status === value}
            onClick={() => setStatus(value)}
          >
            {r[value]}
          </button>
        ))}
      </div>
      <Loaded state={state}>
        {(items) => {
          const all = [...items, ...more];
          if (all.length === 0) return <p className={styles.state}>{r.empty}</p>;
          return (
            <>
              <ul className={styles.cards} style={{ listStyle: "none", padding: 0 }}>
                {all.map((item) => (
                  <li key={item.id} className={styles.card}>
                    <h3 dir="auto">{item.question_text}</h3>
                    <div className={styles.meta}>
                      <Badge
                        tone={item.path === "error" ? "bad" : item.path === "referral" ? "warn" : undefined}
                      >
                        {t.admin.paths[item.path]}
                      </Badge>
                      {item.rating === -1 && <Badge tone="bad">{r.notHelpful}</Badge>}
                      {item.rating === 1 && <Badge tone="good">{r.helpful}</Badge>}
                      {item.citation_failed && <Badge tone="warn">{r.citationStopped}</Badge>}
                      <span className={styles.muted}>{formatDate(item.log_date, language)}</span>
                    </div>
                    <dl>
                      {item.rewritten_question && item.rewritten_question !== item.question_text && (
                        <>
                          <dt>{r.understood}</dt>
                          <dd dir="auto">{item.rewritten_question}</dd>
                        </>
                      )}
                      {item.answer_text && (
                        <>
                          <dt>{r.answer}</dt>
                          <dd dir="auto">{item.answer_text.replaceAll("**", "")}</dd>
                        </>
                      )}
                      {item.referred_office && (
                        <>
                          <dt>{r.referredTo}</dt>
                          <dd>{item.referred_office}</dd>
                        </>
                      )}
                      {item.top_score !== null && (
                        <>
                          <dt>{r.score}</dt>
                          <dd>{formatNumber(Math.round(item.top_score * 100) / 100, language)}</dd>
                        </>
                      )}
                    </dl>
                    <div className={styles.cardActions}>
                      {status === "open" ? (
                        <>
                          <Button variant="primary" onClick={() => mark(item, "resolved")}>
                            {r.resolve}
                          </Button>
                          <button
                            type="button"
                            className={styles.textButton}
                            onClick={() => mark(item, "dismissed")}
                          >
                            {r.dismiss}
                          </button>
                        </>
                      ) : (
                        <button
                          type="button"
                          className={styles.textButton}
                          onClick={() => mark(item, "open")}
                        >
                          {r.reopen}
                        </button>
                      )}
                    </div>
                  </li>
                ))}
              </ul>
              {hasMore && (
                <div className={styles.cardActions}>
                  <button type="button" className={styles.textButton} onClick={loadMore}>
                    {r.more}
                  </button>
                </div>
              )}
            </>
          );
        }}
      </Loaded>
    </>
  );
}
