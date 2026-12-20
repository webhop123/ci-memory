from matrix import supported_versions


def test_double_digit_minor_keeps_input_order():
    versions = ["3.11", "3.8", "3.10", "3.9"]
    assert supported_versions(versions, "3.9") == ["3.11", "3.10", "3.9"]


def test_major_takes_precedence():
    assert supported_versions(["2.13", "4.0", "3.10"], "3.10") == ["4.0", "3.10"]


def test_no_supported_versions():
    assert supported_versions(["3.8", "3.9"], "3.10") == []
