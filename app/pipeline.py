"""One dub, from upload to finished tracks."""
import asyncio
import json
import re
import shutil
from pathlib import Path

from . import config, media
from .feelings import clean

END = re.compile(r"[.!?।॥…]+[\"'”’)]*$")
PAUSE = 0.55  # a gap this long starts a new line even without punctuation


def split_lines(words: list[dict], seconds: float) -> list[dict]:
    """Group timed words into lines an actor would say in one breath."""
    lines, now, last = [], [], 0.0
    for w in words:
        # Saaras returns null times for words it couldn't place; borrow the neighbour's.
        start = w["start"] if w.get("start") is not None else last
        end = w["end"] if w.get("end") is not None else start
        text = clean(w["text"])
        if not text:
            continue
        # "Wait! Come back!" said in one go is one line; a one-word line with a pause stands alone.
        ended = now and END.search(now[-1][0]) and (len(now) > 1 or start - last > 0.25)
        if now and (start - last > PAUSE or ended or len(now) >= 22):
            lines.append(now)
            now = []
        now.append((text, start, max(end, start)))
        last = max(end, start)
    if now:
        lines.append(now)
    return [{"text": " ".join(w[0] for w in l), "start": round(l[0][1], 3),
             "end": round(min(max(l[-1][2], l[0][1] + 0.3), seconds), 3), "words": len(l)} for l in lines]


def choose(probabilities: dict) -> tuple[str, float]:
    feeling = max(probabilities, key=probabilities.get)
    confidence = probabilities[feeling]
    # An unsure guess performed loudly is worse than a plain reading.
    return (feeling, confidence) if confidence >= 0.35 else ("plain", confidence)


class Job:
    def __init__(self, folder: Path, state: dict):
        self.folder, self.state, self.lock = folder, state, asyncio.Lock()

    def save(self):
        tmp = self.folder / "job.tmp"
        tmp.write_text(json.dumps(self.state, ensure_ascii=False))
        tmp.replace(self.folder / "job.json")

    def step(self, name):
        self.state["step"] = name
        self.save()

    async def run(self, api):
        s, work = self.state, asyncio.to_thread
        src = self.folder / "source"
        self.step("listening")
        await work(media.to_wav, src, self.folder / "stt.wav", 16000, config.MAX_SECONDS)
        await work(media.to_wav, src, self.folder / "original.wav", media.RATE, config.MAX_SECONDS)
        sound, rate = await work(media.read, self.folder / "stt.wav")
        s["seconds"] = round(len(sound) / rate, 3)
        if s["seconds"] < 0.5:
            raise media.MediaError("That clip is too short to dub.")
        heard = await api.transcribe((self.folder / "stt.wav").read_bytes())
        lines = split_lines(heard.get("words") or [], s["seconds"])
        if not lines:
            raise media.MediaError("No speech was found in that clip. Try one with a clear voice.")
        s["heard"] = heard.get("language_code")

        self.step("feeling")
        for l in lines:
            l["delivery"] = await work(media.delivery, sound[int(l["start"] * rate):int(l["end"] * rate)],
                                       rate, l.pop("words"))
        for i, l in enumerate(lines):
            l["how"] = media.describe(l["delivery"], [o["delivery"] for o in lines[:i] + lines[i + 1:]])
        votes = await asyncio.gather(*(api.decide(
            l["text"], lines[i - 1]["text"] if i else "",
            lines[i + 1]["text"] if i + 1 < len(lines) else "", l["how"]) for i, l in enumerate(lines)))
        for l, p in zip(lines, votes):
            l["feeling"], l["confidence"] = choose(p)
            l["sound"] = "none"

        self.step("writing")
        for l, text in zip(lines, await api.adapt(lines, config.LANGUAGES[s["language"]])):
            l["dub"] = text
        s["lines"] = lines

        self.step("speaking")
        await self.speak_lines(api, range(len(lines)))
        self.step("mixing")
        await self.mix()
        s["status"] = "done"
        self.step("done")

    async def speak_lines(self, api, indexes, flat=True):
        """Record the lines. A plain line sounds the same in both tracks, so it is paid for once."""
        lines = self.state["lines"]
        plain = [i for i in indexes if lines[i]["feeling"] == "plain" and lines[i]["sound"] == "none"]
        await asyncio.gather(*(self.speak(api, i, flat=True) for i in indexes if flat),
                             *(self.speak(api, i) for i in indexes if i not in plain))
        for i in plain:
            shutil.copyfile(self.folder / f"raw-flat-{i}.wav", self.folder / f"raw-feel-{i}.wav")

    async def speak(self, api, i, flat=False):
        l, s = self.state["lines"][i], self.state
        args = {} if flat else {"feeling": l["feeling"], "sound": l["sound"]}
        audio = await api.speak(l["dub"], s["language"], s["voice"], **args)
        raw = self.folder / f"raw-{'flat' if flat else 'feel'}-{i}"
        raw.write_bytes(audio)
        # Decode through ffmpeg so any sample rate or header the API sends is handled.
        await asyncio.to_thread(media.to_wav, raw, raw.with_suffix(".wav"), media.RATE)

    async def mix(self):
        s, f = self.state, self.folder
        for kind, name in (("flat", "flat.wav"), ("feel", "feeling.wav")):
            clips = [f / f"raw-{kind}-{i}.wav" for i in range(len(s["lines"]))]
            notes = await asyncio.to_thread(media.lay_out, s["lines"], clips, s["seconds"], f / name)
        for l, note in zip(s["lines"], notes):
            l["fit"] = note
        await asyncio.to_thread(media.export, f / "source" if s["video"] else None,
                                f / "feeling.wav", f / ("dub.mp4" if s["video"] else "dub.m4a"))
        s["version"] = s.get("version", 0) + 1

    async def edit(self, api, i, change: dict):
        async with self.lock:
            l = self.state["lines"][i]
            before = dict(l)
            try:
                text_changed = change.get("dub", l["dub"]) != l["dub"]
                l.update(change)
                if "feeling" in change:
                    l["confidence"] = None  # chosen by a person
                await self.speak_lines(api, [i], flat=text_changed)
                await self.mix()
            except Exception:
                l.clear()
                l.update(before)
                raise
            finally:
                self.save()


