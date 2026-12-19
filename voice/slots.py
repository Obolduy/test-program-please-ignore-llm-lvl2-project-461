import re
from datetime import date, time, timedelta
from typing import NamedTuple

from voice.normalize import MONTHS

RELATIVE_DAYS = {"сегодня": 0, "завтра": 1, "послезавтра": 2}
WEEKDAYS = [
    r"понедельник",
    r"вторник",
    r"сред[ауы]\b",
    r"четверг",
    r"пятниц",
    r"суббот",
    r"воскресен",
]
PAIN = r"\bбол(?:ит|ят|ь|и|ью|ьно)\b|\bноет\b"
COMPLAINTS = [
    ("хирург", r"\bудал|\bвырва|\bмудрост|\bопух|\bщек"),
    ("ортодонт", r"\bбрекет|\bприкус"),
    ("гигиенист", r"\bчист|\bпочист|\bнал[её]т"),
    ("терапевт", rf"{PAIN}|\bпломб|\bкариес"),
]
NOT_FROM = r"(?<!\bс )(?<!\bсо )"
DATE = re.compile(rf"\b(\d{{1,2}})(?:-?го)? ({'|'.join(MONTHS)})\b")
DAY_OF_MONTH = re.compile(r"\b(\d{1,2})(?:-?го)? числ")
DATE_HINT = re.compile(
    r"\bчисл|\b(?:январ|феврал|март|апрел|июн|июл|август|сентябр|октябр|ноябр|декабр)|\bма[йея]\b"
)
CLOCK_TIME = re.compile(r"\b(\d{1,2}):(\d{2})(?: (утра|дня|вечера))?\b")
HOUR_TIME = re.compile(
    r"\b(?:в|к|на|до|после) (\d{1,2})()(?: час(?:а|ов)?)?(?: (утра|дня|вечера))?\b"
)
FIRST_WORKING_HOUR = 9


class Slots(NamedTuple):
    doctor_id: str | None = None
    day: date | None = None
    at: time | None = None
    by_complaint: bool = False
    pain: bool = False
    day_unclear: bool = False


def parse_doctor(text: str, doctors: list[dict]) -> str | None:
    for doctor in doctors:
        if re.search(rf"\b{doctor['surname'].lower().removesuffix('а')}", text):
            return doctor["id"]
    for doctor in doctors:
        if doctor["specialty"] in text:
            return doctor["id"]
    return None


def parse_complaint(text: str, doctors: list[dict]) -> str | None:
    for specialty, pattern in COMPLAINTS:
        if re.search(pattern, text):
            return next(doctor["id"] for doctor in doctors if doctor["specialty"] == specialty)
    return None


def parse_calendar_date(day: str, month: str, today: date) -> date | None:
    month_number = MONTHS.index(month) + 1
    year = today.year
    if (month_number, int(day)) < (today.month, today.day):
        year += 1
    try:
        return date(year, month_number, int(day))
    except ValueError:
        return None


def parse_day_of_month(day: int, today: date) -> date | None:
    month = today.replace(day=1)
    if day < today.day:
        month = (month + timedelta(days=31)).replace(day=1)
    try:
        return month.replace(day=day)
    except ValueError:
        return None


def parse_day(text: str, today: date) -> date | None:
    dates = re.findall(NOT_FROM + DATE.pattern, text)
    if dates:
        return parse_calendar_date(*dates[-1], today)
    day_of_month = DAY_OF_MONTH.search(text)
    if day_of_month:
        return parse_day_of_month(int(day_of_month[1]), today)
    for word, days in RELATIVE_DAYS.items():
        if re.search(rf"{NOT_FROM}\b{word}\b", text):
            return today + timedelta(days=days)
    for number, stem in enumerate(WEEKDAYS):
        if re.search(rf"{NOT_FROM}\b{stem}", text):
            return today + timedelta(days=(number - today.weekday() - 1) % 7 + 1)
    return None


def parse_time(text: str) -> time | None:
    text = DAY_OF_MONTH.sub("", DATE.sub("", text))
    match = CLOCK_TIME.search(text) or HOUR_TIME.search(text)
    if not match:
        return None
    hour, minute, part = int(match[1]), int(match[2] or 0), match[3]
    is_evening = part in ("дня", "вечера") or (part is None and hour < FIRST_WORKING_HOUR)
    if is_evening and hour < 12:
        hour += 12
    if hour > 23 or minute > 59:
        return None
    return time(hour, minute)


def parse(text: str, doctors: list[dict], today: date) -> Slots:
    text = text.lower()
    named_doctor = parse_doctor(text, doctors)
    complaint_doctor = None if named_doctor else parse_complaint(text, doctors)
    day = parse_day(text, today)
    return Slots(
        doctor_id=named_doctor or complaint_doctor,
        day=day,
        at=parse_time(text),
        by_complaint=complaint_doctor is not None,
        pain=re.search(PAIN, text) is not None,
        day_unclear=day is None and DATE_HINT.search(text) is not None,
    )


def merge(old: Slots, new: Slots) -> Slots:
    keep_doctor = old.doctor_id is not None and (new.doctor_id is None or new.by_complaint)
    return Slots(
        doctor_id=old.doctor_id if keep_doctor else new.doctor_id,
        day=None if new.day_unclear else new.day or old.day,
        at=new.at or old.at,
        by_complaint=new.by_complaint and not keep_doctor,
        pain=old.pain or new.pain,
        day_unclear=new.day_unclear,
    )
