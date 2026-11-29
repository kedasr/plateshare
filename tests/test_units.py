import pytest

from app.units import format_quantity, parse_quantity


@pytest.mark.parametrize(
    "text, expected",
    [("2", 2.0), ("0.5", 0.5), ("1/2", 0.5), ("1 1/2", 1.5), (" 3 ", 3.0)],
)
def test_parse_quantity_accepts_numbers_and_fractions(text, expected):
    assert parse_quantity(text) == expected


@pytest.mark.parametrize("text", ["", "   ", "abc", "0", "-1", "1/0", "1/2/3", "99999"])
def test_parse_quantity_rejects_bad_input(text):
    assert parse_quantity(text) is None


def test_parse_quantity_handles_none():
    assert parse_quantity(None) is None


@pytest.mark.parametrize(
    "value, expected",
    [(2.0, "2"), (0.5, "0.5"), (1.5, "1.5"), (0.333, "0.33"), (None, "")],
)
def test_format_quantity(value, expected):
    assert format_quantity(value) == expected
