from voice.catalog import Match, best_threshold


def test_best_threshold_is_middle_of_interval():
    pairs = [
        ("hours", Match({"id": "hours"}, 0.9)),
        ("address", Match({"id": "address"}, 0.8)),
        (None, Match({"id": "hours"}, 0.6)),
    ]

    threshold, share = best_threshold(pairs)

    assert share == 1
    assert 0.69 <= threshold <= 0.71


def test_best_threshold_counts_wrong_item_as_error():
    pairs = [
        ("hours", Match({"id": "address"}, 0.9)),
        ("address", Match({"id": "address"}, 0.8)),
        (None, Match({"id": "hours"}, 0.6)),
        (None, Match({"id": "hours"}, 0.5)),
    ]

    _, share = best_threshold(pairs)

    assert share == 0.75
