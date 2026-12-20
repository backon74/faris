import { createClient, type SupabaseClient } from "@supabase/supabase-js";

// Public values of the Supabase project: the publishable key is safe in the
// browser. Sign-in only; the app reads all data through the FastAPI backend.
const PROJECT = process.env.NEXT_PUBLIC_SUPABASE_URL;
const KEY = process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY;

let client: SupabaseClient | null = null;

export function supabase(): SupabaseClient {
  if (!PROJECT || !KEY) {
    throw new Error("NEXT_PUBLIC_SUPABASE_URL and NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY must be set");
  }
  // Only https://<project-ref>.supabase.co. The dashboard also shows the address
  // of the Data API, which ends in /rest/v1/: with it, every sign-in is a 404.
  client ??= createClient(new URL(PROJECT.trim()).origin, KEY);
  return client;
}
