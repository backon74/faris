import type { SpeechRequest } from "@shared/api";
import { hasVoice, synthesize } from "@/mocks/elevenlabs";

// Mock of POST /speech/synthesize. Without an ElevenLabs key it answers 503,
// and the web app reads the answer with the voice of the browser instead.
export async function POST(request: Request) {
  const body = (await request.json().catch(() => null)) as SpeechRequest | null;
  if (!body?.text || (body.language !== "en" && body.language !== "ar")) {
    return Response.json({ detail: "text and language are required" }, { status: 422 });
  }
  if (!hasVoice) {
    return Response.json({ detail: "No speech provider is set up" }, { status: 503 });
  }
  try {
    return new Response(await synthesize(body), { headers: { "Content-Type": "audio/mpeg" } });
  } catch (error) {
    console.error(error);
    return Response.json({ detail: "The speech provider failed" }, { status: 502 });
  }
}
