"""Single-worker trial server. No desktop endpoints, files or phone pairing."""
import asyncio
from collections import Counter
from contextlib import asynccontextmanager, suppress
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from hashlib import sha256
import json
import os
import re
import secrets
import shutil
from time import monotonic
from typing import Literal
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, StrictBool
from starlette.background import BackgroundTask
from starlette.concurrency import run_in_threadpool
import uvicorn

from actions import Add, Rate, Remove
import feedback
import storage as db
import vision

ROOT = feedback.ROOT
DIST = db.BASE / "dist-cloud"
COOKIE = "fries_trial_v1"
MAX_PHOTO = 3 * 1024 * 1024
MAX_SCANS = int(os.getenv("FRIES_MAX_SCANS", "1000"))
MAX_USER = 30
MAX_JOBS = 4
TUNNEL = os.getenv("FRIES_TUNNEL") == "1"


def init():
    if ROOT == db.ROOT.resolve() or ROOT.is_relative_to(DIST.resolve()):
        raise RuntimeError("请单独指定非公开的试玩数据目录。")
    ROOT.mkdir(parents=True, exist_ok=True)
    with db.connect(ROOT) as con:
        con.execute("PRAGMA journal_mode=WAL")
        con.execute("""CREATE TABLE IF NOT EXISTS scans(
            owner TEXT NOT NULL, id TEXT PRIMARY KEY, created TEXT NOT NULL, updated TEXT NOT NULL,
            example TEXT, revision INTEGER NOT NULL, width INTEGER, height INTEGER,
            engine TEXT, fries TEXT, original BLOB, thumb BLOB,
            share TEXT UNIQUE, consent INTEGER NOT NULL DEFAULT 0, UNIQUE(owner, example)
        )""")
        # Existing private uploads, link shares and training consents stay unlisted.
        if "gallery" not in {col["name"] for col in con.execute("PRAGMA table_info(scans)")}:
            con.execute("ALTER TABLE scans ADD COLUMN gallery TEXT")
        con.execute("CREATE UNIQUE INDEX IF NOT EXISTS gallery_key ON scans(gallery) WHERE gallery IS NOT NULL")
        con.execute("CREATE INDEX IF NOT EXISTS expiration ON scans(created)")
    purge()


def expiry_cutoff():
    return (datetime.now(timezone.utc) - timedelta(days=7)).isoformat(timespec="milliseconds")


def purge():
    with db.connect(ROOT) as con:
        con.execute("DELETE FROM scans WHERE created < ?", (expiry_cutoff(),))


async def housekeeping():
    while True:
        await asyncio.sleep(300)
        await run_in_threadpool(purge)


@asynccontextmanager
async def lifespan(app):
    init()
    app.state.lane = asyncio.Lock()
    app.state.jobs = 0
    app.state.rates = Counter()
    app.state.window = monotonic()
    task = asyncio.create_task(housekeeping())
    try:
        yield
    finally:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


@app.exception_handler(ValueError)
async def invalid(request, exc):
    return JSONResponse({"detail": str(exc)}, 400)


@app.exception_handler(KeyError)
async def missing(request, exc):
    return JSONResponse({"detail": exc.args[0]}, 404)


@app.exception_handler(db.Conflict)
async def conflict(request, exc):
    return JSONResponse({"detail": str(exc)}, 409)


def within_limit(request, bucket, per_user, per_ip, total):
    state = request.app.state
    if monotonic() - state.window >= 60:
        state.rates.clear()
        state.window = monotonic()
    peer = request.client.host
    if TUNNEL and peer in ("127.0.0.1", "::1"):
        peer = request.headers.get("cf-connecting-ip", peer)
    keys = [(bucket, "all"), (bucket, "peer", peer), (bucket, "owner", request.state.owner)]
    if any(state.rates[k] >= n for k, n in zip(keys, [total, per_ip, per_user])):
        return False
    state.rates.update(keys)
    return True


