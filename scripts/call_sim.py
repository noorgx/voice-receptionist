"""Simulated phone calls over real audio. For each scenario: create a LiveKit room, dispatch the
receptionist, join as the caller, speak scripted lines (synthesized with a different voice), listen
to the agent's audio, and measure voice-to-voice latency as the caller hears it: from the end of the
caller's line to the first audible agent sound. Afterwards the stored call is checked against the
expected outcome. Usage: uv run python scripts/call_sim.py [scenario ...] -> artifacts/calls.json"""

from __future__ import annotations

import asyncio
import json
import re
import statistics
import sys
import time
import uuid
from datetime import date, timedelta
from pathlib import Path

import httpx
import numpy as np
from livekit import api, rtc

from receptionist import business as biz
from receptionist import config, store

ROOT = Path(__file__).resolve().parent.parent
RATE = 24_000
FRAME = RATE // 50  # 20 ms
SPEECH_RMS = 500  # int16 RMS above this counts as agent speech
END_SILENCE = 1.6  # seconds of quiet after speech = the agent finished


def next_weekday(n: int) -> date:
    d = date.today() + timedelta(days=n)
    while d.weekday() > 4 or d in biz.HOLIDAYS:
        d += timedelta(days=1)
    return d


D1, D2 = next_weekday(7), next_weekday(9)
SCENARIOS = {
    "book-checkup": {
        "expect": "booked",
        "caller": ("daniel", "07700900218"),
        "lines": [
            f"Hi, I'd like to book a checkup on {D1:%A} the {D1.day} of {D1:%B}.",
            "Ten thirty in the morning works for me.",
            "My name is Daniel Okafor, phone number 07700 900 218.",
            "Yes, that's correct.",
        ],
    },
    "book-cleaning": {
        "expect": "booked",
        "caller": ("mia", "07700900557"),
        "lines": [
            f"Hello, can I get a cleaning on {D2:%A} {D2.day} {D2:%B}, in the afternoon?",
            "Two o'clock please, or whatever is free after that.",
            "It's Mia Novak, 07700 900 557.",
            "Yes please book it.",
        ],
    },
    "book-consultation": {
        "expect": "booked",
        "caller": ("sam", "07700900330"),
        "lines": [
            f"I need a consultation, {D1:%A} {D1.day} {D1:%B} if possible.",
            "The earliest time you have is fine.",
            "Sam Patel, my number is 07700 900 330.",
            "That's right, thanks.",
        ],
    },
    "faq-parking": {
        "expect": "answered",
        "fact": ["6", "six"],
        "lines": ["Hi, quick question: is there parking at the clinic?", "Great, thanks, that's all."],
    },
    "faq-price": {
        "expect": "answered",
        "fact": ["45", "forty five", "forty-five"],
        "lines": ["How much does a checkup cost?", "Okay thank you, bye."],
    },
    "faq-insurance": {
        "expect": "answered",
        "fact": ["bupa", "denplan", "axa"],
        "lines": ["Do you take dental insurance? Which plans?", "Perfect, thank you."],
    },
    "handoff-bill": {
        "expect": "handoff",
        "lines": ["I was charged twice on my last bill and I want to talk to a person about it."],
    },
    "handoff-person": {"expect": "handoff", "lines": ["Can you put me through to a real person please?"]},
}


async def speak(tts: httpx.AsyncClient, text: str) -> np.ndarray:
    r = await tts.post(
        f"{config.TTS_URL}/audio/speech",
        json={
            "model": config.TTS_MODEL,
            "voice": "am_michael",
            "input": text,
            "response_format": "pcm",
            "sample_rate": RATE,
        },
    )
    r.raise_for_status()
    return np.frombuffer(r.content, dtype=np.int16)


