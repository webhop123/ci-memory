from logstream import records


def test_build_output():
    assert list(records([b"x\r", b"\ny\r\r\n"])) == ["x", "y\r"]


def test_status_output():
    assert list(records([b" \n\n", b"z\r"])) == [" ", "", "z\r"]


def test_tool_output():
    assert list(records([b"\xc3", b"\xa9\n"])) == ["\xe9"]
