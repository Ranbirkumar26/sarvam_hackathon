"""The requests match Sarvam's documented contracts, checked without the network."""
import asyncio
import base64
import json

import httpx
import pytest

from app import config, sarvam


def client(handler):
    return sarvam.Sarvam(httpx.MockTransport(handler))


def test_decide_reads_probabilities():
    def handler(r):
        body = json.loads(r.content)
        assert r.url.path == "/v2/systemone" and body["model"] == "sarvam-prism"
        assert body["questions"]["feeling"]["type"] == "choice"
        return httpx.Response(200, json={"answers": {"feeling": {"choice": "sad", "probabilities": {"sad": .9}}}})
    got = asyncio.run(client(handler).decide("a", "", "", "slow"))
    assert got["sad"] == .9 and got["plain"] == 0


LINE = {"text": "Stay here!", "feeling": "plain", "start": 0, "end": 2}


def writer(*replies):
    """Answers the chat model's calls in turn, and Mayura's with one Tamil word."""
    left, seen = list(replies), []
    def handler(r):
        seen.append(r.url.path)
        if r.url.path == "/translate":
            assert json.loads(r.content)["target_language_code"] == "ta-IN"
            return httpx.Response(200, json={"translated_text": "இரு"})
        lines = [{"id": i, "translation": t} for i, t in left.pop(0)]
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps({"lines": lines})}}]})
    return client(handler), seen


def test_script_is_put_back_in_order():
    api, seen = writer([(1, "दो"), (0, "<b>एक</b>")])
    assert asyncio.run(api.adapt([LINE, LINE], "hi-IN")) == ["एक", "दो"] and len(seen) == 1


def test_wrong_language_is_asked_again():
    api, seen = writer([(0, "I told you to stay here!")], [(0, "இங்கேயே இரு!")])
    assert asyncio.run(api.adapt([LINE], "ta-IN")) == ["இங்கேயே இரு!"] and len(seen) == 2


def test_only_bad_lines_are_replaced():
    api, seen = writer([(0, "இங்கேயே இரு!"), (1, "Stay here!")], [])
    assert asyncio.run(api.adapt([LINE, LINE], "ta-IN")) == ["இங்கேயே இரு!", "இரு"]
    assert seen == ["/v2/chat/completions"] * 2 + ["/translate"]


def test_language_and_repetition_checks():
    assert sarvam.written_in("आपका order confirm है", "hi-IN")
    assert not sarvam.written_in("I told you", "ta-IN") and not sarvam.written_in("रुको", "ta-IN")
    assert sarvam.doubled("Stay right here! Stay right here!", "Stay right here!")
    assert not sarvam.doubled("रुको! रुको!", "Stop! Stop!")


def test_every_language_has_a_script():
    assert set(sarvam.SCRIPTS) == set(config.LANGUAGES)


@pytest.mark.parametrize("expressive,want", [(True, "<sad>जाओ"), (False, "जाओ")])
def test_tags_are_sent_only_to_expressive_models(monkeypatch, expressive, want):
    monkeypatch.setattr(config, "TTS_EXPRESSIVE", expressive)
    def handler(r):
        assert json.loads(r.content)["text"] == want
        return httpx.Response(200, json={"audios": [base64.b64encode(b"hi").decode()]})
    assert asyncio.run(client(handler).speak("जाओ", "hi-IN", "v", "sad")) == b"hi"


def test_busy_is_retried_and_bad_key_is_not():
    calls = []
    def busy(r):
        calls.append(1)
        return httpx.Response(429, headers={"retry-after": "0"}) if len(calls) < 3 else httpx.Response(200, json={"words": []})
    asyncio.run(client(busy).transcribe(b""))
    assert len(calls) == 3
    calls.clear()
    def denied(r):
        calls.append(1)
        return httpx.Response(403)
    with pytest.raises(sarvam.SarvamError, match="API key"):
        asyncio.run(client(denied).transcribe(b""))
    assert len(calls) == 1
