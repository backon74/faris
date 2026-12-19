import { useLanguage } from "@/components/LanguageProvider";
import styles from "./Questions.module.css";

/** Examples under the question box of an empty chat. */
export function Questions({ onAsk }: { onAsk: (question: string) => void }) {
  const { t } = useLanguage();
  return (
    <ul className={`arrive ${styles.questions}`} data-leaves>
      {t.start.questions.map((question) => (
        <li key={question}>
          <button type="button" onClick={() => onAsk(question)}>
            {question}
          </button>
        </li>
      ))}
    </ul>
  );
}