@app.middleware("http")
async def access(request: Request, call_next):
    path = request.url.path
    api = path.startswith("/api/")
    landing = path in ("/", "/index.html")
    guest = request.cookies.get(COOKIE, "")
    new = not re.fullmatch(r"[A-Za-z0-9_-]{43}", guest)
    if new:
        guest = secrets.token_urlsafe(32)
    request.state.owner = sha256(guest.encode()).hexdigest()

    if api:
        public = path.startswith(("/api/shared/", "/api/gallery/")) or path in ("/api/health", "/api/gallery")
        if new and not public:
            return JSONResponse({"detail": "请允许本站使用 Cookie，再刷新页面。"}, 401)
        if request.method not in ("GET", "HEAD"):
            if request.headers.get("x-fries") != "1" or request.headers.get("sec-fetch-site") == "cross-site":
                return Response(status_code=403)
            size = request.headers.get("content-length", "0")
            limit = MAX_PHOTO if path == "/api/scans" else 4096
            reads_body = request.method != "DELETE" and not path.startswith("/api/examples/")
            if not size.isdecimal() or len(size) > 9 or int(size) > limit or (
                    reads_body and "transfer-encoding" in request.headers):
                return JSONResponse({"detail": "上传内容太大，请缩小后再试。"}, 413)
        if not within_limit(request, "api", 240, 900, 1800):
            return JSONResponse({"detail": "操作过于频繁，请稍后再试。"}, 429)
    result = await call_next(request)
    if landing and result.status_code == 200 and new:
        local = request.url.hostname in {"127.0.0.1", "localhost", "::1", "testserver"}
        result.set_cookie(COOKIE, guest, max_age=30*86400, httponly=True, samesite="lax", secure=not local)
    if api or landing:
        result.headers["Cache-Control"] = "private, no-store"
    result.headers["Referrer-Policy"] = "no-referrer"
    result.headers["X-Content-Type-Options"] = "nosniff"
    result.headers["X-Frame-Options"] = "DENY"
    result.headers["Content-Security-Policy"] = ("default-src 'self'; img-src 'self' data: blob:; "
                                                 "style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; "
                                                 "object-src 'none'; base-uri 'none'; form-action 'self'")
    return result


@asynccontextmanager
async def slot(request):
    state = request.app.state
    if state.jobs >= MAX_JOBS:
        raise HTTPException(429, "前面已经有几盒薯条在排队，请稍后再试。")
    state.jobs += 1
    try:
        async with state.lane:
            yield
    finally:
        state.jobs -= 1


@lru_cache(maxsize=3)
def sample(name):
    return analyse((DIST / "photos" / db.EXAMPLES[name].name).read_bytes())


def analyse(data):
    im = db.open_photo(data, cloud=True)
    im.thumbnail((1280, 1280))
    im.info.clear()
    return im.width, im.height, json.dumps(vision.analyse(im)), db.jpeg(im, 1280), db.jpeg(im, 384)


def create(owner, data=None, example=None):
    with db.connect(ROOT) as con:
        if example:
            found = con.execute("SELECT id FROM scans WHERE owner=? AND example=?", (owner, example)).fetchone()
            if found:
                return db.describe(db.row_for(con, found[0], owner))
        if con.execute("SELECT COUNT(*) FROM scans WHERE owner=?", (owner,)).fetchone()[0] >= MAX_USER:
            raise HTTPException(409, "最多保留 30 次检测，请先在历史记录中删除旧照片。")
        if (con.execute("SELECT COUNT(*) FROM scans").fetchone()[0] >= MAX_SCANS
                or shutil.disk_usage(ROOT).free < 1024**3):
            raise HTTPException(503, "试玩存储暂时已满，请稍后再试。")
    width, height, fries, photo, thumb = sample(example) if example else analyse(data)
    sid, date = uuid4().hex, db.now()
    with db.connect(ROOT) as con:
        con.execute("""INSERT INTO scans(owner, id, created, updated, example, revision, width, height,
                    engine, fries, original, thumb) VALUES(?,?,?,?,?,1,?,?,?,?,?,?)""",
                    (owner, sid, date, date, example, width, height, vision.VERSION, fries, photo, thumb))
        return db.describe(db.row_for(con, sid, owner))


