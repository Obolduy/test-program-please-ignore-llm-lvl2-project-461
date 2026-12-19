import pytest

from voice.actions import detect


@pytest.mark.parametrize(
    ("text", "action"),
    [
        ("Запишите меня к доктору Смирновой на 5 декабря в 14:30.", "book"),
        ("Хочу записаться на приём.", "book"),
        ("Хочу отменить запись на завтра.", "cancel"),
        ("Отмените мою запись.", "cancel"),
        ("Перенесите мою запись на 10 декабря.", "reschedule"),
        ("Можно перенести мой приём к Иванову?", "reschedule"),
        ("Сколько стоит чистка зубов?", None),
        ("Во сколько вы открываетесь в субботу?", None),
    ],
)
def test_detect(text, action):
    assert detect(text) == action
