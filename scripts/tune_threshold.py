import yaml

from voice.catalog import Catalog, best_threshold
from voice.config import DATA, THRESHOLD_FILE


def main() -> None:
    intents = yaml.safe_load((DATA / "intents.yaml").read_text(encoding="utf-8"))
    matches = Catalog().scores([intent["text"] for intent in intents])

    for intent, found in zip(intents, matches, strict=True):
        expected = intent["expected"] or "null"
        print(f"{found.score:.3f}  {found.item['id']:<18} {expected:<18} {intent['text']}")

    pairs = [(intent["expected"], found) for intent, found in zip(intents, matches, strict=True)]
    threshold, share = best_threshold(pairs)
    print(f"Порог: {threshold}, верных ответов: {share:.0%}")
    THRESHOLD_FILE.write_text(f"{threshold}\n")


if __name__ == "__main__":
    main()
