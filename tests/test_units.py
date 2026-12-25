import numpy as np
import pytest

from app import listen, media
from app.feelings import clean, perform
from app.pipeline import choose, split_lines


def words(*items):
    return [{"text": t, "start": a, "end": b} for t, a, b in items]


def test_lines_split_on_sentences_and_pauses():
    got = split_lines(words(("Come", 0, .3), ("here.", .3, .6), ("Now", .7, .9), ("then", 2.0, 2.3)), 5)
    assert [l["text"] for l in got] == ["Come here.", "Now", "then"]


def test_hindi_full_stop_ends_a_line():
    got = split_lines(words(("घर", 0, .3), ("चलो।", .3, .6), ("अभी", .65, .9), ("चलो", .9, 1.2)), 5)
    assert len(got) == 2


def test_quick_one_word_sentence_stays_with_the_next():
    assert len(split_lines(words(("Wait!", 0, .3), ("Come", .35, .5), ("back!", .5, .8)), 5)) == 1


def test_words_without_times_are_kept():
    got = split_lines([{"text": "a", "start": 1, "end": 1.2}, {"text": "b", "start": None, "end": None}], 5)
    assert got[0]["text"] == "a b" and got[0]["start"] == 1


def test_tags_in_text_cannot_reach_the_voice_model():
    assert perform("<shout>hello [LAUGH] </shout> there", "sad") == "<sad>hello there"
    assert "<" not in clean("a <break time='9s'/> b < c")


def test_sound_comes_after_the_feeling():
    assert perform("you came back", "happy", "laugh") == "<happy>[LAUGH] you came back"


NORMAL = {"voiced": .8}
FLAT_WORDS = {"plain": .8, "sad": .05, "angry": .05, "afraid": .05, "happy": .05}


def hear(**p):
    return {"plain": .05, "afraid": .05, "angry": .05, "happy": .05, "sad": .05, **p}


def test_a_loud_scared_line_is_scared_not_shouted():
    assert choose(hear(afraid=.8), FLAT_WORDS, NORMAL, 12)[0] == "afraid"


def test_a_quiet_sad_line_is_sad_not_whispered():
    assert choose(hear(sad=.8), FLAT_WORDS, {"voiced": .69}, -12)[0] == "sad"


def test_a_real_whisper_is_a_whisper():
    assert choose(hear(sad=.8), FLAT_WORDS, {"voiced": .1}, -8)[0] == "whisper"


def test_words_settle_a_close_call():
    close = hear(plain=.45, angry=.4)
    assert choose(close, FLAT_WORDS, NORMAL, 0)[0] == "plain"
    assert choose(close, {"angry": .9}, NORMAL, 0)[0] == "angry"


def test_unsure_guesses_are_read_plainly():
    assert choose(hear(plain=.2, sad=.21, angry=.2, happy=.19, afraid=.2), {}, NORMAL, 0)[0] == "plain"


def test_listener_gives_probabilities():
    x = np.random.default_rng(0).normal(0, .1, 16000).astype(np.float32)
    p = listen.Listener()(np.array([listen.features(x), listen.features(x[:300])]))
    assert p.shape == (2, 5) and np.allclose(p.sum(1), 1) and np.isfinite(p).all()


def test_whisper_and_voice_are_told_apart():
    rate = 16000
    t = np.arange(rate) / rate
    voice = sum(np.sin(2 * np.pi * 150 * k * t) / k for k in range(1, 8)) * .3
    breath = np.random.default_rng(1).normal(0, .02, rate)
    v, b = (media.delivery(x.astype(np.float32), rate, 3) for x in (voice, breath))
    assert v["voiced"] > .9 and abs(v["pitch"] - 150) < 5
    assert b["voiced"] < .3


def tone(path, seconds):
    t = np.arange(int(seconds * media.RATE)) / media.RATE
    media.write(path, (np.sin(2 * np.pi * 220 * t) * .3).astype(np.float32))
    return path


def test_dub_lands_on_the_original_times(tmp_path):
    lines = [{"start": 1.0}, {"start": 3.0}]
    notes = media.lay_out(lines, [tone(tmp_path / "a.wav", 1), tone(tmp_path / "b.wav", 1)], 5, tmp_path / "o.wav")
    x, r = media.read(tmp_path / "o.wav")
    loud = np.abs(x) > .05
    assert notes == ["ok", "ok"] and len(x) / r == pytest.approx(5, abs=.01)
    assert np.flatnonzero(loud)[0] / r == pytest.approx(1, abs=.05)
    assert not loud[int(2.2 * r):int(2.9 * r)].any() and loud[int(3.1 * r):int(3.8 * r)].any()


def test_long_lines_speed_up_and_never_overlap(tmp_path):
    clips = [tone(tmp_path / "a.wav", 1.2), tone(tmp_path / "b.wav", 4)]
    notes = media.lay_out([{"start": 0}, {"start": 1.1}], clips, 2.5, tmp_path / "o.wav")
    x, r = media.read(tmp_path / "o.wav")
    assert notes == ["fast", "long"] and len(x) / r == pytest.approx(2.5, abs=.01) and np.abs(x).max() < .35


def test_a_different_microphone_barely_changes_what_is_heard():
    rng = np.random.default_rng(2)
    t = np.arange(24000) / 16000
    lines = [sum(np.sin(2 * np.pi * f * k * (t + .002 * np.sin(6 * t))) / k for k in range(1, 9)) * a
             * (.6 + .4 * np.sin(20 * t)) for f, a in ((120, .1), (240, .3), (160, .05))]
    muffled = [np.convolve(x, np.ones(6) / 6, "same") * .4 for x in lines]
    hear = lambda c: listen.Listener()(np.array([listen.features(x.astype(np.float32)) for x in c]))
    assert np.abs(hear(lines) - hear(muffled)).max() < .35
