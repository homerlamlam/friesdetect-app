"""Create an allowlisted bundle including verified weights. Never package visitor data."""
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile
import re
from hashlib import file_digest
from setup_models import HASHES

BASE = Path(__file__).resolve().parent
runtime = ["cloud.py", "feedback.py", "storage.py", "vision.py", "actions.py", "setup_models.py", "export_training.py",
           "requirements.txt", "Dockerfile", ".dockerignore", "CLOUD.md",
           "models/prompts.npy", "models/CLIP-LICENSE", "models/SAM-LICENSE"]
assets = ["index.html", "fries.svg", "detective.webp", "heading.woff2", "ui.woff2",
          "photos/classic.webp", "photos/thick.webp", "photos/wave.webp",
          "Lilita-One-LICENSE.txt", "Noto-Sans-SC-LICENSE.txt"]
dist = BASE/"dist-cloud"
built = [f.name for f in (dist/"assets").iterdir()
         if re.fullmatch(r"(index-[\w-]+\.(js|css)|lilita-one-latin-400-normal-[\w-]+\.woff2)",f.name)]
if len(built)!=3 or "云端试玩" not in next((dist/"assets"/a).read_text("utf-8") for a in built if a.endswith(".js")):
    raise SystemExit("请先执行 npm run build:cloud。")
runtime += ["dist-cloud/"+asset for asset in assets] + ["dist-cloud/assets/"+a for a in built]
for name, digest in HASHES.items():
    with (BASE/"models"/name).open("rb") as handle:
        if file_digest(handle, "sha256").hexdigest() != digest:
            raise SystemExit("模型文件不完整，请先执行 setup_models.py。")
    runtime.append("models/"+name)

out = BASE/"output"/"FriesDetect-Cloud.zip"
out.parent.mkdir(exist_ok=True)
with ZipFile(out, "w", compression=ZIP_DEFLATED, compresslevel=2) as z:
    for name in runtime:
        path = BASE/name
        if path.resolve() != path or not path.is_file():
            raise ValueError(name)
        z.write(path, name)
with ZipFile(out) as z:
    assert set(z.namelist())==set(runtime) and not z.testzip()
print(f"{out}, {len(runtime)} files, {out.stat().st_size/1024**2:.1f} MiB")
