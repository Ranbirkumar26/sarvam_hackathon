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


def test_script_is_put_back_in_order():
    content = json.dumps({"lines": [{"id": 1, "text": "दो"}, {"id": 0, "text": "<b>एक</b>"}]})
    api = client(lambda r: httpx.Response(200, json={"choices": [{"message": {"content": content}}]}))
    line = {"text": "x", "feeling": "plain", "start": 0, "end": 2}
    assert asyncio.run(api.adapt([line, line], "Hindi")) == ["एक", "दो"]


def test_missing_line_is_an_error():
    api = client(lambda r: httpx.Response(200, json={"choices": [{"message": {"content": '{"lines": []}'}}]}))
    with pytest.raises(sarvam.SarvamError):
        asyncio.run(api.adapt([{"text": "x", "feeling": "plain", "start": 0, "end": 2}], "Hindi"))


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
