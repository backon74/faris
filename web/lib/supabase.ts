import { createClient, type SupabaseClient } from "@supabase/supabase-js";

// Public values of the Supabase project: the publishable key is safe in the
// browser. Sign-in only; the app reads all data through the FastAPI backend.
const URL = process.env.NEXT_PUBLIC_SUPABASE_URL;
const KEY = process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY;

let client: SupabaseClient | null = null;

export function supabase(): SupabaseClient {
  if (!URL || !KEY) {
    throw new Error("NEXT_PUBLIC_SUPABASE_URL and NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY must be set");
  }
  client ??= createClient(URL, KEY);
  return client;
}
