import pytest

from cache_flags import cache_enabled


def test_default():
    assert cache_enabled({}) is True


@pytest.mark.parametrize("value", ["ON", " True ", "1"])
def test_enabled(value):
    assert cache_enabled({"CI_CACHE": value}) is True


@pytest.mark.parametrize("value", ["off", "False", "0", "", "auto"])
def test_disabled(value):
    assert cache_enabled({"CI_CACHE": value}) is False