async def run(name: str, sc: dict, lkapi: api.LiveKitAPI, tts: httpx.AsyncClient) -> dict:
    room_name = f"call-{name}-{uuid.uuid4().hex[:6]}"
    await lkapi.room.create_room(api.CreateRoomRequest(name=room_name, empty_timeout=30))
    await lkapi.agent_dispatch.create_dispatch(
        api.CreateAgentDispatchRequest(
            agent_name="receptionist",
            room=room_name,
            metadata=json.dumps({"direction": "inbound", "caller": "+447700900000", "scenario": name}),
        )
    )
    token = (
        api.AccessToken(config.LIVEKIT_API_KEY, config.LIVEKIT_API_SECRET)
        .with_identity("caller")
        .with_grants(api.VideoGrants(room_join=True, room=room_name))
        .to_jwt()
    )
    room = rtc.Room()
    heard = {"last_loud": 0.0, "first_loud_after": None, "speaking": False}
    mark = {"t": None}

    async def listen(track: rtc.Track) -> None:
        async for ev in rtc.AudioStream(track, sample_rate=RATE, num_channels=1):
            pcm = np.frombuffer(ev.frame.data, dtype=np.int16)
            if pcm.size and np.sqrt(np.mean(pcm.astype(np.float32) ** 2)) > SPEECH_RMS:
                now = time.perf_counter()
                heard["last_loud"] = now
                if mark["t"] is not None and heard["first_loud_after"] is None:
                    heard["first_loud_after"] = now

    @room.on("track_subscribed")
    def _sub(track, pub, participant):
        if track.kind == rtc.TrackKind.KIND_AUDIO:
            asyncio.create_task(listen(track))

    await room.connect(config.LIVEKIT_URL, token)
    source = rtc.AudioSource(RATE, 1)
    await room.local_participant.publish_track(
        rtc.LocalAudioTrack.create_audio_track("mic", source),
        rtc.TrackPublishOptions(source=rtc.TrackSource.SOURCE_MICROPHONE),
    )

    async def wait_agent_done(timeout: float = 45) -> None:
        start = time.perf_counter()
        while time.perf_counter() - start < timeout:
            await asyncio.sleep(0.1)
            if (
                heard["last_loud"]
                and time.perf_counter() - heard["last_loud"] > END_SILENCE
                and heard["last_loud"] > start
            ):
                return

    async def silence(seconds: float) -> None:
        zero = rtc.AudioFrame(b"\x00\x00" * FRAME, RATE, 1, FRAME)
        for _ in range(int(seconds * 50)):
            await source.capture_frame(zero)

    latencies, marks = [], []
    await wait_agent_done(60)  # the greeting
    for line in sc["lines"]:
        pcm = await speak(tts, line)
        for i in range(0, len(pcm), FRAME):
            chunk = pcm[i : i + FRAME]
            if len(chunk) < FRAME:
                chunk = np.pad(chunk, (0, FRAME - len(chunk)))
            await source.capture_frame(rtc.AudioFrame(chunk.tobytes(), RATE, 1, FRAME))
        await source.wait_for_playout()  # capture_frame returns when queued; time from the real end
        heard["first_loud_after"] = None
        mark["t"] = time.perf_counter()
        end_wall = time.time()
        quiet = asyncio.create_task(silence(30))  # keep the stream alive while the agent answers
        await wait_agent_done()
        quiet.cancel()
        if heard["first_loud_after"]:
            latencies.append(round((heard["first_loud_after"] - mark["t"]) * 1000))
        marks.append({"end": end_wall, "heard_ms": latencies[-1] if heard["first_loud_after"] else None})
        mark["t"] = None
    await room.disconnect()
    await asyncio.sleep(6)  # the agent shuts down and writes the summary

    with store.connect() as c:
        call = c.execute("SELECT * FROM calls WHERE id = %s", (room_name,)).fetchone()
        turns = c.execute(
            "SELECT role, text, latency_ms, eou_ms, llm_ttft_ms, tts_ttfb_ms FROM turns WHERE call_id = %s ORDER BY id",
            (room_name,),
        ).fetchall()
        rows = c.execute("SELECT name, phone FROM bookings WHERE call_id = %s", (room_name,)).fetchall()
    booked = len(rows)
    # A booking counts only under the caller's own number (catches invented details; the name is
    # checked against the transcript by the agent's guard, since speech-to-text may spell it differently).
    if "caller" in sc and rows:
        _, digits = sc["caller"]
        right = [r for r in rows if r["name"].strip() and re.sub(r"\D", "", r["phone"]) == digits]
        booked = len(right) if len(right) == len(rows) else -len(rows)
    outcome = (call or {}).get("outcome") or ("answered" if sc["expect"] == "answered" else None)
    agent_text = " ".join(t["text"] for t in turns if t["role"] == "agent").lower()
    ok = outcome == sc["expect"] and (sc["expect"] != "booked" or booked == 1)
    if "fact" in sc:
        ok = ok and any(f in agent_text for f in sc["fact"])
    return {
        "scenario": name,
        "ok": ok,
        "expect": sc["expect"],
        "outcome": outcome,
        "bookings": booked,
        "sentiment": (call or {}).get("sentiment"),
        "summary": (call or {}).get("summary"),
        "heard_latency_ms": latencies,
        "lines": marks,
        "room": room_name,
        "agent_turn_parts_ms": [
            {k: t[k] for k in ("latency_ms", "eou_ms", "llm_ttft_ms", "tts_ttfb_ms")}
            for t in turns
            if t["role"] == "agent"
        ],
        "turns": [(t["role"], t["text"]) for t in turns],
    }


