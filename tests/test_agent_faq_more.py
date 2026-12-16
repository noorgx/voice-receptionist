"""Voice runs showed the small model handing over price and insurance questions; the transfer tool's
FAQ guard turns those into answers. Checked in text mode against the local model."""

import pytest
from livekit.agents import AgentSession

from receptionist import store
from receptionist.agent import Receptionist
from receptionist.calendar import MemoryCalendar
from tests.test_agent_llm import TODAY, llm, new_call, pytestmark  # noqa: F401


@pytest.mark.parametrize(
    "question, fact",
    [
        ("How much does a checkup cost?", ["45", "forty"]),
        ("Do you take dental insurance? Which plans?", ["bupa", "denplan", "axa"]),
    ],
)
async def test_answers_without_handing_over(question, fact):
    cid = new_call()
    async with llm() as model, AgentSession(llm=model) as session:
        await session.start(Receptionist(MemoryCalendar(), cid, today=TODAY))
        r = await session.run(user_input=question)
    with store.connect() as c:
        outcome = c.execute("SELECT outcome FROM calls WHERE id = %s", (cid,)).fetchone()["outcome"]
    text = " ".join(str(getattr(getattr(e, "item", None), "content", "")) for e in r.events).lower()
    assert outcome != "handoff", "handed over a question the facts answer"
    assert any(f in text for f in fact), text
