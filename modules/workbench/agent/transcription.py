"""Speech to text for the operator's voice messages (`agent-voice-messages`): one call to OpenAI's transcription route,
the model and languages AgenticEnglish uses. The recording lives in memory for the call and nowhere else."""

from __future__ import annotations

import logging
from dataclasses import dataclass

import httpx

log = logging.getLogger(__name__)

OPENAI_BASE_URL = "https://api.openai.com/v1"
LANGUAGES = ("pl", "en")
# A five-minute m4a at 128 kb/s is about 4.8 MB, a browser's opus smaller still: this is a ceiling, not a target.
MAX_BYTES = 8 * 1024 * 1024
TIMEOUT_SECONDS = 120.0


class TranscriptionRefused(Exception):
    """A recording the model cannot read, or one with no words: sending it again changes nothing."""


class TranscriptionUnavailable(Exception):
    """OpenAI did not answer, or refused the key: the operator's recording was fine."""


@dataclass(frozen=True)
class Transcript:
    text: str
    language: str | None


class Transcriber:
    """`transport` is for the tests; production speaks to OpenAI over the network."""

    def __init__(self, *, api_key: str, model: str, transport: httpx.AsyncBaseTransport | None = None) -> None:
        self._api_key = api_key
        self._model = model
        self._transport = transport

    async def transcribe(self, audio: bytes, *, filename: str, content_type: str) -> Transcript:
        data = {"model": self._model, "languages[]": list(LANGUAGES)}
        files = {"file": (filename, audio, content_type)}
        try:
            async with httpx.AsyncClient(transport=self._transport, timeout=TIMEOUT_SECONDS) as client:
                response = await client.post(
                    f"{OPENAI_BASE_URL}/audio/transcriptions",
                    headers={"Authorization": f"Bearer {self._api_key}"},
                    data=data,
                    files=files,
                )
        except httpx.HTTPError as err:
            raise TranscriptionUnavailable(f"OpenAI nie odpowiedziało ({type(err).__name__})") from None

        if response.status_code in (400, 413, 415, 422):
            log.warning("transcription refused by OpenAI: %s %s", response.status_code, _excerpt(response))
            raise TranscriptionRefused("nie dało się odczytać nagrania")
        if response.status_code in (401, 403):
            raise TranscriptionUnavailable("OpenAI odrzuciło klucz transkrypcji")
        if response.status_code >= 400:
            log.warning("transcription failed: %s %s", response.status_code, _excerpt(response))
            raise TranscriptionUnavailable(f"OpenAI odpowiedziało błędem {response.status_code}")

        try:
            body = response.json()
        except ValueError:
            raise TranscriptionUnavailable("OpenAI odpowiedziało czymś nieczytelnym") from None
        text = str(body.get("text") or "").strip()
        if not text:
            raise TranscriptionRefused("w nagraniu nie było słów")
        languages = body.get("languages") or []
        language = languages[0].get("code") if languages and isinstance(languages[0], dict) else body.get("language")
        return Transcript(text=text, language=language)


def _excerpt(response: httpx.Response) -> str:
    # OpenAI's error bodies never echo the key, but they can be long; the log needs the reason, not the page.
    return response.text[:300]
