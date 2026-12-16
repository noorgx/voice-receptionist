"""Appointments behind one interface: CalDAV (Radicale locally, any CalDAV server or Google's CalDAV
endpoint in production) and an in-memory calendar for tests. Slot rules come from business.py."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Protocol

from . import business as biz


@dataclass(frozen=True)
class Booking:
    id: str
    start: datetime
    minutes: int
    service: str
    name: str
    phone: str

    @property
    def end(self) -> datetime:
        return self.start + timedelta(minutes=self.minutes)


class Calendar(Protocol):
    def bookings_on(self, day: date) -> list[Booking]: ...
    def add(self, b: Booking) -> None: ...


def candidate_slots(day: date, minutes: int, step: int = 15) -> list[datetime]:
    """Every start time inside opening hours, outside lunch, that fits before closing."""
    if day.weekday() not in biz.HOURS or day in biz.HOLIDAYS:
        return []
    open_, close = biz.HOURS[day.weekday()]
    t = datetime.combine(day, open_, biz.TZ)
    end = datetime.combine(day, close, biz.TZ)
    lunch = (datetime.combine(day, biz.LUNCH[0], biz.TZ), datetime.combine(day, biz.LUNCH[1], biz.TZ))
    out = []
    while t + timedelta(minutes=minutes) <= end:
        e = t + timedelta(minutes=minutes)
        if not (t < lunch[1] and e > lunch[0]):
            out.append(t)
        t += timedelta(minutes=step)
    return out


def free_slots(cal: Calendar, day: date, service: str, now: datetime | None = None) -> list[datetime]:
    minutes = biz.SERVICES[service]
    taken = cal.bookings_on(day)
    now = now or datetime.now(biz.TZ)
    return [
        s
        for s in candidate_slots(day, minutes)
        if s > now and all(not (s < b.end and s + timedelta(minutes=minutes) > b.start) for b in taken)
    ]


class SlotTaken(Exception):
    pass


def book(cal: Calendar, start: datetime, service: str, name: str, phone: str, now: datetime | None = None) -> Booking:
    """Books if the slot is free; the check and the write happen together (one caller per clinic line)."""
    if service not in biz.SERVICES:
        raise ValueError(f"unknown service {service!r}")
    if start not in free_slots(cal, start.date(), service, now):
        raise SlotTaken(f"{start:%A %d %B %H:%M} is not free for a {service}")
    b = Booking(str(uuid.uuid4()), start, biz.SERVICES[service], service, name, phone)
    cal.add(b)
    return b


@dataclass
class MemoryCalendar:
    items: list[Booking] = field(default_factory=list)

    def bookings_on(self, day: date) -> list[Booking]:
        return [b for b in self.items if b.start.date() == day]

    def add(self, b: Booking) -> None:
        self.items.append(b)


class CalDAVCalendar:
    """Radicale locally; any CalDAV server in production (Google Calendar has a CalDAV endpoint too)."""

    def __init__(self, url: str, user: str, password: str, name: str = "appointments"):
        import caldav

        self.client = caldav.DAVClient(url=url, username=user, password=password)
        principal = self.client.principal()
        try:
            self.cal = principal.calendar(name=name)
        except caldav.error.NotFoundError:
            self.cal = principal.make_calendar(name=name)

    def bookings_on(self, day: date) -> list[Booking]:
        start = datetime.combine(day, datetime.min.time(), biz.TZ)
        out = []
        for ev in self.cal.search(start=start, end=start + timedelta(days=1), event=True, expand=False):
            c = ev.icalendar_component
            s, e = c.get("dtstart").dt, c.get("dtend").dt
            desc = str(c.get("description", ""))
            fields = dict(line.split(": ", 1) for line in desc.splitlines() if ": " in line)
            out.append(
                Booking(
                    str(c.get("uid")),
                    s,
                    int((e - s).total_seconds() // 60),
                    fields.get("service", ""),
                    fields.get("name", ""),
                    fields.get("phone", ""),
                )
            )
        return out

    def add(self, b: Booking) -> None:
        self.cal.save_event(
            dtstart=b.start,
            dtend=b.end,
            uid=b.id,
            summary=f"{b.service.title()}: {b.name}",
            description=f"service: {b.service}\nname: {b.name}\nphone: {b.phone}",
        )

    def delete(self, uid: str) -> None:
        self.cal.event_by_uid(uid).delete()
