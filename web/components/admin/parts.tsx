"use client";

import { useCallback, useEffect, useRef, useState, type ReactNode } from "react";
import { useLanguage } from "@/components/LanguageProvider";
import { Button } from "@/components/ui/Button";
import { ApiError } from "@/lib/api";
import panel from "@/components/account/Panel.module.css";
import styles from "./Admin.module.css";

/**
 * Loads data, again when a value in `deps` changes, and on reload().
 * data is undefined while it loads.
 */
export function useLoad<T>(load: () => Promise<T>, deps: unknown[] = []) {
  const [data, setData] = useState<T | undefined>(undefined);
  const [failed, setFailed] = useState(false);
  const [version, setVersion] = useState(0);
  const latest = useRef(load);
  useEffect(() => {
    latest.current = load;
  });
  const key = JSON.stringify(deps);
  useEffect(() => {
    let live = true;
    latest.current().then(
      (value) => {
        if (live) {
          setData(value);
          setFailed(false);
        }
      },
      () => live && setFailed(true),
    );
    return () => {
      live = false;
    };
  }, [key, version]);
  const reload = useCallback(() => setVersion((value) => value + 1), []);
  return { data, setData, failed, reload };
}

/** Loading, failed, or the content. */
export function Loaded<T>({
  state,
  children,
}: {
  state: { data: T | undefined; failed: boolean; reload: () => void };
  children: (data: T) => ReactNode;
}) {
  const { t } = useLanguage();
  if (state.failed)
    return (
      <div className={styles.state}>
        <p role="alert">{t.admin.failed}</p>
        <Button onClick={state.reload}>{t.admin.retry}</Button>
      </div>
    );
  if (state.data === undefined)
    return (
      <p className={styles.state} role="status">
        {t.admin.loading}
      </p>
    );
  return <>{children(state.data)}</>;
}

export function SectionTop({ title, lead, children }: { title: string; lead: string; children?: ReactNode }) {
  return (
    <div className={styles.top}>
      <div>
        <h1 tabIndex={-1} data-autofocus>
          {title}
        </h1>
        <p className={panel.lead}>{lead}</p>
      </div>
      {children && <div className={styles.actions}>{children}</div>}
    </div>
  );
}

export type Tone = "published" | "draft" | "good" | "warn" | "bad" | undefined;

export function Badge({ tone, children }: { tone?: Tone; children: ReactNode }) {
  return (
    <span className={styles.badge} data-tone={tone}>
      {children}
    </span>
  );
}

export function StatusBadge({ status }: { status: "draft" | "published" | "archived" }) {
  const { t } = useLanguage();
  return <Badge tone={status === "archived" ? undefined : status}>{t.admin.status[status]}</Badge>;
}

/** Messages for refused changes, by HTTP status. */
export type Problems = Partial<Record<409 | 422, string>>;

/** A message for a refused change, in the page's language (the server's are English only). */
export function problemText(error: unknown, fallback: string, problems: Problems = {}) {
  if (error instanceof ApiError && (error.status === 409 || error.status === 422)) {
    return problems[error.status] ?? fallback;
  }
  return fallback;
}

// ---------------------------------------------------------------- Forms

export interface FieldSpec {
  name: string;
  label: string;
  kind?: "text" | "textarea" | "date" | "email" | "url" | "number" | "select";
  options?: { value: string; label: string }[];
  required?: boolean;
  hint?: string;
  /** Arabic fields are right to left; codes and URLs left to right. */
  dir?: "ltr" | "rtl" | "auto";
  wide?: boolean;
  disabled?: boolean;
  step?: string;
}

export type Values = Record<string, string>;

/** Turns a record into form values: null becomes "". */
export function toValues(record: object | null, fields: FieldSpec[]): Values {
  const source = (record ?? {}) as Record<string, unknown>;
  return Object.fromEntries(
    fields.map(({ name }) => {
      const value = source[name];
      return [
        name,
        value === null || value === undefined
          ? ""
          : typeof value === "object"
            ? JSON.stringify(value)
            : String(value),
      ];
    }),
  );
}

/** "" becomes null, so a cleared field is saved as empty. */
export const orNull = (value: string) => (value.trim() === "" ? null : value.trim());

