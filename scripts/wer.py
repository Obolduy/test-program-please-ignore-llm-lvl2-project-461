import csv
import re
import time

from voice.asr import make_recognizer
from voice.config import DATA, ROOT

ASR_DIR = DATA / "asr"
REPORT = ROOT / "docs" / "wer.tsv"


def split_words(text: str) -> list[str]:
    return re.sub(r"[^\w\s]", "", text.lower()).split()


def count_errors(expected: list[str], actual: list[str]) -> int:
    previous = list(range(len(actual) + 1))
    for i, expected_word in enumerate(expected, 1):
        current = [i]
        for j, actual_word in enumerate(actual, 1):
            replace = previous[j - 1] + (expected_word != actual_word)
            current.append(min(previous[j] + 1, current[j - 1] + 1, replace))
        previous = current
    return previous[-1]


def read_references() -> list[tuple[str, str]]:
    references = []
    for path in sorted(ASR_DIR.rglob("reference.tsv")):
        folder = path.parent.relative_to(ASR_DIR)
        with path.open(encoding="utf-8", newline="") as file:
            for name, text in csv.reader(file, delimiter="\t"):
                references.append(((folder / name).as_posix(), text))
    return sorted(references)


def main() -> None:
    recognizer = make_recognizer()
    rows = []
    total_errors = 0
    total_words = 0

    for name, expected in read_references():
        wav = (ASR_DIR / name).read_bytes()
        started = time.perf_counter()
        actual = recognizer.transcribe(wav)
        seconds = time.perf_counter() - started

        expected_words = split_words(expected)
        errors = count_errors(expected_words, split_words(actual))
        total_errors += errors
        total_words += len(expected_words)
        rows.append([name, expected, actual, errors, len(expected_words), f"{seconds:.2f}"])
        print(f"{name}: {actual} ({seconds:.2f} с)")

    print(f"WER: {total_errors / total_words:.1%} ({total_errors} из {total_words})")

    REPORT.parent.mkdir(exist_ok=True)
    with REPORT.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file, delimiter="\t", lineterminator="\n")
        writer.writerow(["файл", "эталон", "распознано", "ошибок", "слов", "секунд"])
        writer.writerows(rows)
        writer.writerow(["итого", "", "", total_errors, total_words])


if __name__ == "__main__":
    main()
