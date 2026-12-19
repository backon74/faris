"use client";

import { useState } from "react";
import { useLanguage } from "@/components/LanguageProvider";
import { Button } from "@/components/ui/Button";
import { admin } from "@/lib/adminApi";
import type { Settings } from "@shared/admin";
import panel from "@/components/account/Panel.module.css";
import {
  Fields,
  Loaded,
  SectionTop,
  problemText,
  toValues,
  useLoad,
  type FieldSpec,
  type Values,
} from "./parts";

const MODELS = ["small_model", "large_model", "embedding_model", "reranker_model"] as const;
const NUMBERS = {
  fact_threshold: "0.01",
  fact_margin: "0.01",
  evidence_threshold: "0.01",
  passages_k: "1",
  rrf_k: "1",
} as const;

/** Models and thresholds (admins only). */
export function SettingsSection({ notify }: { notify: (text: string) => void }) {
  const { t } = useLanguage();
  const s = t.admin.settings;
  const [values, setValues] = useState<Values | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const fields: FieldSpec[] = [
    ...MODELS.map((name) => ({ name, label: s[name], dir: "ltr" as const })),
    ...Object.entries(NUMBERS).map(([name, step]) => ({
      name,
      label: s[name as keyof typeof NUMBERS],
      kind: "number" as const,
      step,
      dir: "ltr" as const,
    })),
  ];
  const state = useLoad(async () => {
    const settings = await admin.settings.get();
    setValues(toValues(settings, fields));
    return settings;
  });

  async function save(current: Values, saved: Settings) {
    const changes: Record<string, string | number> = {};
    for (const name of MODELS) if (current[name].trim() !== saved[name]) changes[name] = current[name].trim();
    for (const name of Object.keys(NUMBERS) as (keyof typeof NUMBERS)[]) {
      const value = Number(current[name]);
      if (value !== saved[name]) changes[name] = value;
    }
    setBusy(true);
    setProblem(null);
    try {
      const settings = await admin.settings.update(changes as Partial<Settings>);
      state.setData(settings);
      setValues(toValues(settings, fields));
      notify(t.admin.saved);
    } catch (error) {
      setProblem(
        problemText(error, t.admin.common.saveFailed, {
          422: t.admin.common.invalid,
        }),
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <SectionTop title={t.admin.sections.settings} lead={s.lead} />
      <Loaded state={state}>
        {(saved) =>
          values && (
            <form
              className={panel.form}
              onSubmit={(event) => {
                event.preventDefault();
                save(values, saved);
              }}
            >
              <Fields
                fields={fields}
                values={values}
                onChange={(name, value) => setValues({ ...values, [name]: value })}
              />
              {problem && (
                <p className={panel.error} role="alert">
                  {problem}
                </p>
              )}
              <div className={panel.buttons}>
                <Button type="submit" variant="primary" disabled={busy}>
                  {t.admin.common.save}
                </Button>
                <Button variant="plain" disabled={busy} onClick={() => setValues(toValues(saved, fields))}>
                  {t.admin.common.cancel}
                </Button>
              </div>
            </form>
          )
        }
      </Loaded>
    </>
  );
}
