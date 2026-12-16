"""The CalDAV calendar against the compose Radicale (skipped when it is not running)."""

from datetime import date, datetime, timedelta

import httpx
import pytest

from receptionist import business as biz
from receptionist import config
from receptionist.calendar import CalDAVCalendar, SlotTaken, book, free_slots


def up() -> bool:
    try:
        return httpx.get(config.CALDAV_URL, timeout=2).status_code < 500
    except httpx.HTTPError:
        return False


pytestmark = pytest.mark.skipif(not up(), reason="Radicale not running")


def next_weekday(n: int = 30) -> date:
    d = date.today() + timedelta(days=n)
    while d.weekday() > 4:
        d += timedelta(days=1)
    return d


def test_book_then_the_slot_is_gone_and_a_double_booking_fails():
    cal = CalDAVCalendar(
        config.CALDAV_URL, config.CALDAV_USER, config.CALDAV_PASSWORD, name=f"test-{datetime.now():%H%M%S%f}"
    )
    d = next_weekday()
    slot = free_slots(cal, d, "checkup")[0]
    b = book(cal, slot, "checkup", "Test Patient", "07700900123")
    again = cal.bookings_on(d)
    assert [x.id for x in again] == [b.id] and again[0].start == slot and again[0].name == "Test Patient"
    assert slot not in free_slots(cal, d, "checkup")
    with pytest.raises(SlotTaken):
        book(cal, slot, "cleaning", "Other", "1")
    assert slot.tzinfo is not None and slot.astimezone(biz.TZ).hour == 9
