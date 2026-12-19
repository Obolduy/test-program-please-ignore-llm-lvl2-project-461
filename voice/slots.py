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
NOT_FROM = r"(?<!\bс )(?<!\bсо )"
DATE = re.compile(rf"\b(\d{{1,2}})(?:-?го)? ({'|'.join(MONTHS)})\b")
CLOCK_TIME = re.compile(r"\b(\d{1,2}):(\d{2})(?: (утра|дня|вечера))?\b")
HOUR_TIME = re.compile(
    r"\b(?:в|к|на|до|после) (\d{1,2})()(?: час(?:а|ов)?)?(?: (утра|дня|вечера))?\b"
)
FIRST_WORKING_HOUR = 9


class Slots(NamedTuple):
    doctor_id: str | None
    day: date | None
    at: time | None


def parse_doctor(text: str, doctors: list[dict]) -> str | None:
    for doctor in doctors:
        if re.search(rf"\b{doctor['surname'].lower().removesuffix('а')}", text):
            return doctor["id"]
    for doctor in doctors:
        if doctor["specialty"] in text:
            return doctor["id"]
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


def parse_day(text: str, today: date) -> date | None:
    dates = re.findall(NOT_FROM + DATE.pattern, text)
    if dates:
        return parse_calendar_date(*dates[-1], today)
    for word, days in RELATIVE_DAYS.items():
        if re.search(rf"{NOT_FROM}\b{word}\b", text):
            return today + timedelta(days=days)
    for number, stem in enumerate(WEEKDAYS):
        if re.search(rf"{NOT_FROM}\b{stem}", text):
            return today + timedelta(days=(number - today.weekday() - 1) % 7 + 1)
    return None


def parse_time(text: str) -> time | None:
    text = DATE.sub("", text)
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
    return Slots(parse_doctor(text, doctors), parse_day(text, today), parse_time(text))
