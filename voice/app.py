from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse

from voice.assistant import AUDIO_DIR, Assistant

assistant = Assistant()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    await assistant.start()
    yield


app = FastAPI(title="Голосовой ассистент стоматологии", lifespan=lifespan)


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}


@app.post("/turns")
async def create_turn(
    session_id: Annotated[str, Form()], audio: Annotated[UploadFile, File()]
) -> dict:
    log = await assistant.handle_turn(session_id, await audio.read())
    return {key: log[key] for key in ("turn_id", "session_id", "source", "text", "audio_url")}


@app.get("/turns/{turn_id}")
async def get_turn(turn_id: str) -> dict:
    if turn_id not in assistant.turns:
        raise HTTPException(404, "Нет такого хода")
    return assistant.turns[turn_id]


@app.get("/sessions/{session_id}/messages")
async def get_messages(session_id: str) -> list[dict]:
    if session_id not in assistant.sessions:
        return []
    return assistant.sessions[session_id].messages


@app.get("/audio/{name}")
async def get_audio(name: str) -> FileResponse:
    path = AUDIO_DIR / name
    if not path.is_file():
        raise HTTPException(404, "Нет такого файла")
    return FileResponse(path, media_type="audio/wav")
