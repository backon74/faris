import Link from "next/link";
import { useLanguage } from "@/components/LanguageProvider";
import { Button } from "@/components/ui/Button";
import { Icon } from "@/components/ui/Icon";
import { Mark } from "@/components/ui/Mark";
import styles from "./Header.module.css";

interface HeaderProps {
  signedIn: boolean;
  /** A staff account: the dashboard link shows. */
  staff?: boolean;
  menuOpen: boolean;
  onHome: () => void;
  onMenu: () => void;
  onSignIn: () => void;
  onProfile: () => void;
}

export function Header({ signedIn, staff = false, menuOpen, onHome, onMenu, onSignIn, onProfile }: HeaderProps) {
  const { language, t, switchLanguage } = useLanguage();
  return (
    <header className={styles.header}>
      <button type="button" className={styles.brand} title={t.nav.home} onClick={onHome}>
        <Mark className={styles.mark} />
        {t.appName}
      </button>
      <Button aria-expanded={menuOpen} onClick={onMenu}>
        <Icon name="chats" />
        <span className={styles.wide}>{t.nav.chats}</span>
      </Button>
      {staff && (
        <Link href="/admin" className={styles.staff}>
          {t.admin.title}
        </Link>
      )}
      <Button lang={language === "en" ? "ar" : "en"} onClick={switchLanguage}>
        {t.switchLanguage}
      </Button>
      {signedIn ? (
        <Button onClick={onProfile}>
          <Icon name="user" />
          <span className={styles.wide}>{t.nav.myProfile}</span>
        </Button>
      ) : (
        <Button className={styles.signIn} onClick={onSignIn}>
          {t.nav.signIn}
        </Button>
      )}
    </header>
  );
}
