import { useCallback, useEffect, useRef, useState } from "react";
import type { UiLanguage } from "@shared/api";
import { ApiError, synthesize } from "./api";

interface SpeechOptions {
  /** Called while Faris speaks with the loudness of the voice, 0 to 1. */
  onLevel: (level: number) => void;
  onStart: () => void;
  onEnd: () => void;
  onFailed: () => void;
}

export interface Speech {
  /** The answer that is loading or playing, if any. */
  id: string | null;
  playing: boolean;
  toggle: (id: string, text: string, language: UiLanguage) => void;
  stop: () => void;
}

/** True after the server said that no speech provider is set up (503). Asking again would not help. */
let noProvider = false;

/** Reads one answer aloud at a time. */
export function useSpeech(options: SpeechOptions): Speech {
  const [current, setCurrent] = useState<{ id: string; playing: boolean } | null>(null);
  const callbacks = useRef(options);
  useEffect(() => {
    callbacks.current = options;
  });
  const abort = useRef<AbortController>(undefined);

  const stop = useCallback(() => abort.current?.abort(), []);
  useEffect(() => stop, [stop]);

  async function toggle(id: string, text: string, language: UiLanguage) {
    const same = current?.id === id;
    stop();
    if (same) return;

    const controller = new AbortController();
    const { signal } = controller;
    abort.current = controller;
    setCurrent({ id, playing: false });
    const started = () => {
      setCurrent({ id, playing: true });
      callbacks.current.onStart();
    };
    const level = (value: number) => callbacks.current.onLevel(value);

    // Resuming the audio must happen inside the click, before any waiting.
    const audio = new AudioContext();
    try {
      const recording = noProvider
        ? null
        : await synthesize({ text, language }, signal).catch((error) => {
            if (signal.aborted) throw error;
            noProvider = error instanceof ApiError && error.status === 503;
            return null;
          });
      if (recording) await play(audio, recording, signal, started, level);
      else await speakInBrowser(text, language, signal, started, level);
    } catch {
      if (!signal.aborted) callbacks.current.onFailed();
    }
    audio.close();
    level(0);
    if (abort.current === controller) {
      setCurrent(null);
      callbacks.current.onEnd();
    }
  }

  return { id: current?.id ?? null, playing: current?.playing ?? false, toggle, stop };
}

async function play(
  audio: AudioContext,
  recording: Blob,
  signal: AbortSignal,
  started: () => void,
  level: (value: number) => void,
) {
  const source = audio.createBufferSource();
  source.buffer = await audio.decodeAudioData(await recording.arrayBuffer());
  signal.throwIfAborted();
  const analyser = audio.createAnalyser();
  source.connect(analyser).connect(audio.destination);
  const samples = new Float32Array(analyser.fftSize);
  let frame = 0;
  const measure = () => {
    analyser.getFloatTimeDomainData(samples);
    const power = samples.reduce((sum, sample) => sum + sample * sample, 0) / samples.length;
    level(Math.min(1, Math.sqrt(power) * 3.5));
    frame = requestAnimationFrame(measure);
  };
  await new Promise<void>((resolve) => {
    source.onended = () => resolve();
    signal.addEventListener("abort", () => source.stop());
    source.start();
    started();
    measure();
  });
  cancelAnimationFrame(frame);
}

/** Used when the speech service is down. Needs a voice for the language. */
async function speakInBrowser(
  text: string,
  language: UiLanguage,
  signal: AbortSignal,
  started: () => void,
  level: (value: number) => void,
) {
  if (!window.speechSynthesis) throw new Error("This browser cannot speak");
  let voices = speechSynthesis.getVoices();
  if (voices.length === 0) {
    // Chrome loads the list of voices after the first request for it.
    await new Promise((resolve) => {
      speechSynthesis.addEventListener("voiceschanged", resolve, { once: true });
      setTimeout(resolve, 1000);
    });
    voices = speechSynthesis.getVoices();
  }
  signal.throwIfAborted();
  const voice = voices.find(({ lang }) => lang.toLowerCase().startsWith(language));
  if (!voice) throw new Error(`No voice for "${language}"`);

  const speech = new SpeechSynthesisUtterance(text);
  speech.voice = voice;
  speech.lang = voice.lang;
  await new Promise<void>((resolve, reject) => {
    speech.onstart = started;
    // The browser gives no sound data, so the star moves with every word.
    speech.onboundary = () => {
      level(0.5);
      setTimeout(() => level(0.08), 130);
    };
    speech.onend = () => resolve();
    speech.onerror = reject;
    signal.addEventListener("abort", () => {
      speechSynthesis.cancel();
      resolve();
    });
    speechSynthesis.speak(speech);
  });
}
