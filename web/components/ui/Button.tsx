import type { ComponentProps } from "react";
import styles from "./Button.module.css";

type Variant = "tint" | "primary" | "plain";

export function Button({
  variant = "tint",
  round = false,
  className = "",
  ...props
}: ComponentProps<"button"> & { variant?: Variant; round?: boolean }) {
  return (
    <button
      type="button"
      className={`${styles.button} ${styles[variant]} ${round ? styles.round : ""} ${className}`}
      {...props}
    />
  );
}
