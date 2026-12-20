from deliveries import audit


def test_parallel_jobs():
    assert audit([("a", 4), ("b", 4), ("a", 7)], 3) == [4, 4, 7]


def test_replayed_job():
    events = [("a", 0), ("a", 2), ("a", 3)]
    assert audit(events, 3) == [0, 3]


def test_delayed_job():
    assert audit([("b", 8), ("b", 2), ("b", 9)], 5) == [8]
