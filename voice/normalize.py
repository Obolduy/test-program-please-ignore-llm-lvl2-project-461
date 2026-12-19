import re

from num2words import num2words

MONTHS = [
    "января",
    "февраля",
    "марта",
    "апреля",
    "мая",
    "июня",
    "июля",
    "августа",
    "сентября",
    "октября",
    "ноября",
    "декабря",
]
GENITIVE_AFTER = r"(?P<before>\b(?:с|до|от|после|около)\s+)?"

THINK = re.compile(r"<think>.*?(?:</think>|\Z)", re.DOTALL)
LINK = re.compile(r"\[([^\]]+)\]\([^)]+\)")
LIST_MARKER = re.compile(r"^\s*(?:[-•]|\d+[.)])\s+", re.MULTILINE)
MARKUP = re.compile(r"[*_#`>]")
THOUSANDS = re.compile(r"\b\d{1,3}(?:[ \u00a0\u202f]\d{3})+\b")

TIME = re.compile(GENITIVE_AFTER + r"\b(?P<hours>[01]?\d|2[0-3]):(?P<minutes>[0-5]\d)\b", re.I)
NUMERIC_DATE = re.compile(
    r"\b(?P<day>0?[1-9]|[12]\d|3[01])\.(?P<month>0?[1-9]|1[0-2])\.(?P<year>\d{4})\b"
)
TEXT_DATE = re.compile(
    rf"\b(?P<day>\d{{1,2}}) (?P<month>{'|'.join(MONTHS)})\b(?: (?P<year>\d{{4}})\b(?: года)?)?",
    re.I,
)
NUMBER = r"(?P<number>\d+(?:[.,]\d+)?)"
MONEY = re.compile(GENITIVE_AFTER + NUMBER + r"\s*(?:₽|руб(?:лей|ля|ль)?\b)", re.I)
PERCENT = re.compile(GENITIVE_AFTER + NUMBER + r"\s*%", re.I)
PLAIN_NUMBER = re.compile(GENITIVE_AFTER + NUMBER + r"(?=(?P<after>\s+\w+)?)", re.I)


def number_words(number: str, genitive: bool = False, feminine: bool = False) -> str:
    if "," in number or "." in number:
        return num2words(number.replace(",", "."), lang="ru")
    return num2words(
        int(number),
        lang="ru",
        case="genitive" if genitive else "accusative",
        animate=False,
        gender="f" if feminine else "m",
    )


def ordinal_words(number: str) -> str:
    return num2words(int(number), lang="ru", to="ordinal", case="genitive")


def plural(number: str, one: str, few: str, many: str, genitive: bool = False) -> str:
    if "," in number or "." in number:
        return few
    last, last_two = int(number) % 10, int(number) % 100
    if last == 1 and last_two != 11:
        return few if genitive else one
    if last in (2, 3, 4) and last_two not in (12, 13, 14) and not genitive:
        return few
    return many


def time_words(match: re.Match) -> str:
    before, hours, minutes = match["before"] or "", match["hours"], match["minutes"]
    words = before + number_words(hours, bool(before))
    if minutes == "00":
        return f"{words} {plural(hours, 'час', 'часа', 'часов', bool(before))}"
    zero = "ноль " if minutes[0] == "0" else ""
    return f"{words} {zero}{number_words(minutes, bool(before))}"


def date_words(match: re.Match) -> str:
    month = match["month"]
    if month.isdigit():
        month = MONTHS[int(month) - 1]
    words = f"{ordinal_words(match['day'])} {month}"
    if match["year"]:
        words += f" {ordinal_words(match['year'])} года"
    return words


def unit_words(match: re.Match, one: str, few: str, many: str) -> str:
    before, number = match["before"] or "", match["number"]
    unit = plural(number, one, few, many, bool(before))
    return f"{before}{number_words(number, bool(before))} {unit}"


def plain_number_words(match: re.Match) -> str:
    before, number, after = match["before"] or "", match["number"], match["after"] or ""
    feminine_endings = ("у", "ю") if number.endswith("1") else ("ы", "и")
    feminine = after.strip() != "или" and after.endswith(feminine_endings)
    return before + number_words(number, bool(before), feminine)


def normalize(text: str) -> str:
    text = THINK.sub("", text)
    text = LINK.sub(r"\1", text)
    text = LIST_MARKER.sub("", text)
    text = MARKUP.sub("", text)
    text = THOUSANDS.sub(lambda match: re.sub(r"\s", "", match[0]), text)
    text = TIME.sub(time_words, text)
    text = NUMERIC_DATE.sub(date_words, text)
    text = TEXT_DATE.sub(date_words, text)
    text = MONEY.sub(lambda match: unit_words(match, "рубль", "рубля", "рублей"), text)
    text = PERCENT.sub(lambda match: unit_words(match, "процент", "процента", "процентов"), text)
    text = PLAIN_NUMBER.sub(plain_number_words, text)
    return " ".join(text.split())
