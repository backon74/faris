import { IS_MOCK } from "./config";
import { supabase } from "./supabase";

// The student's session. With the mock API the app signs in locally; with
// the real API it uses Supabase Auth (email and password). Nothing else in
// the app knows how sign-in works.

const MOCK_KEY = "faris_session";

/** The access token for the API, or null for a guest. Supabase refreshes it. */
export async function getToken(): Promise<string | null> {
  if (IS_MOCK) {
    try {
      return localStorage.getItem(MOCK_KEY);
    } catch {
      return null; // The browser blocks storage.
    }
  }
  const { data } = await supabase().auth.getSession();
  return data.session?.access_token ?? null;
}

export async function signIn(email: string, password: string) {
  if (IS_MOCK) {
    await new Promise((resolve) => setTimeout(resolve, 500));
    localStorage.setItem(MOCK_KEY, "mock-student");
    return;
  }
  const { error } = await supabase().auth.signInWithPassword({ email, password });
  if (error) throw error;
}

/**
 * Creates an account. Returns true when the student is signed in at once,
 * false when Supabase first sends a confirmation email.
 */
export async function signUp(email: string, password: string): Promise<boolean> {
  if (IS_MOCK) {
    await signIn(email, password);
    return true;
  }
  const { data, error } = await supabase().auth.signUp({
    email,
    password,
    options: { emailRedirectTo: window.location.origin },
  });
  if (error) throw error;
  return data.session !== null;
}

export async function signOut() {
  if (IS_MOCK) {
    localStorage.removeItem(MOCK_KEY);
    return;
  }
  const { error } = await supabase().auth.signOut();
  // Offline: sign out this device anyway.
  if (error) await supabase().auth.signOut({ scope: "local" });
}

export type StaffRole = "staff_editor" | "admin";

/**
 * The staff role in the access token (the Custom Access Token hook adds it).
 * Only decides what the dashboard shows: the backend checks the role on
 * every request.
 */
export async function getRole(): Promise<StaffRole | null> {
  const token = await getToken();
  if (!token || IS_MOCK) return null;
  try {
    const payload = token.split(".")[1].replace(/-/g, "+").replace(/_/g, "/");
    const role = JSON.parse(atob(payload)).user_role;
    return role === "staff_editor" || role === "admin" ? role : null;
  } catch {
    return null;
  }
}
