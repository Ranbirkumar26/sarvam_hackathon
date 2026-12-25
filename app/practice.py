"""Stand-in for Sarvam when there is no API key, so the app can be built and tested offline.
It makes placeholder tones, never speech, and the UI says so."""
import asyncio
import io
import wave

import numpy as np

SCRIPT = [
    ("Don't make a sound.", "whisper", "आवाज़ मत करना।"),
    ("Wait, did you hear that?", "afraid", "रुको... तुमने वो सुना?"),
    ("I told you to stay home!", "angry", "मैंने कहा था, घर पर रहो!"),
    ("Surprise! Happy birthday!", "happy", "सरप्राइज़! जन्मदिन मुबारक हो!"),
]


class Practice:
    async def transcribe(self, wav: bytes) -> dict:
        with wave.open(io.BytesIO(wav)) as w:
            seconds = w.getnframes() / w.getframerate()
        step, words = seconds / len(SCRIPT), []
        for i, (text, _, _) in enumerate(SCRIPT):
            parts = text.split()
            each = step * 0.75 / len(parts)
            words += [{"text": p, "start": i * step + j * each, "end": i * step + (j + 1) * each}
                      for j, p in enumerate(parts)]
        return {"transcript": " ".join(s[0] for s in SCRIPT), "words": words, "language_code": "en-IN"}

    async def decide(self, line, before, after, how) -> dict:
        from .feelings import FEELINGS
        pick = next((f for t, f, _ in SCRIPT if t == line), "plain")
        return {k: 0.86 if k == pick else 0.02 for k in FEELINGS}

    async def adapt(self, lines, language) -> list[str]:
        known = {t: hi for t, _, hi in SCRIPT}
        return [known.get(l["text"], l["text"]) if language == "Hindi" else l["text"] for l in lines]

    async def speak(self, text, language, voice, feeling="plain", sound="none") -> bytes:
        await asyncio.sleep(0.05)
        volume = {"whisper": 0.05, "shout": 0.5, "angry": 0.4}.get(feeling, 0.2)
        pitch = {"happy": 330, "sad": 150, "afraid": 300, "shout": 360}.get(feeling, 220)
        t = np.arange(int(24000 * max(0.6, len(text) * 0.05))) / 24000
        x = np.sin(2 * np.pi * pitch * t) * volume * np.abs(np.sin(2 * np.pi * 2 * t))
        buf = io.BytesIO()
        with wave.open(buf, "wb") as w:
            w.setnchannels(1), w.setsampwidth(2), w.setframerate(24000)
            w.writeframes((x * 32767).astype("<i2").tobytes())
        return buf.getvalue()
