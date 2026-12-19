"use client";

import { useState } from "react";
import { useLanguage } from "@/components/LanguageProvider";
import { Button } from "@/components/ui/Button";
import { admin } from "@/lib/adminApi";
import { formatDate, localDay } from "@/lib/format";
import type {
  ContentStatus,
  Fact,
  FactCategory,
  FactFields,
  FormLanguage,
  QuestionForm,
} from "@shared/admin";
import panel from "@/components/account/Panel.module.css";
import {
  Editor,
  Loaded,
  SectionTop,
  StatusBadge,
  orNull,
  useEditor,
  useLoad,
  type FieldSpec,
  type Values,
} from "./parts";
import styles from "./Admin.module.css";

const CATEGORIES: FactCategory[] = [
  "office_hours",
  "facility_hours",
  "fees",
  "deadlines",
  "admissions",
  "registration",
  "advising",
  "visa_residency",
  "travel",
  "general",
];
const STATUSES: ContentStatus[] = ["draft", "published", "archived"];
const FORM_LANGUAGES: FormLanguage[] = ["en", "ar", "mixed"];

/** Facts with their question forms (FR8). */
export function FactsSection({ notify }: { notify: (text: string) => void }) {
  const { language, t } = useLanguage();
  const f = t.admin.facts;
  const c = t.admin.common;
  const [status, setStatus] = useState<ContentStatus | "">("");
  const state = useLoad(
    () =>
      Promise.all([
        admin.facts.list({ status: status || undefined }),
        admin.offices.list(),
        admin.terms.list(),
      ]),
    [status],
  );
  const [forms, setForms] = useState<QuestionForm[]>([]);

  const offices = state.data?.[1] ?? [];
  const terms = state.data?.[2] ?? [];
  const fields: FieldSpec[] = [
    {
      name: "fact_key",
      label: f.key,
      required: true,
      dir: "ltr",
      hint: f.keyHint,
    },
    {
      name: "category",
      label: f.category,
      kind: "select",
      required: true,
      options: CATEGORIES.map((value) => ({
        value,
        label: t.admin.categories[value],
      })),
    },
    {
      name: "term_code",
      label: c.term,
      kind: "select",
      options: terms.map((term) => ({
        value: term.code,
        label: language === "ar" ? term.name_ar : term.name_en,
      })),
    },
    {
      name: "status",
      label: c.status,
      kind: "select",
      required: true,
      options: STATUSES.map((value) => ({
        value,
        label: t.admin.status[value],
      })),
    },
    {
      name: "headline_en",
      label: f.headlineEn,
      dir: "ltr",
      hint: f.headlineHint,
    },
    { name: "headline_ar", label: f.headlineAr, dir: "rtl" },
    {
      name: "answer_en",
      label: f.answerEn,
      kind: "textarea",
      required: true,
      dir: "ltr",
    },
    {
      name: "answer_ar",
      label: f.answerAr,
      kind: "textarea",
      required: true,
      dir: "rtl",
    },
    {
      name: "event_date",
      label: f.eventDate,
      kind: "date",
      hint: f.eventDateHint,
    },
    {
      name: "last_verified",
      label: c.lastVerified,
      kind: "date",
      required: true,
    },
    {
      name: "office_id",
      label: c.office,
      kind: "select",
      required: true,
      options: offices.map((office) => ({
        value: office.id,
        label: language === "ar" ? office.name_ar : office.name_en,
      })),
    },
    {
      name: "source_url",
      label: c.sourceUrl,
      kind: "url",
      required: true,
      dir: "ltr",
    },
    {
      name: "applies_to",
      label: f.appliesTo,
      dir: "ltr",
      hint: f.appliesToHint,
      wide: true,
    },
  ];
  const editor = useEditor(fields, notify);

  function open(fact: Fact | null) {
    setForms(fact ? fact.question_forms : [{ language: "en", text: "" }]);
    editor.open(fact?.id ?? null, fact, {
      status: "draft",
      category: "general",
      applies_to: "{}",
      last_verified: localDay(),
      office_id: offices[0]?.id ?? "",
    });
  }

  function body(values: Values): FactFields | null {
    let appliesTo: unknown;
    try {
      appliesTo = JSON.parse(values.applies_to || "{}");
    } catch {
      appliesTo = null;
    }
    if (!appliesTo || typeof appliesTo !== "object" || Array.isArray(appliesTo)) {
      editor.setProblem(f.appliesToError);
      return null;
    }
    const questionForms = forms
      .filter(({ text }) => text.trim())
      .map(({ language: lang, text }) => ({
        language: lang,
        text: text.trim(),
      }));
    if (
      questionForms.length === 0 ||
      !values.fact_key ||
      !values.answer_en ||
      !values.answer_ar ||
      !values.office_id ||
      !values.source_url
    ) {
      editor.setProblem(c.required);
      return null;
    }
    return {
      fact_key: values.fact_key.trim(),
      category: values.category as FactCategory,
      term_code: orNull(values.term_code),
      headline_en: orNull(values.headline_en),
      headline_ar: orNull(values.headline_ar),
      answer_en: values.answer_en.trim(),
      answer_ar: values.answer_ar.trim(),
      event_date: orNull(values.event_date),
      applies_to: appliesTo as Record<string, unknown>,
      office_id: values.office_id,
      source_url: values.source_url.trim(),
      last_verified: values.last_verified,
      status: values.status as ContentStatus,
      question_forms: questionForms,
    };
  }

  if (editor.editing) {
    const { key, values } = editor.editing;
    return (
      <Editor
        title={key ? f.editTitle : f.newTitle}
        fields={fields}
        values={values}
        onChange={editor.change}
        busy={editor.busy}
        problem={editor.problem}
        onCancel={editor.close}
        onSave={() => {
          const fact = body(values);
          if (!fact) return;
          editor.run(async () => {
            if (key) await admin.facts.update(key, fact);
            else await admin.facts.create(fact);
            state.reload();
          }, t.admin.saved);
        }}
        onDelete={
          key
            ? () =>
                editor.run(async () => {
                  await admin.facts.remove(key);
                  state.reload();
                }, t.admin.deleted)
            : undefined
        }
      >
        <fieldset className={styles.forms} style={{ border: 0, padding: 0, margin: 0 }}>
          <legend className={panel.field} style={{ padding: 0, marginBottom: 8 }}>
            {f.forms} *
          </legend>
          <p className={styles.hint}>{f.formsHint}</p>
          {forms.map((form, index) => (
            <div key={index} className={styles.formRow}>
              <div className={panel.field}>
                <select
                  aria-label={f.language}
                  value={form.language}
                  onChange={(event) =>
                    setForms((all) =>
                      all.map((item, i) =>
                        i === index
                          ? {
                              ...item,
                              language: event.target.value as FormLanguage,
                            }
                          : item,
                      ),
                    )
                  }
                >
                  {FORM_LANGUAGES.map((value) => (
                    <option key={value} value={value}>
                      {t.admin.languages[value]}
                    </option>
                  ))}
                </select>
              </div>
              <div className={panel.field}>
                <input
                  aria-label={f.formText}
                  dir="auto"
                  value={form.text}
                  onChange={(event) =>
                    setForms((all) =>
                      all.map((item, i) => (i === index ? { ...item, text: event.target.value } : item)),
                    )
                  }
                />
              </div>
              <button
                type="button"
                className={styles.textButton}
                disabled={forms.length === 1}
                onClick={() => setForms((all) => all.filter((_, i) => i !== index))}
              >
                {f.removeForm}
              </button>
            </div>
          ))}
          <div>
            <button
              type="button"
              className={styles.textButton}
              onClick={() =>
                setForms((all) => [...all, { language: language === "ar" ? "ar" : "en", text: "" }])
              }
            >
              {f.addForm}
            </button>
          </div>
        </fieldset>
      </Editor>
    );
  }

  return (
    <>
      <SectionTop title={t.admin.sections.facts} lead={f.lead}>
        <Button variant="primary" onClick={() => open(null)} disabled={!state.data}>
          {c.new}
        </Button>
      </SectionTop>
      <div className={styles.filters} role="group" aria-label={c.status}>
        {(["", ...STATUSES] as const).map((value) => (
          <button
            type="button"
            className={styles.tab}
            key={value || "all"}
            aria-pressed={status === value}
            onClick={() => setStatus(value)}
          >
            {value ? t.admin.status[value] : c.all}
          </button>
        ))}
      </div>
      <Loaded state={state}>
        {([facts]) =>
          facts.length === 0 ? (
            <p className={styles.state}>{c.nothing}</p>
          ) : (
            <table className={styles.table}>
              <thead>
                <tr>
                  <th>{f.key}</th>
                  <th>{c.term}</th>
                  <th className={styles.hideSmall}>{f.category}</th>
                  <th>{language === "ar" ? f.answerAr : f.answerEn}</th>
                  <th>{c.status}</th>
                  <th className={styles.hideSmall}>{c.lastVerified}</th>
                  <th>
                    <span className="sr-only">{c.edit}</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {facts.map((fact) => (
                  <tr key={fact.id}>
                    <td className={styles.mono} dir="ltr">
                      {fact.fact_key}
                    </td>
                    <td>{fact.term_code ?? <span className={styles.muted}>{c.noTerm}</span>}</td>
                    <td className={styles.hideSmall}>{t.admin.categories[fact.category]}</td>
                    <td dir={language === "ar" ? "rtl" : "ltr"}>
                      {language === "ar" ? fact.answer_ar : fact.answer_en}
                    </td>
                    <td>
                      <StatusBadge status={fact.status} />
                    </td>
                    <td className={`${styles.hideSmall} ${styles.muted} ${styles.date}`}>
                      {formatDate(fact.last_verified, language)}
                    </td>
                    <td>
                      <button type="button" className={styles.textButton} onClick={() => open(fact)}>
                        {c.edit}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )
        }
      </Loaded>
    </>
  );
}
