import { useCallback, useEffect, useRef, useState } from "react";

export type RecorderState = "off" | "starting" | "recording";

const MAX_MS = 60_000;
const MIN_MS = 600;

interface RecorderOptions {
  /** Called about 60 times a second with the loudness of the voice, 0 to 1. */
  onLevel: (level: number) => void;
  onRecorded: (recording: Blob) => void;
  onTooShort: () => void;
  onBlocked: () => void;
}

/** Records the microphone with MediaRecorder and measures how loud it is. */
export function useRecorder(options: RecorderOptions) {
  const [state, setState] = useState<RecorderState>("off");
  const callbacks = useRef(options);
  useEffect(() => {
    callbacks.current = options;
  });

  /** Ends the current recording. keep: false throws it away. */
  const end = useRef<(keep: boolean) => void>(undefined);

  const start = useCallback(async () => {
    if (end.current) return;
    let keepWhenReady: boolean | null = null;
    end.current = (keep) => {
      keepWhenReady = keep;
    };
    setState("starting");

    let stream: MediaStream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch {
      end.current = undefined;
      setState("off");
      callbacks.current.onBlocked();
      return;
    }

    const audio = new AudioContext();
    const analyser = audio.createAnalyser();
    analyser.fftSize = 1024;
    audio.createMediaStreamSource(stream).connect(analyser);
    const samples = new Float32Array(analyser.fftSize);

    const type = ["audio/webm;codecs=opus", "audio/mp4"].find((name) =>
      MediaRecorder.isTypeSupported(name),
    );
    const recorder = new MediaRecorder(stream, type ? { mimeType: type } : undefined);
    const chunks: Blob[] = [];
    const startedAt = performance.now();
    let frame = 0;

    const measure = () => {
      analyser.getFloatTimeDomainData(samples);
      const power = samples.reduce((sum, sample) => sum + sample * sample, 0) / samples.length;
      callbacks.current.onLevel(Math.min(1, Math.sqrt(power) * 5.5));
      frame = requestAnimationFrame(measure);
    };

    const limit = setTimeout(() => end.current?.(true), MAX_MS);
    end.current = (keep) => {
      end.current = undefined;
      const longEnough = performance.now() - startedAt >= MIN_MS;
      recorder.onstop = () => {
        if (!keep) return;
        if (longEnough) callbacks.current.onRecorded(new Blob(chunks, { type: recorder.mimeType }));
        else callbacks.current.onTooShort();
      };
      recorder.stop();
      clearTimeout(limit);
      cancelAnimationFrame(frame);
      stream.getTracks().forEach((track) => track.stop());
      audio.close();
      callbacks.current.onLevel(0);
      setState("off");
    };

    recorder.ondataavailable = ({ data }) => chunks.push(data);
    recorder.start();
    measure();
    setState("recording");
    if (keepWhenReady !== null) end.current(keepWhenReady);
  }, []);

  const finish = useCallback(() => end.current?.(true), []);
  const cancel = useCallback(() => end.current?.(false), []);
  useEffect(() => cancel, [cancel]);

  return { state, start, finish, cancel };
}
