from dashboard import runs_url


def test_repeated_filter_names():
    filters = [("os", "linux"), ("arch", "arm64"), ("os", "windows")]
    assert runs_url(filters) == "/runs?os=linux&arch=arm64&os=windows"


def test_multiselect_and_empty_selection():
    filters = [("state", ["new", "in progress"]), ("os", [])]
    assert runs_url(filters) == "/runs?state=new&state=in+progress"


def test_special_characters():
    assert runs_url([("ref", "fix/a+b&c")]) == "/runs?ref=fix%2Fa%2Bb%26c"
