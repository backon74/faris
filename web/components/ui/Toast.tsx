import styles from "./Toast.module.css";

/** A short message at the bottom. Screen readers hear it. */
export function Toast({ text, visible }: { text: string; visible: boolean }) {
  return (
    <div className={styles.toast} data-visible={visible}>
      <p role="status">{visible && text}</p>
      {/* Keeps the words while the toast leaves. */}
      <p aria-hidden="true">{text}</p>
    </div>
  );
}
