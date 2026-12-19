"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { useLanguage } from "@/components/LanguageProvider";
import { SignIn } from "@/components/account/SignIn";
import { Button } from "@/components/ui/Button";
import { Mark } from "@/components/ui/Mark";
import { IS_MOCK } from "@/lib/config";
import { getRole, getToken, signOut, type StaffRole } from "@/lib/session";
import panel from "@/components/account/Panel.module.css";
import toastStyles from "@/components/ui/Toast.module.css";
import { DocumentsSection } from "./DocumentsSection";
import { FactsSection } from "./FactsSection";
import { OfficesSection } from "./OfficesSection";
import { ReviewSection } from "./ReviewSection";
import { SettingsSection } from "./SettingsSection";
import { StatsSection } from "./StatsSection";
import { TermsSection } from "./TermsSection";
import styles from "./Admin.module.css";

const SECTIONS = ["review", "facts", "documents", "offices", "terms", "stats", "settings"] as const;
type Section = (typeof SECTIONS)[number];

/** undefined while it loads; "guest" when nobody is signed in. */
type Access = StaffRole | "guest" | "student" | undefined;

async function readAccess(): Promise<Access> {
  const role = await getRole();
  if (role) return role;
  return (await getToken()) ? "student" : "guest";
}

/** The staff dashboard (design contract, Section 7). */
export function AdminApp() {
  const { language, t, switchLanguage } = useLanguage();
  const [access, setAccess] = useState<Access>(undefined);
  const [section, setSection] = useState<Section>("review");
  const [toast, setToast] = useState({ text: "", visible: false });
  const main = useRef<HTMLElement>(null);
  const router = useRouter();

  const check = () => readAccess().then(setAccess);

  useEffect(() => {
    if (IS_MOCK) return;
    let live = true;
    readAccess().then((value) => live && setAccess(value));
    return () => {
      live = false;
    };
  }, []);

  useEffect(() => {
    if (!toast.visible) return;
    const timer = setTimeout(() => setToast((current) => ({ ...current, visible: false })), 3200);
    return () => clearTimeout(timer);
  }, [toast]);

  // Moves focus to the new section's title, as the chat does between screens.
  useEffect(() => {
    main.current?.querySelector<HTMLElement>("[data-autofocus]")?.focus({ preventScroll: true });
    main.current?.scrollTo({ top: 0 });
  }, [section]);

  const notify = (text: string) => setToast({ text, visible: true });

  async function leave() {
    await signOut();
    setAccess("guest");
  }

  const header = (
    <header className={styles.header}>
      <Link href="/" className={styles.brand}>
        <Mark className={styles.mark} />
        {t.admin.brand}
      </Link>
      <Link href="/" className={`${styles.link} ${styles.hideSmall}`}>
        {t.admin.backToChat}
      </Link>
      <Button lang={language === "en" ? "ar" : "en"} onClick={switchLanguage}>
        {t.switchLanguage}
      </Button>
      {access && access !== "guest" && <Button onClick={leave}>{t.admin.signOut}</Button>}
    </header>
  );

  function gate(text: string | null) {
    return (
      <main className={styles.gate}>
        <div className={`glass arrive ${panel.panel}`}>
          <h1 tabIndex={-1} data-autofocus>
            {t.admin.title}
          </h1>
          <p className={panel.lead}>{text}</p>
        </div>
      </main>
    );
  }

  let body;
  if (IS_MOCK) body = gate(t.admin.needsBackend);
  else if (access === undefined) body = gate(t.admin.loading);
  else if (access === "guest") body = <SignIn onSignedIn={check} onGuest={() => router.push("/")} />;
  else if (access === "student") body = gate(t.admin.notStaff);
  else {
    const role = access;
    const visible = SECTIONS.filter((name) => name !== "settings" || role === "admin");
    body = (
      <div className={styles.body}>
        <nav className={`glass ${styles.nav}`} aria-label={t.admin.title}>
          {visible.map((name) => (
            <button
              key={name}
              type="button"
              aria-current={section === name ? "page" : undefined}
              onClick={() => setSection(name)}
            >
              {t.admin.sections[name]}
            </button>
          ))}
        </nav>
        <main ref={main} className={`glass arrive ${styles.main}`}>
          <div className={styles.content}>
            {section === "review" && <ReviewSection notify={notify} />}
            {section === "facts" && <FactsSection notify={notify} />}
            {section === "documents" && <DocumentsSection role={role} notify={notify} />}
            {section === "offices" && <OfficesSection notify={notify} />}
            {section === "terms" && <TermsSection notify={notify} />}
            {section === "stats" && <StatsSection />}
            {section === "settings" && role === "admin" && <SettingsSection notify={notify} />}
          </div>
        </main>
      </div>
    );
  }

  return (
    <div className={styles.shell}>
      <div className={styles.backdrop} aria-hidden="true" />
      <div className={styles.page}>
        {header}
        {body}
      </div>
      <div className={`${toastStyles.toast} ${styles.toast}`} data-visible={toast.visible}>
        <p role="status">{toast.visible && toast.text}</p>
        <p aria-hidden="true">{toast.text}</p>
      </div>
    </div>
  );
}
