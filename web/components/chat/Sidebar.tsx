import { useEffect, useRef } from "react";
import { useLanguage } from "@/components/LanguageProvider";
import { Button } from "@/components/ui/Button";
import { Icon } from "@/components/ui/Icon";
import styles from "./Sidebar.module.css";

/** A chat in the list: one of this visit, or a saved one from the server. */
export interface ChatItem {
  id: string;
  /** The first question. */
  title: string;
}

interface SidebarProps {
  open: boolean;
  signedIn: boolean;
  chats: ChatItem[];
  currentId: string;
  onClose: () => void;
  onNewChat: () => void;
  onSelect: (id: string) => void;
  onSignIn: () => void;
  onSignOut: () => void;
  onAbout: () => void;
}

export function Sidebar({
  open,
  signedIn,
  chats,
  currentId,
  onClose,
  onNewChat,
  onSelect,
  onSignIn,
  onSignOut,
  onAbout,
}: SidebarProps) {
  const { t } = useLanguage();
  const closeButton = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (!open) return;
    closeButton.current?.focus({ preventScroll: true });
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  return (
    <>
      <div className={styles.backdrop} data-open={open} onClick={onClose} />
      <nav className={`glass ${styles.sidebar}`} aria-label={t.nav.label} data-open={open} inert={!open}>
        <div className={styles.top}>
          <h2>{t.nav.yourChats}</h2>
          <Button ref={closeButton} variant="plain" className={styles.close} aria-label={t.nav.close} onClick={onClose}>
            <Icon name="close" />
          </Button>
        </div>

        <Button variant="primary" onClick={onNewChat}>
          <Icon name="plus" />
          {t.nav.newChat}
        </Button>

        {signedIn ? (
          <ul className={styles.chats}>
            {chats.map((chat) => (
              <li key={chat.id}>
                <button
                  type="button"
                  className={styles.chat}
                  dir="auto"
                  aria-current={chat.id === currentId ? "page" : undefined}
                  onClick={() => onSelect(chat.id)}
                >
                  {chat.title}
                </button>
              </li>
            ))}
            {chats.length === 0 && <li className={styles.prompt}>{t.nav.noChats}</li>}
          </ul>
        ) : (
          <div className={styles.signIn}>
            <p className={styles.prompt}>{t.nav.signInPrompt}</p>
            <Button onClick={onSignIn}>{t.nav.signIn}</Button>
          </div>
        )}

        <div className={styles.links}>
          <button type="button" onClick={onAbout}>
            {t.nav.aboutAi}
          </button>
          {signedIn && (
            <button type="button" onClick={onSignOut}>
              {t.nav.signOut}
            </button>
          )}
        </div>
      </nav>
    </>
  );
}
