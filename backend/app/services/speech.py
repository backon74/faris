"""Speech Service (design contract, Section 3): ElevenLabs Scribe for speech
to text and Eleven TTS for text to speech. The same calls as the web app's
mock in web/mocks/elevenlabs.ts."""

from collections.abc import AsyncIterator

import httpx

from app.config import Config

API = "https://api.elevenlabs.io/v1"


class NotConfigured(Exception):
    pass


class SpeechError(Exception):
    pass


class Speech:
    def __init__(self, config: Config, client: httpx.AsyncClient | None = None):
        self.config = config
        self._client = client or httpx.AsyncClient(base_url=API, timeout=60)

    @property
    def available(self) -> bool:
        return bool(self.config.elevenlabs_api_key)

    def _headers(self) -> dict[str, str]:
        if not self.available:
            raise NotConfigured("No speech provider is set up")
        return {"xi-api-key": self.config.elevenlabs_api_key}

    async def transcribe(self, audio: bytes, filename: str, content_type: str) -> dict[str, str]:
        response = await self._client.post(
            "/speech-to-text",
            headers=self._headers(),
            data={"model_id": self.config.elevenlabs_stt_model},
            files={"file": (filename, audio, content_type)},
        )
        if response.status_code != 200:
            raise SpeechError(f"Transcription failed with status {response.status_code}")
        body = response.json()
        language = str(body.get("language_code", ""))
        return {
            "text": str(body.get("text", "")).strip(),
            "language": "ar" if language.startswith("ar") else "en",
        }

    async def synthesize(self, text: str, language: str) -> AsyncIterator[bytes]:
        """MP3 audio, streamed as it arrives."""
        headers = self._headers()
        voice = self.config.elevenlabs_voice_ar if language == "ar" else self.config.elevenlabs_voice_en
        if not voice:
            raise NotConfigured(f'No ElevenLabs voice is set for "{language}"')
        request = self._client.build_request(
            "POST",
            f"/text-to-speech/{voice}",
            params={"output_format": "mp3_44100_128"},
            headers=headers,
            json={"text": text, "model_id": self.config.elevenlabs_tts_model},
        )
        response = await self._client.send(request, stream=True)
        if response.status_code != 200:
            await response.aclose()
            raise SpeechError(f"Speech failed with status {response.status_code}")

        async def chunks() -> AsyncIterator[bytes]:
            try:
                async for chunk in response.aiter_bytes():
                    yield chunk
            finally:
                await response.aclose()

        return chunks()

    async def close(self) -> None:
        await self._client.aclose()
