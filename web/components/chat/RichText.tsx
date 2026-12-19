import { splitCitations } from "@/lib/format";
import styles from "./Answer.module.css";

interface RichTextProps {
  text: string;
  /** New words fade in while the answer is being written. */
  live: boolean;
  onCite: (source: number) => void;
  citeLabel: string;
  formatNumber: (value: number) => string;
}

/** Paragraphs, "- " lists and source numbers such as [1]. */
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

function Words({ text, live, onCite, citeLabel, formatNumber }: RichTextProps) {
  // A source number stays on the line of the word before it.
  const words = text.replace(/ (?=\[P?\d+\])/g, "\u2060").match(/\S+\s*/g) ?? [];
  return words.map((word, index) => (
    <span key={index} className={live ? styles.word : undefined}>
      {splitCitations(word).map((part, key) =>
        typeof part === "string" ? (
          part
        ) : (
          <button
            key={key}
            type="button"
            className={styles.cite}
            aria-label={`${citeLabel} ${formatNumber(part)}`}
            onClick={() => onCite(part)}
          >
            {formatNumber(part)}
          </button>
        ),
      )}
    </span>
  ));
}
