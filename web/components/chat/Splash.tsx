import { useLanguage } from "@/components/LanguageProvider";
import { Button } from "@/components/ui/Button";
import styles from "./Splash.module.css";

export function Splash({ onStart }: { onStart: () => void }) {
  const { t } = useLanguage();
  return (
    <main className={styles.splash}>
      <div className={`arrive ${styles.name}`} data-leaves>
        <h1>{t.splash.title}</h1>
        <p>{t.splash.subtitle}</p>
      </div>
      <div className={`glass arrive ${styles.bar}`} data-leaves>
        <p>
          {t.splash.about} {t.splash.name}
        </p>
        <Button variant="primary" className={styles.start} onClick={onStart}>
          {t.splash.start}
        </Button>
      </div>
    </main>
  );
}
