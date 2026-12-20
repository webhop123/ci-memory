from preview import split


def test_empty_sample():
    head, rest = split([5, 6], 0)
    assert head == []
    assert next(rest) == 5


def test_active_feed():
    rows = iter([1, 2, 3, 4])
    head, rest = split(rows, 2)
    assert head == [1, 2]
    assert next(rows) == 3
    assert list(rest) == [4]


def test_archived_feed():
    head, rest = split([2, 3], 4)
    assert head == [2, 3]
    assert list(rest) == []
