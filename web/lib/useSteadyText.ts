import { useEffect, useState } from "react";
import { prefersStill } from "./motion";

const WORD_MS = 30;

/** Only whole words, because a token can end in the middle of one. */
const wholeWords = (text: string, complete: boolean) =>
  complete ? text.length : text.search(/\S*$/);

/**
 * Shows streamed text at an even pace. The Citation Checker releases whole
 * sentences, so without this the text would jump.
 */
export function useSteadyText(text: string, complete: boolean, live: boolean) {
  const [shown, setShown] = useState(0);
  const end = wholeWords(text, complete);
  const still = live && prefersStill();
  const visible = live && !still ? Math.min(shown, end) : end;

  useEffect(() => {
    if (visible >= end) return;
    const timer = setTimeout(() => {
      // A long queue goes faster, so the text never falls far behind.
      const words = Math.max(1, Math.round((end - visible) / 260));
      const next = text.slice(visible, end).match(new RegExp(`^(?:\\s*\\S+\\s*){1,${words}}`));
      setShown(visible + (next?.[0].length ?? end - visible));
    }, WORD_MS);
    return () => clearTimeout(timer);
  }, [text, visible, end]);

  return { text: text.slice(0, visible), finished: complete && visible >= text.length };
}
