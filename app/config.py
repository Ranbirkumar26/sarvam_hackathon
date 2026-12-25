import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _load_env():
    path = ROOT / ".env"
    if path.exists():
        for raw in path.read_text().splitlines():
            key, sep, value = raw.strip().partition("=")
            if sep and not key.startswith("#"):
                os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


_load_env()

API_KEY = os.environ.get("SARVAM_API_KEY", "")
PRACTICE = not API_KEY  # no key: run with placeholder sound, clearly labelled in the UI
TTS_MODEL = os.environ.get("SARVAM_TTS_MODEL") or "bulbul:v4-flash"
TTS_EXPRESSIVE = os.environ.get("SARVAM_TTS_EXPRESSIVE", "0") == "1"
DATA = Path(os.environ.get("DATA_DIR") or ROOT / "data")

MAX_SECONDS = 30.0  # Saaras REST limit per request
MAX_BYTES = 40 * 1024 * 1024
MAX_JOBS_PER_HOUR = int(os.environ.get("MAX_JOBS_PER_HOUR") or 6)
MAX_JOBS_PER_DAY = int(os.environ.get("MAX_JOBS_PER_DAY") or 60)
KEEP_HOURS = 6

LANGUAGES = {
    "hi-IN": "Hindi", "bn-IN": "Bengali", "ta-IN": "Tamil", "te-IN": "Telugu",
    "mr-IN": "Marathi", "gu-IN": "Gujarati", "kn-IN": "Kannada", "ml-IN": "Malayalam",
    "pa-IN": "Punjabi", "od-IN": "Odia", "en-IN": "English",
}
VOICES = {
    "shubh_hi_stories_mixed": "Shubh, storyteller",
    "ashok_hi_character": "Ashok, character",
    "mukul_hi_suspense": "Mukul, suspense",
    "mohit_hi_conversational": "Mohit, everyday",
    "aparna_en_companion": "Aparna, warm",
    "ritu_hi_conversation": "Ritu, everyday",
    "simran_hi_conversation": "Simran, everyday",
}
