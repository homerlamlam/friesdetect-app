"""FriesDetect's local application and JSON API."""
from contextlib import asynccontextmanager
from typing import Literal
import os
import sys
import threading
import urllib.error
import urllib.request
import webbrowser

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from actions import Add, Remove, Rate
from starlette.background import BackgroundTask
from starlette.concurrency import run_in_threadpool
import uvicorn

from phone import phone
import feedback
import storage as db


@asynccontextmanager
async def lifespan(app):
    db.init()
    yield
    phone.stop()


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
LOCAL = {"127.0.0.1", "localhost", "::1", "testclient", "testserver"}


@app.middleware("http")
async def access(request: Request, call_next):
    local = request.client.host in LOCAL and request.url.hostname in LOCAL
    path = request.url.path
    api = path.startswith("/api/")
    if path == "/api/inbox" and (not local or request.headers.get("x-fries") != "1"):
        return Response(status_code=403)
    if path == "/api/feedback" and request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdecimal() or len(size) > 5 or int(size) > 4096 or "transfer-encoding" in request.headers:
            return JSONResponse({"detail": "反馈内容太长，请缩短后再试。"}, 413)
    if not local:
        if not phone.active() or request.headers.get("host") != phone.host:
            return Response(status_code=403)
        if api and path != "/api/pair" and not phone.valid(request.cookies.get("fries", "")):
            return JSONResponse({"detail": "请重新扫描电脑上的二维码进行连接。"}, 403)
        if path == "/api/phone":
            return Response(status_code=403)
    if api and request.method not in ("GET", "HEAD") and request.headers.get("x-fries") != "1":
        return Response(status_code=403)
    response = await call_next(request)
    if api:
        response.headers["Cache-Control"] = "private, no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


@app.exception_handler(ValueError)
async def bad_input(request, exc):
    return JSONResponse({"detail": str(exc)}, 400)


@app.exception_handler(KeyError)
async def missing(request, exc):
    return JSONResponse({"detail": exc.args[0]}, 404)


@app.exception_handler(db.Conflict)
async def conflict(request, exc):
    return JSONResponse({"detail": str(exc)}, 409)


@app.post("/api/phone")
def invite():
    return phone.start(app)


@app.delete("/api/phone")
def stop():
    phone.stop()
    return {"active": False}


@app.post("/api/pair")
def pair(request: Request):
    key = request.headers.get("x-pair-key", "")
    if not phone.valid(key):
        raise HTTPException(403, "连接已过期，请用手机重新扫码。")
    response = JSONResponse({"paired": True})
    response.set_cookie("fries", key, max_age=phone.duration, httponly=True, samesite="strict")
    return response


@app.get("/api/scans")
def history():
    with db.connect() as con:
        return [db.describe(row, summary=True) for row in
                con.execute(f"SELECT {db.COLUMNS} FROM scans ORDER BY updated DESC")]


@app.get("/api/health")
def health():
    return {"app": "FriesDetect"}


@app.post("/api/feedback")
def submit_feedback(note: feedback.Note):
    return feedback.save(feedback.ROOT, note)


@app.get("/api/inbox")
def inbox(before: int | None = None, kind: feedback.Kind | None = None):
    return feedback.inbox(feedback.ROOT, before, kind)


@app.post("/api/scans")
async def upload(request: Request):
    data = bytearray()
    async for chunk in request.stream():
        if len(data) + len(chunk) > db.MAX_BYTES:
            raise HTTPException(413, "照片超过 25 MB，请压缩后再上传。")
        data.extend(chunk)
    return await run_in_threadpool(db.create, bytes(data))


@app.post("/api/examples/{name}")
def example(name: Literal["classic", "thick", "wave"]):
    return db.create(db.EXAMPLES[name].read_bytes(), name)


@app.get("/api/scans/{scan_id}")
def scan(scan_id: str):
    with db.connect() as con:
        return db.describe(db.row_for(con, scan_id))


@app.get("/api/scans/{scan_id}/{kind}")
def image(scan_id: str, kind: Literal["preview", "thumb"]):
    field = "preview" if kind == "preview" else "thumb"
    with db.connect() as con:
        row = con.execute(f"SELECT {field} FROM scans WHERE id=?", (scan_id,)).fetchone()
    if not row:
        raise HTTPException(404)
    return Response(row[0], media_type="image/jpeg")


@app.patch("/api/scans/{scan_id}")
def edit(scan_id: str, action: Rate | Add | Remove):
    return db.change(scan_id, action)


@app.delete("/api/scans/{scan_id}")
def delete(scan_id: str, revision: int):
    with db.connect() as con:
        cur = con.execute("DELETE FROM scans WHERE id=? AND revision=?", (scan_id, revision))
        if not cur.rowcount:
            raise db.Conflict("记录已更新或已被删除，请刷新后再试。")
    return {"deleted": scan_id}


@app.get("/api/export")
def export():
    path = db.make_archive()
    return FileResponse(path, filename="FriesDetect-training.zip", media_type="application/zip",
                        background=BackgroundTask(path.unlink, missing_ok=True))


dist = db.BASE / "dist"
app.mount("/", StaticFiles(directory=dist, html=True, check_dir=False), name="web")


if __name__ == "__main__":
    port = int(os.getenv("FRIES_PORT", "8371"))
    if "--open" in sys.argv or "--inbox" in sys.argv:
        url = f"http://127.0.0.1:{port}/"
        target = url + ("#inbox" if "--inbox" in sys.argv else "")
        try:
            direct = urllib.request.build_opener(urllib.request.ProxyHandler({}))
            with direct.open(url + "api/health", timeout=.75) as res:
                if b"FriesDetect" in res.read(256):
                    webbrowser.open(target)
                    sys.exit()
        except (urllib.error.URLError, TimeoutError):
            pass
        threading.Timer(1.25, lambda: webbrowser.open(target)).start()
    uvicorn.run(app, host="127.0.0.1", port=port, proxy_headers=False, access_log=False)
