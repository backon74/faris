import { useEffect, useRef, useState, type KeyboardEvent, type RefObject } from "react";
import { useLanguage } from "@/components/LanguageProvider";
import { Button } from "@/components/ui/Button";
import { Icon } from "@/components/ui/Icon";
import type { useRecorder } from "@/lib/useRecorder";
import styles from "./Composer.module.css";
import { Waveform } from "./Waveform";

/** A press shorter than this starts hands-free recording. */
const HOLD_MS = 350;

interface ComposerProps {
  inputRef: RefObject<HTMLInputElement | null>;
  value: string;
  onChange: (text: string) => void;
  onSubmit: () => void;
  recorder: ReturnType<typeof useRecorder>;
  /** The loudness of the voice, 0 to 1. */
  level: RefObject<number>;
  /** The recording is being turned into text. */
  transcribing: boolean;
  /** The text in the box came from the voice and needs a look. */
  spoken: boolean;
}

export function Composer({
  inputRef,
  value,
  onChange,
  onSubmit,
  recorder,
  level,
  transcribing,
  spoken,
}: ComposerProps) {
  const { t } = useLanguage();
  const [held, setHeld] = useState(false);
  const pressedAt = useRef<number | null>(null);
  const talking = recorder.state !== "off";

  // Hold the button and release it, or tap it once to start and once to finish.
  function press() {
    if (talking) return recorder.finish();
    pressedAt.current = performance.now();
    setHeld(true);
    recorder.start();
  }
  function release() {
    if (pressedAt.current === null) return;
    const long = performance.now() - pressedAt.current > HOLD_MS;
    pressedAt.current = null;
    setHeld(false);
    if (long) recorder.finish();
  }
  function onKey(event: KeyboardEvent, act: () => void) {
    if (event.key !== " ") return;
    event.preventDefault(); // Space works like a press, not like a click.
    if (!event.repeat) act();
  }

  const { cancel } = recorder;
  useEffect(() => {
    if (!talking) return;
    const onEscape = (event: globalThis.KeyboardEvent) => {
      if (event.key === "Escape") cancel();
    };
    window.addEventListener("keydown", onEscape);
    return () => window.removeEventListener("keydown", onEscape);
  }, [talking, cancel]);

  const hint = talking
    ? held
      ? t.composer.release
      : t.composer.tapToFinish
    : transcribing
      ? t.composer.transcribing
      : spoken
        ? t.composer.check
        : t.composer.disclaimer;

  return (
    <form
      className={styles.composer}
      onSubmit={(event) => {
        event.preventDefault();
        onSubmit();
      }}
    >
      <div className={`glass ${styles.box}`} data-talking={talking}>
        <div className={styles.field} inert={talking || transcribing}>
          <label htmlFor="ask" className="sr-only">
            {t.composer.label}
          </label>
          <input
            ref={inputRef}
            id="ask"
            value={value}
            // The box follows the language the student types in.
            dir={value ? "auto" : undefined}
            placeholder={t.composer.placeholder}
            autoComplete="off"
            enterKeyHint="send"
            maxLength={500}
            onChange={(event) => onChange(event.target.value)}
          />
        </div>
        {talking && (
          <div className={styles.recording}>
            <Waveform level={level} label={t.composer.listening} />
            <Button variant="plain" onClick={recorder.cancel}>
              {t.composer.cancel}
            </Button>
          </div>
        )}
        <Button
          round
          variant={talking ? "primary" : "plain"}
          className={styles.talk}
          aria-label={talking ? t.composer.stopTalking : t.composer.talk}
          title={talking ? undefined : t.composer.talk}
          disabled={transcribing}
          onPointerDown={(event) => {
            if (event.button !== 0) return;
            event.currentTarget.setPointerCapture(event.pointerId);
            press();
          }}
          onPointerUp={release}
          onPointerCancel={release}
          onKeyDown={(event) => onKey(event, press)}
          onKeyUp={(event) => onKey(event, release)}
          // A click without a pointer comes from Enter or a screen reader.
          onClick={(event) => {
            if (event.detail !== 0) return;
            press();
            release();
          }}
          onContextMenu={(event) => event.preventDefault()}
        >
          <Icon name={talking ? "stop" : "mic"} />
        </Button>
        <Button
          round
          variant={talking ? "plain" : "primary"}
          type="submit"
          aria-label={t.composer.send}
          disabled={talking || transcribing}
        >
          <Icon name="send" />
        </Button>
      </div>
      <p className={styles.hint} role={talking || transcribing || spoken ? "status" : undefined}>
        {hint}
      </p>
    </form>
  );
}
