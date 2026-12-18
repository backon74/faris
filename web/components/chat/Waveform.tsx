import { useEffect, useRef, type RefObject } from "react";
import styles from "./Composer.module.css";

const BAR = 3;
const GAP = 4;
const STEP_MS = 70;

/** Draws the last seconds of the voice. New sound enters next to the button. */
export function Waveform({ level, label }: { level: RefObject<number>; label: string }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const timer = useRef<HTMLSpanElement>(null);

  useEffect(() => {
    const element = canvas.current;
    const context = element?.getContext("2d");
    if (!element || !context) return;
    const bars: number[] = [];
    const startedAt = performance.now();
    const rightToLeft = getComputedStyle(element).direction === "rtl";
    let lastStep = startedAt;
    let peak = 0;
    let frame = 0;

    const draw = (now: number) => {
      frame = requestAnimationFrame(draw);
      const ratio = window.devicePixelRatio;
      const { clientWidth: width, clientHeight: height } = element;
      if (element.width !== Math.round(width * ratio)) {
        element.width = Math.round(width * ratio);
        element.height = Math.round(height * ratio);
      }
      peak = Math.max(peak, level.current);
      while (now - lastStep >= STEP_MS) {
        lastStep += STEP_MS;
        bars.unshift(peak);
        peak = level.current;
        const seconds = Math.floor((now - startedAt) / 1000);
        if (timer.current) timer.current.textContent = `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}`;
      }
      bars.length = Math.min(bars.length, Math.ceil(width / (BAR + GAP)) + 1);

      context.setTransform(ratio, 0, 0, ratio, 0, 0);
      context.clearRect(0, 0, width, height);
      // Between two steps the bars slide, so the movement stays even.
      const slide = ((now - lastStep) / STEP_MS) * (BAR + GAP);
      bars.forEach((value, index) => {
        const offset = index * (BAR + GAP) + slide;
        const size = Math.max(BAR, value * height);
        context.globalAlpha = Math.max(0, Math.min(1, offset / 12, (width - offset) / 60));
        context.fillStyle = "#fff";
        context.beginPath();
        context.roundRect(rightToLeft ? offset : width - offset - BAR, (height - size) / 2, BAR, size, BAR / 2);
        context.fill();
      });
    };
    frame = requestAnimationFrame(draw);
    return () => cancelAnimationFrame(frame);
  }, [level]);

  return (
    <>
      <span className="sr-only" role="status">
        {label}
      </span>
      <span ref={timer} className={styles.timer} dir="ltr" aria-hidden="true">
        0:00
      </span>
      <canvas ref={canvas} className={styles.wave} aria-hidden="true" />
    </>
  );
}
