"""Start or stop one temporary public demo without exposing the desktop app."""
from hashlib import file_digest
import os
from pathlib import Path
import re
import subprocess
import sys
import threading
import time
from publish_entry import ENTRY, publish

BASE = Path(__file__).resolve().parent
TEMP = BASE / "tmp"
CLIENT = TEMP / "cloudflared-2026.12.2.exe"
SHA256 = "6957105acaf646bd45a85f651057bde93738a7124dc41d6324f8abfe530a7264"
STOP = TEMP / "trial-stop"
LINK = TEMP / "trial-url.txt"
QR = BASE / "output" / "FriesDetect-QR.png"
PUBLIC = BASE / "dist-cloud" / "trial-link.txt"
URL = "http://127.0.0.1:7860"


def make_qr(*, fixed=True):
    import qrcode
    link = LINK.read_text(encoding="utf-8").strip()
    if not re.fullmatch(r"https://[a-z0-9-]+\.trycloudflare\.com/", link):
        raise ValueError("临时链接无效。")
    QR.parent.mkdir(exist_ok=True)
    public_link = ENTRY if fixed else link
    PUBLIC.write_text(public_link, encoding="utf-8")
    code = qrcode.QRCode(box_size=7, border=4)
    code.add_data(public_link)
    code.make_image().save(QR)


def main():
    TEMP.mkdir(exist_ok=True)
    if sys.argv[1:] == ["--stop"]:
        STOP.touch()
        print("已发出停止信号。")
        return
    if sys.argv[1:] != ["--public"]:
        sys.exit("使用 --public 开放试玩，或 --stop 停止。")
    with CLIENT.open("rb") as handle:
        if file_digest(handle, "sha256").hexdigest() != SHA256:
            sys.exit("Cloudflare 工具校验失败。")
    os.environ["FRIES_TUNNEL"] = "1"
    os.environ.setdefault("FRIES_THREADS", "4")
    import uvicorn
    import cloud
    if not (cloud.DIST / "index.html").is_file():
        sys.exit("请先运行 npm run build:cloud")
    config = uvicorn.Config(cloud.app, host="127.0.0.1", port=7860, proxy_headers=False,
                            access_log=False, limit_concurrency=48, timeout_keep_alive=5)
    server = uvicorn.Server(config)
    worker = threading.Thread(target=server.run, daemon=True)
    worker.start()
    while worker.is_alive() and not server.started:
        time.sleep(.1)
    if not server.started or not worker.is_alive():
        sys.exit("试玩服务未启动。若已在运行，请查看 tmp/trial-url.txt。")
    STOP.unlink(missing_ok=True)
    LINK.unlink(missing_ok=True)
    PUBLIC.unlink(missing_ok=True)
    print("本机预览 " + URL + "，正在启动临时公网链接…", flush=True)
    tunnel = subprocess.Popen([str(CLIENT), "tunnel", "--no-autoupdate", "--protocol", "http2",
                               "--edge-ip-version", "4", "--url", URL], cwd=TEMP, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")

    def watch():
        published = False
        for line in tunnel.stdout:
            match = re.search(r"https://[a-z0-9-]+\.trycloudflare\.com", line)
            if match and not LINK.exists():
                LINK.write_text(match.group() + "/\n", encoding="utf-8")
                print("临时网址 " + match.group() + "/", flush=True)
                make_qr(fixed=False)
            elif "Registered tunnel connection" in line:
                print("临时隧道已连接。关闭窗口或运行停止脚本即可结束。", flush=True)
                if not published and LINK.is_file():
                    try:
                        publish(LINK.read_text(encoding="utf-8").strip())
                        if tunnel.poll() is not None or STOP.exists():
                            return
                        make_qr()
                        published = True
                        print("固定入口 " + ENTRY + "，GitHub Pages 更新需要一点时间。", flush=True)
                    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError):
                        print("固定入口暂时未更新，请先使用临时网址。检查 gh auth status 后可运行 publish_entry.py 重试。", flush=True)
                    print("手机二维码 " + str(QR), flush=True)
            elif " ERR " in line or "error" in line.lower():
                # No request URLs, visitor IDs or share links in the local log.
                if "http://" not in line and "/api/" not in line:
                    print(line.strip()[:360], flush=True)

    reader = threading.Thread(target=watch, daemon=True)
    reader.start()
    try:
        while worker.is_alive() and tunnel.poll() is None and not STOP.exists():
            time.sleep(.4)
    except KeyboardInterrupt:
        pass
    finally:
        if tunnel.poll() is None:
            tunnel.terminate()
        tunnel.wait(timeout=10)
        reader.join(timeout=2)
        server.should_exit = True
        worker.join(timeout=10)
        LINK.unlink(missing_ok=True)
        PUBLIC.unlink(missing_ok=True)
        STOP.unlink(missing_ok=True)
        print("已停止公网试玩。", flush=True)
    if tunnel.returncode:
        sys.exit(tunnel.returncode)


if __name__ == "__main__":
    main()