@app.get("/api/health")
def health():
    return {"app": "FriesDetect", "mode": "cloud"}


@app.post("/api/feedback")
async def submit_feedback(request: Request, note: feedback.Note):
    if not within_limit(request, "feedback", 3, 12, 60):
        raise HTTPException(429, "反馈提交得太快了，请稍等一分钟再试。")
    return await run_in_threadpool(feedback.save, ROOT, note)


@app.get("/api/scans")
def history(request: Request):
    with db.connect(ROOT) as con:
        return [db.describe(row, summary=True) for row in
                con.execute(f"SELECT {db.COLUMNS}, consent, share, gallery FROM scans WHERE owner=? ORDER BY updated DESC",
                            (request.state.owner,))]


@app.post("/api/scans")
async def upload(request: Request):
    if not within_limit(request, "upload", 6, 20, 40):
        raise HTTPException(429, "每分钟最多上传 6 张，请稍等再试。")
    async with slot(request):
        try:
            data = await asyncio.wait_for(request.body(), timeout=15)
        except asyncio.TimeoutError:
            raise HTTPException(408, "照片上传超时，请检查网络。")
        if len(data) > MAX_PHOTO:
            raise HTTPException(413, "压缩后仍超过 3 MB，请换一张照片。")
        return await run_in_threadpool(create, request.state.owner, data)


@app.post("/api/examples/{name}")
async def example(request: Request, name: Literal["classic", "thick", "wave"]):
    if not within_limit(request, "examples", 15, 60, 150):
        raise HTTPException(429, "示例请求较多，请稍后再试。")
    async with slot(request):
        return await run_in_threadpool(create, request.state.owner, None, name)


@app.get("/api/scans/{sid}")
def scan(request: Request, sid: str):
    with db.connect(ROOT) as con:
        return db.describe(db.row_for(con, sid, request.state.owner))


@app.get("/api/scans/{sid}/{kind}")
def image(request: Request, sid: str, kind: Literal["thumb", "preview"]):
    col = "original" if kind == "preview" else "thumb"
    with db.connect(ROOT) as con:
        row = con.execute(f"SELECT {col} FROM scans WHERE id=? AND owner=?", (sid, request.state.owner)).fetchone()
    if not row:
        raise HTTPException(404)
    return Response(row[0], media_type="image/jpeg")


@app.patch("/api/scans/{sid}")
def edit(request: Request, sid: str, action: Rate | Add | Remove):
    return db.change(sid, action, cloud_root=ROOT, owner=request.state.owner)


@app.delete("/api/scans/{sid}")
def delete(request: Request, sid: str, revision: int):
    with db.connect(ROOT) as con:
        cur = con.execute("DELETE FROM scans WHERE id=? AND owner=? AND revision=?",
                          (sid, request.state.owner, revision))
        if not cur.rowcount:
            raise db.Conflict("记录已更新或已被删除，请刷新后再试。")
    return {"deleted": sid}


class Option(BaseModel):
    revision: int
    enabled: StrictBool


