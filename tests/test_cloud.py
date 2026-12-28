from io import BytesIO
import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import pytest
from fastapi.testclient import TestClient
from PIL import Image

import cloud
import storage as db


@pytest.fixture
def clients(monkeypatch):
    monkeypatch.setattr(cloud, "MAX_SCANS", 100)
    public = "https://fries.example"
    headers = {"X-Fries": "1"}
    with TemporaryDirectory() as directory:
        monkeypatch.setattr(cloud, "ROOT", Path(directory))
        with TestClient(cloud.app, base_url=public, headers=headers) as a:
            b = TestClient(cloud.app, base_url=public, headers=headers)
            for client in [a, b]:
                cookie = client.get("/").headers["set-cookie"].lower()
                assert "secure" in cookie and "httponly" in cookie and "samesite=lax" in cookie
            assert a.cookies[cloud.COOKIE] != b.cookies[cloud.COOKIE]
            yield a,b
            b.close()


def photo():
    im = Image.new("RGB", (1500, 600), "white")
    exif = Image.Exif()
    exif[270] = "personal EXIF"
    buf = BytesIO()
    im.save(buf, format="JPEG", exif=exif)
    return buf.getvalue()


def rated(client, score):
    response = client.post("/api/scans", content=photo())
    assert response.status_code == 200, response.text
    scan = response.json()
    assert scan["width"] == 1280 and not scan["share"] and not scan["consent"]
    route = "/api/scans/"+scan["id"]
    preview = client.get(route+"/preview")
    assert not Image.open(BytesIO(preview.content)).getexif()
    assert "no-store" in preview.headers["cache-control"]
    added = client.patch(route, json={"op":"add","a":[.2,.2],"b":[.8,.7],"revision":1}).json()
    result = client.patch(route, json={"op":"rate","fry":added["fries"][0]["id"],"rating":score,"revision":2})
    assert result.json()["personal"] == score
    return route


def training():
    archive = db.make_archive(cloud_root=cloud.ROOT, training=True)
    try:
        with ZipFile(archive) as z:
            return [int(r["rating"]) for r in csv.DictReader(z.read("labels.csv").decode("utf-8-sig").splitlines())]
    finally:
        archive.unlink()


def test_guest_boundary_and_revoke(clients):
    a,b = clients
    route = rated(a, 0)
    assert b.get("/api/scans").json() == []
    assert all(b.get(route+p).status_code==404 for p in ["","/thumb","/preview"])
    assert b.delete(route+"?revision=3").status_code == 409
    assert b.patch(route,json={"op":"add","a":[.3,.3],"b":[.9,.9],"revision":3}).status_code == 404
    toggle = {"revision":3,"enabled":True}
    assert b.put(route+"/consent",json=toggle).status_code==404
    assert b.put(route+"/share",json=toggle).status_code==404
    assert a.put(route+"/consent",json={"revision":1,"enabled":True}).status_code==409
    key = a.put(route+"/share",json=toggle).json()["share"]
    share = "/api/shared/"+key
    public = b.get(share).json()
    assert public["personal"]==0 and not set(public).intersection({"consent","owner","share","id","created"})
    assert b.get(share+"/preview").status_code==200
    assert b.patch(share,json={}).status_code>=400
    assert not training()
    assert a.put(route+"/share",json={"revision":4,"enabled":False}).status_code==200
    assert b.get(share).status_code==404 and b.get(share+"/preview").status_code==404
    new_key = a.put(route+"/share",json={"revision":5,"enabled":True}).json()["share"]
    assert new_key != key
    assert a.delete(route+"?revision=6").is_success
    assert b.get("/api/shared/"+new_key).status_code==404


def test_consent_and_private_exports(clients):
    a,b=clients
    route = rated(a, 83)
    rated(b, 74)
    assert not training()
    with pytest.raises(ValueError):
        db.make_archive(cloud_root=cloud.ROOT)
    assert a.put(route+"/consent",json={"revision":3,"enabled":True}).is_success
    assert training()==[83]
    for client,score in [(a,83),(b,74)]:
        with ZipFile(BytesIO(client.get("/api/export").content)) as z:
            scans = json.loads(z.read("annotations.json"))["scans"]
            assert len(scans)==1 and scans[0]["personal"]==score
    assert a.put(route+"/consent",json={"revision":4,"enabled":False}).is_success
    assert not training()


def test_ingress_limits_and_expiry(clients, monkeypatch):
    a,b=clients
    assert a.post("/api/scans",content=b"no",headers={"X-Fries":"0"}).status_code==403
    assert a.post("/api/scans",content=b"x"*(cloud.MAX_PHOTO+1)).status_code==413
    assert a.post("/api/scans",content=b"no").status_code==400
    assert a.post("/api/phone").status_code>=400
    for path in ("/api/consented","/data/fries.sqlite3","/cloud-data/guests.sqlite3","/models/clip.onnx","/cloud.py"):
        assert a.get(path).status_code==404
    monkeypatch.setattr(cloud, "MAX_SCANS", 1)
    route = rated(a, 50)
    assert b.post("/api/scans",content=photo()).status_code==503
    with db.connect(cloud.ROOT) as con:
        con.execute("UPDATE scans SET created='2000-01-01'")
    cloud.purge()
    assert a.get(route).status_code==404
    for _ in range(4):
        assert a.post("/api/scans",content=b"x").status_code==400
    assert a.post("/api/scans",content=b"x").status_code==429


