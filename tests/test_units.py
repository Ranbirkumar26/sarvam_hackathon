import numpy as np
import pytest

from app import media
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


def test_unsure_guesses_are_read_plainly():
    assert choose({"angry": .3, "plain": .2})[0] == "plain"
    assert choose({"angry": .8, "plain": .1}) == ("angry", .8)


def test_whisper_and_voice_are_told_apart():
    rate = 16000
    t = np.arange(rate) / rate
    voice = sum(np.sin(2 * np.pi * 150 * k * t) / k for k in range(1, 8)) * .3
    breath = np.random.default_rng(1).normal(0, .02, rate)
    v, b = (media.delivery(x.astype(np.float32), rate, 3) for x in (voice, breath))
    assert v["voiced"] > .9 and abs(v["pitch"] - 150) < 5
    assert b["voiced"] < .3
    assert "quieter" in media.describe(b, [v]) and "whisper" in media.describe(b, [v])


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
