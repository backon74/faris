import { splitCitations } from "@/lib/format";
import styles from "./Answer.module.css";

interface RichTextProps {
  text: string;
  /** New words fade in while the answer is being written. */
  live: boolean;
  /** The number shown for a marker such as "P3"; see groupSources. Markers without one are hidden. */
  numbers: Map<string, number>;
  onCite: (source: number) => void;
  citeLabel: string;
  formatNumber: (value: number) => string;
}

/** The first line is shown large when it is a short answer with more below it. */
const LEAD_MAX = 130;

/** Paragraphs, "- " lists, **bold** and source numbers such as [P1]. */
export function RichText({ text, ...words }: RichTextProps) {
  const blocks = splitBlocks(text);
  return blocks.map((block, index) => {
    if (typeof block === "string") {
      const lead = index === 0 && block.replace(/\s*\[P\d+\]|\*\*/g, "").length <= LEAD_MAX;
      return (
        <p key={index} className={lead ? styles.lead : undefined}>
          <Words text={block} {...words} />
        </p>
      );
    }
    return (
      <ul key={index}>
        {block.map((line, item) => (
          <li key={item}>
            <Words text={line} {...words} />
          </li>
        ))}
      </ul>
    );
  });
}

/** A paragraph is a string, a list is an array of its lines. */
function splitBlocks(text: string): (string | string[])[] {
  const blocks: (string | string[])[] = [];
  let fresh = true;
  for (const line of text.split("\n")) {
    const last = blocks.at(-1);
    if (!line.trim()) fresh = true;
    else if (/^- /.test(line)) {
      if (Array.isArray(last)) last.push(line.slice(2));
      else blocks.push([line.slice(2)]);
      fresh = true;
    } else {
      if (typeof last === "string" && !fresh) blocks[blocks.length - 1] = `${last} ${line}`;
      else blocks.push(line);
      fresh = false;
    }
  }
  return blocks;
}

function Words({ text, live, numbers, onCite, citeLabel, formatNumber }: RichTextProps) {
  const shown = text.replace(/((?:\s*\[P\d+\])+)/g, (markers) => {
    // Two passages of one document give one number.
    const refs = new Map(splitMarkers(markers).map((ref) => [numbers.get(ref), ref]));
    refs.delete(undefined);
    // A source number stays on the line of the word before it.
    return refs.size ? `\u2060${[...refs.values()].map((ref) => `[${ref}]`).join("")}` : "";
  });
  // Between two ** the text is bold. While it is being written, the second ** can still be missing.
  return shown.split("**").map((part, index) => {
    const words = part.match(/\s*\S+\s*/g) ?? (part ? [part] : []);
    const content = words.map((word, key) => (
      <span key={key} className={live ? styles.word : undefined}>
        {splitCitations(word).map((piece, place) => {
          if (typeof piece === "string") return piece;
          const number = numbers.get(piece.ref)!;
          return (
            <button
              key={place}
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
    return index % 2 ? <strong key={index}>{content}</strong> : <span key={index}>{content}</span>;
  });
}

const splitMarkers = (markers: string) => [...markers.matchAll(/P\d+/g)].map(([ref]) => ref);
