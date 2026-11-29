"""Explicit India-midnight and inclusive date-range boundaries, not host-date guesses."""

from datetime import UTC, date, datetime, timedelta

import pytest

from app.services import marketplace


@pytest.mark.parametrize(
    ("instant", "expected_date"),
    [
        (datetime(2026, 11, 28, 18, 29, 59, tzinfo=UTC), date(2026, 11, 28)),
        (datetime(2026, 11, 28, 18, 30, tzinfo=UTC), date(2026, 11, 29)),
        (datetime(2026, 12, 31, 18, 30, tzinfo=UTC), date(2027, 1, 1)),
        (datetime(2028, 2, 28, 18, 30, tzinfo=UTC), date(2028, 2, 29)),
    ],
)
def test_default_dashboard_day_is_india_day_not_utc_or_host_day(
    monkeypatch, instant, expected_date
):
    class FrozenDateTime(datetime):
        @classmethod
        def now(cls, tz=None):
            assert tz is not None
            return instant.astimezone(tz)

    monkeypatch.setattr(marketplace, "datetime", FrozenDateTime)
    start, end = marketplace.bounds(None, None)
    assert end == datetime.combine(
        expected_date + timedelta(days=1), datetime.min.time(), tzinfo=UTC
    ) - timedelta(hours=5, minutes=30)
    assert end - start == timedelta(days=30)
    assert start.tzinfo == UTC and end.tzinfo == UTC


def test_explicit_india_day_is_half_open_and_contains_utc_previous_evening():
    start, end = marketplace.bounds(date(2026, 11, 29), date(2026, 11, 29))
    assert start == datetime(2026, 11, 28, 18, 30, tzinfo=UTC)
    assert end == datetime(2026, 11, 29, 18, 30, tzinfo=UTC)

    def inside(point):
        return start <= point < end

    assert not inside(start - timedelta(microseconds=1))
    assert inside(start)
    assert inside(end - timedelta(microseconds=1))
    assert not inside(end)
