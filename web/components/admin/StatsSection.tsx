"use client";

import { useState } from "react";
import { useLanguage } from "@/components/LanguageProvider";
import { admin } from "@/lib/adminApi";
import { formatDate, formatNumber, localDay } from "@/lib/format";
import type { DayStats } from "@shared/admin";
import panel from "@/components/account/Panel.module.css";
import { Loaded, SectionTop, useLoad } from "./parts";
import styles from "./Admin.module.css";

const isoDay = (date: Date) => date.toISOString().slice(0, 10);
const daysAgo = (days: number) => {
  const date = new Date();
  date.setDate(date.getDate() - days);
  return localDay(date);
};

/** Every day from `from` to `to`; days without questions count as zero. */
function everyDay(rows: DayStats[], from: string, to: string) {
  const byDay = new Map(rows.map((row) => [row.day, row]));
  const days: { day: string; row: DayStats | undefined }[] = [];
  for (
    let day = new Date(`${from}T00:00:00Z`);
    isoDay(day) <= to;
    day = new Date(day.getTime() + 86_400_000)
  ) {
    days.push({ day: isoDay(day), row: byDay.get(isoDay(day)) });
  }
  return days;
}

const median = (values: number[]) => {
  if (values.length === 0) return null;
  const sorted = [...values].sort((a, b) => a - b);
  const middle = Math.floor(sorted.length / 2);
  return sorted.length % 2 ? sorted[middle] : (sorted[middle - 1] + sorted[middle]) / 2;
};

/** Usage by day (FR17). */
export function StatsSection() {
  const { language, t } = useLanguage();
  const s = t.admin.stats;
  const [from, setFrom] = useState(daysAgo(29));
  const [to, setTo] = useState(daysAgo(0));
  const state = useLoad(() => admin.stats(from, to), [from, to]);
  const number = (value: number) => formatNumber(value, language);
  const day = (iso: string) => formatDate(iso, language);

  return (
    <>
      <SectionTop title={t.admin.sections.stats} lead={s.lead} />
      <div className={styles.filters}>
        <label className={panel.field}>
          {s.from}
          <input
            type="date"
            value={from}
            max={to}
            onChange={(event) => event.target.value && setFrom(event.target.value)}
          />
        </label>
        <label className={panel.field}>
          {s.to}
          <input
            type="date"
            value={to}
            min={from}
            onChange={(event) => event.target.value && setTo(event.target.value)}
          />
        </label>
      </div>
      <Loaded state={state}>
        {(rows) => {
          const sum = (key: keyof DayStats) =>
            rows.reduce((total, row) => total + (Number(row[key]) || 0), 0);
          const questions = sum("questions");
          if (questions === 0) return <p className={styles.state}>{s.empty}</p>;
          const days = everyDay(rows, from, to);
          const most = Math.max(...days.map(({ row }) => row?.questions ?? 0));
          // A day's median is not a median of the period: this is the middle day.
          const time = median(
            rows.flatMap((row) => (row.median_total_ms === null ? [] : [row.median_total_ms])),
          );
          const tiles = [
            [s.questions, number(questions)],
            [s.answered, number(sum("fact") + sum("rag"))],
            [s.referred, number(sum("referral"))],
            [s.helpful, number(sum("helpful"))],
            [s.notHelpful, number(sum("not_helpful"))],
            [
              s.medianTime,
              time === null
                ? "–"
                : s.seconds.replace("{value}", formatNumber(Math.round(time / 100) / 10, language)),
            ],
          ];
          return (
            <>
              <dl className={styles.tiles}>
                {tiles.map(([label, value]) => (
                  <div key={label} className={styles.tile}>
                    <dt>{label}</dt>
                    <dd>{value}</dd>
                  </div>
                ))}
              </dl>
              <figure className={styles.chart} style={{ margin: "28px 0 0" }}>
                <h2>{s.chartTitle}</h2>
                <div className={styles.bars} dir="ltr">
                  {days.map(({ day: iso, row }, index) => {
                    const count = row?.questions ?? 0;
                    const label = `${day(iso)}: ${number(count)}`;
                    return (
                      <div
                        key={iso}
                        className={styles.bar}
                        tabIndex={0}
                        aria-label={label}
                        data-edge={
                          index < days.length / 4
                            ? "start"
                            : index >= (days.length * 3) / 4
                              ? "end"
                              : undefined
                        }
                      >
                        <span
                          style={{
                            height: `${most ? (count / most) * 100 : 0}%`,
                            minHeight: count ? 3 : 0,
                          }}
                        />
                        <span className={styles.tip} dir={language === "ar" ? "rtl" : "ltr"}>
                          {label}
                        </span>
                      </div>
                    );
                  })}
                </div>
                <div className={styles.axis} dir="ltr">
                  <span>{day(from)}</span>
                  <span>{day(to)}</span>
                </div>
              </figure>
              <div className={styles.scroll} tabIndex={0} role="region" aria-label={s.chartTitle}>
                <table className={styles.table}>
                  <thead>
                    <tr>
                      <th>{s.day}</th>
                      <th>{s.questions}</th>
                      <th>{t.admin.paths.fact}</th>
                      <th>{t.admin.paths.rag}</th>
                      <th>{t.admin.paths.followup}</th>
                      <th>{t.admin.paths.referral}</th>
                      <th>{t.admin.paths.error}</th>
                      <th>{s.citationStops}</th>
                      <th>{s.helpful}</th>
                      <th>{s.notHelpful}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {[...rows].reverse().map((row) => (
                      <tr key={row.day}>
                        <td className={styles.date}>{day(row.day)}</td>
                        {(
                          [
                            "questions",
                            "fact",
                            "rag",
                            "followup",
                            "referral",
                            "error",
                            "citation_failed",
                            "helpful",
                            "not_helpful",
                          ] as const
                        ).map((key) => (
                          <td
                            key={key}
                            style={{
                              textAlign: "start",
                              fontVariantNumeric: "tabular-nums",
                            }}
                          >
                            {number(row[key])}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          );
        }}
      </Loaded>
    </>
  );
}
