"""Local API. It has no accounts, so don't expose it to the internet as it is."""

import os
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.demo import demo_lesson
from app.importer.latex import ImportError_
from app.models import Correction, Lesson
from app.pipeline import Models, build_lesson
from app.store import Store

load_dotenv(Path(__file__).parents[1] / ".env")
store = Store(os.getenv("DB_PATH", Path(__file__).parents[1] / "lessons.sqlite"))


@asynccontextmanager
async def lifespan(_: FastAPI):
    store.save(*demo_lesson())
    yield


app = FastAPI(title="Read + Animate", lifespan=lifespan)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self' data:; "
        "object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
    )
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


class Paper(BaseModel):
    title: str = Field(max_length=200)
    tex: str = Field(max_length=5_000_000)


def _get(id: str):
    found = store.get(id)
    if not found:
        raise HTTPException(404, "No such lesson")
    return found


@app.get("/api/lessons")
def lessons() -> list[dict]:
    return store.titles()


@app.get("/api/lessons/{id}")
def lesson(id: str) -> Lesson:
    return _get(id)[0]


@app.get("/api/lessons/{id}/functions.js")
def functions(id: str):
    return Response(_get(id)[1], media_type="text/javascript")


@app.post("/api/lessons")
async def create(paper: Paper) -> dict:
    try:
        models = Models()
        built, js, failures = await build_lesson(uuid.uuid4().hex[:10], paper.title, paper.tex, models)
    except RuntimeError as e:
        raise HTTPException(503, str(e)) from e
    except ImportError_ as e:
        raise HTTPException(422, str(e)) from e
    store.save(built, js)
    return {"id": built.id, "failures": failures}


@app.post("/api/corrections", status_code=201)
def correct(c: Correction) -> dict:
    _get(c.lesson_id)
    store.add_correction(c)
    return {"saved": True}


@app.get("/api/corrections")
def corrections() -> list[Correction]:
    return store.corrections()


DIST = Path(__file__).parents[2] / "frontend" / "dist"
if DIST.is_dir():
    app.mount("/", StaticFiles(directory=DIST, html=True))
