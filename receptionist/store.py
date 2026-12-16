"""Call log in Postgres: one row per call, one per turn (with latency for agent turns), bookings
mirrored from the calendar for reporting."""

from __future__ import annotations

import json

import psycopg
from psycopg.rows import dict_row

from . import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS calls (
    id text PRIMARY KEY,
    direction text NOT NULL CHECK (direction IN ('inbound', 'outbound')),
    caller text,
    started_at timestamptz NOT NULL DEFAULT now(),
    ended_at timestamptz,
    outcome text CHECK (outcome IN ('booked', 'answered', 'handoff', 'abandoned', 'reminder_confirmed', 'reminder_cancelled')),
    sentiment text CHECK (sentiment IN ('positive', 'neutral', 'negative')),
    summary text,
    scenario text
);
CREATE TABLE IF NOT EXISTS turns (
    id bigserial PRIMARY KEY,
    call_id text NOT NULL REFERENCES calls(id),
    role text NOT NULL CHECK (role IN ('caller', 'agent', 'tool')),
    text text NOT NULL,
    at timestamptz NOT NULL DEFAULT now(),
    -- agent turns: end of caller speech to first agent audio, and its parts
    latency_ms integer,
    eou_ms integer,
    llm_ttft_ms integer,
    tts_ttfb_ms integer
);
CREATE INDEX IF NOT EXISTS turns_call ON turns (call_id, id);
CREATE TABLE IF NOT EXISTS bookings (
    id text PRIMARY KEY,
    call_id text REFERENCES calls(id),
    start_at timestamptz NOT NULL,
    minutes integer NOT NULL CHECK (minutes > 0),
    service text NOT NULL,
    name text NOT NULL,
    phone text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);
"""


def connect() -> psycopg.Connection:
    return psycopg.connect(config.DATABASE_URL, autocommit=True, row_factory=dict_row)


def migrate() -> None:
    with connect() as c:
        c.execute("SELECT pg_advisory_lock(5051)")
        c.execute(SCHEMA)
        c.execute("SELECT pg_advisory_unlock(5051)")


def start_call(call_id: str, direction: str, caller: str | None, scenario: str | None = None) -> None:
    with connect() as c:
        c.execute(
            "INSERT INTO calls (id, direction, caller, scenario) VALUES (%s, %s, %s, %s) ON CONFLICT (id) DO NOTHING",
            (call_id, direction, caller, scenario),
        )


def add_turn(call_id: str, role: str, text: str, **latency: int | None) -> None:
    with connect() as c:
        c.execute(
            "INSERT INTO turns (call_id, role, text, latency_ms, eou_ms, llm_ttft_ms, tts_ttfb_ms) VALUES (%s, %s, %s, %s, %s, %s, %s)",
            (
                call_id,
                role,
                text,
                latency.get("latency_ms"),
                latency.get("eou_ms"),
                latency.get("llm_ttft_ms"),
                latency.get("tts_ttfb_ms"),
            ),
        )


def end_call(call_id: str, outcome: str, sentiment: str | None, summary: str | None) -> None:
    with connect() as c:
        c.execute(
            "UPDATE calls SET ended_at = now(), outcome = coalesce(outcome, %s), sentiment = %s, summary = %s WHERE id = %s",
            (outcome, sentiment, summary, call_id),
        )


def set_outcome(call_id: str, outcome: str) -> None:
    with connect() as c:
        c.execute("UPDATE calls SET outcome = %s WHERE id = %s", (outcome, call_id))


def save_booking(call_id: str, b) -> None:
    with connect() as c:
        c.execute(
            "INSERT INTO bookings (id, call_id, start_at, minutes, service, name, phone) VALUES (%s, %s, %s, %s, %s, %s, %s) ON CONFLICT DO NOTHING",
            (b.id, call_id, b.start, b.minutes, b.service, b.name, b.phone),
        )


def dumps(x) -> str:
    return json.dumps(x, default=str)
