"""Dashboard API: calls, transcripts, outcomes, sentiment, latency; bookings; outbound reminder calls."""

from __future__ import annotations

import json
import uuid

from fastapi import FastAPI, HTTPException
from livekit import api as lk

from . import config, store

app = FastAPI(title="Voice receptionist")


@app.on_event("startup")
def _migrate() -> None:
    store.migrate()


@app.get("/calls")
def calls(limit: int = 50):
    with store.connect() as c:
        return c.execute(
            """SELECT c.id, c.direction, c.caller, c.started_at, c.ended_at, c.outcome, c.sentiment, c.summary, c.scenario,
                      extract(epoch FROM c.ended_at - c.started_at)::int AS seconds,
                      (SELECT percentile_cont(0.5) WITHIN GROUP (ORDER BY latency_ms) FROM turns t WHERE t.call_id = c.id AND t.latency_ms IS NOT NULL)::int AS latency_p50_ms,
                      (SELECT count(*) FROM turns t WHERE t.call_id = c.id AND t.role <> 'tool') AS turns
               FROM calls c WHERE c.id NOT LIKE 'test-%%' ORDER BY c.started_at DESC LIMIT %s""",
            (limit,),
        ).fetchall()


@app.get("/calls/{call_id}")
def call(call_id: str):
    with store.connect() as c:
        row = c.execute("SELECT * FROM calls WHERE id = %s", (call_id,)).fetchone()
        if not row:
            raise HTTPException(404, "call not found")
        turns = c.execute(
            "SELECT role, text, at, latency_ms, eou_ms, llm_ttft_ms, tts_ttfb_ms FROM turns WHERE call_id = %s ORDER BY id",
            (call_id,),
        ).fetchall()
        bookings = c.execute("SELECT * FROM bookings WHERE call_id = %s", (call_id,)).fetchall()
    return {**row, "turns": turns, "bookings": bookings}


@app.get("/stats")
def stats():
    with store.connect() as c:
        outcomes = c.execute(
            "SELECT coalesce(outcome, 'unknown') AS outcome, count(*) AS n FROM calls WHERE id NOT LIKE 'test-%%' GROUP BY 1 ORDER BY 2 DESC"
        ).fetchall()
        sentiment = c.execute(
            "SELECT coalesce(sentiment, 'unknown') AS sentiment, count(*) AS n FROM calls WHERE id NOT LIKE 'test-%%' GROUP BY 1"
        ).fetchall()
        lat = c.execute(
            """SELECT percentile_cont(0.5) WITHIN GROUP (ORDER BY latency_ms)::int AS p50,
                      percentile_cont(0.95) WITHIN GROUP (ORDER BY latency_ms)::int AS p95,
                      percentile_cont(0.5) WITHIN GROUP (ORDER BY eou_ms)::int AS eou_p50,
                      percentile_cont(0.5) WITHIN GROUP (ORDER BY llm_ttft_ms)::int AS llm_p50,
                      percentile_cont(0.5) WITHIN GROUP (ORDER BY tts_ttfb_ms)::int AS tts_p50,
                      count(*) AS turns
               FROM turns WHERE latency_ms IS NOT NULL AND call_id NOT LIKE 'test-%%'"""
        ).fetchone()
    return {"outcomes": outcomes, "sentiment": sentiment, "latency": lat}


@app.get("/bookings")
def bookings():
    with store.connect() as c:
        return c.execute("SELECT * FROM bookings ORDER BY start_at").fetchall()


@app.post("/outbound/{booking_id}")
async def outbound(booking_id: str):
    """Places a reminder call for a booking: a room plus an agent dispatch (production: LiveKit SIP
    creates the outbound phone leg through the Twilio trunk into the same room)."""
    with store.connect() as c:
        b = c.execute("SELECT * FROM bookings WHERE id = %s", (booking_id,)).fetchone()
    if not b:
        raise HTTPException(404, "booking not found")
    room = f"reminder-{uuid.uuid4().hex[:8]}"
    meta = {
        "direction": "outbound",
        "caller": b["phone"],
        "booking": {"service": b["service"], "name": b["name"], "when": f"{b['start_at']:%A %d %B at %H:%M}"},
    }
    async with lk.LiveKitAPI(
        config.LIVEKIT_URL.replace("ws", "http"), config.LIVEKIT_API_KEY, config.LIVEKIT_API_SECRET
    ) as client:
        await client.room.create_room(lk.CreateRoomRequest(name=room, empty_timeout=60))
        await client.agent_dispatch.create_dispatch(
            lk.CreateAgentDispatchRequest(agent_name="receptionist", room=room, metadata=json.dumps(meta))
        )
    return {"room": room}


@app.get("/health")
def health():
    return {"ok": True}
