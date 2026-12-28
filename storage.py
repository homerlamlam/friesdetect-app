"""SQLite storage. Desktop and guest services use separate database files."""
from contextlib import contextmanager
import csv
from datetime import datetime, timezone
from io import BytesIO, StringIO
import json
import os
from pathlib import Path
import sqlite3
import tempfile
from uuid import uuid4
from zipfile import ZipFile, ZIP_DEFLATED

from PIL import Image, ImageOps, ImageDraw, UnidentifiedImageError
from pillow_heif import register_heif_opener

import vision

register_heif_opener()
BASE = Path(__file__).resolve().parent
ROOT = Path(os.environ.get("FRIES_DATA_DIR", BASE / "data"))
EXAMPLES = {k: BASE / "static" / "photos" / (k + ".webp") for k in ("classic", "thick", "wave")}
MAX_BYTES = 25 * 1024 * 1024
COLUMNS = "id, created, updated, example, revision, width, height, engine, fries"


def now():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


@contextmanager
def connect(cloud_root=None):
    path = ROOT / "fries.sqlite3" if cloud_root is None else cloud_root / "guests.sqlite3"
    con = sqlite3.connect(path, timeout=15)
    con.row_factory = sqlite3.Row
    try:
        with con:
            yield con
    finally:
        con.close()


def init():
    ROOT.mkdir(parents=True, exist_ok=True)
    with connect() as con:
        con.execute("PRAGMA journal_mode=WAL")
        con.execute("""CREATE TABLE IF NOT EXISTS scans(
            id TEXT PRIMARY KEY, created TEXT NOT NULL, updated TEXT NOT NULL,
            example TEXT UNIQUE, revision INTEGER, width INTEGER, height INTEGER,
            engine TEXT, fries TEXT, original BLOB, preview BLOB, thumb BLOB
        )""")


def open_photo(data, *, cloud=False):
    try:
        with Image.open(BytesIO(data)) as im:
            if cloud and (im.format not in {"JPEG", "PNG", "WEBP"} or im.width * im.height > 4_000_000):
                raise ValueError("请上传 400 万像素以内的 JPG、PNG 或 WebP 照片。")
            if im.format not in {"JPEG", "PNG", "WEBP", "HEIF", "AVIF"}:
                raise ValueError("请使用 JPG、PNG、WebP 或 HEIC 照片。")
            if im.width * im.height > 54_000_000:
                raise ValueError("照片像素过大，请缩小到 5400 万像素以内。")
            if min(im.size) < 80 or max(im.size) > 8 * min(im.size):
                raise ValueError("图片太小或太窄，请换一张能看到整根薯条的照片。")
            im = ImageOps.exif_transpose(im)
            if im.has_transparency_data:
                bg = Image.new("RGB", im.size, "white")
                rgba = im.convert("RGBA")
                bg.paste(rgba, mask=rgba.getchannel("A"))
                return bg
            return im.convert("RGB")
    except (UnidentifiedImageError, SyntaxError, OSError, Image.DecompressionBombError) as e:
        raise ValueError("读不出这张照片，请换一张 JPG、PNG、WebP 或 HEIC 图片。") from e


def jpeg(im, side=None):
    if side:
        im = im.copy()
        im.thumbnail((side, side), Image.Resampling.LANCZOS)
    data = BytesIO()
    im.save(data, format="JPEG", quality=95 if not side else 90)
    return data.getvalue()


def describe(row, summary=False):
    item = dict(row)
    fries = json.loads(item.pop("fries"))
    rated = [f["rating"] for f in fries if f["rating"] is not None]
    item.update(count=len(fries), rated=len(rated),
                score=int(sum(f["predicted"] for f in fries) / len(fries) + .5) if fries else None,
                personal=int(sum(rated) / len(rated) + .5) if rated else None)
    if not summary:
        item["fries"] = fries
    return item


def row_for(con, scan_id, owner=None):
    if owner is None:
        row = con.execute(f"SELECT {COLUMNS} FROM scans WHERE id=?", (scan_id,)).fetchone()
    else:
        row = con.execute(f"SELECT {COLUMNS}, share, consent, gallery FROM scans WHERE id=? AND owner=?",
                          (scan_id, owner)).fetchone()
    if row is None:
        raise KeyError("找不到这次检测，它可能已被删除。")
    return row


