from labels import index


def test_translation():
    names = ["Stra\u00dfe", "STRASSE", "Caf\u00e9", "Cafe\u0301"]
    assert len(index(names)) == 2
    assert index(["\u00df\u0301", "s\u015b"]) == ["\u00df\u0301"]


def test_custom_labels():
    assert index(["\u2460", "1"]) == ["\u2460", "1"]


def test_team_labels():
    assert index([" UI ", "api", "ui"]) == [" UI ", "api"]
