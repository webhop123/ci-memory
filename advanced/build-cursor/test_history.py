from history import page


def test_recent_builds():
    rows = [(7, 3), (5, 2), (6, 1)]
    assert page(rows, (5, 2), 1) == [(6, 1)]


def test_archive():
    assert page([(1, 8), (3, 4)], (3, 4), 2) == []


def test_matrix_builds():
    rows = [(5, 3), (6, 2), (5, 1)]
    assert page(rows, (5, 2), 2) == [(5, 3), (6, 2)]
