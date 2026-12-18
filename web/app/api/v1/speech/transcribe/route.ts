import { setTimeout as wait } from "node:timers/promises";
import { strings } from "@shared/i18n";
import { hasVoice, transcribe } from "@/mocks/elevenlabs";

// Mock of POST /speech/transcribe. Without an ElevenLabs key it does not listen
// to the recording: it returns a sample question, so the flow can be shown.
export async function POST(request: Request) {
  const form = await request.formData().catch(() => null);
  const audio = form?.get("audio");
  if (!(audio instanceof File) || audio.size === 0) {
    return Response.json({ detail: "audio is required" }, { status: 422 });
  }
  if (hasVoice) {
    try {
      return Response.json(await transcribe(audio));
    } catch (error) {
      console.error(error);
      return Response.json({ detail: "The speech provider failed" }, { status: 502 });
    }
  }
  await wait(700);
  const language = request.headers.get("cookie")?.includes("faris_language=ar") ? "ar" : "en";
  return Response.json({ text: strings[language].start.questions[2], language });
}
