from base64 import b64encode, b64decode
from pathlib import Path

import cv2
import pytest

import publish_entry as entry
import trial

LINK = "https://fresh-trial-demo.trycloudflare.com/"


@pytest.mark.parametrize("unsafe",[
    "http://fresh-trial-demo.trycloudflare.com/",
    LINK+"?private=1", LINK+"#share/private",
    "https://fake.trycloudflare.com.example.com/",
    "http://127.0.0.1:8371/",
])
def test_update_rejects_nonpublic_origins(unsafe, monkeypatch):
    monkeypatch.setattr(entry, "github", lambda *args: pytest.fail("Unexpected upload"))
    with pytest.raises(ValueError):
        entry.publish(unsafe)


def test_startup_only_writes_address_when_changed(monkeypatch):
    cloud = {"current.txt": b"https://older-demo.trycloudflare.com/\n"}
    writes = []

    def api(path, payload=None):
        if payload:
            writes.append(path)
            if path in cloud:
                assert payload["sha"] == "current"
            cloud[path]=b64decode(payload["content"])
        elif path in cloud:
            return {"sha":"current", "content":b64encode(cloud[path]).decode()}

    monkeypatch.setattr(entry,"github",api)
    entry.publish(LINK)
    entry.publish(LINK)
    assert writes==["current.txt"]
    assert cloud["current.txt"]==(LINK+"\n").encode()
    entry.publish(LINK,include_html=True)
    assert writes==["current.txt","index.html"]
    assert cloud["index.html"]==(entry.BASE/"entry"/"index.html").read_bytes()


def test_stable_qr_and_local_share_origin(monkeypatch):
    from tempfile import TemporaryDirectory
    with TemporaryDirectory() as temp:
        folder=Path(temp)
        for variable, name in [("QR","qr.png"), ("LINK","url.txt"), ("PUBLIC","trial-link.txt")]:
            monkeypatch.setattr(trial,variable,folder/name)
        trial.LINK.write_text(LINK,encoding="utf-8")
        for fixed,expected in [(False,LINK),(True,entry.ENTRY)]:
            trial.make_qr(fixed=fixed)
            assert trial.PUBLIC.read_text("utf-8")==expected
            assert cv2.QRCodeDetector().detectAndDecode(cv2.imread(str(trial.QR)))[0]==expected
