import asyncio
import time
import uuid
from collections import defaultdict
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field

from voice import config, llm
from voice.asr import make_recognizer
from voice.clinic import Clinic
from voice.normalize import normalize
from voice.tts import load_voice, synthesize

AUDIO_DIR = config.RUNTIME / "audio"


@dataclass
class Session:
    messages: list[dict] = field(default_factory=list)


@dataclass
class Reply:
    source: str
    text: str


def new_log(session_id: str) -> dict:
    return {
        "turn_id": uuid.uuid4().hex[:8],
        "session_id": session_id,
        "transcript": "",
        "source": "",
        "text": "",
        "tts_text": "",
        "audio_url": "",
        "llm_calls": 0,
        "llm_tokens": 0,
        "tts_calls": 0,
        "latency_ms": {"asr": 0, "llm": 0, "tts": 0, "total": 0},
    }


@contextmanager
def measure(log: dict, stage: str) -> Iterator[None]:
    started = time.perf_counter()
    yield
    log["latency_ms"][stage] = round((time.perf_counter() - started) * 1000)


def save_audio(wav: bytes) -> str:
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    name = f"{uuid.uuid4().hex[:8]}.wav"
    (AUDIO_DIR / name).write_bytes(wav)
    return f"/audio/{name}"


class Assistant:
    def __init__(self) -> None:
        self.clinic = Clinic()
        self.sessions: dict[str, Session] = defaultdict(Session)
        self.turns: dict[str, dict] = {}

    async def start(self) -> None:
        info = await self.clinic.info()
        self.facts = f"{info['name']}. Сегодня {info['today']}. Часы работы: {info['hours']}."
        self.recognizer = await asyncio.to_thread(make_recognizer)
        await asyncio.to_thread(load_voice)

    async def handle_turn(self, session_id: str, wav: bytes) -> dict:
        session = self.sessions[session_id]
        log = new_log(session_id)
        with measure(log, "total"):
            with measure(log, "asr"):
                log["transcript"] = await asyncio.to_thread(self.recognizer.transcribe, wav)
            reply = await self.choose_reply(session, log)
            log["source"] = reply.source
            log["text"] = reply.text
            await self.voice_reply(log)
        self.add_message(session, "reply", log["text"], log["audio_url"])
        self.turns[log["turn_id"]] = log
        return log

    async def choose_reply(self, session: Session, log: dict) -> Reply:
        return await self.generate(session, log)

    async def generate(self, session: Session, log: dict) -> Reply:
        with measure(log, "llm"):
            text, tokens = await asyncio.to_thread(llm.answer, log["transcript"], self.facts)
        log["llm_calls"] += 1
        log["llm_tokens"] += tokens
        return Reply("generated", text)

    async def voice_reply(self, log: dict) -> None:
        log["tts_text"] = normalize(log["text"])
        with measure(log, "tts"):
            wav = await asyncio.to_thread(synthesize, log["tts_text"])
        log["tts_calls"] += 1
        log["audio_url"] = save_audio(wav)

    def add_message(self, session: Session, kind: str, text: str, audio_url: str) -> None:
        session.messages.append(
            {"kind": kind, "text": text, "audio_url": audio_url, "at": time.time()}
        )
