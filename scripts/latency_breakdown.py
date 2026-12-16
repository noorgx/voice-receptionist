"""Where the caller's wait goes, per turn: lines up the simulated caller's wall clock (end of each
line, first agent sound) with the worker's state log (VAD end of speech, thinking, speaking).
Usage: python scripts/latency_breakdown.py <worker log> artifacts/calls.json"""

import json
import statistics
import sys
from pathlib import Path


def first(events: list[tuple[float, str, str]], who: str, state: str, after: float) -> float | None:
    return next((t for t, w, s in events if t > after and w == who and s == state), None)


def main(log_path: str, calls_path: str) -> dict:
    states: dict[str, list[tuple[float, str, str]]] = {}
    for line in Path(log_path).read_text(encoding="utf-8", errors="replace").splitlines():
        if '"message": "state"' not in line:
            continue
        try:
            r = json.loads(line)
        except json.JSONDecodeError:
            continue
        states.setdefault(r["call_id"], []).append((r["t"], r["who"], r["state"]))

    parts: dict[str, list[float]] = {k: [] for k in ("vad_end", "stt_and_turn", "llm_and_tts", "audio_out", "heard")}
    for call in json.loads(Path(calls_path).read_text())["calls"]:
        events = sorted(states.get(call["room"], []))
        for ln in call.get("lines", []):
            end, heard = ln["end"], ln["heard_ms"]
            vad = first(events, "user", "listening", end)
            think = first(events, "agent", "thinking", end)
            speak = first(events, "agent", "speaking", think or end)
            if not (heard and vad and think and speak):
                continue
            parts["vad_end"].append((vad - end) * 1000)  # caller stops -> VAD calls end of speech
            parts["stt_and_turn"].append((think - vad) * 1000)  # transcript + endpointing delay
            parts["llm_and_tts"].append((speak - think) * 1000)  # LLM (and tools) + first TTS audio
            parts["audio_out"].append(heard - (speak - end) * 1000)  # WebRTC out + playout
            parts["heard"].append(heard)
    return {k: {"median_ms": round(statistics.median(v)), "n": len(v)} for k, v in parts.items() if v}


if __name__ == "__main__":
    print(json.dumps(main(sys.argv[1], sys.argv[2]), indent=1))
