import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from check_build_number import verdict


def test_next_number_is_accepted():
    ok, message = verdict("10", [str(n) for n in range(1, 10)])
    assert ok and "highest existing build is 9" in message


def test_used_or_lower_number_is_refused():
    assert not verdict("9", [str(n) for n in range(1, 10)])[0]
    assert not verdict("6", ["1", "6", "9"])[0]
    assert not verdict("8", ["9"])[0]


def test_numeric_not_text_ordering():
    assert verdict("10", ["9", "2"])[0]
    assert not verdict("10", ["11"])[0]
