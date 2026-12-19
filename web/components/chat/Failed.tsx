import { useLanguage } from "@/components/LanguageProvider";
import { SmallStar } from "@/components/stage/SmallStar";
import { Button } from "@/components/ui/Button";
import { AUBH_PHONE, STUDENT_GATEWAY_URL } from "@/lib/config";
import answer from "./Answer.module.css";
import styles from "./Failed.module.css";

/** For path "error" and for a request that did not get through. */
export function Failed({
  live,
  onRetry,
  onEdit,
}: {
  live: boolean;
  onRetry: () => void;
  onEdit: () => void;
}) {
  const { t } = useLanguage();
  return (
    <div className={`glass arrive ${answer.card}`} role="alert" data-leaves>
      <div className={answer.plate}>
        <SmallStar live={live} className={answer.star} />
      </div>
      <div className={answer.text}>
        <h2>{t.error.title}</h2>
        <p>{t.error.body}</p>
      </div>
      <div className={answer.buttons}>
        <Button variant="primary" onClick={onRetry}>
          {t.error.retry}
        </Button>
        <Button onClick={onEdit}>{t.error.edit}</Button>
      </div>
      <p className={styles.contact}>
        {t.error.call}{" "}
        <a href={`tel:${AUBH_PHONE.replace(/\s/g, "")}`} className={answer.phone}>
          {AUBH_PHONE}
        </a>{" "}
        {t.error.or}{" "}
        <a href={STUDENT_GATEWAY_URL} target="_blank" rel="noopener noreferrer">
          {t.error.gateway}
        </a>
        .
      </p>
    </div>
  );
}
