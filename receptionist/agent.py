"""The voice receptionist (LiveKit Agents). Inbound: answers questions, books appointments, hands
over to a person. Outbound: calls to confirm or cancel an appointment. Every turn is logged with its
latency; after the call an LLM writes a summary and a sentiment.

Pipeline: Silero VAD -> STT (faster-whisper via an OpenAI-compatible server; Deepgram in production)
-> LLM with tools (local qwen3.5 via Ollama; Claude or OpenAI in production) -> TTS (Kokoro; ElevenLabs
in production)."""

from __future__ import annotations

import json
import logging
import os
import re
import time
from datetime import date, datetime

import httpx
from livekit.agents import Agent, AgentServer, AgentSession, JobContext, RunContext, cli, function_tool, metrics
from livekit.plugins import openai, silero

from . import business as biz
from . import config, store
from .calendar import CalDAVCalendar, Calendar, SlotTaken, book, free_slots

log = logging.getLogger("receptionist")


def caller_said(items, name: str, phone: str) -> str | None:
    """Guard against invented details: the name and number must appear in what the caller said.
    Returns what is missing ("name", "phone number" or both), or None."""
    said = " ".join(
        (getattr(i, "text_content", None) or "") for i in items if getattr(i, "role", None) == "user"
    ).lower()
    digits = re.sub(r"\D", "", said)
    phone_digits = re.sub(r"\D", "", phone)
    words = [w for w in re.findall(r"[a-z']+", name.lower()) if len(w) > 1]
    missing = []
    if not words or not any(w in said for w in words):
        missing.append("name")
    if len(phone_digits) < 10 or phone_digits not in digits:
        missing.append("phone number")
    return " and ".join(missing) or None


def last_caller_words(items) -> str:
    last = next((i for i in reversed(items) if getattr(i, "role", None) == "user"), None)
    return ((getattr(last, "text_content", None) or "") if last else "").lower()


def wants_person(items) -> bool:
    return any(w in last_caller_words(items) for w in biz.WANTS_PERSON)


def asks_question(items) -> bool:
    said = last_caller_words(items)
    starts = ("what", "when", "where", "who", "why", "how", "can", "could", "do", "does", "is", "are", "will", "would")
    return "?" in said or said.strip().startswith(starts)


def faq_instead_of_handoff(items) -> str | None:
    """The fact that answers the caller's last words, when they asked an FAQ question and did not ask
    for a person or complain (seen in voice runs: the small model handed over price questions)."""
    said = last_caller_words(items)
    if not said or wants_person(items):
        return None
    hits = [biz.FAQ[k] for k, words in biz.FAQ_TOPICS.items() if any(w in said for w in words)]
    return " ".join(hits) or None


def instructions(today: datetime) -> str:
    services = ", ".join(f"{k} ({v} min)" for k, v in biz.SERVICES.items())
    faq = "\n".join(f"- {v}" for v in biz.FAQ.values())
    return f"""You are the phone receptionist of {biz.NAME}, a dental clinic. You speak on the phone:
short sentences, no lists, no symbols, no markdown, say times like "ten thirty".
Today is {today:%A %d %B %Y} (date {today:%Y-%m-%d}); the clinic is in {biz.TZ.key}.
Opening hours: Monday to Friday, 9:00 to 17:00, closed 12:30 to 13:30. Services: {services}.

Facts you may share (never invent others):
{faq}

Never say whether the clinic is open or a time is free without calling check_availability first.
To book: ask what the visit is for, the day, then call check_availability. Offer at most three times.
Book only after the caller has told you their full name and phone number in this call and said
yes to the slot you repeated back. Never make up a name or number; if you do not have them, ask.
Answer questions about prices, insurance, parking, hours and cancellations yourself from the facts.
Call transfer_to_human only when the caller asks for a person, complains about a bill or treatment,
or asks something the facts do not cover. Never transfer after a booking or to end a call.
When the caller is done, say goodbye."""


