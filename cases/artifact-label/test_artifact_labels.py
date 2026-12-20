from artifact_labels import report_label


def test_windows_report():
    assert report_label(r"C:\runs\job.2\linux.py3.12.json") == "linux.py3.12"


def test_unix_report():
    assert report_label("build/reports/coverage.json") == "coverage"


def test_other_suffixes_are_preserved():
    assert report_label("artifacts/summary.json.bak") == "summary.json.bak"
    assert report_label("README") == "README"
