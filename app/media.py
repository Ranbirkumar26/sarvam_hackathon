"""Everything that touches audio samples or ffmpeg."""
import json
import subprocess
import wave
from pathlib import Path

import numpy as np

RATE = 24000
# Only real media containers. Playlist formats (HLS, concat) can make ffmpeg read other
# files or URLs, so they are refused before anything is decoded.
SAFE_IN = ["-protocol_whitelist", "file,pipe",
           "-format_whitelist", "mov,matroska,webm,wav,mp3,ogg,flac,aac"]


class MediaError(Exception):
    """The message is shown to the person using the app."""


def _run(args, timeout=120):
    try:
        return subprocess.run(args, capture_output=True, timeout=timeout, check=True).stdout
    except subprocess.TimeoutExpired:
        raise MediaError("That file took too long to read. Try a shorter clip.")
    except subprocess.CalledProcessError as e:
        raise MediaError("That file couldn't be read. Use MP4, MOV, WebM, MP3 or WAV.") from e


def probe(path: Path) -> dict:
    info = json.loads(_run(["ffprobe", "-v", "error", *SAFE_IN, "-show_entries",
                            "format=duration:stream=codec_type:stream_disposition=attached_pic",
                            "-of", "json", str(path)], 30))
    streams = info.get("streams", [])
    if not any(s.get("codec_type") == "audio" for s in streams):
        raise MediaError("That clip has no sound, so there is nothing to dub.")
    video = any(s.get("codec_type") == "video" and not s.get("disposition", {}).get("attached_pic")
                for s in streams)
    try:
        seconds = float(info["format"]["duration"])
    except (KeyError, ValueError):
        seconds = 0.0  # browser recordings often omit it; measured after decoding
    return {"seconds": seconds, "video": video}


def to_wav(src: Path, dst: Path, rate: int, limit: float | None = None):
    _run(["ffmpeg", "-y", "-v", "error", *SAFE_IN, "-i", str(src), "-vn", "-ac", "1",
          "-ar", str(rate), *(["-t", str(limit)] if limit else []), "-c:a", "pcm_s16le", str(dst)])


def read(path: Path) -> tuple[np.ndarray, int]:
    with wave.open(str(path), "rb") as w:
        data = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2")
        return data.astype(np.float32) / 32768, w.getframerate()


def write(path: Path, samples: np.ndarray, rate: int = RATE):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(rate)
        w.writeframes((np.clip(samples, -1, 1) * 32767).astype("<i2").tobytes())


def delivery(x: np.ndarray, rate: int, words: int) -> dict:
    """Measure how a line was said: loudness, pitch, speed and how much voice is in it."""
    size, hop = int(rate * 0.04), int(rate * 0.02)
    if len(x) < size:
        return {"db": -60.0, "pitch": 0.0, "voiced": 0.0, "speed": 0.0}
    frames = np.lib.stride_tricks.sliding_window_view(x, size)[::hop]
    rms = np.sqrt((frames ** 2).mean(1)) + 1e-6
    loud = frames[rms > max(rms.max() * 0.15, 1e-4)]
    if not len(loud):
        return {"db": -60.0, "pitch": 0.0, "voiced": 0.0, "speed": 0.0}
    loud = loud - loud.mean(1, keepdims=True)
    spec = np.fft.rfft(loud, size * 2)
    ac = np.fft.irfft(np.abs(spec) ** 2)[:, :size]
    ac /= ac[:, :1] + 1e-9
    lo, hi = rate // 400, rate // 70
    peak = ac[:, lo:hi].argmax(1) + lo
    voiced = ac[np.arange(len(ac)), peak] > 0.45
    return {
        "db": round(float(20 * np.log10(np.sqrt((loud ** 2).mean()) + 1e-6)), 1),
        "pitch": round(float(np.median(rate / peak[voiced])), 0) if voiced.any() else 0.0,
        "voiced": round(float(voiced.mean()), 2),
        "speed": round(words / (len(x) / rate), 1),
    }


def describe(d: dict, others: list[dict]) -> str:
    """Turn measurements into words, compared with the rest of the clip."""
    notes = []
    if others:
        gap = d["db"] - float(np.median([o["db"] for o in others]))
        if abs(gap) >= 4:
            notes.append(("much " if abs(gap) >= 9 else "") + ("louder" if gap > 0 else "quieter")
                         + " than the other lines")
        pitches = [o["pitch"] for o in others if o["pitch"]]
        if pitches and d["pitch"]:
            ratio = d["pitch"] / float(np.median(pitches))
            if ratio > 1.2 or ratio < 0.83:
                notes.append(("higher" if ratio > 1 else "lower") + " pitched than the other lines")
    if d["voiced"] < 0.3:
        notes.append("breathy, with almost no voice in it, like a whisper")
    if d["speed"] > 3.8:
        notes.append("fast")
    elif 0 < d["speed"] < 1.4:
        notes.append("slow")
    return ", ".join(notes) or "similar to the other lines"


def _tempo(src: Path, factor: float) -> np.ndarray:
    raw = _run(["ffmpeg", "-v", "error", "-i", str(src), "-af", f"atempo={factor:.4f}",
                "-ac", "1", "-ar", str(RATE), "-f", "s16le", "-"])
    return np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768


def trim(x: np.ndarray, floor=0.004) -> np.ndarray:
    keep = np.flatnonzero(np.abs(x) > floor)
    if not len(keep):
        return x[:0]
    pad = int(RATE * 0.03)
    return x[max(0, keep[0] - pad): keep[-1] + pad]


def lay_out(lines: list[dict], clips: list[Path], seconds: float, out: Path) -> list[str]:
    """Place each spoken line at its original time. Returns 'ok', 'fast' or 'long' per line."""
    track = np.zeros(int(seconds * RATE) + 1, np.float32)
    cursor, notes = 0.0, []
    for i, (line, clip) in enumerate(zip(lines, clips)):
        begin = max(line["start"], cursor)
        stop = lines[i + 1]["start"] if i + 1 < len(lines) else seconds
        slot = max(stop - begin - 0.04, 0.3)
        x = trim(read(clip)[0])
        factor, note = len(x) / RATE / slot, "ok"
        if factor > 1.02:
            note = "long" if factor > 1.3 else "fast"
            x = trim(_tempo(clip, min(factor, 1.3)))
        at = int(begin * RATE)
        x = x[: max(len(track) - at, 0)].copy()
        fade = min(len(x), 240)
        if fade:
            x[-fade:] *= np.linspace(1, 0, fade)
        track[at: at + len(x)] += x
        cursor = begin + len(x) / RATE + 0.04
        notes.append(note)
    write(out, track)
    return notes


def export(video: Path | None, track: Path, out: Path):
    """The file people download: the original picture with the new voice."""
    if video is None:
        _run(["ffmpeg", "-y", "-v", "error", "-i", str(track), "-c:a", "aac", "-b:a", "160k", str(out)])
        return
    _run(["ffmpeg", "-y", "-v", "error", *SAFE_IN, "-i", str(video), "-i", str(track),
          "-map", "0:v:0", "-map", "1:a", "-vf", "scale='min(1280,iw)':-2", "-c:v", "libx264",
          "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p", "-c:a", "aac",
          "-b:a", "160k", "-shortest", "-movflags", "+faststart", str(out)], 240)