def create(data: bytes, example=None):
    if example:
        with connect() as con:
            saved = con.execute(f"SELECT {COLUMNS} FROM scans WHERE example=?", (example,)).fetchone()
            if saved:
                return describe(saved)
    im = open_photo(data)
    fries = vision.analyse(im)
    scan_id, date = uuid4().hex, now()
    with connect() as con:
        con.execute("""INSERT OR IGNORE INTO scans VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (scan_id, date, date, example, 1, im.width, im.height, vision.VERSION,
                     json.dumps(fries), data, jpeg(im, 1920), jpeg(im, 480)))
        if example:
            scan_id = con.execute("SELECT id FROM scans WHERE example=?", (example,)).fetchone()[0]
        return describe(row_for(con, scan_id))


class Conflict(Exception):
    pass


def change(scan_id, action, *, cloud_root=None, owner=None):
    if cloud_root is not None and not owner:
        raise ValueError("缺少访客身份。")
    with connect(cloud_root) as con:
        con.execute("BEGIN IMMEDIATE")
        row = row_for(con, scan_id, owner)
        if row["revision"] != action.revision:
            raise Conflict("这条记录已在其他页面更新，请刷新后再试。")
        fries = json.loads(row["fries"])
        if action.op == "add":
            if len(fries) >= 180:
                raise ValueError("单张最多能标记 180 根，请分成两张拍。")
            data = con.execute("SELECT original FROM scans WHERE id=?", (scan_id,)).fetchone()[0]
            new = vision.mark(open_photo(data), action.a, action.b)
            new["number"] = max((f["number"] for f in fries), default=0) + 1
            fries.append(new)
        else:
            target = next((f for f in fries if f["id"] == action.fry), None)
            if target is None:
                raise KeyError("找不到这根薯条，请刷新页面。")
            if action.op == "rate":
                target["rating"] = action.rating
            elif action.op == "remove":
                fries.remove(target)
        con.execute("UPDATE scans SET fries=?, updated=?, revision=revision+1 WHERE id=?",
                    (json.dumps(fries), now(), scan_id))
        if owner is not None and not fries:
            con.execute("UPDATE scans SET gallery=NULL WHERE id=? AND owner=?", (scan_id, owner))
        return describe(row_for(con, scan_id, owner))


def make_archive(*, cloud_root=None, owner=None, training=False):
    """Keep originals on the host. Export upright images without GPS or other EXIF."""
    filters, params = ["example IS NULL"], ()
    if cloud_root is not None:
        if training and owner is None:
            filters.append("consent=1")
        elif owner and not training:
            filters.append("owner=?")
            params = (owner,)
        else:
            raise ValueError("需要指定导出范围。")
    elif training or owner:
        raise ValueError("请选择云端数据目录。")
    handle = tempfile.NamedTemporaryFile(suffix=".zip", delete=False)
    path = Path(handle.name)
    handle.close()
    try:
        with connect(cloud_root) as con, ZipFile(path, "w", compression=ZIP_DEFLATED, compresslevel=3) as z:
            labels = StringIO(newline="")
            writer = csv.writer(labels)
            writer.writerow(["scan_id", "fry_id", "number", "photo", "crop", "source",
                             "predicted", "rating", "x", "y", "width", "height"])
            records = []
            rows = con.execute(f"SELECT {COLUMNS}, original FROM scans WHERE {' AND '.join(filters)} ORDER BY created", params)
            for row in rows:
                info = dict(row)
                raw = info.pop("original")
                scan = describe(info)
                if not scan["rated"]:
                    continue
                photo = open_photo(raw)
                sid = scan["id"]
                scan["photo"] = f"photos/{sid}.jpg"
                z.writestr(scan["photo"], jpeg(photo))
                for f in scan["fries"]:
                    if f["rating"] is None:
                        continue
                    # The PNG alpha plane carries the per-fry segmentation/annotation.
                    pts = [(round(x * photo.width), round(y * photo.height)) for x, y in f["polygon"]]
                    x0, y0 = map(min, zip(*pts))
                    x1, y1 = map(max, zip(*pts))
                    crop = photo.crop((x0, y0, min(photo.width, x1+1), min(photo.height, y1+1)))
                    alpha = Image.new("L", crop.size)
                    ImageDraw.Draw(alpha).polygon([(x-x0, y-y0) for x,y in pts], fill=255)
                    crop.info.clear()
                    crop.putalpha(alpha)
                    buf = BytesIO()
                    crop.save(buf, format="PNG")
                    f["crop"] = f"crops/{sid}_{f['id']}.png"
                    z.writestr(f["crop"], buf.getvalue())
                    writer.writerow([sid, f["id"], f["number"], scan["photo"], f["crop"], f["source"],
                                     f["predicted"], f["rating"], *f["bbox"]])
                records.append(scan)
            z.writestr("labels.csv", labels.getvalue().encode("utf-8-sig"))
            z.writestr("annotations.json", json.dumps({"schema": 1, "scans": records}, ensure_ascii=False, indent=2))
            z.writestr("README.txt", """FriesDetect v1
labels.csv 仅含真实上传中有试吃分的薯条。rating 是人工分，predicted 是外观估分，均为 0 到 100。
photos/ 是按拍摄方向校正、去除元数据的整图。crops/ 中 PNG 的透明通道为标记范围。
annotations.json 保留入选照片的全部标记。未试吃为 null，不能作为训练标签。
bbox 为左上角 x、y、宽、高。polygon 与 center 为 x、y 坐标。数值均按整图宽高归一化到 0 到 1。
source 为 manual 时标注是两端连线附近的取样区，非完整轮廓。自动检测的轮廓也需检查。
score 是整盒的预测均分，personal 只统计已尝过的薯条。训练和验证请按 scan_id 分组，避免同图泄漏。
""")
        return path
    except BaseException:
        path.unlink(missing_ok=True)
        raise