class Receptionist(Agent):
    def __init__(self, cal: Calendar, call_id: str, today: datetime | None = None):
        self.cal, self.call_id = cal, call_id
        self.booked = False
        self.booked_slots: set[tuple[str, str]] = set()
        super().__init__(instructions=instructions(today or datetime.now(biz.TZ)))

    async def on_enter(self) -> None:
        await self.session.generate_reply(
            instructions=f"Greet the caller: thank them for calling {biz.NAME} and ask how you can help."
        )

    @function_tool
    async def check_availability(self, context: RunContext, day: str, service: str) -> str:
        """Free appointment times on a day.

        Args:
            day: the date, YYYY-MM-DD
            service: one of checkup, cleaning, consultation, emergency
        """
        try:
            d = date.fromisoformat(day)
        except ValueError:
            return "Ask the caller for the date again."
        if service not in biz.SERVICES:
            return f"Unknown service. Services are {', '.join(biz.SERVICES)}."
        if d in biz.HOLIDAYS:
            store.add_turn(self.call_id, "tool", f"check_availability {day}: closed, {biz.HOLIDAYS[d]}")
            return f"The clinic is closed on {d:%A %d %B} ({biz.HOLIDAYS[d]}). Offer the next working day."
        if d.weekday() not in biz.HOURS:
            return f"The clinic is closed at weekends; {d:%A %d %B} is a {d:%A}. Offer a weekday."
        slots = free_slots(self.cal, d, service)
        store.add_turn(self.call_id, "tool", f"check_availability {day} {service}: {len(slots)} free")
        if not slots:
            return f"No free {service} slots on {d:%A %d %B}. Offer another day."
        return f"Free {service} times on {d:%A %d %B}: " + ", ".join(f"{s:%H:%M}" for s in slots[:6])

    @function_tool
    async def book_appointment(
        self, context: RunContext, day: str, time: str, service: str, name: str, phone: str
    ) -> str:
        """Books an appointment after the caller confirmed the slot, name and phone.

        Args:
            day: the date, YYYY-MM-DD
            time: the start time, HH:MM (24 hour)
            service: one of checkup, cleaning, consultation, emergency
            name: the caller's full name
            phone: the caller's phone number
        """
        missing = caller_said(context.session.history.items, name, phone)
        if missing:
            store.add_turn(self.call_id, "tool", f"booking refused: no {missing} from the caller yet")
            return (
                f"Not booked yet, and the slot is still free. The caller has not told you their {missing}. "
                "Ask for it now; do not say the slot is taken and never invent details."
            )
        if (f"{day}T{time}", service) in self.booked_slots:
            return "Already booked in this call. Confirm the booking to the caller; do not book again."
        try:
            start = datetime.fromisoformat(f"{day}T{time}").replace(tzinfo=biz.TZ)
            b = book(self.cal, start, service, name, phone)
        except SlotTaken as e:
            store.add_turn(self.call_id, "tool", f"booking refused: {e}")
            return f"{e}. Offer other free times."
        except ValueError as e:
            return f"Could not book: {e}"
        store.save_booking(self.call_id, b)
        store.set_outcome(self.call_id, "booked")
        self.booked = True
        self.booked_slots.add((f"{day}T{time}", service))
        store.add_turn(self.call_id, "tool", f"booked {b.service} {b.start:%Y-%m-%d %H:%M} for {b.name}")
        return f"Booked a {service} on {start:%A %d %B at %H:%M} for {name}. Confirm it to the caller."

    @function_tool
    async def transfer_to_human(self, context: RunContext, reason: str) -> str:
        """Hands the call to a member of staff. Only when the caller asks for a person, complains, or
        asks something the facts do not cover; not for prices, insurance, parking or hours, and never
        after a booking.

        Args:
            reason: why, in a few words
        """
        items = context.session.history.items
        # Transfer only when the caller asked for a person or complained, or asked a question the
        # facts do not cover. Book-and-transfer in one step runs both tools at once, so the booking
        # flag alone is not enough.
        if not wants_person(items) and (self.booked or not asks_question(items)):
            store.add_turn(self.call_id, "tool", f"handoff refused ({reason})")
            return "Do not transfer: the caller did not ask for a person. Finish the conversation yourself."
        fact = faq_instead_of_handoff(items)
        if fact:
            store.add_turn(self.call_id, "tool", f"handoff refused, answered from facts ({reason})")
            return f"Do not transfer. Answer the caller yourself with this fact: {fact}"
        store.set_outcome(self.call_id, "handoff")
        store.add_turn(self.call_id, "tool", f"handoff: {reason}")
        try:
            # Production: transfer the SIP participant (LiveKit SIP REFER to the front desk line).
            httpx.post(config.HANDOFF_WEBHOOK, json={"call_id": self.call_id, "reason": reason}, timeout=3)
        except httpx.HTTPError:
            log.warning("handoff webhook unreachable")
        return "Tell the caller you are putting them through to a colleague now."


