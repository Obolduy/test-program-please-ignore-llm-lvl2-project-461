from typing import NamedTuple

import yaml

from voice import config
from voice.embeddings import embed


class Match(NamedTuple):
    item: dict | None
    score: float


class Catalog:
    def __init__(self) -> None:
        self.items = yaml.safe_load((config.DATA / "catalog.yaml").read_text(encoding="utf-8"))
        examples = [(item, text) for item in self.items for text in item["examples"]]
        self.example_items = [item for item, _ in examples]
        self.example_vectors = embed([text for _, text in examples])

    def scores(self, texts: list[str]) -> list[Match]:
        similarities = embed(texts) @ self.example_vectors.T
        return [Match(self.example_items[row.argmax()], float(row.max())) for row in similarities]

    def match(self, text: str) -> Match:
        nearest = self.scores([text])[0]
        if nearest.score < config.MATCH_THRESHOLD:
            return Match(None, nearest.score)
        return nearest


def is_correct(expected: str | None, found: Match, threshold: float) -> bool:
    found_id = found.item["id"] if found.score >= threshold else None
    return found_id == expected


def best_threshold(pairs: list[tuple[str | None, Match]]) -> tuple[float, float]:
    thresholds = [step / 1000 for step in range(300, 951, 5)]
    shares = [
        sum(is_correct(expected, found, threshold) for expected, found in pairs) / len(pairs)
        for threshold in thresholds
    ]
    best_share = max(shares)
    best = [
        threshold
        for threshold, share in zip(thresholds, shares, strict=True)
        if share == best_share
    ]
    return best[len(best) // 2], best_share
