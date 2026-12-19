"""POST /speech/transcribe and /speech/synthesize (design contract, Section 5).
Open to anyone. 503 when no speech provider is set up: the web app then
reads answers with the browser's voice."""

from fastapi import APIRouter, HTTPException, Request, UploadFile
from fastapi.responses import StreamingResponse

from app.models.api import SpeechRequest, Transcript
from app.services.speech import NotConfigured, Speech, SpeechError

router = APIRouter(prefix="/speech", tags=["speech"])
MAX_AUDIO_BYTES = 10 * 1024 * 1024
AUDIO_TYPES = ("audio/webm", "audio/mp4", "audio/mpeg", "audio/ogg", "audio/wav")


def speech(request: Request) -> Speech:
    service: Speech = request.app.state.speech
    if not service.available:
        raise HTTPException(503, "No speech provider is set up")
    return service


@router.post("/transcribe")
async def transcribe(audio: UploadFile, request: Request) -> Transcript:
    service = speech(request)
    content_type = (audio.content_type or "").split(";")[0]
    if content_type not in AUDIO_TYPES:
        raise HTTPException(422, "audio must be audio/webm or audio/mp4")
    data = await audio.read(MAX_AUDIO_BYTES + 1)
    if not data:
        raise HTTPException(422, "audio is required")
    if len(data) > MAX_AUDIO_BYTES:
        raise HTTPException(413, "The recording is too long")
    try:
        return Transcript(**await service.transcribe(data, audio.filename or "question.webm", content_type))
    except SpeechError:
        raise HTTPException(502, "The speech provider failed") from None


@router.post("/synthesize", response_class=StreamingResponse)
async def synthesize(body: SpeechRequest, request: Request) -> StreamingResponse:
    service = speech(request)
    try:
        audio = await service.synthesize(body.text, body.language)
    except NotConfigured as error:
        raise HTTPException(503, str(error)) from None
    except SpeechError:
        raise HTTPException(502, "The speech provider failed") from None
    return StreamingResponse(audio, media_type="audio/mpeg")
