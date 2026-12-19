"use client";

import { useLanguage } from "@/components/LanguageProvider";
import { Button } from "@/components/ui/Button";
import { admin } from "@/lib/adminApi";
import type { OfficeFields } from "@shared/admin";
import { Editor, Loaded, SectionTop, orNull, useEditor, useLoad, type FieldSpec } from "./parts";
import styles from "./Admin.module.css";

/** Offices that Faris refers students to (FR8). */
export function OfficesSection({ notify }: { notify: (text: string) => void }) {
  const { language, t } = useLanguage();
  const o = t.admin.offices;
  const c = t.admin.common;
  const state = useLoad(() => admin.offices.list());
  const fields: FieldSpec[] = [
    { name: "name_en", label: o.nameEn, required: true, dir: "ltr" },
    { name: "name_ar", label: o.nameAr, required: true, dir: "rtl" },
    { name: "email", label: o.email, kind: "email", dir: "ltr" },
    { name: "phone", label: o.phone, dir: "ltr" },
    { name: "location_en", label: o.locationEn, dir: "ltr" },
    { name: "location_ar", label: o.locationAr, dir: "rtl" },
    { name: "hours_en", label: o.hoursEn, dir: "ltr" },
    { name: "hours_ar", label: o.hoursAr, dir: "rtl" },
    {
      name: "helpdesk_url",
      label: o.helpdesk,
      kind: "url",
      dir: "ltr",
      wide: true,
    },
  ];
  const editor = useEditor(fields, notify);

  if (editor.editing) {
    const { key, values } = editor.editing;
    const body: OfficeFields = {
      name_en: values.name_en.trim(),
      name_ar: values.name_ar.trim(),
      email: orNull(values.email),
      phone: orNull(values.phone),
      location_en: orNull(values.location_en),
      location_ar: orNull(values.location_ar),
      hours_en: orNull(values.hours_en),
      hours_ar: orNull(values.hours_ar),
      helpdesk_url: orNull(values.helpdesk_url),
    };
    return (
      <Editor
        title={key ? o.editTitle : o.newTitle}
        fields={fields}
        values={values}
        onChange={editor.change}
        busy={editor.busy}
        problem={editor.problem}
        onCancel={editor.close}
        onSave={() =>
          editor.run(async () => {
            if (key) await admin.offices.update(key, body);
            else await admin.offices.create(body);
            state.reload();
          }, t.admin.saved)
        }
        onDelete={
          key
            ? () =>
                editor.run(
                  async () => {
                    await admin.offices.remove(key);
                    state.reload();
                  },
                  t.admin.deleted,
                  { 422: o.inUse },
                )
            : undefined
        }
      />
    );
  }

  return (
    <>
      <SectionTop title={t.admin.sections.offices} lead={o.lead}>
        <Button variant="primary" onClick={() => editor.open(null, null)}>
          {c.new}
        </Button>
      </SectionTop>
      <Loaded state={state}>
        {(offices) =>
          offices.length === 0 ? (
            <p className={styles.state}>{c.nothing}</p>
          ) : (
            <table className={styles.table}>
              <thead>
                <tr>
                  <th>{language === "ar" ? o.nameAr : o.nameEn}</th>
                  <th>{o.email}</th>
                  <th className={styles.hideSmall}>{o.phone}</th>
                  <th className={styles.hideSmall}>{language === "ar" ? o.hoursAr : o.hoursEn}</th>
                  <th>
                    <span className="sr-only">{c.edit}</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {offices.map((office) => (
                  <tr key={office.id}>
                    <td>{language === "ar" ? office.name_ar : office.name_en}</td>
                    <td dir="ltr" style={{ textAlign: "start" }}>
                      {office.email ?? <span className={styles.muted}>{c.none}</span>}
                    </td>
                    <td className={styles.hideSmall} dir="ltr">
                      {office.phone ?? ""}
                    </td>
                    <td className={styles.hideSmall}>
                      {(language === "ar" ? office.hours_ar : office.hours_en) ?? ""}
                    </td>
                    <td>
                      <button
                        type="button"
                        className={styles.textButton}
                        onClick={() => editor.open(office.id, office)}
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
