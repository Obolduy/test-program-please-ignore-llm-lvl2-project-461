import asyncio
import re
import time
import uuid
from collections.abc import Coroutine, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

import httpx

from voice import config, llm
from voice.actions import detect
from voice.asr import make_recognizer
from voice.catalog import Catalog
from voice.clinic import Clinic
from voice.normalize import MONTHS, normalize
from voice.slots import Slots, merge, parse
from voice.tts import load_voice, synthesize

AUDIO_DIR = config.RUNTIME / "audio"
CHECKING = "Сейчас проверю расписание."
CONFIRMING = "Хорошо, оформляю."
ASK_COMPLAINT = "Что вас беспокоит? Я подберу врача и время."
ASK_DAY = "На какой день вас записать?"
ASK_DAY_AGAIN = "Не разобрал дату. Назовите число и месяц."
OFFERS = {
    "book": "Записать вас? Скажите „да, записывайте“ или „нет“.",
    "reschedule": "Перенести запись? Скажите „да, записывайте“ или „нет“.",
    "cancel": "Отменить запись? Скажите „да, отменяйте“ или „нет“.",
}
SEARCH_DAYS = 7
YES = re.compile(r"\W*да\b", re.IGNORECASE)
NO = re.compile(r"\W*нет\b", re.IGNORECASE)


@dataclass
class Draft:
    action: str
    slots: Slots


@dataclass
class Pending:
    action: str
    doctor_id: str
    start: datetime
    appointment_id: str | None = None
    key: str = field(default_factory=lambda: uuid.uuid4().hex)


@dataclass
class Session:
    id: str
    pending: Pending | None = None
    draft: Draft | None = None
    messages: list[dict] = field(default_factory=list)


@dataclass
class Reply:
    source: str
    text: str
    tts_text: str = ""
    audio_url: str = ""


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


def format_day(day: date) -> str:
    return f"{day.day} {MONTHS[day.month - 1]}"


def choose_slot(free: list[str], slots: Slots) -> datetime:
    starts = [datetime.fromisoformat(start) for start in free]
    if slots.at is None:
        return starts[0]
    wanted = datetime.combine(starts[0], slots.at)
    return min(starts, key=lambda start: abs(start - wanted))


