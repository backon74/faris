import { Button } from "@/components/ui/Button";
import type { Followup, UiLanguage } from "@shared/api";
import { strings } from "@shared/i18n";
import styles from "./Answer.module.css";

/** A short list is easier to scan. Any other major can be typed. */
const MAJORS = ["computer_science", "computer_engineering", "finance", "management", "other"];

/** Ready answers to a follow-up question. The student can also type, or skip. */
export function FollowupChoices({
  field,
  language,
  onAsk,
}: {
  field: Followup["field"];
  language: UiLanguage;
  onAsk: (answer: string) => void;
}) {
  const t = strings[language];
  const options: Record<string, string> = t.options[field];
  const keys = field === "major" ? MAJORS : Object.keys(options);
  return (
    <div className="arrive" style={{ animationDuration: "0.45s" }}>
      <div className={styles.choices}>
        {keys.map((key) => (
          <Button key={key} onClick={() => onAsk(options[key])}>
            {options[key]}
          </Button>
        ))}
      </div>
      <Button variant="plain" onClick={() => onAsk(t.followup.skipMessage)}>
        {t.followup.skip}
      </Button>
      <p className={styles.note}>{t.followup.note}</p>
    </div>
  );
}
