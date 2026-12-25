import asyncio
import json
import re
import secrets
import shutil
import time
from collections import defaultdict, deque

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import config, media
from .feelings import FEELINGS, MAX_LINE, SOUNDS, clean
from .pipeline import Job
from .practice import Practice
from .sarvam import Sarvam, SarvamError

app = FastAPI(title="DubLok Emotion", docs_url=None, redoc_url=None, openapi_url=None)
JOBS = config.DATA / "jobs"
JOBS.mkdir(parents=True, exist_ok=True)
jobs: dict[str, Job] = {}
tasks: set[asyncio.Task] = set()
recent: dict[str, deque] = defaultdict(deque)
slots = asyncio.Semaphore(2)
api = Practice() if config.PRACTICE else Sarvam()
FILES = {"original.wav", "flat.wav", "feeling.wav", "dub.mp4", "dub.m4a"}


@app.middleware("http")
async def headers(request: Request, call_next):
    r = await call_next(request)
    r.headers["X-Content-Type-Options"] = "nosniff"
    r.headers["Referrer-Policy"] = "no-referrer"
    r.headers["Content-Security-Policy"] = (
        "default-src 'self'; media-src 'self' blob:; img-src 'self' data:; "
        "object-src 'none'; base-uri 'none'; frame-ancestors 'none'")
    return r


def limit(key: str, most: int, seconds: int, cost=1):
    now, seen = time.time(), recent[key]
    while seen and seen[0] < now - seconds:
        seen.popleft()
    if len(seen) + cost > most:
        raise HTTPException(429, "You've reached the limit for now. Try again later.")
    seen.extend([now] * cost)


def tidy():
    for folder in JOBS.iterdir():
        if folder.is_dir() and folder.stat().st_mtime < time.time() - config.KEEP_HOURS * 3600:
            shutil.rmtree(folder, ignore_errors=True)
            jobs.pop(folder.name, None)


def find(job_id: str) -> Job:
    if not re.fullmatch(r"[A-Za-z0-9_-]{22}", job_id):
        raise HTTPException(404, "That dub doesn't exist.")
    if job_id not in jobs:
        path = JOBS / job_id / "job.json"
        if not path.exists():
            raise HTTPException(404, "That dub has expired. Upload the clip again.")
        state = json.loads(path.read_text())
        if state["status"] == "working":  # the server restarted halfway
            state.update(status="failed", error="This dub was interrupted. Upload the clip again.")
        jobs[job_id] = Job(path.parent, state)
    return jobs[job_id]


async def work(job: Job):
    async with slots:
        try:
            await job.run(api)
        except (media.MediaError, SarvamError) as e:
            job.state.update(status="failed", error=str(e))
        except Exception as e:
            print("job failed:", repr(e))
            job.state.update(status="failed", error="Something broke while dubbing. Try again.")
        job.save()


@app.get("/api/config")
def settings():
    return {"languages": config.LANGUAGES, "voices": config.VOICES, "feelings": list(FEELINGS),
            "sounds": list(SOUNDS), "practice": config.PRACTICE,
            "expressive": config.PRACTICE or config.TTS_EXPRESSIVE, "max_seconds": config.MAX_SECONDS}


@app.post("/api/jobs", status_code=201)
async def create(request: Request, file: UploadFile = File(), language: str = Form(), voice: str = Form()):
    if language not in config.LANGUAGES or voice not in config.VOICES:
        raise HTTPException(422, "Choose a language and a voice from the list.")
    tidy()
    job_id = secrets.token_urlsafe(16)
    folder = JOBS / job_id
    folder.mkdir()
    try:
        size = 0
        with open(folder / "source", "wb") as out:
            while chunk := await file.read(1 << 20):
                size += len(chunk)
                if size > config.MAX_BYTES:
                    raise HTTPException(413, "That file is over 40 MB. Trim it or lower the quality.")
                out.write(chunk)
        info = await asyncio.to_thread(media.probe, folder / "source")
        if info["seconds"] > config.MAX_SECONDS + 0.5:
            raise HTTPException(422, "Clips can be up to 30 seconds. Trim this one and try again.")
        # Counted only once the file is usable, so a wrong file doesn't use up the limit.
        limit(f"job:{request.client.host}", config.MAX_JOBS_PER_HOUR, 3600)
        limit("all", config.MAX_JOBS_PER_DAY, 86400)
    except media.MediaError as e:
        shutil.rmtree(folder, ignore_errors=True)
        raise HTTPException(422, str(e))
    except HTTPException:
        shutil.rmtree(folder, ignore_errors=True)
        raise
    job = Job(folder, {"id": job_id, "status": "working", "step": "listening", "language": language,
                       "voice": voice, "video": info["video"], "practice": config.PRACTICE, "lines": []})
    job.save()
    jobs[job_id] = job
    task = asyncio.create_task(work(job))
    tasks.add(task)
    task.add_done_callback(tasks.discard)
    return job.state


@app.get("/api/jobs/{job_id}")
def read(job_id: str):
    return find(job_id).state


class Change(BaseModel):
    dub: str | None = Field(None, max_length=MAX_LINE)
    feeling: str | None = None
    sound: str | None = None


@app.patch("/api/jobs/{job_id}/lines/{index}")
async def edit(job_id: str, index: int, change: Change, request: Request):
    job = find(job_id)
    if job.state["status"] != "done" or not 0 <= index < len(job.state["lines"]):
        raise HTTPException(409, "That line isn't ready to change yet.")
    new = change.model_dump(exclude_none=True)
    if new.get("feeling", "plain") not in FEELINGS or new.get("sound", "none") not in SOUNDS:
        raise HTTPException(422, "Choose a feeling and a sound from the list.")
    if "dub" in new:
        new["dub"] = clean(new["dub"])
        if not new["dub"]:
            raise HTTPException(422, "Write something for this line to say.")
    limit(f"edit:{request.client.host}", 60, 3600)
    limit("edits", config.MAX_JOBS_PER_DAY * 10, 86400)
    try:
        await job.edit(api, index, new)
    except (media.MediaError, SarvamError) as e:
        raise HTTPException(502, str(e))
    return job.state


@app.get("/api/jobs/{job_id}/files/{name}")
def files(job_id: str, name: str, download: bool = False):
    job = find(job_id)
    path = job.folder / name
    if name not in FILES or not path.exists():
        raise HTTPException(404, "That file isn't ready.")
    kind = "audio/wav" if name.endswith("wav") else "audio/mp4" if name.endswith("m4a") else "video/mp4"
    return FileResponse(path, media_type=kind, filename=f"dublok-{name}" if download else None,
                        headers={"Cache-Control": "private, no-cache"})


app.mount("/", StaticFiles(directory=config.ROOT / "web", html=True), name="web")
