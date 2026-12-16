# 0001. LiveKit Agents with a swappable STT, LLM and TTS

Date: 2026-12-16. Status: accepted.

## Context
A phone receptionist needs to turn audio into an answer and back in about a second, call tools (calendar, handoff), and run the same way on a real phone line and in tests.

## Decision
- **Framework:** LiveKit Agents 1.9 (open source) on a self-hosted LiveKit server.
  - The phone leg in production: LiveKit SIP with a Twilio Elastic SIP trunk, so inbound and outbound calls land in a room like any test caller.
  - Turn handling: Silero VAD finds the end of a caller's turn; interruptions (barge-in) are handled by the framework.
- **Components behind OpenAI-compatible interfaces:**
  - Local: faster-whisper STT and Kokoro TTS through Speaches, qwen3.5:4b through Ollama with thinking off.
  - Production: Deepgram (STT), ElevenLabs (TTS), and Claude or OpenAI (LLM), each a constructor change in `build_session()`. Their keys are owner todos.
- **Measured per agent turn:** end-of-utterance delay, LLM time to first token and TTS time to first byte, from the framework's metrics events, stored with each turn. The simulated caller also measures the latency it actually hears.

## Rejected
- Vapi or Retell as the main build: hosted and quick, but the latency budget and the data stay on someone else's platform. They are the "hosted version" option for a client who wants no servers.
- A realtime speech-to-speech model: lower latency, but tool calls and a written transcript are harder to control, and it ties the build to one vendor.
