"""C26 Speech services. TTS runs in the browser (Speech Synthesis API).
STT: a Whisper service when WHISPER_URL is set (OpenAI-compatible /v1/audio/transcriptions,
e.g. faster-whisper-server); otherwise the client uses browser speech recognition
or the text alternative."""
from __future__ import annotations

import httpx

from app.config import settings
from app.core.errors import ExternalServiceError, Invalid

MAX_AUDIO_BYTES = 10 * 1024 * 1024  # about 10 minutes of compressed speech; a viva answer is far shorter


def transcribe(audio: bytes, filename: str = "answer.webm", client: httpx.Client | None = None,
               retries: int = 1) -> str:
    """Turn a recorded viva answer into text with the configured Whisper server (one retry on network or server errors).
    Refuses empty or too long recordings; without a Whisper server the browser's own speech input is used instead.
    """
    if not settings.whisper_url:
        raise ExternalServiceError("Server speech-to-text is not configured; use browser speech input or type your answer",
                                   code="stt_not_configured")
    if not audio:
        raise Invalid("The recording is empty")
    if len(audio) > MAX_AUDIO_BYTES:
        raise Invalid("The recording is too long; keep a viva answer under a few minutes")
    http = client or httpx.Client(timeout=30)
    last: Exception | None = None
    try:
        for _ in range(retries + 1):
            try:
                r = http.post(f"{settings.whisper_url.rstrip('/')}/v1/audio/transcriptions",
                              files={"file": (filename, audio)}, data={"model": "whisper-1"})
            except httpx.TransportError as exc:  # timeouts, refused connections: one more try
                last = exc
                continue
            if r.status_code >= 500:
                last = httpx.HTTPStatusError(f"Whisper returned {r.status_code}", request=r.request, response=r)
                continue
            if r.status_code >= 400:
                raise ExternalServiceError(f"Speech-to-text rejected the recording ({r.status_code})")
            return (r.json().get("text") or "").strip()
    finally:
        if client is None:
            http.close()
    raise ExternalServiceError(f"Speech-to-text failed: {last}") from last
