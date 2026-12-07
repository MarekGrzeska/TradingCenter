"""`POST /transcriptions`: a voice message becomes text for the client to send (`agent-chat`, "Mowa operatora staje się
tekstem, a nagranie nie zostaje"). No conversation, no turn and no row: the recording is read, sent, and dropped."""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException, Request, UploadFile

from ..auth import current_principal
from ..contract import TranscriptionOut
from ..transcription import MAX_BYTES, TranscriptionRefused, TranscriptionUnavailable

log = logging.getLogger(__name__)

router = APIRouter()


@router.post("/transcriptions")
async def transcribe(file: UploadFile, request: Request, owner: str = Depends(current_principal)) -> TranscriptionOut:
    # One byte past the ceiling is enough to refuse, and it keeps a large upload from being read whole into memory.
    audio = await file.read(MAX_BYTES + 1)
    if len(audio) > MAX_BYTES:
        raise HTTPException(413, f"nagranie jest większe niż {MAX_BYTES // (1024 * 1024)} MB")
    if not audio:
        raise HTTPException(422, "nagranie jest puste")
    try:
        transcript = await request.app.state.agent.transcriber.transcribe(
            audio, filename=file.filename or "voice.m4a", content_type=file.content_type or "application/octet-stream"
        )
    except TranscriptionRefused as err:
        raise HTTPException(422, str(err)) from None
    except TranscriptionUnavailable as err:
        raise HTTPException(503, str(err)) from None
    log.info("transcribed %d bytes of %s into %d characters", len(audio), file.content_type, len(transcript.text))
    return TranscriptionOut(text=transcript.text, language=transcript.language)
