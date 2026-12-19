import type { Metadata } from "next";
import { cookies } from "next/headers";
import { AdminApp } from "@/components/admin/AdminApp";
import { LANGUAGE_COOKIE } from "@/lib/config";
import { strings } from "@shared/i18n";

export async function generateMetadata(): Promise<Metadata> {
  const t = strings[(await cookies()).get(LANGUAGE_COOKIE)?.value === "ar" ? "ar" : "en"];
  return { title: `${t.admin.title} | ${t.appName}`, robots: { index: false } };
}

export default function AdminPage() {
  return <AdminApp />;
}
