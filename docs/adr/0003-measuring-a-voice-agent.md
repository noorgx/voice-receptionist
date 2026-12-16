# 0003. How the receptionist is measured

Date: 2026-12-16. Status: accepted.

Two levels:
- **Text mode** (`tests/test_agent_llm.py`): the LiveKit Agents test harness drives the agent with typed caller lines against the real LLM. It checks a booking lands in the calendar with the right day, time and name; that a FAQ answer contains the fact; that a request for a person calls `transfer_to_human`. Fast enough for every change.
- **Voice** (`scripts/call_sim.py`): a simulated caller joins a LiveKit room, speaks scripted lines in a different TTS voice and listens to the agent's audio.
  - Voice-to-voice latency is the time from the end of the caller's line to the first audible agent sound, as a caller hears it.
  - Each call is then checked against the expected outcome (booked with one booking row, answered with the fact in the transcript, or handed off).
- **After every call:** the same LLM writes a one-sentence summary and the caller's sentiment, shown in the dashboard.

## Findings from the first voice runs (2026-12-16)

The outcome-only check passed a call where the model booked as "John Smith" before asking for a name. Since then:
- A booking counts only under the caller's own phone number.
- The booking tool refuses a name or number the caller never said (guard on the transcript, not the prompt).
- The transfer tool refuses when the caller asked an FAQ question (it returns the fact instead), said goodbye, or already has a booking and did not ask for a person. The 4B model ignored the same rules in the prompt.
- Bank holidays are in the business rules; the model had invented a closure.
- The stored reply time is measured (VAD end of speech to first agent audio), not the sum of the three metrics, which hid about 1.5 s per tool turn. `scripts/latency_breakdown.py` lines the caller's clock up with the worker's state log.
