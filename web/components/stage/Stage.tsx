"use client";

import { createContext, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import type { Engine } from "./engine";
import styles from "./Stage.module.css";

interface StageValue {
  /** null until the scene is ready, and always null without WebGL. */
  engine: Engine | null;
  failed: boolean;
}

const StageContext = createContext<StageValue>({ engine: null, failed: false });

export const useStage = () => useContext(StageContext);

/** The canopy and the star behind every screen. */
export function Stage({ children }: { children: ReactNode }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const [stage, setStage] = useState<StageValue>({ engine: null, failed: false });

  useEffect(() => {
    let engine: Engine | undefined;
    let closed = false;
    async function open() {
      try {
        const { Engine } = await import("./engine");
        if (closed || !canvas.current) return;
        engine = new Engine(canvas.current);
        await engine.start();
        if (!closed) setStage({ engine, failed: false });
      } catch {
        // Without WebGL the page keeps the still picture and the flat logo.
        if (!closed) setStage({ engine: null, failed: true });
      }
    }
    open();
    return () => {
      closed = true;
      engine?.dispose();
    };
  }, []);

  return (
    <StageContext value={stage}>
      <div className={styles.stage} aria-hidden="true">
        <canvas ref={canvas} className={styles.canvas} data-ready={stage.engine !== null} />
      </div>
      {children}
    </StageContext>
  );
}
