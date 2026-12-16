"""Settings from the environment, with local compose defaults."""

import os

DATABASE_URL = os.environ.get("DATABASE_URL", "postgresql://voice:voice@127.0.0.1:54510/voice")
LIVEKIT_URL = os.environ.get("LIVEKIT_URL", "ws://127.0.0.1:7880")
LIVEKIT_API_KEY = os.environ.get("LIVEKIT_API_KEY", "devkey")
LIVEKIT_API_SECRET = os.environ.get("LIVEKIT_API_SECRET", "secret-for-local-dev-only-0123456789")
# OpenAI-compatible endpoints: Speaches (faster-whisper + Kokoro) and Ollama locally.
STT_URL = os.environ.get("STT_URL", "http://127.0.0.1:8060/v1")
STT_MODEL = os.environ.get("STT_MODEL", "Systran/faster-whisper-small.en")
TTS_URL = os.environ.get("TTS_URL", "http://127.0.0.1:8060/v1")
TTS_MODEL = os.environ.get("TTS_MODEL", "speaches-ai/Kokoro-82M-v1.0-ONNX")
TTS_VOICE = os.environ.get("TTS_VOICE", "af_heart")
LLM_URL = os.environ.get("LLM_URL", "http://127.0.0.1:11440/v1")
LLM_MODEL = os.environ.get("LLM_MODEL", "qwen3.5:4b")
CALDAV_URL = os.environ.get("CALDAV_URL", "http://127.0.0.1:5232/")
CALDAV_USER = os.environ.get("CALDAV_USER", "clinic")
CALDAV_PASSWORD = os.environ.get("CALDAV_PASSWORD", "clinic-local-only")
HANDOFF_WEBHOOK = os.environ.get("HANDOFF_WEBHOOK", "http://127.0.0.1:8098/handoff")
