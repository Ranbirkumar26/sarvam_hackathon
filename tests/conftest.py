import os
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
# Set before the app loads, so tests never use a real key or spend credits.
os.environ.update(SARVAM_API_KEY="", DATA_DIR=tempfile.mkdtemp(), MAX_JOBS_PER_HOUR="50", MAX_JOBS_PER_DAY="500")


@pytest.fixture(scope="session")
def clip(tmp_path_factory):
    path = tmp_path_factory.mktemp("media") / "clip.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc2=size=320x180:rate=15:duration=8",
                    "-f", "lavfi", "-i", "sine=220:duration=8", "-pix_fmt", "yuv420p", str(path)], check=True)
    return path
