import { useEffect, useRef } from "react";
import { Mark } from "@/components/ui/Mark";
import { useStage } from "./Stage";
import styles from "./Stage.module.css";

/**
 * The star inside the page, in the same pose as the big one.
 * The newest answer is live: the big star flies to it and then moves there.
 */
export function SmallStar({ live, className = "" }: { live: boolean; className?: string }) {
  const { engine, failed } = useStage();
  const canvas = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const element = canvas.current;
    if (!engine || !element) return;
    const remove = engine.addSmallStar(element, live);
    if (live) engine.setAnchor(element);
    return () => {
      remove();
      if (live) engine.setAnchor(null);
    };
  }, [engine, live]);

  if (failed) return <Mark className={`${styles.flat} ${className}`} />;
  return <canvas ref={canvas} aria-hidden="true" className={`${styles.small} ${className}`} />;
}
