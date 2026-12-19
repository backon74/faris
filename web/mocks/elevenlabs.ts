import type { SpeechRequest, Transcript } from "@shared/api";

// Optional real voice for the prototype. It is used only when the key is in
// web/.env.local. The backend Speech Service replaces it later.

const API = "https://api.elevenlabs.io/v1";
const key = process.env.ELEVENLABS_API_KEY;

export const hasVoice = Boolean(key);

export async function transcribe(audio: File): Promise<Transcript> {
  const form = new FormData();
  form.set("model_id", process.env.ELEVENLABS_STT_MODEL ?? "scribe_v2");
  form.set("file", audio);
  const response = await fetch(`${API}/speech-to-text`, {
    method: "POST",
    headers: { "xi-api-key": key! },
    body: form,
  });
  if (!response.ok) throw new Error(`Transcription failed with status ${response.status}`);
  const { text, language_code } = (await response.json()) as { text: string; language_code: string };
  return { text: text.trim(), language: language_code.startsWith("ar") ? "ar" : "en" };
}

/** Returns MP3 audio. */
export async function synthesize({ text, language }: SpeechRequest) {
  const voice = language === "ar" ? process.env.ELEVENLABS_VOICE_AR : process.env.ELEVENLABS_VOICE_EN;
  if (!voice) throw new Error(`No ElevenLabs voice is set for "${language}"`);
  const response = await fetch(`${API}/text-to-speech/${voice}?output_format=mp3_44100_128`, {
    method: "POST",
    headers: { "xi-api-key": key!, "Content-Type": "application/json" },
    body: JSON.stringify({
      text,
      model_id: process.env.ELEVENLABS_TTS_MODEL ?? "eleven_multilingual_v2",
    }),
  });
  if (!response.ok || !response.body) throw new Error(`Speech failed with status ${response.status}`);
  return response.body;
}
