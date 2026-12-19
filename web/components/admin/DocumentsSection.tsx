"use client";

import { useState } from "react";
import { useLanguage } from "@/components/LanguageProvider";
import { Button } from "@/components/ui/Button";
import { admin } from "@/lib/adminApi";
import { formatDate, formatNumber, localDay } from "@/lib/format";
import type { StaffRole } from "@/lib/session";
import type { ContentStatus, Document, DocumentFields } from "@shared/admin";
import {
  Editor,
  Loaded,
  SectionTop,
  StatusBadge,
  orNull,
  problemText,
  useEditor,
  useLoad,
  type FieldSpec,
} from "./parts";
import styles from "./Admin.module.css";

const STATUSES: ContentStatus[] = ["draft", "published", "archived"];
const fill = (text: string, values: Record<string, string>) =>
  text.replace(/\{(\w+)\}/g, (_, key: string) => values[key] ?? "");

/** Documents, and refreshing their passages from the website (FR8). */
export function DocumentsSection({ role, notify }: { role: StaffRole; notify: (text: string) => void }) {
  const { language, t } = useLanguage();
  const d = t.admin.documents;
  const c = t.admin.common;
  const state = useLoad(() =>
    Promise.all([admin.documents.list(), admin.offices.list(), admin.terms.list()]),
  );
  const [refreshing, setRefreshing] = useState<string | null>(null);
  const offices = state.data?.[1] ?? [];
  const terms = state.data?.[2] ?? [];

  const fields: FieldSpec[] = [
    { name: "title_en", label: d.titleEn, required: true, dir: "ltr" },
    { name: "title_ar", label: d.titleAr, required: true, dir: "rtl" },
    { name: "doc_type", label: d.type, required: true, dir: "ltr" },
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
      name: "source_url",
      label: c.sourceUrl,
      kind: "url",
      required: true,
      dir: "ltr",
      wide: true,
    },
    {
      name: "office_id",
      label: c.office,
      kind: "select",
      options: offices.map((office) => ({
        value: office.id,
        label: language === "ar" ? office.name_ar : office.name_en,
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
      name: "last_verified",
      label: c.lastVerified,
      kind: "date",
      required: true,
    },
  ];
  const editor = useEditor(fields, notify);

  async function refresh(documentId?: string) {
    setRefreshing(documentId ?? "all");
    try {
      const report = await admin.ingest(documentId);
      const failed = Object.keys(report.failed);
      notify(
        failed.length
          ? fill(d.refreshFailed, { urls: failed.join(", ") })
          : fill(d.refreshed, {
              documents: formatNumber(report.documents, language),
              passages: formatNumber(report.passages_written, language),
            }),
      );
      state.reload();
    } catch (error) {
      notify(problemText(error, t.admin.failed));
    } finally {
      setRefreshing(null);
    }
  }

  if (editor.editing) {
    const { key, values } = editor.editing;
    const body: DocumentFields = {
      title_en: values.title_en.trim(),
      title_ar: values.title_ar.trim(),
      doc_type: values.doc_type.trim(),
      source_url: values.source_url.trim(),
      office_id: orNull(values.office_id),
      term_code: orNull(values.term_code),
      last_verified: values.last_verified,
      status: values.status as ContentStatus,
    };
    return (
      <Editor
        title={key ? d.editTitle : d.newTitle}
        fields={fields}
        values={values}
        onChange={editor.change}
        busy={editor.busy}
        problem={editor.problem}
        onCancel={editor.close}
        onSave={() =>
          editor.run(async () => {
            if (key) await admin.documents.update(key, body);
            else await admin.documents.create(body);
            state.reload();
          }, t.admin.saved)
        }
        onDelete={
          key
            ? () =>
                editor.run(async () => {
                  await admin.documents.remove(key);
                  state.reload();
                }, t.admin.deleted)
            : undefined
        }
      />
    );
  }

  return (
    <>
      <SectionTop title={t.admin.sections.documents} lead={d.lead}>
        {role === "admin" && (
          <Button onClick={() => refresh()} disabled={refreshing !== null || !state.data}>
            {refreshing === "all" ? d.refreshing : d.refreshAll}
          </Button>
        )}
        <Button
          variant="primary"
          disabled={!state.data}
          onClick={() =>
            editor.open(null, null, {
              status: "draft",
              doc_type: "web_page",
              last_verified: localDay(),
            })
          }
        >
          {c.new}
        </Button>
      </SectionTop>
      {role !== "admin" && (
        <p className={styles.hint} style={{ marginTop: 12 }}>
          {d.adminOnly}
        </p>
      )}
      <Loaded state={state}>
        {([documents]: [Document[], unknown, unknown]) =>
          documents.length === 0 ? (
            <p className={styles.state}>{c.nothing}</p>
          ) : (
            <table className={styles.table}>
              <thead>
                <tr>
                  <th>{language === "ar" ? d.titleAr : d.titleEn}</th>
                  <th className={styles.hideSmall}>{d.type}</th>
                  <th>{d.passages}</th>
                  <th>{c.status}</th>
                  <th className={styles.hideSmall}>{c.lastVerified}</th>
                  <th>
                    <span className="sr-only">{c.edit}</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {documents.map((document) => (
                  <tr key={document.id}>
                    <td>
                      <a
                        href={document.source_url}
                        target="_blank"
                        rel="noreferrer"
                        style={{ color: "inherit" }}
                      >
                        {language === "ar" ? document.title_ar : document.title_en}
                      </a>
                    </td>
                    <td className={`${styles.hideSmall} ${styles.mono}`} dir="ltr">
                      {document.doc_type}
                    </td>
                    <td>{formatNumber(document.passages, language)}</td>
                    <td>
                      <StatusBadge status={document.status} />
                    </td>
                    <td className={`${styles.hideSmall} ${styles.muted} ${styles.date}`}>
                      {formatDate(document.last_verified, language)}
                    </td>
                    <td>
                      <div
                        className={styles.actions}
                        style={{ justifyContent: "flex-end", flexWrap: "nowrap", gap: 16 }}
                      >
                        {role === "admin" && document.status === "published" && (
                          <button
                            type="button"
                            className={styles.textButton}
                            onClick={() => refresh(document.id)}
                            disabled={refreshing !== null}
                          >
                            {refreshing === document.id ? d.refreshing : d.refresh}
                          </button>
                        )}
                        <button
                          type="button"
                          className={styles.textButton}
                          onClick={() => editor.open(document.id, document)}
                        >
                          {c.edit}
                        </button>
                      </div>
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
