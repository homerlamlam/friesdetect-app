"""A temporary second listener, started only when the desktop asks to pair a phone."""
from base64 import b64encode
from io import BytesIO
from ipaddress import ip_address, ip_network
import secrets
import socket
import threading
import time

import qrcode
import uvicorn


def lan_ip():
    ranges = [ip_network(v) for v in ("192.168.0.0/16", "10.0.0.0/8", "172.16.0.0/12")]
    ips = socket.gethostbyname_ex(socket.gethostname())[2]
    for block in ranges:
        for addr in ips:
            if ip_address(addr) in block:
                return addr
    raise ValueError("未找到局域网地址，请确认电脑和手机已接入同一个路由器。")


class PhoneLink:
    duration = 2 * 3600

    def __init__(self):
        self.lock = threading.RLock()
        self.server = None
        self.key = ""
        self.host = ""
        self.expiry = 0
        self.timer = None

    def active(self):
        return bool(self.key) and self.expiry > time.time()

    def valid(self, token):
        return self.active() and secrets.compare_digest(self.key.encode(), token.encode())

    def stop(self):
        with self.lock:
            self.key = ""
            if self.server:
                self.server.should_exit = True
                self.server = None
            if self.timer:
                self.timer.cancel()
                self.timer = None

    def start(self, app):
        with self.lock:
            if not self.active():
                self.stop()
                ip = lan_ip()
                sock = socket.socket()
                sock.bind((ip, 0))
                self.host = f"{ip}:{sock.getsockname()[1]}"
                self.key = secrets.token_urlsafe(24)
                self.expiry = time.time() + self.duration
                config = uvicorn.Config(app, lifespan="off", proxy_headers=False, access_log=False, log_level="warning")
                self.server = uvicorn.Server(config)
                worker = threading.Thread(target=self.server.run, kwargs={"sockets": [sock]}, daemon=True)
                worker.start()
                self.timer = threading.Timer(self.duration, self.stop)
                self.timer.daemon = True
                self.timer.start()
            url = f"http://{self.host}/#pair={self.key}"
            png = BytesIO()
            qrcode.make(url, border=3, box_size=7).save(png, format="PNG")
            return {"qr": "data:image/png;base64," + b64encode(png.getvalue()).decode(),
                    "url": url, "expiry": round(self.expiry * 1000)}


phone = PhoneLink()
