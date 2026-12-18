import { IS_MOCK } from "./config";

// The student's session. Supabase Auth replaces signIn, signOut and getToken
// when the project exists. Nothing else in the app knows how sign-in works.

const KEY = "faris_session";

export function getToken(): string | null {
  try {
    return localStorage.getItem(KEY);
  } catch {
    return null; // The browser blocks storage.
  }
}

// eslint-disable-next-line @typescript-eslint/no-unused-vars -- the mock never reads the password
export async function signIn(email: string, password: string) {
  if (!IS_MOCK) throw new Error("Supabase Auth is not connected yet");
  await new Promise((resolve) => setTimeout(resolve, 500));
  localStorage.setItem(KEY, "mock-student");
}

export async function signOut() {
  localStorage.removeItem(KEY);
}
