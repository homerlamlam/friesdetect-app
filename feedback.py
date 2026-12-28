"""Text-only feedback. The public service can write, only the desktop app lists messages."""
from contextlib import closing
import os
from pathlib import Path
import sqlite3
from typing import Literal

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator

import storage as db

ROOT = Path(os.getenv("FRIES_CLOUD_DATA", db.BASE / "cloud-data")).resolve()
MAX_MESSAGES = 10_000
PAGE_SIZE = 25
Kind = Literal["recognition", "rating", "idea", "other"]


class Note(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    key: str = Field(pattern=r"^[a-f0-9]{32}$")
    kind: Kind
    page: Literal["home", "report", "history", "shared"]
    text: str = Field(min_length=1, max_length=500)

    @field_validator("text")
    @classmethod
    def printable(cls, text):
        if "\0" in text or not any(c.isprintable() and not c.isspace() for c in text):
            raise ValueError("请输入反馈内容。")
        return text


def save(root: Path, note: Note):
    # A per-submission random key handles retries without retaining an account, IP, URL or photo.
    root.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(root / "feedback.sqlite3", timeout=5)) as con, con:
        con.execute("BEGIN IMMEDIATE")
        con.execute("""CREATE TABLE IF NOT EXISTS feedback(
                    id INTEGER PRIMARY KEY, submission TEXT NOT NULL UNIQUE,
                    created TEXT NOT NULL, kind TEXT NOT NULL, page TEXT NOT NULL, message TEXT NOT NULL)""")
        if con.execute("SELECT 1 FROM feedback WHERE submission=?", (note.key,)).fetchone():
            return {"saved": True}
        if con.execute("SELECT count(*) FROM feedback").fetchone()[0] >= MAX_MESSAGES:
            raise HTTPException(503, "反馈箱已满，暂时无法提交。")
        con.execute("INSERT INTO feedback(submission,created,kind,page,message) VALUES(?,?,?,?,?)",
                    (note.key, db.now(), note.kind, note.page, note.text))
    return {"saved": True}


def read_only(path):
    return closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=5))


def inbox(root: Path, before: int | None = None, kind: Kind | None = None):
    notes, guests = root / "feedback.sqlite3", root / "guests.sqlite3"
    data = {"count": 0, "items": [], "more": False}
    if notes.is_file():
        with read_only(notes) as con:
            con.row_factory = sqlite3.Row
            data["count"] = con.execute("SELECT count(*) FROM feedback WHERE (? IS NULL OR kind=?)",
                                        (kind, kind)).fetchone()[0]
            rows = con.execute("""SELECT id, created, kind, page, message FROM feedback
                        WHERE (? IS NULL OR kind=?) AND (? IS NULL OR id<?)
                        ORDER BY id DESC LIMIT ?""", (kind, kind, before, before, PAGE_SIZE+1)).fetchall()
            data.update(items=[dict(row) for row in rows[:PAGE_SIZE]], more=len(rows)>PAGE_SIZE)
    uploads = examples = 0
    if guests.is_file():
        with read_only(guests) as con:
            uploads, examples = con.execute(
                "SELECT count(*)-count(example), count(example) FROM scans").fetchone()
    data["storage"] = {
        "uploads": uploads, "examples": examples,
        "databaseBytes": guests.stat().st_size if guests.is_file() else 0,
        "feedbackBytes": notes.stat().st_size if notes.is_file() else 0,
        "exportBytes": sum(p.stat().st_size for p in (root / "exports").glob("*.zip") if p.is_file()),
    }
    return data