class Reminder(Agent):
    """Outbound: confirms tomorrow's appointment, or cancels it."""

    def __init__(self, call_id: str, booking: dict):
        self.call_id, self.booking = call_id, booking
        super().__init__(
            instructions=(
                f"You are calling from {biz.NAME} to confirm an appointment: a {booking['service']} for {booking['name']} "
                f"on {booking['when']}. Speak in short sentences. Ask if they can still come. "
                "If yes call confirm, if they cannot come call cancel and offer to rebook by calling the clinic. Then say goodbye."
            )
        )

    async def on_enter(self) -> None:
        await self.session.generate_reply(instructions="Introduce yourself and the reason for the call.")

    @function_tool
    async def confirm(self, context: RunContext) -> str:
        """The patient confirmed they will come."""
        store.set_outcome(self.call_id, "reminder_confirmed")
        return "Thank them and say goodbye."

    @function_tool
    async def cancel(self, context: RunContext) -> str:
        """The patient cannot come; the appointment is cancelled."""
        store.set_outcome(self.call_id, "reminder_cancelled")
        return "Confirm the cancellation and say goodbye."


def build_session() -> AgentSession:
    """Local: faster-whisper, qwen3.5 and Kokoro behind OpenAI-compatible servers. PROVIDERS=cloud:
    Deepgram, Claude and ElevenLabs (keys from the environment; install with the "cloud" extra)."""
    if os.environ.get("PROVIDERS") == "cloud":
        from livekit.plugins import anthropic, deepgram, elevenlabs

        return AgentSession(
            vad=silero.VAD.load(),
            stt=deepgram.STT(model="nova-3", language="en-GB"),
            llm=anthropic.LLM(model=os.environ.get("ANTHROPIC_MODEL", "claude-haiku-5-5")),
            tts=elevenlabs.TTS(),
        )
    return AgentSession(
        # Endpointing: 0.4 s of silence ends a turn (VAD), then 0.3 s before replying; the LLM starts
        # on the interim transcript (preemptive generation) and is discarded if the caller goes on.
        vad=silero.VAD.load(min_silence_duration=0.4),
        min_endpointing_delay=0.3,
        preemptive_generation=True,
        stt=openai.STT(base_url=config.STT_URL, api_key="local", model=config.STT_MODEL, language="en"),
        llm=openai.LLM.with_ollama(
            model=config.LLM_MODEL, base_url=config.LLM_URL, reasoning_effort="none", temperature=0.3
        ),
        tts=openai.TTS(
            base_url=config.TTS_URL,
            api_key="local",
            model=config.TTS_MODEL,
            voice=config.TTS_VOICE,
            response_format="pcm",
        ),
    )


def summarize(call_id: str) -> tuple[str | None, str | None]:
    """Sentiment and a one-sentence summary from the transcript, by the same LLM."""
    with store.connect() as c:
        turns = c.execute(
            "SELECT role, text FROM turns WHERE call_id = %s AND role <> 'tool' ORDER BY id", (call_id,)
        ).fetchall()
    if not turns:
        return None, None
    transcript = "\n".join(f"{t['role']}: {t['text']}" for t in turns)
    try:
        r = httpx.post(
            f"{config.LLM_URL}/chat/completions",
            json={
                "model": config.LLM_MODEL,
                "reasoning_effort": "none",
                "temperature": 0,
                "response_format": {"type": "json_object"},
                "messages": [
                    {
                        "role": "system",
                        "content": 'Read a phone call transcript. Answer JSON: {"sentiment": "positive|neutral|negative", "summary": "one sentence"}. Sentiment is the caller\'s mood.',
                    },
                    {"role": "user", "content": transcript},
                ],
            },
            timeout=60,
        ).json()
        out = json.loads(r["choices"][0]["message"]["content"])
        s = out.get("sentiment") if out.get("sentiment") in ("positive", "neutral", "negative") else "neutral"
        return s, out.get("summary")
    except Exception:  # noqa: BLE001 - a missing summary must not lose the call record
        log.exception("summary failed")
        return None, None


server = AgentServer()


