# AI Voice Receptionist: answers calls, books appointments, hands over to a person

Showcase project. Northside Dental is a fictional clinic; callers are simulated. A phone receptionist on LiveKit Agents. It answers questions from the clinic's facts, books into a CalDAV calendar, confirms appointments by outbound call, and puts callers through to the front desk when they ask. Every call is logged with its transcript, outcome, sentiment and per-turn latency.

- **LiveKit Agents 1.9** on a self-hosted LiveKit server; phone leg through LiveKit SIP and a Twilio Elastic SIP trunk (production)
- **Runs fully local**: faster-whisper (STT), qwen3.5:4b on Ollama (LLM), Kokoro (TTS), all behind OpenAI-compatible APIs
- **Cloud switch** (`PROVIDERS=cloud`): Deepgram nova-3, Claude Haiku 5.5, ElevenLabs
- **Tools**: free slots (opening hours, lunch, bank holidays, overlaps), booking with a re-check, handover
- **Guards in code, not the prompt**: no booking under a name or number the caller never said; no handover for questions the facts answer
- **Dashboard** (React, shadcn/ui): calls, transcripts, latency bars, bookings, outbound reminder calls
- **AWS Terraform**: LiveKit on EC2 (UDP media), agents and API on Fargate, RDS, ALB + WAF

![Call detail: transcript, tool calls, guard refusals, per-turn latency](docs/screenshots/02-call-detail.png)

## Results

Local, one RTX 5060 Ti.

| Check | Result |
|---|---|
| Simulated phone calls over real audio (3 bookings, 3 FAQ, 2 handovers) | **8 of 8** pass: each booking under the caller's own number, each FAQ answer contains the fact, each handover reached |
| What the caller hears: end of their line to the first agent sound | p50 **4.0 s**, p95 **6.1 s** (20 turns; earlier run p50 3.3 s; rerun 2026-12-18 p50 4.5 s, p95 5.7 s) |
| Tests | **19 of 19**: 5 text-mode agent tests on the real LLM (booking, FAQ, handover), guards, slot rules, CalDAV against Radicale; the agent tests passed 3 runs in a row |
| Terraform | `validate` passes |

Where the caller's wait goes (medians, `scripts/latency_breakdown.py`, final run):

| Step | ms |
|---|---|
| Caller stops, VAD calls end of speech (0.4 s silence window) | 388 |
| Transcript (faster-whisper) and endpointing | 561 |
| LLM to first agent audio: first sentence, tool round trips, TTS | 3,007 |
| Audio back to the caller (WebRTC, playout) | 108 |

The LLM's first token takes 118 ms; the time goes to tool turns (two LLM rounds before any audio) and whole-sentence TTS. The cloud providers stream both. Their latency is not measured here because there are no keys yet.

## What testing found

Text-mode tests passed from the start; real calls did not:

1. The model booked as "John Smith" before asking the caller's name, then told the caller their own slot was taken. The simulator passed it because it only checked "booked". Now a booking counts only under the caller's number, and the booking tool refuses details the caller never said.
2. The model handed price and insurance questions to a person. The prompt rule did not hold on a 4B model; the transfer tool now answers from the facts instead.
3. It transferred after a finished booking and after "thanks, bye". Booking and transfer arrived in one step and ran in parallel, so a "booked" flag was not enough; the transfer tool now needs a request for a person, a complaint, or an open question.
4. It claimed the clinic was closed on a Tuesday, and the test date fell on Christmas Day. Bank holidays are now in the business rules, and the agent must check before it says "closed".
5. The dashboard's latency was a sum of three metrics and hid about 1.5 s per tool turn. It now stores the measured time from end of speech to first audio.
6. The first caller after a restart heard nothing (7 of 8 calls, 2026-12-18 rerun). A cold qwen3.5 load took 27 to 44 s, longer than the agent waits, and Ollama unloads an idle model after 5 minutes, so a quiet hour would do the same. The worker now loads the LLM, TTS and STT before it registers, and Ollama keeps the model loaded (`OLLAMA_KEEP_ALIVE=-1`); the rerun passed 8 of 8 from a cold start.

## How it works

See the bullets above and the diagrams below. Decisions: `docs/adr/` (pipeline, calendar, measurement and findings).

## Screenshots

<!-- gallery:screenshots:start -->
6 screenshots from local runs (showcase, not client data).

<table>
<tr><td width="50%" valign="top"><a href="docs/screenshots/01-calls.png"><img src="docs/screenshots/01-calls.png" alt="Calls with outcome, sentiment and reply time"></a><br><sub>Calls with outcome, sentiment and reply time</sub></td><td width="50%" valign="top"><a href="docs/screenshots/02-call-detail.png"><img src="docs/screenshots/02-call-detail.png" alt="Transcript, tool calls, guard refusals, per-turn latency"></a><br><sub>Transcript, tool calls, guard refusals, per-turn latency</sub></td></tr>
<tr><td width="50%" valign="top"><a href="docs/screenshots/03-bookings.png"><img src="docs/screenshots/03-bookings.png" alt="Bookings and outbound reminder calls"></a><br><sub>Bookings and outbound reminder calls</sub></td><td width="50%" valign="top"><a href="docs/screenshots/04-call-sim.png"><img src="docs/screenshots/04-call-sim.png" alt="8 simulated calls over real audio from a cold start: 3 booked, 3 answered, 2 handed over; p50 4.5 s to the first agent sound"></a><br><sub>8 simulated calls over real audio from a cold start: 3 booked, 3 answered, 2 handed over; p50 4.5 s to the first agent sound</sub></td></tr>
<tr><td width="50%" valign="top"><a href="docs/screenshots/05-latency-breakdown.png"><img src="docs/screenshots/05-latency-breakdown.png" alt="Where the caller's wait goes (medians): VAD 404 ms, STT and turn 587 ms, LLM and TTS 3,214 ms, audio out 115 ms"></a><br><sub>Where the caller's wait goes (medians): VAD 404 ms, STT and turn 587 ms, LLM and TTS 3,214 ms, audio out 115 ms</sub></td><td width="50%" valign="top"><a href="docs/screenshots/06-tests.png"><img src="docs/screenshots/06-tests.png" alt="19 tests: agent on the real LLM, guards, slot rules, CalDAV against Radicale"></a><br><sub>19 tests: agent on the real LLM, guards, slot rules, CalDAV against Radicale</sub></td></tr>
</table>
<!-- gallery:screenshots:end -->