@app.put("/api/scans/{sid}/{option}")
def settings(request: Request, sid: str, option: Literal["share", "consent", "gallery"], action: Option):
    owner = request.state.owner
    with db.connect(ROOT) as con:
        con.execute("BEGIN IMMEDIATE")
        row = db.row_for(con, sid, owner)
        if row["revision"] != action.revision:
            raise db.Conflict("这条记录已更新，请刷新后再试。")
        if option == "consent":
            if row["example"] or (action.enabled and not db.describe(row)["rated"]):
                raise ValueError("请先给自己上传的薯条打分。")
            value = int(action.enabled)
        elif option == "gallery":
            if action.enabled and (row["example"] or row["created"] < expiry_cutoff() or not json.loads(row["fries"])):
                raise ValueError("只能公开自己上传且有检测结果的照片。")
            value = (row["gallery"] or secrets.token_urlsafe(24)) if action.enabled else None
        else:
            value = (row["share"] or secrets.token_urlsafe(24)) if action.enabled else None
        con.execute(f"UPDATE scans SET {option}=?, updated=?, revision=revision+1 WHERE id=? AND owner=?",
                    (value, db.now(), sid, owner))
        return db.describe(db.row_for(con, sid, owner))


LISTED = "gallery IS NOT NULL AND example IS NULL AND created>=?"


@app.get("/api/gallery")
def gallery():
    # Up to two rows of candidates so the browser can skip the last three.
    with db.connect(ROOT) as con:
        rows = con.execute(f"SELECT gallery, fries FROM scans WHERE {LISTED} ORDER BY random() LIMIT 6",
                           (expiry_cutoff(),))
        return [{"key": row["gallery"], "score": db.describe(row, summary=True)["score"]} for row in rows]


def listed(key, columns):
    with db.connect(ROOT) as con:
        row = con.execute(f"SELECT {columns} FROM scans WHERE gallery=? AND {LISTED}",
                          (key, expiry_cutoff())).fetchone()
    if not row:
        raise HTTPException(404, "这盒薯条已撤下或已过期。")
    return row


@app.get("/api/gallery/{key}")
def gallery_item(key: str):
    item = db.describe(listed(key, "width, height, fries"))
    # The public gallery only shows predictions. Tasting scores stay link-only.
    item.update(rated=0, personal=None, example=None)
    item["fries"] = [{k: f[k] for k in ("id", "number", "center", "bbox", "polygon", "predicted", "features")}
                     | {"rating": None} for f in item["fries"]]
    return item


@app.get("/api/gallery/{key}/{kind}")
def gallery_image(key: str, kind: Literal["thumb", "preview"]):
    row = listed(key, "thumb" if kind == "thumb" else "original")
    return Response(row[0], media_type="image/jpeg")


@app.get("/api/shared/{key}")
def shared(key: str):
    with db.connect(ROOT) as con:
        row = con.execute(f"SELECT {db.COLUMNS} FROM scans WHERE share=?", (key,)).fetchone()
    if not row:
        raise HTTPException(404, "分享已取消或已过期。")
    item = db.describe(row)
    return {k: item[k] for k in ("width", "height", "count", "rated", "score", "personal", "fries", "example")}


@app.get("/api/shared/{key}/preview")
def shared_photo(key: str):
    with db.connect(ROOT) as con:
        row = con.execute("SELECT original FROM scans WHERE share=?", (key,)).fetchone()
    if not row:
        raise HTTPException(404)
    return Response(row[0], media_type="image/jpeg")


@app.get("/api/export")
async def export(request: Request):
    if not within_limit(request, "export", 2, 6, 12):
        raise HTTPException(429, "刚刚已经导出过，请稍等再试。")
    async with slot(request):
        path = await run_in_threadpool(db.make_archive, cloud_root=ROOT, owner=request.state.owner)
    return FileResponse(path, filename="FriesDetect-training.zip", media_type="application/zip",
                        background=BackgroundTask(path.unlink, missing_ok=True))


app.mount("/", StaticFiles(directory=DIST, html=True, check_dir=False), name="web")


if __name__ == "__main__":
    os.environ.setdefault("FRIES_THREADS", "2")
    uvicorn.run(app, host=os.getenv("FRIES_BIND", "127.0.0.1"), port=int(os.getenv("PORT", "7860")),
                proxy_headers=False, access_log=False, limit_concurrency=48, timeout_keep_alive=5)
