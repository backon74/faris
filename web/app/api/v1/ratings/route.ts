import type { RatingRequest } from "@shared/api";

// Mock of POST /ratings. It checks the request and stores nothing.
export async function POST(request: Request) {
  const body = (await request.json().catch(() => null)) as RatingRequest | null;
  const valid =
    typeof body?.log_id === "string" &&
    (body.rating === 1 || body.rating === -1);
  return valid
    ? new Response(null, { status: 204 })
    : Response.json({ detail: "log_id and rating are required" }, { status: 422 });
}
