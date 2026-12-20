from offsets import minutes


def test_morning_schedule():
    assert minutes("00:40") == 40
    assert minutes("+05:30") == 330


def test_evening_schedule():
    assert minutes("-03:30") == -210
    assert minutes("-00:45") == -45


def test_midday_schedule():
    assert minutes("-02:00") == -120
    assert minutes("+00:00") == 0
