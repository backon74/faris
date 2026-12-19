import type {
  ChatEvent,
  ChatRequest,
  Profile,
  ProfileRequest,
  ConversationSummary,
  RatingRequest,
  SavedMessage,
  SpeechRequest,
  Transcript,
} from "@shared/api";
import { API_BASE_URL } from "./config";
import { getToken } from "./session";
import { readSse } from "./sse";

/** The answer counts as failed when the stream takes longer than this. */
const CHAT_TIMEOUT_MS = 60_000;

export class ApiError extends Error {
  constructor(
    public status: number,
    request: string,
    /** The server's {"detail": "..."} message, when it sent one. */
    public detail: string | null = null,
  ) {
    super(`${request} failed with status ${status}`);
  }
}

/** Sends one request. Guests send no token (design contract, Section 5). */
export async function send(
  method: "GET" | "POST" | "PUT" | "PATCH" | "DELETE",
  path: string,
  body?: object,
  signal?: AbortSignal,
) {
  const headers = new Headers();
  const token = await getToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);
  const isForm = body instanceof FormData;
  if (body && !isForm) headers.set("Content-Type", "application/json");

  const response = await fetch(API_BASE_URL + path, {
    method,
    headers,
    body: isForm ? body : body && JSON.stringify(body),
    signal,
  });
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    const detail = typeof body?.detail === "string" ? body.detail : null;
    throw new ApiError(response.status, `${method} ${path}`, detail);
  }
  return response;
}

/** POST /chat. Yields the events in the order the server sends them. */
export async function* askFaris(
  request: ChatRequest,
  signal: AbortSignal,
): AsyncGenerator<ChatEvent> {
  const limit = AbortSignal.any([signal, AbortSignal.timeout(CHAT_TIMEOUT_MS)]);
  const response = await send("POST", "/chat", request, limit);
  if (!response.body) throw new Error("POST /chat returned no stream");
  for await (const { event, data } of readSse(response.body)) {
    yield { event, data: JSON.parse(data) } as ChatEvent;
  }
}

export async function rateAnswer(request: RatingRequest) {
  await send("POST", "/ratings", request);
}

export async function transcribe(recording: Blob): Promise<Transcript> {
  const form = new FormData();
  const extension = recording.type.includes("mp4") ? "mp4" : "webm";
  form.set("audio", recording, `question.${extension}`);
  return (await send("POST", "/speech/transcribe", form)).json();
}

/** Returns MP3 audio. */
export async function synthesize(request: SpeechRequest, signal: AbortSignal) {
  return (await send("POST", "/speech/synthesize", request, signal)).blob();
}

/** Returns null when the student has not saved a profile. */
export async function getProfile(): Promise<Profile | null> {
  try {
    return await (await send("GET", "/me/profile")).json();
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) return null;
    throw error;
  }
}

export async function saveProfile(request: ProfileRequest): Promise<Profile> {
  return (await send("PUT", "/me/profile", request)).json();
}

export async function deleteProfile() {
  await send("DELETE", "/me/profile");
}

/** The student's saved chats, newest first. */
export async function getConversations(): Promise<ConversationSummary[]> {
  return (await send("GET", "/me/conversations")).json();
}

/** The messages of one saved chat, oldest first. */
export async function getConversation(id: string): Promise<SavedMessage[]> {
  return (await send("GET", `/me/conversations/${encodeURIComponent(id)}`)).json();
}
