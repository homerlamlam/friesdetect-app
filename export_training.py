"""Run on the server, never a web endpoint. Export opt-in, rated, unexpired uploads."""
from datetime import datetime, timezone
from pathlib import Path
import shutil
from uuid import uuid4
from zipfile import ZipFile
import json

import cloud
import storage as db


def export():
    if not (cloud.ROOT / "guests.sqlite3").is_file():
        raise SystemExit("找不到试玩数据库，请核对 FRIES_CLOUD_DATA。")
    cloud.purge()
    archive = db.make_archive(cloud_root=cloud.ROOT, training=True)
    try:
        with ZipFile(archive) as z:
            records = json.loads(z.read("annotations.json"))["scans"]
        if not records:
            print("暂时没有已授权且已试吃的照片。")
            return
        destination = Path(cloud.ROOT) / "exports"
        destination.mkdir(exist_ok=True)
        name = datetime.now(timezone.utc).strftime("ratings-%Y%m%d-%H%M%S-") + uuid4().hex[:6] + ".zip"
        shutil.move(archive, destination / name)
        print(f"已导出 {len(records)} 张照片、{sum(s['rated'] for s in records)} 根已评分薯条。")
        print(destination / name)
    finally:
        archive.unlink(missing_ok=True)


if __name__ == "__main__":
    export()
