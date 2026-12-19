from datetime import date, time

import pytest

from stand.server import DOCTORS
from voice.slots import Slots, parse

TODAY = date(2026, 12, 1)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            "Запишите меня к доктору Смирновой на 5 декабря в 14:30.",
            Slots("smirnova", date(2026, 12, 5), time(14, 30)),
        ),
        (
            "Хочу записаться к хирургу Иванову на 7 декабря в 10 утра.",
            Slots("ivanov", date(2026, 12, 7), time(10)),
        ),
        ("Хочу записаться на приём.", Slots(None, None, None)),
    ],
)
def test_parse(text, expected):
    assert parse(text, DOCTORS, TODAY) == expected


@pytest.mark.parametrize(
    ("text", "doctor_id"),
    [
        ("к Смирновой", "smirnova"),
        ("Доктор Смирнова принимает?", "smirnova"),
        ("с Ивановым", "ivanov"),
        ("к Кузнецову", "kuznetsov"),
        ("к доктору Орловой", "orlova"),
        ("к ортодонту", "kuznetsov"),
        ("к гигиенисту", "orlova"),
        ("к терапевту", "smirnova"),
        ("к хирургу", "ivanov"),
    ],
)
def test_doctor(text, doctor_id):
    assert parse(text, DOCTORS, TODAY).doctor_id == doctor_id


@pytest.mark.parametrize(
    ("text", "day"),
    [
        ("сегодня", date(2026, 12, 1)),
        ("на завтра", date(2026, 12, 2)),
        ("послезавтра", date(2026, 12, 3)),
        ("в среду", date(2026, 12, 2)),
        ("на пятницу", date(2026, 12, 4)),
        ("в понедельник", date(2026, 12, 7)),
        ("во вторник", date(2026, 12, 8)),
        ("на 23 января", date(2027, 1, 23)),
        ("на 1 декабря", date(2026, 12, 1)),
        ("на 32 декабря", None),
        ("с понедельника на среду", date(2026, 12, 2)),
        ("с 5 декабря на 10 декабря", date(2026, 12, 10)),
        ("10 декабря, в четверг", date(2026, 12, 10)),
    ],
)
def test_day(text, day):
    assert parse(text, DOCTORS, TODAY).day == day


@pytest.mark.parametrize(
    ("text", "at"),
    [
        ("в 14:30", time(14, 30)),
        ("в 10 утра", time(10)),
        ("после 6 вечера", time(18)),
        ("в 2 часа дня", time(14)),
        ("в 3", time(15)),
        ("в 12 часов", time(12)),
        ("на 5 декабря", None),
        ("в 25:70", None),
    ],
)
def test_time(text, at):
    assert parse(text, DOCTORS, TODAY).at == at