export function Fields({
  fields,
  values,
  onChange,
}: {
  fields: FieldSpec[];
  values: Values;
  onChange: (name: string, value: string) => void;
}) {
  const { t } = useLanguage();
  return (
    <div className={panel.grid}>
      {fields.map((field) => {
        const id = `field-${field.name}`;
        const hint = field.hint ? `${id}-hint` : undefined;
        const common = {
          id,
          name: field.name,
          value: values[field.name] ?? "",
          required: field.required,
          disabled: field.disabled,
          dir: field.dir,
          "aria-describedby": hint,
          onChange: (event: { target: { value: string } }) => onChange(field.name, event.target.value),
        };
        return (
          <div
            key={field.name}
            className={`${panel.field} ${field.wide || field.kind === "textarea" ? styles.wide : ""}`}
          >
            <label htmlFor={id}>
              {field.label}
              {field.required && <span aria-hidden="true"> *</span>}
            </label>
            {field.kind === "textarea" ? (
              <textarea {...common} />
            ) : field.kind === "select" ? (
              <select {...common}>
                {!field.required && <option value="">{t.admin.common.none}</option>}
                {field.options?.map((option) => (
                  <option key={option.value} value={option.value}>
                    {option.label}
                  </option>
                ))}
              </select>
            ) : (
              <input {...common} type={field.kind ?? "text"} step={field.step} />
            )}
            {field.hint && (
              <p id={hint} className={styles.hint}>
                {field.hint}
              </p>
            )}
          </div>
        );
      })}
    </div>
  );
}

/** An editor panel: fields, extra content, save, cancel and delete. */
export function Editor({
  title,
  fields,
  values,
  onChange,
  onSave,
  onCancel,
  onDelete,
  problem,
  busy,
  children,
}: {
  title: string;
  fields: FieldSpec[];
  values: Values;
  onChange: (name: string, value: string) => void;
  onSave: () => void;
  onCancel: () => void;
  onDelete?: () => void;
  problem: string | null;
  busy: boolean;
  children?: ReactNode;
}) {
  const { t } = useLanguage();
  const dialog = useRef<HTMLDialogElement>(null);
  return (
    <>
      <div className={styles.top}>
        <h1 tabIndex={-1} data-autofocus>
          {title}
        </h1>
      </div>
      <form
        className={styles.form}
        onSubmit={(event) => {
          event.preventDefault();
          onSave();
        }}
      >
        <Fields fields={fields} values={values} onChange={onChange} />
        {children}
        {problem && (
          <p className={panel.error} role="alert">
            {problem}
          </p>
        )}
        <div className={panel.buttons}>
          <Button type="submit" variant="primary" disabled={busy}>
            {t.admin.common.save}
          </Button>
          <Button variant="plain" onClick={onCancel} disabled={busy}>
            {t.admin.common.cancel}
          </Button>
          {onDelete && (
            <Button variant="plain" onClick={() => dialog.current?.showModal()} disabled={busy}>
              {t.admin.common.delete}
            </Button>
          )}
        </div>
      </form>
      {onDelete && (
        <dialog ref={dialog} className={panel.dialog} aria-labelledby="delete-title">
          <h2 id="delete-title">{t.admin.common.delete}</h2>
          <p>{t.admin.common.confirmDelete}</p>
          <div className={panel.buttons}>
            <Button
              variant="primary"
              onClick={() => {
                dialog.current?.close();
                onDelete();
              }}
            >
              {t.admin.common.delete}
            </Button>
            <Button variant="plain" onClick={() => dialog.current?.close()}>
              {t.admin.common.cancel}
            </Button>
          </div>
        </dialog>
      )}
    </>
  );
}

/** State and save/delete handling shared by the content editors. */
export function useEditor(fields: FieldSpec[], notify: (text: string) => void) {
  const { t } = useLanguage();
  const [editing, setEditing] = useState<{
    key: string | null;
    values: Values;
  } | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const open = (key: string | null, record: object | null, defaults: Values = {}) => {
    setProblem(null);
    setEditing({
      key,
      values: { ...toValues(record, fields), ...(record ? {} : defaults) },
    });
  };
  const change = (name: string, value: string) =>
    setEditing((current) => current && { ...current, values: { ...current.values, [name]: value } });
  const close = () => setEditing(null);

  async function run(action: () => Promise<unknown>, done: string, problems: Problems = {}) {
    setBusy(true);
    setProblem(null);
    try {
      await action();
      notify(done);
      setEditing(null);
    } catch (error) {
      setProblem(
        problemText(error, t.admin.common.saveFailed, {
          409: t.admin.common.duplicate,
          422: t.admin.common.invalid,
          ...problems,
        }),
      );
    } finally {
      setBusy(false);
    }
  }

  return { editing, open, change, close, run, problem, setProblem, busy };
}
