import { splitCitations } from "@/lib/format";
import styles from "./Answer.module.css";

interface RichTextProps {
  text: string;
  /** New words fade in while the answer is being written. */
  live: boolean;
  /** The number shown for a marker such as "P3"; see citationNumbers. */
  numberOf: (ref: string) => number;
  onCite: (source: number) => void;
  citeLabel: string;
  formatNumber: (value: number) => string;
}

/** Paragraphs, "- " lists and source numbers such as [P1]. */
export function RichText({ text, ...words }: RichTextProps) {
  return text
    .split(/\n{2,}/)
    .filter(Boolean)
    .map((block, index) => {
      const lines = block.split("\n").filter(Boolean);
      if (!lines[0]?.startsWith("- ")) {
        return (
          <p key={index}>
            <Words text={block} {...words} />
          </p>
        );
      }
      return (
        <ul key={index}>
          {lines.map((line, item) => (
            <li key={item}>
              <Words text={line.replace(/^- /, "")} {...words} />
            </li>
          ))}
        </ul>
      );
    });
}

function Words({ text, live, numberOf, onCite, citeLabel, formatNumber }: RichTextProps) {
  // A source number stays on the line of the word before it.
  const words = text.replace(/ (?=\[P\d+\])/g, "\u2060").match(/\S+\s*/g) ?? [];
  return words.map((word, index) => (
    <span key={index} className={live ? styles.word : undefined}>
      {splitCitations(word).map((part, key) => {
        if (typeof part === "string") return part;
        const number = numberOf(part.ref);
        return (
          <button
            key={key}
            type="button"
            className={styles.cite}
            aria-label={`${citeLabel} ${formatNumber(number)}`}
            onClick={() => onCite(number)}
          >
            {formatNumber(number)}
          </button>
        );
      })}
    </span>
  ));
}