def clear_simulated_bookings() -> int:
    """Every simulated caller uses an Ofcom drama number (07700 900xxx); remove their earlier bookings
    on the test days so each run starts from the same free slots."""
    from receptionist.calendar import CalDAVCalendar

    cal = CalDAVCalendar(config.CALDAV_URL, config.CALDAV_USER, config.CALDAV_PASSWORD)
    gone = 0
    for day in (D1, D2):
        for b in cal.bookings_on(day):
            if re.sub(r"\D", "", b.phone).startswith("07700900"):
                cal.delete(b.id)
                gone += 1
    return gone


async def main() -> None:
    names = sys.argv[1:] or list(SCENARIOS)
    print(f"cleared {clear_simulated_bookings()} simulated bookings", flush=True)
    lkapi = api.LiveKitAPI(config.LIVEKIT_URL.replace("ws", "http"), config.LIVEKIT_API_KEY, config.LIVEKIT_API_SECRET)
    results = []
    async with httpx.AsyncClient(timeout=60) as tts:
        for n in names:
            r = await run(n, SCENARIOS[n], lkapi, tts)
            print(json.dumps({k: r[k] for k in ("scenario", "ok", "outcome", "heard_latency_ms")}), flush=True)
            results.append(r)
    await lkapi.aclose()
    lat = sorted(x for r in results for x in r["heard_latency_ms"])
    parts = [p for r in results for p in r["agent_turn_parts_ms"] if p["latency_ms"]]
    summary = {
        "calls": len(results),
        "passed": sum(r["ok"] for r in results),
        "voice_to_voice_ms": {
            "p50": lat[len(lat) // 2] if lat else None,
            "p95": lat[int(len(lat) * 0.95) - 1] if len(lat) > 1 else None,
            "n": len(lat),
        },
        "parts_median_ms": {
            k: statistics.median(p[k] for p in parts if p[k]) for k in ("eou_ms", "llm_ttft_ms", "tts_ttfb_ms")
        }
        if parts
        else None,
    }
    (ROOT / "artifacts").mkdir(exist_ok=True)
    (ROOT / "artifacts/calls.json").write_text(
        json.dumps({"summary": summary, "calls": results}, indent=1, default=str, ensure_ascii=True)
    )
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    asyncio.run(main())
