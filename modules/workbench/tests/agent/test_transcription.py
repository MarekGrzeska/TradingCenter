"""Voice messages become text (`agent-chat`, "Mowa operatora staje się tekstem, a nagranie nie zostaje"): the call to
OpenAI at its lowest layer over a fake transport, then the route once through and once refused."""

from __future__ import annotations

from types import SimpleNamespace

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import agent.surface
from agent.transcription import (
    MAX_BYTES,
    Transcriber,
    TranscriptionRefused,
    TranscriptionUnavailable,
)

AUDIO = b"\x00\x01m4a"


def _openai(status: int = 200, body: dict | None = None, seen: list | None = None) -> httpx.MockTransport:
    def answer(request: httpx.Request) -> httpx.Response:
        if seen is not None:
            seen.append(request)
        return httpx.Response(status, json=body if body is not None else {"text": "pokaż US100", "languages": [{"code": "pl"}]})

    return httpx.MockTransport(answer)


async def test_the_recording_goes_with_agenticenglish_s_model_and_both_languages() -> None:
    seen: list[httpx.Request] = []
    transcriber = Transcriber(api_key="sk-secret", model="gpt-transcribe", transport=_openai(seen=seen))

    transcript = await transcriber.transcribe(AUDIO, filename="voice.m4a", content_type="audio/mp4")

    assert (transcript.text, transcript.language) == ("pokaż US100", "pl")
    [request] = seen
    body = request.read().decode("latin-1")
    assert str(request.url) == "https://api.openai.com/v1/audio/transcriptions"
    assert request.headers["authorization"] == "Bearer sk-secret"
    assert 'name="model"\r\n\r\ngpt-transcribe' in body
    assert body.count('name="languages[]"') == 2 and 'filename="voice.m4a"' in body


@pytest.mark.parametrize(
    ("status", "body", "refusal", "reason"),
    [
        (400, {"error": {"message": "bad audio"}}, TranscriptionRefused, "nie dało się odczytać nagrania"),
        (200, {"text": "  "}, TranscriptionRefused, "w nagraniu nie było słów"),
        (401, {"error": {"message": "Incorrect API key sk-secret"}}, TranscriptionUnavailable, "odrzuciło klucz"),
        (500, {}, TranscriptionUnavailable, "błędem 500"),
    ],
)
async def test_what_openai_answers_is_a_refusal_or_unavailability_and_never_the_key(status, body, refusal, reason) -> None:
    transcriber = Transcriber(api_key="sk-secret", model="gpt-transcribe", transport=_openai(status, body))

    with pytest.raises(refusal) as raised:
        await transcriber.transcribe(AUDIO, filename="voice.m4a", content_type="audio/mp4")

    assert reason in str(raised.value) and "sk-secret" not in str(raised.value)


async def test_no_answer_from_openai_is_unavailable() -> None:
    def hang(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("slow", request=request)

    transcriber = Transcriber(api_key="k", model="gpt-transcribe", transport=httpx.MockTransport(hang))

    with pytest.raises(TranscriptionUnavailable):
        await transcriber.transcribe(AUDIO, filename="voice.m4a", content_type="audio/mp4")


@pytest.fixture
def client() -> tuple[TestClient, list[httpx.Request]]:
    seen: list[httpx.Request] = []
    app = FastAPI()
    agent.surface.include(app)
    app.state.agent = SimpleNamespace(
        settings=SimpleNamespace(require_authenticated_principal=False),
        transcriber=Transcriber(api_key="k", model="gpt-transcribe", transport=_openai(seen=seen)),
    )
    return TestClient(app), seen


def test_the_route_answers_the_text_and_keeps_nothing(client) -> None:
    http, seen = client

    response = http.post("/transcriptions", files={"file": ("voice.webm", AUDIO, "audio/webm")})

    assert response.status_code == 200, response.text
    assert response.json() == {"text": "pokaż US100", "language": "pl"}
    assert len(seen) == 1


@pytest.mark.parametrize(("audio", "status"), [(b"0" * (MAX_BYTES + 1), 413), (b"", 422)])
def test_a_recording_past_the_ceiling_or_empty_never_reaches_openai(client, audio: bytes, status: int) -> None:
    http, seen = client

    response = http.post("/transcriptions", files={"file": ("voice.webm", audio, "audio/webm")})

    assert response.status_code == status and seen == []
