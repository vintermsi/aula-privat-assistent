import datetime

import pytest

from aula_privat.dates import DateError, describe_day, parse_day, parse_week

THURSDAY = datetime.date(2026, 12, 17)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (None, THURSDAY),
        ("i dag", THURSDAY),
        ("I morgen", datetime.date(2026, 12, 18)),
        ("overmorgen", datetime.date(2026, 12, 19)),
        ("fredag", datetime.date(2026, 12, 18)),
        ("torsdag", THURSDAY),
        ("mandag", datetime.date(2026, 12, 21)),
        ("lørdag", datetime.date(2026, 12, 19)),
        ("på søndag", datetime.date(2026, 12, 20)),
        ("2027-01-04", datetime.date(2027, 1, 4)),
        ("4-1-2027", datetime.date(2027, 1, 4)),
        ("24/12", datetime.date(2026, 12, 24)),
        ("24.12.26", datetime.date(2026, 12, 24)),
    ],
)
def test_parse_day(text, expected):
    assert parse_day(text, base=THURSDAY) == expected


@pytest.mark.parametrize("text", ["32-12-2026", "i forgårs", "snart"])
def test_parse_day_rejects_nonsense(text):
    with pytest.raises(DateError):
        parse_day(text, base=THURSDAY)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (None, "2026-W51"),
        ("denne uge", "2026-W51"),
        ("næste uge", "2026-W52"),
        ("Næste", "2026-W52"),
        ("forrige uge", "2026-W50"),
        ("uge 52", "2026-W52"),
        ("uge 2", "2027-W2"),
        ("2027-W3", "2027-W3"),
        ("2027-01-04", "2027-W1"),
    ],
)
def test_parse_week(text, expected):
    assert parse_week(text, base=THURSDAY) == expected


def test_parse_week_rejects_week_60():
    with pytest.raises(DateError):
        parse_week("uge 60", base=THURSDAY)


def test_describe_day():
    assert describe_day(datetime.date(2026, 12, 18), base=THURSDAY) == "i morgen, fredag 18/12 2026"
