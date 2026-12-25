"""Hears a feeling in the voice alone, without knowing the words.

A small neural network, trained on acted speech by scripts/train_listener.py. Each line is
judged on its own and against the other lines in the clip, because "loud" only means
something next to how that person usually talks. Runs in numpy, in milliseconds."""
import json
from pathlib import Path

import numpy as np

HEARD = ["plain", "afraid", "angry", "happy", "sad"]
# Loudness, brightness and overall tone depend on the microphone and room as much as on the
# speaker, so the model only sees how they change between the lines of one clip.
MICROPHONE = [0, 9, *range(12, 24)]
_MODEL = Path(__file__).with_name("listener.json")


def _bank(rate, size, n=24):
    mel = lambda f: 2595 * np.log10(1 + f / 700)
    edges = 700 * (10 ** (np.linspace(mel(80), mel(7600), n + 2) / 2595) - 1)
    f = np.fft.rfftfreq(size, 1 / rate)
    up = (f - edges[:-2, None]) / np.diff(edges)[:-1, None]
    down = (edges[2:, None] - f) / np.diff(edges)[1:, None]
    return np.clip(np.minimum(up, down), 0, None)


def features(x: np.ndarray, rate: int = 16000) -> np.ndarray:
    size, hop = int(rate * .04), int(rate * .01)
    if len(x) < size * 4:
        x = np.pad(x, (0, size * 4 - len(x)))
    fr = np.lib.stride_tricks.sliding_window_view(x, size)[::hop]
    fr = fr - fr.mean(1, keepdims=True)
    db = 20 * np.log10(np.sqrt((fr ** 2).mean(1)) + 1e-5)
    on = db > db.max() - 30
    a, b = np.flatnonzero(on)[[0, -1]]
    fr, db, on = fr[a:b + 1], db[a:b + 1], on[a:b + 1]
    # Pitch, by autocorrelation
    ac = np.fft.irfft(np.abs(np.fft.rfft(fr, size * 2)) ** 2)[:, :size]
    ac /= ac[:, :1] + 1e-9
    lo, hi = rate // 500, rate // 65
    part = ac[:, lo:hi]
    top = part.max(1)
    lag = (part >= top[:, None] * .92).argmax(1) + lo  # the first strong peak avoids octave errors
    ok = (top > .5) & on
    semi = 12 * np.log2(rate / lag[ok] / 100) if ok.sum() > 4 else np.zeros(5)
    q = np.percentile(semi, [10, 50, 90])
    def slope(v):
        return float(np.polyfit(np.linspace(-1, 1, len(v)), v, 1)[0]) if len(v) > 4 else 0.
    # Tone of voice: pressed voices carry more high frequencies than relaxed ones
    p = np.abs(np.fft.rfft(fr * np.hanning(size))) ** 2 + 1e-10
    f = np.fft.rfftfreq(size, 1 / rate)
    tilt = 10 * np.log10(p[:, (f > 1000) & (f < 4000)].sum(1) / p[:, (f > 80) & (f <= 1000)].sum(1))
    # Tone is measured only while the voice sounds, and with a floor, so that hiss or perfect
    # silence between words can't be mistaken for a feeling.
    say = ok if ok.sum() > 4 else on
    logmel = np.log(p @ _bank(rate, size).T + 1e-9)[say]
    logmel = np.maximum(logmel, logmel.max() - 9)
    n = logmel.shape[1]
    dct = np.cos(np.pi / n * (np.arange(n) + .5) * np.arange(1, 13)[:, None])
    cep = logmel @ dct.T / n
    smooth = np.convolve(db, np.ones(7) / 7, "same")
    beats = ((smooth[1:-1] > smooth[:-2]) & (smooth[1:-1] >= smooth[2:]) & (smooth[1:-1] > db.max() - 18)).sum()
    return np.concatenate([[
        db[on].mean(), q[1], q[2] - q[0], semi.std(), q[2], slope(semi), ok.sum() / max(on.sum(), 1),
        db[on].std(), slope(db), tilt[say].mean(), tilt[say].std(), beats / (len(db) * .01)], cep.mean(0), cep.std(0)]).astype(np.float64)


def inputs(clip: np.ndarray) -> np.ndarray:
    """One row per line: the line itself, then how it differs from the clip's average."""
    return np.hstack([np.delete(clip, MICROPHONE, 1), clip - clip.mean(0),
                      np.full((len(clip), 1), min(len(clip), 6) / 6)])


class Listener:
    def __init__(self, path: Path = _MODEL):
        m = json.loads(path.read_text())
        self.mean, self.scale = np.array(m["mean"]), np.array(m["scale"])
        self.nets = [[(np.array(w), np.array(b)) for w, b in net] for net in m["nets"]]

    def __call__(self, clip: np.ndarray) -> np.ndarray:
        x = np.clip((inputs(clip) - self.mean) / self.scale, -3, 3)
        out = 0
        for net in self.nets:
            h = x
            for w, b in net[:-1]:
                h = np.maximum(h @ w + b, 0)
            z = h @ net[-1][0] + net[-1][1]
            e = np.exp(z - z.max(1, keepdims=True))
            out = out + e / e.sum(1, keepdims=True)
        return out / len(self.nets)
