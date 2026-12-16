"""The receptionist's behaviour in text mode (LiveKit Agents test harness) with the local LLM:
booking, FAQ, and handoff. Skipped when the LLM or Postgres is not running."""

import uuid
from datetime import date, datetime, timedelta

import httpx
import pytest
from livekit.agents import AgentSession
from livekit.plugins import openai

from receptionist import business as biz
from receptionist import config, store
from receptionist.agent import Receptionist
from receptionist.calendar import MemoryCalendar


def up() -> bool:
    try:
        httpx.get(config.LLM_URL.replace("/v1", "/api/tags"), timeout=2).raise_for_status()
        store.migrate()
        return True
    except Exception:  # noqa: BLE001
        return False


pytestmark = pytest.mark.skipif(not up(), reason="LLM or Postgres not running")

TODAY = datetime(2027, 3, 1, 9, 0, tzinfo=biz.TZ)  # a Monday


def llm():
    return openai.LLM.with_ollama(
        model=config.LLM_MODEL, base_url=config.LLM_URL, reasoning_effort="none", temperature=0
    )


def new_call() -> str:
    cid = f"test-{uuid.uuid4().hex[:8]}"
    store.start_call(cid, "inbound", "test", "pytest")
    return cid


async def test_books_a_checkup_after_getting_name_and_phone(monkeypatch):
    cal = MemoryCalendar()
    monkeypatch.setattr("receptionist.calendar.datetime", _FrozenDatetime)
    async with llm() as model, AgentSession(llm=model) as session:
        await session.start(Receptionist(cal, new_call(), today=TODAY))
        await session.run(user_input="Hi, I'd like a checkup on Wednesday the 3rd of March, in the morning please.")
        await session.run(user_input="Ten o'clock is good.")
        await session.run(user_input="My name is Priya Shah and my number is 07700 900 412.")
        r = await session.run(user_input="Yes, that's right, please book it.")
    booked = cal.bookings_on(date(2027, 3, 3))
    assert len(booked) == 1, r.events
    assert booked[0].service == "checkup" and booked[0].name.lower().startswith("priya") and booked[0].start.hour == 10


async def test_answers_parking_from_the_facts():
    async with llm() as model, AgentSession(llm=model) as session:
        await session.start(Receptionist(MemoryCalendar(), new_call(), today=TODAY))
        r = await session.run(user_input="Is there parking at the clinic?")
    text = " ".join(
        e.item.text_content or ""
        for e in r.events
        if getattr(e, "item", None) is not None and getattr(e.item, "role", "") == "assistant"
    ).lower()
    assert "6" in text or "six" in text, text


async def test_asks_for_a_person_and_gets_handed_over():
    async with llm() as model, AgentSession(llm=model) as session:
        await session.start(Receptionist(MemoryCalendar(), new_call(), today=TODAY))
        r = await session.run(user_input="I want to speak to a real person about my bill, now.")
    r.expect.contains_function_call(name="transfer_to_human")


class _FrozenDatetime(datetime):
    """free_slots compares with now(): pin it to the test's Monday morning."""

    @classmethod
    def now(cls, tz=None):
        return TODAY if tz is None else TODAY.astimezone(tz)


_ = timedelta
