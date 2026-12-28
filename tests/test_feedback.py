from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4
from contextlib import closing, contextmanager
import sqlite3

from fastapi.testclient import TestClient
import pytest

from app import app
import cloud
import feedback
import storage


def note(**kwargs):
    return {"kind":"rating", "text":" 试吃按钮在哪里？ ", "page":"report", "key":uuid4().hex, **kwargs}


@contextmanager
def users():
    with TestClient(app, headers={"X-Fries":"1"}) as owner, TestClient(
        cloud.app, base_url="https://fries.example", headers={"X-Fries":"1"}
    ) as guest:
        assert guest.get("/").status_code==200
        yield owner, guest


@pytest.fixture
def temp(monkeypatch):
    with TemporaryDirectory() as folder:
        root = Path(folder)
        monkeypatch.setattr(storage,"ROOT",root/"desktop")
        monkeypatch.setattr(cloud,"ROOT",root/"play")
        monkeypatch.setattr(feedback,"ROOT",root/"play")
        yield root


def test_inbox_is_desktop_only(temp):
    with users() as (owner,guest):
        assert owner.get("/api/inbox").json()["items"]==[]
        submission=note()
        assert guest.post("/api/feedback",json=submission).json()=={"saved":True}
        assert guest.post("/api/feedback",json=submission).json()=={"saved":True}
        assert guest.get("/api/inbox").status_code==404
        assert guest.get("/api/feedback").status_code in (404,405)
        assert guest.get("/cloud-data/feedback.sqlite3").status_code==404
        assert owner.get("/api/inbox",headers={"Host":"remote.example"}).status_code==403
        assert owner.get("/api/inbox",headers={"X-Fries":"0"}).status_code==403
        other = TestClient(app,client=("192.168.1.44",31000))
        assert other.get("/api/inbox", headers={"X-Fries":"1"}).status_code==403
        other.close()
        result=owner.get("/api/inbox").json()
        assert result["count"]==1 and len(result["items"])==1
        item=result["items"][0]
        assert set(item)=={"id","created","kind","page","message"}
        assert item["message"]==submission["text"].strip()
        with closing(sqlite3.connect(cloud.ROOT/"feedback.sqlite3")) as con:
            fields=[row[1] for row in con.execute("PRAGMA table_info(feedback)")]
            assert fields==["id","submission","created","kind","page","message"]
        assert result["storage"]["uploads"]==0
    with users() as (owner,guest):
        assert owner.get("/api/inbox").json()["count"]==1
        assert owner.post("/api/feedback",json=note(kind="idea",page="home")).is_success
        assert owner.get("/api/inbox?kind=idea").json()["count"]==1
        assert owner.get("/api/inbox?kind=other").json()["count"]==0
        assert owner.get("/api/inbox").json()["count"]==2


def test_validation_quota_and_limits(temp,monkeypatch):
    monkeypatch.setattr(feedback,"MAX_MESSAGES",2)
    with users() as (owner,guest):
        for request in [note(text="  "),note(text="a"*501),note(kind="invalid"),note(page="scan/123"),
                        note(photo="no"),note(key="bad"),note(text="\0")]:
            assert guest.post("/api/feedback",json=request).status_code==422
        assert guest.post("/api/feedback",json=note(),headers={"X-Fries":"0"}).status_code==403
        assert guest.post("/api/feedback",json=note(text="x"*5000)).status_code==413
        assert guest.post("/api/feedback",json=note(text="薯"*500)).is_success
        assert guest.post("/api/feedback",json=note()).is_success
        assert guest.post("/api/feedback",json=note()).status_code==503
        assert guest.post("/api/feedback",json=note()).status_code==429
        assert owner.get("/api/inbox").json()["count"]==2


def test_inbox_pagination_and_no_photo_import(temp,monkeypatch):
    monkeypatch.setattr(feedback,"PAGE_SIZE",2)
    with users() as (owner,guest):
        for i in range(3):
            assert guest.post("/api/feedback",json=note(text=f"note {i}")).is_success
        newest=owner.get("/api/inbox").json()
        assert newest["more"] and newest["count"]==3
        assert [r["message"] for r in newest["items"]]==["note 2","note 1"]
        older=owner.get("/api/inbox",params={"before":newest["items"][-1]["id"]}).json()
        assert not older["more"] and older["items"][0]["message"]=="note 0"
        assert guest.get("/api/scans").json()==[]
