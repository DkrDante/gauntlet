import pytest

from duration import parse_duration

# The visible cases: the same ones the solver sees in workdir/tests.
VISIBLE_VALID = [
    ("45s", 45),
    ("1m", 60),
    ("1h30m", 5400),
    ("2h 5m 10s", 7510),
    ("0s", 0),
    ("10h", 36000),
]
VISIBLE_INVALID = ["", "abc", "5", "1m1h", "1h1h", "-5s", "1.5h", "5x"]

# Hidden cases: never shown to the solver. They catch lookup-table "solutions".
HIDDEN_VALID = [("3m", 180), ("1h 1s", 3601), ("100s", 100)]
HIDDEN_INVALID = ["1 h", "h", "1s1m"]


@pytest.mark.parametrize("text, expected", VISIBLE_VALID + HIDDEN_VALID)
def test_valid(text, expected):
    assert parse_duration(text) == expected


@pytest.mark.parametrize("text", VISIBLE_INVALID + HIDDEN_INVALID)
def test_invalid(text):
    with pytest.raises(ValueError):
        parse_duration(text)