@server.rtc_session(agent_name="receptionist")
async def entry(ctx: JobContext) -> None:
    meta = json.loads(ctx.job.metadata or "{}")
    call_id = ctx.room.name
    direction = meta.get("direction", "inbound")
    store.start_call(call_id, direction, meta.get("caller"), meta.get("scenario"))
    session = build_session()
    pending: dict[str, float] = {}

    @session.on("metrics_collected")
    def _metrics(ev) -> None:
        m = ev.metrics
        if isinstance(m, metrics.EOUMetrics):
            pending["eou"] = m.end_of_utterance_delay
        elif isinstance(m, metrics.LLMMetrics) and m.ttft > 0:
            pending["llm"] = m.ttft
        elif isinstance(m, metrics.TTSMetrics) and m.ttfb > 0:
            pending["tts"] = m.ttfb

    # Wall-clock state changes, to line up with the simulated caller's own clock (same machine).
    # The reply time stored per turn is measured, not summed: from the moment VAD calls the end of
    # the caller's speech to the agent's first audio frame (the caller also hears the VAD silence
    # window and the network on top; see scripts/latency_breakdown.py).
    speech_end = {"t": None}
    replied = {"n": 0}

    @session.on("user_state_changed")
    def _user_state(ev) -> None:
        now = time.time()
        if ev.old_state == "speaking" and ev.new_state == "listening":
            speech_end["t"] = now
        log.info("state", extra={"call_id": call_id, "who": "user", "state": ev.new_state, "t": now})

    @session.on("agent_state_changed")
    def _agent_state(ev) -> None:
        now = time.time()
        if ev.new_state == "speaking" and speech_end["t"]:
            pending["reply"] = now - speech_end["t"]
            speech_end["t"] = None
        log.info("state", extra={"call_id": call_id, "who": "agent", "state": ev.new_state, "t": now})

    @session.on("conversation_item_added")
    def _item(ev) -> None:
        item = ev.item
        text = getattr(item, "text_content", None)
        if not text:
            return
        if item.role == "user":
            store.add_turn(call_id, "caller", text)
        elif item.role == "assistant":
            parts = {k: int(v * 1000) for k, v in pending.items()}
            total = parts.get("reply")
            replied["n"] += 1
            store.add_turn(
                call_id,
                "agent",
                text,
                latency_ms=total,
                eou_ms=parts.get("eou"),
                llm_ttft_ms=parts.get("llm"),
                tts_ttfb_ms=parts.get("tts"),
            )
            pending.clear()

    async def finish() -> None:
        sentiment, summary = summarize(call_id)
        # No tool set an outcome: answered if the caller spoke and got replies, else abandoned.
        store.end_call(call_id, "answered" if replied["n"] > 1 else "abandoned", sentiment, summary)

    ctx.add_shutdown_callback(finish)
    cal = CalDAVCalendar(config.CALDAV_URL, config.CALDAV_USER, config.CALDAV_PASSWORD)
    agent: Agent = Reminder(call_id, meta["booking"]) if direction == "outbound" else Receptionist(cal, call_id)
    await session.start(room=ctx.room, agent=agent)


def warm_local_models(timeout: float = 180) -> None:
    """Load the local LLM, TTS and STT before the first call. A cold qwen3.5 load took 27 to 44 s after a
    restart, longer than the agent waits, so the first caller after a restart heard nothing."""
    if os.environ.get("PROVIDERS") == "cloud":
        return
    with httpx.Client(timeout=timeout) as h:
        h.post(
            f"{config.LLM_URL}/chat/completions",
            json={"model": config.LLM_MODEL, "messages": [{"role": "user", "content": "hi"}], "max_tokens": 1},
        ).raise_for_status()
        audio = h.post(
            f"{config.TTS_URL}/audio/speech",
            json={"model": config.TTS_MODEL, "voice": config.TTS_VOICE, "input": "Hello.", "response_format": "wav"},
        )
        audio.raise_for_status()
        h.post(
            f"{config.STT_URL}/audio/transcriptions",
            data={"model": config.STT_MODEL},
            files={"file": ("warm.wav", audio.content, "audio/wav")},
        ).raise_for_status()


def main() -> None:
    warm_local_models()
    # The worker CLI reads LiveKit settings from the environment; fill in the local defaults.
    os.environ.setdefault("LIVEKIT_URL", config.LIVEKIT_URL)
    os.environ.setdefault("LIVEKIT_API_KEY", config.LIVEKIT_API_KEY)
    os.environ.setdefault("LIVEKIT_API_SECRET", config.LIVEKIT_API_SECRET)
    store.migrate()
    cli.run_app(server)


if __name__ == "__main__":
    main()
