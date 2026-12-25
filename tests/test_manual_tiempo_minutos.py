"""Sim6 B3: a bare integer in Tiempo of the general manual form means minutes."""
import pytest

from web import manual


def test_bare_integer_is_minutes_and_the_other_forms_stay():
    assert manual._tiempo("29") == 29 * 60
    assert manual._tiempo(" 5 ") == 300
    assert manual._tiempo("29:00") == 29 * 60
    assert manual._tiempo("1:02:03") == 3723
    assert manual._tiempo("") is None


@pytest.mark.parametrize("malo", ["abc", "29.5", "-3", "1:75", "1234"])
def test_still_rejects_nonsense(malo):
    with pytest.raises(ValueError):
        manual._tiempo(malo)
