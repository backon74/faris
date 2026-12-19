import type { Metadata, Viewport } from "next";
import { cookies } from "next/headers";
import type { ReactNode } from "react";
import "@fontsource-variable/readex-pro";
import "./globals.css";
import { LanguageProvider } from "@/components/LanguageProvider";
import { LANGUAGE_COOKIE } from "@/lib/config";
import type { UiLanguage } from "@shared/api";
import { direction, strings } from "@shared/i18n";

async function readLanguage(): Promise<UiLanguage> {
  const value = (await cookies()).get(LANGUAGE_COOKIE)?.value;
  return value === "ar" ? "ar" : "en";
}

export async function generateMetadata(): Promise<Metadata> {
  const t = strings[await readLanguage()];
  return {
    title: `${t.appName} | ${t.tagline}`,
    icons: { icon: "/art/aubh-icon-on-dark.svg" },
  };
}

export const viewport: Viewport = { themeColor: "#060c1c" };

export default async function RootLayout({ children }: { children: ReactNode }) {
  const language = await readLanguage();
  return (
    <html lang={language} dir={direction(language)}>
      <body>
        <LanguageProvider initialLanguage={language}>{children}</LanguageProvider>
      </body>
    </html>
  );
}
