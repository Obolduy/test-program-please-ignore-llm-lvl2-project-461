import re

KEYWORDS = [
    ("cancel", re.compile(r"\bотмен")),
    ("reschedule", re.compile(r"\bперенес(?:и|ти|ите)\b|\bперенос|\bперезапи[сш]")),
    ("book", re.compile(r"\bзапи[сш]")),
]


def detect(text: str) -> str | None:
    for action, pattern in KEYWORDS:
        if pattern.search(text.lower()):
            return action
    return None
