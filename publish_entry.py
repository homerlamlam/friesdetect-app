"""Update just the two public GitHub Pages files. Keep the application and its data local."""
from base64 import b64decode, b64encode
import json
from pathlib import Path
import re
import subprocess
import sys

BASE = Path(__file__).resolve().parent
REPO = "homerlamlam/friesdetect"
ENTRY = "https://homerlamlam.github.io/friesdetect/"


def github(path, payload=None):
    args = ["gh", "api", f"repos/{REPO}/contents/{path}"]
    if payload is not None:
        args.extend(["-X", "PUT", "--input", "-"])
    response = subprocess.run(args, capture_output=True, timeout=25, encoding="utf-8", errors="replace",
                              input=json.dumps(payload) if payload is not None else None)
    if response.returncode:
        if payload is None and "HTTP 404" in response.stderr:
            return None
        raise RuntimeError("GitHub 更新失败，请检查网络及 gh auth status。")
    return json.loads(response.stdout)


def upload(path, content):
    if path not in {"current.txt","index.html"}:
        raise ValueError("只允许上传入口和地址。")
    old = github(path)
    if old and b64decode(old["content"]) == content:
        return
    payload = {"message": "Update FriesDetect trial entry", "content": b64encode(content).decode("ascii")}
    if old:
        payload["sha"] = old["sha"]
    github(path, payload)


def publish(link, *, include_html=False):
    if not re.fullmatch(r"https://[a-z0-9-]+\.trycloudflare\.com/", link):
        raise ValueError("试玩地址无效。")
    if include_html:
        upload("index.html", (BASE / "entry" / "index.html").read_bytes())
    upload("current.txt", (link + "\n").encode("ascii"))


if __name__ == "__main__":
    publish((BASE/"tmp"/"trial-url.txt").read_text("utf-8").strip(), include_html="--page" in sys.argv)
    from trial import make_qr
    make_qr()
    print(ENTRY)
