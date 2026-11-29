import pytest

from duration import parse_duration


@pytest.mark.parametrize(
    "text, expected",
    [
        ("45s", 45),
        ("1m", 60),
        ("1h30m", 5400),
        ("2h 5m 10s", 7510),
        ("0s", 0),
        ("10h", 36000),
    ],
)
def test_valid(text, expected):
    assert parse_duration(text) == expected


@pytest.mark.parametrize("text", ["", "abc", "5", "1m1h", "1h1h", "-5s", "1.5h", "5x"])
def test_invalid(text):
    with pytest.raises(ValueError):
        parse_duration(text)
