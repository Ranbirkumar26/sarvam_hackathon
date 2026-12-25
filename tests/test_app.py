import re
import subprocess
import time

import pytest
from fastapi.testclient import TestClient

from app import config, main, media
from tests.conftest import ROOT

FORM = {"language": "hi-IN", "voice": "shubh_hi_stories_mixed"}


@pytest.fixture(scope="module")
def web():
    with TestClient(main.app) as c:
        yield c


def send(web, data, name="a.mp4", **form):
    return web.post("/api/jobs", files={"file": (name, data)}, data={**FORM, **form})


@pytest.fixture(scope="module")
def done(web, clip):
    job = send(web, clip.read_bytes()).json()
    for _ in range(150):
        job = web.get(f"/api/jobs/{job['id']}").json()
        if job["status"] != "working":
            break
        time.sleep(.1)
    assert job["status"] == "done", job
    return job


def test_a_clip_becomes_a_dub(web, done, tmp_path):
    assert [l["feeling"] for l in done["lines"]] == ["whisper", "afraid", "angry", "happy"]
    for name in ("original.wav", "flat.wav", "feeling.wav", "dub.mp4"):
        assert web.get(f"/api/jobs/{done['id']}/files/{name}").status_code == 200
    out = tmp_path / "dub.mp4"
    out.write_bytes(web.get(f"/api/jobs/{done['id']}/files/dub.mp4").content)
    info = media.probe(out)
    assert info["video"] and abs(info["seconds"] - 8) < .3


def test_editing_a_line(web, done):
    url = f"/api/jobs/{done['id']}/lines/0"
    r = web.patch(url, json={"feeling": "sad", "dub": "<shout>धीरे [LAUGH]"}).json()
    assert r["lines"][0]["dub"] == "धीरे" and r["lines"][0]["feeling"] == "sad" and r["version"] > done["version"]
    assert web.patch(url, json={"feeling": "lust"}).status_code == 422
    assert web.patch(url, json={"dub": "<b></b>"}).status_code == 422
    assert web.patch(url, json={"dub": "a" * 5000}).status_code == 422
    assert web.patch(f"/api/jobs/{done['id']}/lines/99", json={}).status_code == 409


def test_sound_only_clip(web, clip, tmp_path):
    wav = tmp_path / "a.wav"
    media.to_wav(clip, wav, 16000)
    job = send(web, wav.read_bytes(), "a.wav").json()
    assert job["video"] is False


def test_bad_uploads_are_refused(web, tmp_path):
    assert send(web, b"not a video").status_code == 422
    assert send(web, b"", language="xx").status_code == 422
    assert send(web, b"x", voice="../../etc").status_code == 422
    silent = tmp_path / "s.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=size=64x64:duration=1", str(silent)], check=True)
    assert "no sound" in send(web, silent.read_bytes()).json()["detail"]
    long = tmp_path / "l.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=duration=40", str(long)], check=True)
    assert "30 seconds" in send(web, long.read_bytes()).json()["detail"]


def test_playlists_cannot_read_other_files(web, clip):
    hls = f"#EXTM3U\n#EXT-X-TARGETDURATION:8\n#EXTINF:8,\nfile://{clip}\n#EXT-X-ENDLIST\n"
    concat = f"ffconcat version 1.0\nfile {clip}\n"
    for text in (hls, concat):
        assert send(web, text.encode()).status_code == 422


def test_too_big(web, monkeypatch):
    monkeypatch.setattr(config, "MAX_BYTES", 1000)
    assert send(web, b"0" * 2000).status_code == 413


def test_files_stay_private(web, done):
    for name in ("job.json", "source", "stt.wav", "..%2f..%2f.env", "raw-feel-0.wav"):
        assert web.get(f"/api/jobs/{done['id']}/files/{name}").status_code == 404
    for job in ("x", "a" * 22, "..%2f" * 4):
        assert web.get(f"/api/jobs/{job}").status_code == 404
    for path in ("/.env", "/..%2f.env", "/app/config.py", "/docs", "/openapi.json"):
        assert web.get(path).status_code == 404


def test_limits_protect_credits(web, clip, monkeypatch):
    monkeypatch.setattr(config, "MAX_JOBS_PER_HOUR", 0)
    assert send(web, clip.read_bytes()).status_code == 429


def test_security_headers(web):
    r = web.get("/")
    assert "default-src 'self'" in r.headers["content-security-policy"] and r.headers["x-content-type-options"] == "nosniff"


def test_nothing_private_is_committed():
    """No keys, and no voice model ID other than the public ones."""
    public = {"bulbul:v3", "bulbul:v4-flash"}
    for name in subprocess.check_output(["git", "ls-files", "-co", "--exclude-standard"], cwd=ROOT, text=True).split("\n"):
        path = ROOT / name
        if not name or path.suffix in {".woff2", ".png", ".mp4", ".m4a", ".wav"} or not path.is_file():
            continue
        text = path.read_text(errors="ignore")
        assert not re.search(r"\bsk_[A-Za-z0-9_]{12,}", text), f"API key in {name}"
        assert set(re.findall(r"bulbul:v\d[\w.-]*\w", text)) <= public, f"private model ID in {name}"
        assert "buildwith" + "fern" not in text, f"private link in {name}"
