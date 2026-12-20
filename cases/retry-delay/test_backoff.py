from backoff import retry_delay


def test_default_schedule():
    assert [retry_delay(i) for i in range(1, 6)] == [2, 4, 8, 16, 32]


def test_custom_maximum():
    assert [retry_delay(i, base=3, cap=10) for i in range(1, 6)] == [3, 6, 10, 10, 10]
    assert retry_delay(1, base=20, cap=10) == 10
