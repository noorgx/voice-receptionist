from datetime import date, datetime

import pytest

from receptionist import business as biz
from receptionist.calendar import MemoryCalendar, SlotTaken, book, candidate_slots, free_slots

MON = date(2027, 1, 4)
NOW = datetime(2027, 1, 1, 8, 0, tzinfo=biz.TZ)


def at(h, m=0, d=MON):
    return datetime(d.year, d.month, d.day, h, m, tzinfo=biz.TZ)


def test_slots_respect_hours_lunch_and_closing():
    slots = candidate_slots(MON, 45)
    assert slots[0] == at(9) and slots[-1] == at(16, 15)
    assert at(12, 0) not in slots, "12:00 + 45 min runs into lunch"
    assert at(13, 30) in slots


def test_weekends_are_closed():
    assert candidate_slots(date(2027, 1, 9), 30) == []


def test_a_booking_blocks_overlapping_slots_only():
    cal = MemoryCalendar()
    book(cal, at(10), "cleaning", "Ana", "07700900001", now=NOW)
    free = free_slots(cal, MON, "checkup", now=NOW)
    assert at(10) not in free and at(10, 30) not in free and at(9, 30) in free and at(10, 45) in free


def test_double_booking_is_refused():
    cal = MemoryCalendar()
    book(cal, at(11), "checkup", "Ana", "1", now=NOW)
    with pytest.raises(SlotTaken):
        book(cal, at(11, 15), "checkup", "Ben", "2", now=NOW)


def test_past_slots_are_not_offered():
    assert at(9) not in free_slots(MemoryCalendar(), MON, "checkup", now=at(10))


def test_closed_on_bank_holidays():
    from datetime import date

    from receptionist.calendar import candidate_slots

    assert candidate_slots(date(2026, 12, 25), 30) == []
    assert candidate_slots(date(2026, 12, 24), 30)
