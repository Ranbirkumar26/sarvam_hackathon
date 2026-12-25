"""Uses the app the way a person does. Skipped when no Chrome is installed."""
import os
import shutil
import socket
import subprocess
import sys
import time

import pytest

from tests.conftest import ROOT

sync = pytest.importorskip("playwright.sync_api")
CHROME = shutil.which("google-chrome") or shutil.which("chromium")


@pytest.fixture(scope="module")
def url(tmp_path_factory):
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    env = {**os.environ, "DATA_DIR": str(tmp_path_factory.mktemp("web"))}
    p = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(port)], cwd=ROOT, env=env)
    for _ in range(50):
        with socket.socket() as s:
            if not s.connect_ex(("127.0.0.1", port)):
                break
        time.sleep(.1)
    yield f"http://127.0.0.1:{port}/"
    p.terminate()


@pytest.mark.skipif(not CHROME, reason="Chrome isn't installed")
def test_dub_compare_edit(url, clip):
    with sync.sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROME, args=["--autoplay-policy=no-user-gesture-required"])
        page, errors = b.new_page(), []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.goto(url)
        page.set_input_files("#file", clip)
        page.click("#go")
        page.wait_for_selector("#studio:not([hidden])", timeout=30000)
        page.click("#play")
        page.wait_for_selector(".row:nth-child(2).now", timeout=8000)
        before = page.evaluate("document.getElementById('video').currentTime")
        page.click(".takes >> text=Original")
        page.wait_for_selector("#sub:text-is('Wait, did you hear that?')")
        assert page.evaluate("document.getElementById('video').currentTime") >= before  # place is kept
        page.select_option(".row:nth-child(1) .feeling", "shout")
        page.click(".row:nth-child(1) .save")
        page.wait_for_selector(".row:nth-child(1) .note:text-is('Your choice')")
        page.set_viewport_size({"width": 360, "height": 740})
        assert page.evaluate("document.documentElement.scrollWidth") <= 360
        page.reload()  # the link brings the same dub back
        page.wait_for_selector(".row:nth-child(1) .line[data-feeling=shout]")
        b.close()
    assert errors == []
