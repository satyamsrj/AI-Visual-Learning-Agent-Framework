import sqlite3
from pathlib import Path

from app.models import Correction, Lesson


class Store:
    def __init__(self, path: str | Path):
        self.path = str(path)
        with self._db() as db:
            db.execute("create table if not exists lessons (id text primary key, json text, js text)")
            db.execute("create table if not exists corrections (n integer primary key, json text)")

    def _db(self):
        return sqlite3.connect(self.path)

    def save(self, lesson: Lesson, js: str):
        with self._db() as db:
            db.execute("replace into lessons values (?,?,?)", (lesson.id, lesson.model_dump_json(), js))

    def get(self, id: str) -> tuple[Lesson, str] | None:
        with self._db() as db:
            row = db.execute("select json, js from lessons where id=?", (id,)).fetchone()
        return (Lesson.model_validate_json(row[0]), row[1]) if row else None

    def titles(self) -> list[dict]:
        with self._db() as db:
            rows = db.execute("select json from lessons").fetchall()
        return [{"id": x.id, "title": x.title} for x in (Lesson.model_validate_json(r[0]) for r in rows)]

    def add_correction(self, c: Correction):
        c.confirmed = False  # only a person reviewing the list can confirm
        with self._db() as db:
            db.execute("insert into corrections (json) values (?)", (c.model_dump_json(),))

    def corrections(self) -> list[Correction]:
        with self._db() as db:
            return [Correction.model_validate_json(r[0]) for r in db.execute("select json from corrections")]