class Assistant:
    def __init__(self) -> None:
        self.clinic = Clinic()
        self.sessions: dict[str, Session] = {}
        self.turns: dict[str, dict] = {}
        self.tasks: set[asyncio.Task] = set()

    async def start(self) -> None:
        info = await self.clinic.info()
        self.facts = f"{info['name']}. Сегодня {info['today']}. Часы работы: {info['hours']}."
        self.today = date.fromisoformat(info["today"])
        self.doctors = await self.clinic.doctors()
        self.recognizer = await asyncio.to_thread(make_recognizer)
        await asyncio.to_thread(load_voice)
        self.catalog = await asyncio.to_thread(Catalog)
        self.templates = await asyncio.to_thread(self.prepare_templates)
        self.checking = await asyncio.to_thread(self.prepare_reply, "action", CHECKING)
        self.confirming = await asyncio.to_thread(self.prepare_reply, "action", CONFIRMING)

    def prepare_reply(self, source: str, text: str) -> Reply:
        tts_text = normalize(text)
        return Reply(source, text, tts_text, save_audio(synthesize(tts_text)))

    def prepare_templates(self) -> dict[str, Reply]:
        return {
            item["id"]: self.prepare_reply("template", item["answer"])
            for item in self.catalog.items
        }

    async def handle_turn(self, session_id: str, wav: bytes) -> dict:
        session = self.sessions.setdefault(session_id, Session(session_id))
        log = new_log(session_id)
        with measure(log, "total"):
            with measure(log, "asr"):
                log["transcript"] = await asyncio.to_thread(self.recognizer.transcribe, wav)
            reply = await self.choose_reply(session, log)
            if not reply.audio_url:
                await self.voice_reply(reply, log)
            log["source"] = reply.source
            log["text"] = reply.text
            log["tts_text"] = reply.tts_text
            log["audio_url"] = reply.audio_url
        self.add_message(session, "reply", log["text"], log["audio_url"])
        self.turns[log["turn_id"]] = log
        return log

    async def choose_reply(self, session: Session, log: dict) -> Reply:
        for check in (self.confirm, self.start_action, self.find_template, self.generate):
            reply = await check(session, log)
            if reply:
                return reply

    async def confirm(self, session: Session, log: dict) -> Reply | None:
        text = log["transcript"]
        is_yes, is_no = YES.match(text), NO.match(text)
        if session.pending is None:
            if session.draft is None and (is_yes or is_no):
                return Reply("clarify", "Сейчас нечего подтверждать.")
            return None
        if is_yes:
            self.run_in_background(session, self.execute(session, session.pending))
            return self.confirming
        if is_no:
            session.pending = None
            return Reply("action", "Хорошо, ничего не меняю.")
        if len(text.split()) <= 2:
            return Reply("clarify", "Не расслышал. " + OFFERS[session.pending.action])
        return None

    async def execute(self, session: Session, pending: Pending) -> None:
        visit = self.describe_visit(pending.doctor_id, pending.start)
        start = pending.start.isoformat()
        try:
            if pending.action == "cancel":
                await self.clinic.cancel(pending.appointment_id)
                text = f"Запись отменена: {visit}."
            elif pending.action == "reschedule":
                await self.clinic.reschedule(pending.appointment_id, start)
                text = f"Запись перенесена: {visit}."
            else:
                await self.clinic.book(session.id, pending.doctor_id, start, pending.key)
                text = f"Вы записаны: {visit}."
        except httpx.HTTPStatusError as error:
            if error.response.status_code != httpx.codes.CONFLICT:
                raise
            session.draft = Draft(pending.action, Slots(pending.doctor_id))
            text = "Это время уже занято. Назовите другой день и время."
        finally:
            if session.pending is pending:
                session.pending = None
        await self.notify(session, text)

    def describe_visit(self, doctor_id: str, start: datetime) -> str:
        doctor = self.find_doctor(doctor_id)
        return f"{doctor['name']}, {format_day(start)} в {start:%H:%M}"

    async def start_action(self, session: Session, log: dict) -> Reply | None:
        action = detect(log["transcript"])
        if action is None and session.draft is None:
            return None
        session.pending = None
        if action == "cancel":
            session.draft = None
            self.run_in_background(session, self.offer_cancel(session))
            return self.checking
        return self.collect_details(session, action, log["transcript"])

    def collect_details(self, session: Session, action: str | None, text: str) -> Reply:
        old = session.draft
        action = action or old.action
        if old and old.action != action:
            old = None
        slots = merge(old.slots if old else Slots(), parse(text, self.doctors, self.today))
        session.draft = Draft(action, slots)

        advice = ""
        if action == "book":
            if slots.doctor_id is None:
                return Reply("clarify", self.list_doctors() if old else ASK_COMPLAINT)
            if slots.by_complaint:
                advice = f"С этим поможет {self.find_doctor(slots.doctor_id)['specialty']}. "

        is_urgent = action == "book" and slots.pain
        if slots.day_unclear or (slots.day is None and not is_urgent):
            asked_before = old is not None and (action == "reschedule" or old.slots.doctor_id)
            question = ASK_DAY_AGAIN if slots.day_unclear or asked_before else ASK_DAY
            return Reply("clarify", advice + question)

        session.draft = None
        self.run_in_background(session, self.offer_visit(session, action, slots))
        return Reply("action", advice + CHECKING) if advice else self.checking

    def find_doctor(self, doctor_id: str) -> dict:
        return next(doctor for doctor in self.doctors if doctor["id"] == doctor_id)

    def list_doctors(self) -> str:
        names = ", ".join(f"{doctor['specialty']} {doctor['surname']}" for doctor in self.doctors)
        return f"К какому врачу вас записать? У нас принимают {names}."

    def run_in_background(self, session: Session, work: Coroutine) -> None:
        task = asyncio.create_task(self.report_failure(session, work))
        self.tasks.add(task)
        task.add_done_callback(self.tasks.discard)

    async def report_failure(self, session: Session, work: Coroutine) -> None:
        try:
            await work
        except httpx.HTTPError:
            await self.notify(session, "Расписание сейчас недоступно. Попробуйте позже.")

    async def find_free(self, slots: Slots) -> list[str]:
        days = [slots.day]
        if slots.day is None:
            days = [self.today + timedelta(days=number) for number in range(SEARCH_DAYS)]
        for day in days:
            free = await self.clinic.free_slots(slots.doctor_id, day.isoformat())
            if free:
                return free
        return []

    async def find_appointment(self, session: Session) -> dict | None:
        appointments = await self.clinic.appointments(session.id)
        if not appointments:
            await self.notify(session, "У вас пока нет записи.")
            return None
        return appointments[-1]

    async def offer_cancel(self, session: Session) -> None:
        appointment = await self.find_appointment(session)
        if appointment:
            start = datetime.fromisoformat(appointment["start"])
            pending = Pending("cancel", appointment["doctor_id"], start, appointment["id"])
            await self.offer(session, pending)

    async def offer_visit(self, session: Session, action: str, slots: Slots) -> None:
        appointment_id = None
        if action == "reschedule":
            appointment = await self.find_appointment(session)
            if appointment is None:
                return
            appointment_id = appointment["id"]
            slots = slots._replace(doctor_id=appointment["doctor_id"])

        free = await self.find_free(slots)
        if not free:
            day = f"на {format_day(slots.day)}" if slots.day else "на ближайшую неделю"
            session.draft = Draft(action, Slots(slots.doctor_id, at=slots.at))
            await self.notify(session, f"Свободного времени {day} нет. Назовите другой день.")
            return
        start = choose_slot(free, slots)
        await self.offer(session, Pending(action, slots.doctor_id, start, appointment_id))

    async def offer(self, session: Session, pending: Pending) -> None:
        session.pending = pending
        visit = self.describe_visit(pending.doctor_id, pending.start)
        await self.notify(session, f"{visit}. {OFFERS[pending.action]}")

    async def notify(self, session: Session, text: str) -> None:
        wav = await asyncio.to_thread(synthesize, normalize(text))
        self.add_message(session, "background", text, save_audio(wav))

    async def find_template(self, session: Session, log: dict) -> Reply | None:
        with measure(log, "route"):
            found = await asyncio.to_thread(self.catalog.match, log["transcript"])
        log["score"] = round(found.score, 3)
        return self.templates[found.item["id"]] if found.item else None

    async def generate(self, session: Session, log: dict) -> Reply:
        with measure(log, "llm"):
            text, tokens = await asyncio.to_thread(llm.answer, log["transcript"], self.facts)
        log["llm_calls"] += 1
        log["llm_tokens"] += tokens
        return Reply("generated", text)

    async def voice_reply(self, reply: Reply, log: dict) -> None:
        reply.tts_text = normalize(reply.text)
        with measure(log, "tts"):
            wav = await asyncio.to_thread(synthesize, reply.tts_text)
        log["tts_calls"] += 1
        reply.audio_url = save_audio(wav)

    def add_message(self, session: Session, kind: str, text: str, audio_url: str) -> None:
        session.messages.append(
            {"kind": kind, "text": text, "audio_url": audio_url, "at": time.time()}
        )
