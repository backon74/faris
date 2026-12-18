import { cookies } from "next/headers";
import type { Profile, ProfileRequest } from "@shared/api";
import { isSignedIn, unauthorized } from "@/mocks/student";

// Mock of /me/profile. The profile stays in a cookie of this browser.

const COOKIE = "faris_mock_profile";

async function readProfile(): Promise<Profile | null> {
  const value = (await cookies()).get(COOKIE)?.value;
  return value ? (JSON.parse(value) as Profile) : null;
}

export async function GET(request: Request) {
  if (!isSignedIn(request)) return unauthorized();
  const profile = await readProfile();
  return profile
    ? Response.json(profile)
    : Response.json({ detail: "No profile" }, { status: 404 });
}

export async function PUT(request: Request) {
  if (!isSignedIn(request)) return unauthorized();
  const body = (await request.json().catch(() => null)) as ProfileRequest | null;
  if (!body) return Response.json({ detail: "The profile is missing" }, { status: 422 });

  const { consent, ...fields } = body;
  const saved = await readProfile();
  if (!saved && consent !== true) {
    return Response.json({ detail: "consent is required" }, { status: 422 });
  }
  const profile: Profile = {
    ...fields,
    consent_at: saved?.consent_at ?? new Date().toISOString(),
  };
  (await cookies()).set(COOKIE, JSON.stringify(profile), { httpOnly: true, sameSite: "lax" });
  return Response.json(profile);
}

export async function DELETE(request: Request) {
  if (!isSignedIn(request)) return unauthorized();
  (await cookies()).delete(COOKIE);
  return new Response(null, { status: 204 });
}
