import { useState, type FormEvent } from "react";
import { useLanguage } from "@/components/LanguageProvider";
import { Button } from "@/components/ui/Button";
import styles from "./Panel.module.css";

/**
 * The AI and data notice (FR15). Before the first question the student has to
 * agree. Later it can be read again from the menu.
 */
export function Notice({ agreed, onDone }: { agreed: boolean; onDone: () => void }) {
  const { t } = useLanguage();
  const [checked, setChecked] = useState(false);

  function submit(event: FormEvent) {
    event.preventDefault();
    onDone();
  }

  return (
    <main className={styles.screen}>
      <form className={`glass arrive ${styles.panel}`} onSubmit={submit} data-leaves>
        <h1 tabIndex={-1} data-autofocus>
          {t.notice.title}
        </h1>
        <p className={styles.lead}>{t.notice.lead}</p>
        <dl className={styles.points}>
          {t.notice.points.map(({ title, body }) => (
            <div key={title}>
              <dt>{title}</dt>
              <dd>{body}</dd>
            </div>
          ))}
        </dl>
        {!agreed && (
          <label className={styles.check}>
            <input type="checkbox" checked={checked} onChange={(event) => setChecked(event.target.checked)} />
            {t.notice.agree}
          </label>
        )}
        <div className={styles.buttons} style={{ marginTop: 26 }}>
          <Button type="submit" variant="primary" disabled={!agreed && !checked}>
            {agreed ? t.notice.back : t.notice.start}
          </Button>
        </div>
      </form>
    </main>
  );
}
