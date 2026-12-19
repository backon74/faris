"use client";

import { useLanguage } from "@/components/LanguageProvider";
import { Button } from "@/components/ui/Button";
import { admin } from "@/lib/adminApi";
import { formatDate, localDay } from "@/lib/format";
import { Badge, Editor, Loaded, SectionTop, useEditor, useLoad, type FieldSpec } from "./parts";
import styles from "./Admin.module.css";

/** Academic terms (FR8). */
export function TermsSection({ notify }: { notify: (text: string) => void }) {
  const { language, t } = useLanguage();
  const m = t.admin.terms;
  const c = t.admin.common;
  const state = useLoad(() => admin.terms.list());
  const today = localDay();

  const fieldsFor = (creating: boolean): FieldSpec[] => [
    {
      name: "code",
      label: m.code,
      required: true,
      dir: "ltr",
      hint: m.codeHint,
      disabled: !creating,
    },
    { name: "name_en", label: m.nameEn, required: true, dir: "ltr" },
    { name: "name_ar", label: m.nameAr, required: true, dir: "rtl" },
    { name: "starts_on", label: m.startsOn, kind: "date", required: true },
    { name: "ends_on", label: m.endsOn, kind: "date", required: true },
  ];
  const editor = useEditor(fieldsFor(true), notify);

  if (editor.editing) {
    const { key, values } = editor.editing;
    const body = {
      name_en: values.name_en.trim(),
      name_ar: values.name_ar.trim(),
      starts_on: values.starts_on,
      ends_on: values.ends_on,
    };
    return (
      <Editor
        title={key ? m.editTitle : m.newTitle}
        fields={fieldsFor(!key)}
        values={values}
        onChange={editor.change}
        busy={editor.busy}
        problem={editor.problem}
        onCancel={editor.close}
        onSave={() =>
          editor.run(async () => {
            if (key) await admin.terms.update(key, body);
            else
              await admin.terms.create({
                code: values.code.trim().toUpperCase(),
                ...body,
              });
            state.reload();
          }, t.admin.saved)
        }
        onDelete={
          key
            ? () =>
                editor.run(
                  async () => {
                    await admin.terms.remove(key);
                    state.reload();
                  },
                  t.admin.deleted,
                  { 422: m.inUse },
                )
            : undefined
        }
      />
    );
  }

  return (
    <>
      <SectionTop title={t.admin.sections.terms} lead={m.lead}>
        <Button variant="primary" onClick={() => editor.open(null, null)}>
          {c.new}
        </Button>
      </SectionTop>
      <Loaded state={state}>
        {(terms) =>
          terms.length === 0 ? (
            <p className={styles.state}>{c.nothing}</p>
          ) : (
            <table className={styles.table}>
              <thead>
                <tr>
                  <th>{m.code}</th>
                  <th>{language === "ar" ? m.nameAr : m.nameEn}</th>
                  <th>{m.startsOn}</th>
                  <th>{m.endsOn}</th>
                  <th>
                    <span className="sr-only">{c.edit}</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {terms.map((term) => (
                  <tr key={term.code}>
                    <td className={styles.mono} dir="ltr" style={{ textAlign: "start" }}>
                      {term.code}
                    </td>
                    <td>
                      {language === "ar" ? term.name_ar : term.name_en}{" "}
                      {term.starts_on <= today && today <= term.ends_on && (
                        <Badge tone="good">{m.current}</Badge>
                      )}
                    </td>
                    <td className={styles.date}>{formatDate(term.starts_on, language)}</td>
                    <td className={styles.date}>{formatDate(term.ends_on, language)}</td>
                    <td>
                      <button
                        type="button"
                        className={styles.textButton}
                        onClick={() => editor.open(term.code, term)}
                      >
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
