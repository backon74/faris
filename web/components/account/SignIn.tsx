import { useState, type FormEvent } from "react";
import { useLanguage } from "@/components/LanguageProvider";
import { Button } from "@/components/ui/Button";
import { IS_MOCK } from "@/lib/config";
import { signIn, signUp } from "@/lib/session";
import styles from "./Panel.module.css";

type Problem = "email" | "password" | "failed" | "createFailed" | null;

export function SignIn({ onSignedIn, onGuest }: { onSignedIn: () => void; onGuest: () => void }) {
  const { t } = useLanguage();
  const [show, setShow] = useState(false);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<Problem>(null);
  const [checkEmail, setCheckEmail] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    // "Create an account" submits the same form.
    const create = (event.nativeEvent as SubmitEvent).submitter?.getAttribute("value") === "create";
    const email = (form.elements.namedItem("email") as HTMLInputElement).value.trim();
    const password = (form.elements.namedItem("password") as HTMLInputElement).value;
    const missing = !/^\S+@\S+\.\S+$/.test(email) ? "email" : !password ? "password" : null;
    setProblem(missing);
    if (missing) {
      (form.elements.namedItem(missing) as HTMLInputElement).focus();
      return;
    }
    setBusy(true);
    setCheckEmail(false);
    try {
      if (!create) {
        await signIn(email, password);
        onSignedIn();
      } else if (await signUp(email, password)) {
        onSignedIn();
      } else {
        setCheckEmail(true);
        setBusy(false);
      }
    } catch {
      setProblem(create ? "createFailed" : "failed");
      setBusy(false);
    }
  }

  return (
    <main className={styles.screen}>
      <div className={`glass arrive ${styles.panel}`} data-leaves>
        <h1 tabIndex={-1} data-autofocus>
          {t.signIn.title}
        </h1>
        <p className={styles.lead}>{t.signIn.lead}</p>
        <form className={styles.form} onSubmit={submit} noValidate>
          <div className={styles.field}>
            <label htmlFor="email">{t.signIn.email}</label>
            <input
              id="email"
              name="email"
              type="email"
              dir="ltr"
              autoComplete="email"
              aria-invalid={problem === "email"}
              aria-describedby={problem === "email" ? "problem" : undefined}
            />
          </div>
          <div className={styles.field}>
            <label htmlFor="password">{t.signIn.password}</label>
            <input
              id="password"
              name="password"
              type={show ? "text" : "password"}
              dir="ltr"
              autoComplete="current-password"
              aria-invalid={problem === "password"}
              aria-describedby={problem === "password" ? "problem" : undefined}
            />
          </div>
          <label className={styles.check}>
            <input type="checkbox" checked={show} onChange={(event) => setShow(event.target.checked)} />
            {t.signIn.show}
          </label>
          {problem && (
            <p id="problem" className={styles.error} role="alert">
              {problem === "email"
                ? t.signIn.emailError
                : problem === "password"
                  ? t.signIn.passwordError
                  : problem === "createFailed"
                    ? t.signIn.createFailed
                    : t.signIn.failed}
            </p>
          )}
          {checkEmail && (
            <p className={styles.lead} role="status">
              {t.signIn.checkEmail}
            </p>
          )}
          {IS_MOCK && <p className={styles.demo}>{t.signIn.demo}</p>}
          <div className={styles.buttons}>
            <Button type="submit" variant="primary" disabled={busy}>
              {t.signIn.submit}
            </Button>
            <Button type="submit" value="create" variant="plain" disabled={busy}>
              {t.signIn.create}
            </Button>
            <Button variant="plain" onClick={onGuest}>
              {t.signIn.guest}
            </Button>
          </div>
        </form>
      </div>
    </main>
  );
}
