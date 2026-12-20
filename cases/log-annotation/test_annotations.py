from annotations import warning


def test_literal_escape_sequences():
    assert warning("95% of %0A") == "::warning::95%25 of %250A"


def test_multiline_warning():
    assert warning("a\r\nb\nc\rd") == "::warning::a%0D%0Ab%0Ac%0Dd"


def test_plain_message():
    assert warning("lint: foo, bar") == "::warning::lint: foo, bar"
