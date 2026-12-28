from io import BytesIO, StringIO
import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from fastapi.testclient import TestClient
from PIL import Image
import pytest

from app import app
import storage
import vision


@pytest.fixture
def client(monkeypatch):
    with TemporaryDirectory() as directory:
        monkeypatch.setattr(storage, "ROOT", Path(directory))
        with TestClient(app, headers={"X-Fries": "1"}) as client:
            yield client


def photo(fmt="JPEG", size=(500, 400), orientation=None):
    im = Image.new("RGB", size, "white")
    data = BytesIO()
    exif = Image.Exif()
    if orientation:
        exif[274] = orientation
    im.save(data, format=fmt, exif=exif)
    return data.getvalue()


@pytest.mark.parametrize("name,count", [("classic", 10), ("thick", 7), ("wave", 8)])
def test_real_segmentation(client, name, count):
    # Exercise actual weights and preprocessing, no model or score mocks.
    response = client.post("/api/examples/" + name)
    assert response.is_success, response.text
    record = response.json()
    fries = record["fries"]
    assert len(fries) == count
    assert len({f["id"] for f in fries}) == count
    assert record["personal"] is None
    assert record["score"] == int(sum(f["predicted"] for f in fries)/count + .5)
    for f in fries:
        assert f["source"] == "sam" and f["rating"] is None
        assert 0 <= f["predicted"] <= 100
        assert len(f["polygon"]) > 3
        assert all(0 <= x <= 1 and 0 <= y <= 1 for x,y in f["polygon"])
        assert f["features"]["area"] > 0
    patch = dict(revision=1, op="rate", fry=fries[0]["id"], rating=92)
    path = "/api/scans/" + record["id"]
    updated = client.patch(path, json=patch).json()
    assert updated["personal"] == 92
    assert updated["score"] == record["score"]
    assert client.post("/api/examples/"+name).json()["id"] == record["id"]
    with ZipFile(BytesIO(client.get("/api/export").content)) as z:
        assert not json.loads(z.read("annotations.json"))["scans"]


def test_training_lifecycle(client):
    original = photo(orientation=6)
    empty = client.post("/api/scans", content=original).json()
    assert empty["count"] == 0 and empty["score"] is None
    path = "/api/scans/" + empty["id"]
    assert Image.open(BytesIO(client.get(path + "/preview").content)).size == (400, 500)
    with storage.connect() as con:
        assert con.execute("SELECT original FROM scans").fetchone()[0] == original
    assert client.patch(path, json=dict(op="add",revision=1,a=[0,0],b=[0,0])).status_code == 400
    added = client.patch(path, json=dict(op="add",revision=1,a=[.1,.2],b=[.65,.3])).json()
    f = added["fries"][0]
    assert f["source"] == "manual" and f["predicted"] == added["score"]
    assert client.patch(path, json=dict(op="add",revision=2,a=[.1,.5],b=[.9,.5])).is_success
    for invalid in [-1, 101, 2.7, True]:
        assert client.patch(path, json=dict(op="rate",revision=3,fry=f["id"],rating=invalid)).status_code == 422
    change = dict(op="rate",revision=3,fry=f["id"],rating=0)
    assert client.patch(path, json=change).is_success
    assert client.patch(path, json=change).status_code == 409
    stored = client.get(path).json()
    assert stored["rated"] == 1 and stored["personal"] == 0
    assert stored["fries"][0]["rating"] == 0 and stored["fries"][1]["rating"] is None
    with ZipFile(BytesIO(client.get("/api/export").content)) as z:
        assert z.testzip() is None
        csv_data = list(csv.DictReader(StringIO(z.read("labels.csv").decode("utf-8-sig"))))
        assert len(csv_data) == 1 and csv_data[0]["rating"] == "0"
        saved = json.loads(z.read("annotations.json"))["scans"][0]
        assert saved["fries"][0]["id"] == csv_data[0]["fry_id"]
        whole = Image.open(BytesIO(z.read(csv_data[0]["photo"])))
        assert whole.size == (400,500) and not whole.getexif()
        assert Image.open(BytesIO(z.read(csv_data[0]["crop"]))).mode == "RGBA"
    cleared = client.patch(path, json=dict(op="rate",revision=4,fry=f["id"],rating=None)).json()
    assert not cleared["rated"]
    removed=client.patch(path, json=dict(op="remove",revision=5,fry=f["id"])).json()
    assert removed["count"] == 1 and removed["fries"][0]["number"] == 2
    assert client.delete(path, params={"revision":5}).status_code == 409
    assert client.delete(path, params={"revision":6}).is_success
    assert not client.get("/api/scans").json()
    assert client.get(path+"/preview").status_code == 404


def test_reject_invalid_and_unauthorized(client):
    assert client.post("/api/scans", content=b"invalid").status_code == 400
    assert client.post("/api/scans", content=photo("PNG",(32,42))).status_code == 400
    assert client.post("/api/scans", content=b"",headers={"x-fries":"0"}).status_code == 403
    assert client.post("/api/pair",headers={"x-pair-key":"invalid"}).status_code == 403
    assert client.get("/api/scans", headers={"host":"example.org"}).status_code == 403
    assert not client.get("/api/scans").json()


def test_heic_and_nonfood():
    assert storage.open_photo(photo("HEIF")).size == (500,400)
    illustration = storage.open_photo((storage.BASE/"static"/"detective.webp").read_bytes())
    assert not vision.analyse(illustration)
