import { useEffect, useRef, useState, type FormEvent } from "react";
import { useLanguage } from "@/components/LanguageProvider";
import { Button } from "@/components/ui/Button";
import { deleteProfile, getProfile, saveProfile } from "@/lib/api";
import { formatDate } from "@/lib/format";
import type { Profile, ProfileFields, UiLanguage } from "@shared/api";
import styles from "./Panel.module.css";

const FIELDS = [
  "nationality",
  "residency",
  "major",
  "year",
  "is_commuter",
  "preferred_language",
] as const satisfies readonly (keyof ProfileFields)[];

/** "" in a select means that the student did not share the detail. */
function readForm(form: HTMLFormElement): ProfileFields {
  const data = new FormData(form);
  const value = (name: keyof ProfileFields) => String(data.get(name) ?? "") || null;
  const year = value("year");
  const commuter = value("is_commuter");
  return {
    nationality: value("nationality"),
    residency: value("residency") as ProfileFields["residency"],
    major: value("major"),
    year: year ? Number(year) : null,
    is_commuter: commuter ? commuter === "true" : null,
    preferred_language: value("preferred_language") as UiLanguage | null,
  };
}

interface ProfileScreenProps {
  onBack: () => void;
  onSaved: (profile: Profile) => void;
  onDeleted: () => void;
}

/** View, edit and delete the optional profile (FR4). */
export function ProfileScreen({ onBack, onSaved, onDeleted }: ProfileScreenProps) {
  const { language, t } = useLanguage();
  /** undefined while it loads, null when there is none */
  const [profile, setProfile] = useState<Profile | null | undefined>(undefined);
  const [editing, setEditing] = useState(false);
  const [problem, setProblem] = useState<"failed" | "consent" | null>(null);
  const [busy, setBusy] = useState(false);
  const dialog = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    getProfile().then(setProfile, () => setProblem("failed"));
  }, []);

  async function run(action: () => Promise<void>) {
    setBusy(true);
    setProblem(null);
    try {
      await action();
    } catch {
      setProblem("failed");
    }
    setBusy(false);
  }

  function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const consent = new FormData(form).has("consent");
    if (!profile && !consent) return setProblem("consent");
    run(async () => {
      const saved = await saveProfile({ ...readForm(form), ...(profile ? {} : { consent: true }) });
      setProfile(saved);
      setEditing(false);
      onSaved(saved);
    });
  }

  const remove = () =>
    run(async () => {
      dialog.current?.close();
      await deleteProfile();
      setProfile(null);
      onDeleted();
    });

  const labelOf = (field: keyof ProfileFields, value: unknown) =>
    (t.options[field] as Record<string, string>)[String(value)] ?? t.profile.none;

  return (
    // The key starts each view at the top with its own entrance.
    <main key={String(editing)} className={styles.screen}>
      <div className={`glass arrive ${styles.panel}`} data-leaves>
        <h1 tabIndex={-1} data-autofocus>
          {editing ? t.profile.editTitle : t.profile.title}
        </h1>
        <p className={styles.lead}>
          {editing ? t.profile.editLead : profile === null ? t.profile.empty : t.profile.lead}
        </p>

        {editing ? (
          <form className={styles.form} onSubmit={save}>
            <div className={styles.grid}>
              {FIELDS.map((field) => (
                <label key={field} className={styles.field}>
                  {t.profile[field]}
                  <select name={field} defaultValue={String(profile?.[field] ?? "")}>
                    <option value="">{t.profile.none}</option>
                    {Object.entries(t.options[field]).map(([value, label]) => (
                      <option key={value} value={value}>
                        {label}
                      </option>
                    ))}
                  </select>
                </label>
              ))}
            </div>
            {!profile && (
              <label className={styles.check}>
                <input
                  name="consent"
                  type="checkbox"
                  aria-invalid={problem === "consent"}
                  aria-describedby={problem === "consent" ? "problem" : undefined}
                  onChange={() => setProblem(null)}
                />
                {t.profile.consent}
              </label>
            )}
            <Problem problem={problem} />
            <div className={styles.buttons}>
              <Button type="submit" variant="primary" disabled={busy}>
                {t.profile.save}
              </Button>
              <Button
                variant="plain"
                onClick={() => {
                  setProblem(null);
                  setEditing(false);
                }}
              >
                {t.profile.cancel}
              </Button>
            </div>
          </form>
        ) : (
          <>
            {profile && (
              <>
                <dl className={styles.details}>
                  {FIELDS.map((field) => (
                    <div key={field}>
                      <dt>{t.profile[field]}</dt>
                      <dd>{labelOf(field, profile[field])}</dd>
                    </div>
                  ))}
                </dl>
                <p className={styles.lead}>
                  {t.profile.consentedOn.replace("{date}", formatDate(profile.consent_at.slice(0, 10), language))}
                </p>
              </>
            )}
            <Problem problem={problem} />
            <div className={styles.buttons} style={{ marginTop: 28 }}>
              {profile !== undefined && (
                <Button variant="primary" onClick={() => setEditing(true)}>
                  {profile ? t.profile.edit : t.profile.add}
                </Button>
              )}
              {profile && <Button onClick={() => dialog.current?.showModal()}>{t.profile.delete}</Button>}
              <Button variant="plain" onClick={onBack}>
                {t.profile.back}
              </Button>
            </div>
          </>
        )}
      </div>

      <dialog ref={dialog} className={styles.dialog} aria-labelledby="delete-title">
        <h2 id="delete-title">{t.profile.deleteTitle}</h2>
        <p>{t.profile.deleteBody}</p>
        <p>{t.profile.deleteNote}</p>
        <div className={styles.buttons}>
          <Button variant="primary" onClick={remove}>
            {t.profile.delete}
          </Button>
          <Button autoFocus onClick={() => dialog.current?.close()}>
            {t.profile.keep}
          </Button>
        </div>
      </dialog>
    </main>
  );
}

function Problem({ problem }: { problem: "failed" | "consent" | null }) {
  const { t } = useLanguage();
  if (!problem) return null;
  return (
    <p id="problem" className={styles.error} role="alert">
      {problem === "consent" ? t.profile.consentError : t.profile.failed}
    </p>
  );
}
