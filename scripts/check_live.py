"""Try every Sarvam API the app needs, once, with your real key. Run: python scripts/check_live.py
Uses a few credits. Saves live-check.wav in data/ so you can listen."""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app import config, media  # noqa: E402
from app.sarvam import Sarvam, written_in  # noqa: E402


async def main():
    if config.PRACTICE:
        sys.exit("No key found. Put SARVAM_API_KEY in .env first.")
    api, voice, ok = Sarvam(), "shubh_hi_stories_mixed", True
    config.DATA.mkdir(exist_ok=True)
    raw, wav, stt = (config.DATA / f"live-check{x}" for x in (".raw", ".wav", "-16k.wav"))

    async def speak():
        raw.write_bytes(await api.speak("मैंने कहा था, यहीं रुको!", "hi-IN", voice, "angry"))
        media.to_wav(raw, wav, media.RATE)
        media.to_wav(raw, stt, 16000)
        return f"saved {wav}"

    async def hear():
        r = await api.transcribe(stt.read_bytes())
        assert r["words"], "no word times came back"
        return r["transcript"]

    async def feel():
        p = await api.decide("I told you to stay here!", "", "", "much louder than the other lines, fast")
        return ", ".join(f"{k} {v:.0%}" for k, v in sorted(p.items(), key=lambda x: -x[1])[:3])

    async def write():
        line = [{"text": "I told you to stay here!", "feeling": "angry", "start": 0, "end": 2}]
        out = []
        for code, name in config.LANGUAGES.items():
            if code != "en-IN":
                out.append(f"\n        {name}: {(await api.adapt(line, code))[0]}")
        return "".join(out)

    async def fallback():
        text = await api.translate("I told you to stay here!", "ta-IN")
        assert written_in(text, "ta-IN"), f"not Tamil: {text}"
        return text

    for name, step in (("Bulbul (voice)", speak), ("Saaras (listening)", hear),
                       ("Prism (feeling)", feel), ("Mayura (backup translator)", fallback),
                       ("Sarvam 105B (script)", write)):
        try:
            print(f"ok    {name}: {await step()}")
        except Exception as e:
            ok = False
            print(f"FAIL  {name}: {e!r}")
    print("Feeling tags are", "on" if config.TTS_EXPRESSIVE else "OFF: set SARVAM_TTS_EXPRESSIVE=1 for an expressive model")
    sys.exit(0 if ok else 1)


asyncio.run(main())
