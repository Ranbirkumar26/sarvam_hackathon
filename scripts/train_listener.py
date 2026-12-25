"""Train app/listener.json from CREMA-D (Cao et al., 2014; Open Database License).
https://github.com/CheyneyComputerScience/CREMA-D

    pip install scikit-learn
    python scripts/train_listener.py path/to/AudioWAV

A fifth of the actors are never trained on, and all reported scores come from them."""
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app import listen, media  # noqa: E402

TAG = {"NEU": "plain", "FEA": "afraid", "ANG": "angry", "HAP": "happy", "SAD": "sad"}
HOLD = {"1064"}  # the actor in our own test clip


def one(job):
    """Measure a line. With a seed, first make it sound like another microphone and room."""
    path, seed = job
    x, rate = media.read(path)
    if seed is None:
        return listen.features(x, rate)
    rng = np.random.default_rng(seed)
    spec, f = np.fft.rfft(x), np.fft.rfftfreq(len(x), 1 / rate)
    curve = np.interp(np.log(f + 1), np.log([1, 120, 400, 1000, 2500, 5000, 8000]), rng.normal(0, 5, 7))
    x = np.fft.irfft(spec * 10 ** (curve / 20), len(x))
    x += rng.normal(0, np.sqrt((x ** 2).mean()) * 10 ** (-rng.uniform(15, 45) / 20), len(x))
    return listen.features(x.astype(np.float32), rate)


def clips(F, y, actor, who, rounds, rng, size=None):
    """Pretend clips: 1 to 6 lines by one actor, in one or several feelings."""
    X, Y = [], []
    for _ in range(rounds):
        for a in who:
            pool = rng.permutation(np.flatnonzero(actor == a))
            while len(pool):
                k = size or rng.integers(1, 7)
                take, pool = pool[:k], pool[k:]
                if size is None and rng.random() < .3:  # the whole clip in one feeling
                    take = rng.choice(np.flatnonzero((actor == a) & (y == y[take[0]])), k)
                X.append(listen.inputs(F[take])), Y.append(y[take])
    return np.vstack(X), np.concatenate(Y)


def main(folder):
    from sklearn.neural_network import MLPClassifier
    files = [f for f in sorted(Path(folder).glob("*.wav")) if f.stem.split("_")[2] in TAG and f.stat().st_size > 5000]
    with ProcessPoolExecutor() as ex:
        F = np.array(list(ex.map(one, [(f, None) for f in files], chunksize=40)))
        # Every actor gets a different "phone": one seed per actor, so a clip shares one microphone.
        G = np.array(list(ex.map(one, [(f, int(f.stem[:4])) for f in files], chunksize=40)))
    y = np.array([listen.HEARD.index(TAG[f.stem.split("_")[2]]) for f in files])
    actor = np.array([f.stem[:4] for f in files])
    rng = np.random.default_rng(7)
    names = [a for a in rng.permutation(sorted(set(actor))) if a not in HOLD]
    test = sorted(names[: len(names) // 5]) + sorted(HOLD)
    train = sorted(set(names) - set(test))
    X, Y = map(np.concatenate, zip(clips(F, y, actor, train, 6, rng), clips(G, y, actor, train, 6, rng)))
    mean, scale = X.mean(0), X.std(0) + 1e-6
    nets = []
    for seed in range(3):
        m = MLPClassifier((64,), alpha=3., learning_rate_init=1.5e-3, batch_size=512, max_iter=14, random_state=seed)
        m.fit(np.clip((X - mean) / scale, -3, 3), Y)
        nets.append([[w.round(4).tolist(), b.round(4).tolist()] for w, b in zip(m.coefs_, m.intercepts_)])
    out = Path(listen._MODEL)
    out.write_text(json.dumps({"source": "CREMA-D, Open Database License", "mean": mean.round(5).tolist(),
                               "scale": scale.round(5).tolist(), "nets": nets}))
    net = listen.Listener()
    print(f"{len(files)} lines. Trained on {len(train)} actors, tested on {len(test)} others. Guessing scores 20%.")
    for room, H in (("studio", F), ("other microphones", G)):
        for k in (1, 3, 5):
            hit, seen = np.zeros((5, 5)), []
            for _ in range(5):
                for a in test:
                    pool = rng.permutation(np.flatnonzero(actor == a))
                    for i in range(0, len(pool) - k + 1, k):
                        p = net(H[pool[i:i + k]])
                        for row, t in zip(p, y[pool[i:i + k]]):
                            hit[t, row.argmax()] += 1
                            seen.append((row.max(), row.argmax() == t))
            s = np.array(seen, float)
            sure = s[s[:, 0] >= .6]
            print(f"{room}, clips of {k}: {np.trace(hit) / hit.sum():.0%} right; when at least 60% sure "
                  f"({len(sure) / len(s):.0%} of lines): {sure[:, 1].mean():.0%} right")
    print("rows are the truth:", listen.HEARD)
    print((hit / hit.sum(1, keepdims=True)).round(2))


if __name__ == "__main__":
    main(sys.argv[1])