def test_example_cache_is_private(clients):
    a,b=clients
    # Some tunnel proxies forward an empty POST using chunked transfer encoding.
    s1 = a.post("/api/examples/wave", headers={"transfer-encoding":"chunked"}).json()
    route = "/api/scans/"+s1["id"]
    r = a.patch(route,json={"op":"rate","rating":42,"fry":s1["fries"][0]["id"],"revision":1})
    assert r.json()["personal"]==42
    assert a.put(route+"/consent",json={"revision":2,"enabled":True}).status_code==400
    assert a.put(route+"/gallery",json={"revision":2,"enabled":True}).status_code==400
    assert a.post("/api/examples/wave").json()["personal"]==42
    s2 = b.post("/api/examples/wave").json()
    assert s2["personal"] is None and s1["id"]!=s2["id"]
    assert s2["count"]==8 and not training()


def test_gallery_is_opt_in_and_separate_from_links_and_training(clients):
    a,b = clients
    route = rated(a, 72)
    assert b.get("/api/gallery").json()==[]
    assert b.put(route+"/gallery",json={"revision":3,"enabled":True}).status_code==404
    link = a.put(route+"/share",json={"revision":3,"enabled":True}).json()["share"]
    assert a.put(route+"/consent",json={"revision":4,"enabled":True}).is_success
    assert b.get("/api/gallery").json()==[]
    assert a.put(route+"/gallery",json={"revision":3,"enabled":True}).status_code==409
    item = a.put(route+"/gallery",json={"revision":5,"enabled":True}).json()
    key = item["gallery"]
    assert key and key != link
    assert b.get("/api/gallery").json()==[{"key":key,"score":item["score"]}]
    assert b.get("/api/shared/"+key).status_code==404
    assert b.get("/api/gallery/"+link).status_code==404
    gallery = "/api/gallery/"+key
    view = b.get(gallery).json()
    assert set(view)=={"width","height","score","count","fries","personal","rated","example"}
    assert view["score"]==item["score"] and view["rated"]==0 and view["personal"] is None
    assert all(f["rating"] is None for f in view["fries"])
    for path in (gallery+"/thumb",gallery+"/preview"):
        response = b.get(path)
        assert response.is_success and "no-store" in response.headers["cache-control"]
        assert not Image.open(BytesIO(response.content)).getexif()
    assert b.patch(gallery,json={}).status_code>=400
    assert a.put(route+"/gallery",json={"revision":6,"enabled":False}).is_success
    assert b.get("/api/gallery").json()==[]
    assert all(b.get(gallery+p).status_code==404 for p in ("","/thumb","/preview"))
    assert b.get("/api/shared/"+link).json()["personal"]==72 and training()==[72]
    again = a.put(route+"/gallery",json={"revision":7,"enabled":True}).json()
    assert again["gallery"]!=key
    assert a.delete(route+"?revision=8").is_success
    assert b.get("/api/gallery").json()==[]
    assert b.get("/api/gallery/"+again["gallery"]+"/preview").status_code==404


def test_gallery_removal_and_expiry(clients):
    a,b = clients
    route = rated(a, 0)
    item = a.put(route+"/gallery",json={"revision":3,"enabled":True}).json()
    assert not item["share"] and not item["consent"] and not training()
    removed = a.patch(route,json={"op":"remove","fry":item["fries"][0]["id"],"revision":4}).json()
    assert not removed["gallery"] and not b.get("/api/gallery").json()
    assert a.put(route+"/gallery",json={"revision":5,"enabled":True}).status_code==400
    route = rated(a, 85)
    key = a.put(route+"/gallery",json={"revision":3,"enabled":True}).json()["gallery"]
    with db.connect(cloud.ROOT) as con:
        con.execute("UPDATE scans SET created='2000-01-01' WHERE gallery=?", (key,))
    assert not b.get("/api/gallery").json()
    assert all(b.get("/api/gallery/"+key+p).status_code==404 for p in ("","/thumb","/preview"))


def test_gallery_upgrade_keeps_older_records_private(clients):
    a,b = clients
    route = rated(a, 88)
    token = a.put(route+"/share",json={"revision":3,"enabled":True}).json()["share"]
    with db.connect(cloud.ROOT) as con:
        con.execute("DROP INDEX gallery_key")
        con.execute("ALTER TABLE scans DROP COLUMN gallery")
    cloud.init()
    assert not b.get("/api/gallery").json()
    assert b.get("/api/shared/"+token).json()["personal"]==88
    assert a.get(route).json()["gallery"] is None
