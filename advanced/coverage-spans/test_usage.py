from usage import busy


def test_full_build():
    assert busy([(4, 9), (1, 7), (2, 3)]) == 8


def test_split_build():
    assert busy([(8, 10), (1, 4), (4, 6)]) == 7


def test_parallel_build():
    assert busy([(1, 4), (3, 6), (5, 8)]) == 7
