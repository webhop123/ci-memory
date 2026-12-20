from releases import release_day


def test_east_of_utc_at_new_year():
    assert release_day("2026-01-01T01:10:00+05:30") == "2025-12-31"


def test_west_of_utc_at_month_end():
    assert release_day("2024-02-29T21:00:00-03:00") == "2024-03-01"


def test_midday_and_utc():
    assert release_day("2026-04-10T12:00:00+01:00") == "2026-04-10"
    assert release_day("2026-04-10T00:00:00+00:00") == "2026-04-10"