## Architecture

<!-- gallery:architecture:start -->
Nine draw.io diagrams; source in `docs/diagrams/architecture.drawio`. Click for full size.

<table>
<tr><td width="33%" valign="top"><a href="docs/diagrams/1-context.png"><img src="docs/diagrams/1-context.png" alt="1. System context"></a><br><sub>1. System context</sub></td><td width="33%" valign="top"><a href="docs/diagrams/2-containers.png"><img src="docs/diagrams/2-containers.png" alt="2. Containers"></a><br><sub>2. Containers</sub></td><td width="33%" valign="top"><a href="docs/diagrams/3-deployment.png"><img src="docs/diagrams/3-deployment.png" alt="3. Deployment (AWS)"></a><br><sub>3. Deployment (AWS)</sub></td></tr>
<tr><td width="33%" valign="top"><a href="docs/diagrams/4-data-flow.png"><img src="docs/diagrams/4-data-flow.png" alt="4. Data flow"></a><br><sub>4. Data flow</sub></td><td width="33%" valign="top"><a href="docs/diagrams/5-sequence.png"><img src="docs/diagrams/5-sequence.png" alt="5. Sequence: a booking call"></a><br><sub>5. Sequence: a booking call</sub></td><td width="33%" valign="top"><a href="docs/diagrams/6-use-cases.png"><img src="docs/diagrams/6-use-cases.png" alt="6. Use cases"></a><br><sub>6. Use cases</sub></td></tr>
<tr><td width="33%" valign="top"><a href="docs/diagrams/7-modules.png"><img src="docs/diagrams/7-modules.png" alt="7. Modules"></a><br><sub>7. Modules</sub></td><td width="33%" valign="top"><a href="docs/diagrams/8-data-model.png"><img src="docs/diagrams/8-data-model.png" alt="8. ERD"></a><br><sub>8. ERD</sub></td><td width="33%" valign="top"><a href="docs/diagrams/9-state-machines.png"><img src="docs/diagrams/9-state-machines.png" alt="9. State machines"></a><br><sub>9. State machines</sub></td></tr>
</table>
<!-- gallery:architecture:end -->

## Run it

Needs Docker with an NVIDIA GPU, and uv.

```bash
docker compose up -d                                   # Postgres, LiveKit, Speaches (STT+TTS), Ollama, Radicale
curl -X POST localhost:8060/v1/models/Systran/faster-whisper-small.en
curl -X POST localhost:8060/v1/models/speaches-ai/Kokoro-82M-v1.0-ONNX
uv run python -m receptionist.agent start              # agent worker
uv run uvicorn receptionist.api:app --port 8070        # dashboard API
uv run python scripts/call_sim.py                      # 8 simulated calls -> artifacts/calls.json
cd web && npm ci && npx vite                           # dashboard on :5195
```

Local test values are in `.env.example`. Tests: `uv run pytest -q`.

## Cloud version

AWS Terraform in `deploy/terraform`: LiveKit on EC2 (UDP media), agents and API on Fargate, RDS, ALB + WAF. `validate` passes.

Cost (AWS eu-west-2, as sized in Terraform, list prices, before call minutes):

| Item | Per month |
|---|---|
| Fargate ARM: 2 agent workers (2 vCPU / 4 GB), 2 API tasks | about $130 |
| EC2 c7g.large for LiveKit + Elastic IP | about $60 |
| RDS PostgreSQL db.t4g.small Multi-AZ | about $50 |
| ALB, WAF, NAT gateway, CloudWatch, Secrets Manager | about $70 |
| **Total** | **about $310** |

Call minutes add the providers' per-minute prices: Twilio for the phone line, plus Deepgram, ElevenLabs and Claude in cloud mode. The local mode needs a GPU host instead.

## Decisions

<!-- gallery:decisions:start -->
- [0001. LiveKit Agents with a swappable STT, LLM and TTS](docs/adr/0001-livekit-agents-pipeline.md)
- [0002. Appointments through CalDAV](docs/adr/0002-calendar-behind-caldav.md)
- [0003. How the receptionist is measured](docs/adr/0003-measuring-a-voice-agent.md)
<!-- gallery:decisions:end -->

## Limits

- Not deployed: Terraform validates; `apply` needs AWS, a Twilio number and a SIP trunk.
- Cloud providers (Deepgram, ElevenLabs, Claude) are wired but not measured: no keys yet.
- Callers are simulated with a second TTS voice; real phone audio (8 kHz, noise) will be harder for STT.
- CI workflow is committed but has not run (GitHub Actions billing).
