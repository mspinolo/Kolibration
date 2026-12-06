"""Shared helpers: a fake pattern server, pack fixtures and a plugin runner."""
import hashlib
import json
import os
import shutil
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import kodi_mocks as km

ADDON_DIR = km.ADDON_DIR
PROFILE = km.PROFILE
SETTINGS, LOG, KODI_SETTINGS, RPC = km.SETTINGS, km.LOG, km.KODI_SETTINGS, km.RPC
YESNO, PROGRESS, PLAYER, MONITOR, INFO = km.YESNO, km.PROGRESS, km.PLAYER, km.MONITOR, km.INFO
COND, WINDOW, ANSWERS = km.COND, km.WINDOW, km.ANSWERS
BASE = "plugin://plugin.video.kolibration/"

with open(os.path.join(ADDON_DIR, "resources", "data", "probe.json"), encoding="utf-8") as _fh:
    PROBE = json.load(_fh)
NAMES = [p["file"] for p in PROBE["patterns"]]
FILES = {n: (b"\x00\x00\x00\x18ftypisom fake pattern " + n.encode()) * 50 for n in NAMES}


def sums_text(files):
    return "".join("%s  %s\n" % (hashlib.sha256(data).hexdigest(), name) for name, data in sorted(files.items()))


# -- fake pattern server -------------------------------------------------------------------------

SERVER = {"files": {}, "sums": None, "mode": {}, "requests": [], "delay": 0.0}


def reset_server():
    SERVER.update(files=dict(FILES), sums=None, mode={}, requests=[], delay=0.0)


class _Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        name = self.path.rsplit("/", 1)[-1]
        SERVER["requests"].append(name)
        mode = SERVER["mode"].get(name)
        if mode == "slow" or SERVER["delay"]:
            time.sleep(SERVER["delay"] or 3)
        if name == "SHA256SUMS":
            body = (SERVER["sums"] if SERVER["sums"] is not None else sums_text(SERVER["files"])).encode()
        elif name in SERVER["files"] and mode != "404":
            body = SERVER["files"][name]
            if mode == "corrupt":
                body = body[:-1] + b"X"
        else:
            self.send_response(404)
            self.end_headers()
            return
        if mode == "truncate":
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body[: len(body) // 2])
            return
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


_httpd = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
threading.Thread(target=_httpd.serve_forever, daemon=True).start()
SERVER_URL = "http://127.0.0.1:%d/packs/probe/" % _httpd.server_address[1]
reset_server()

# -- packs on disk -------------------------------------------------------------------------------------


def pack_dir():
    return os.path.join(PROFILE, "packs", PROBE["pack"])


def install_pack(folder, files=None, with_sums=True, corrupt=()):
    files = dict(FILES if files is None else files)
    if os.path.isdir(folder):
        shutil.rmtree(folder)
    os.makedirs(folder)
    for name, data in files.items():
        with open(os.path.join(folder, name), "wb") as fh:
            fh.write(data[:-1] + b"Y" if name in corrupt else data)
    if with_sums:
        with open(os.path.join(folder, "SHA256SUMS"), "w", encoding="utf-8") as fh:
            fh.write(sums_text(files))
    return folder


# -- running the plugin ------------------------------------------------------------------------------------


def run(query="", handle=1):
    from resources.lib import plugin
    plugin.run([BASE, str(handle), query])
    return plugin


def L(key, *args):
    from resources.lib import plugin
    return plugin.L(key, *args)


def notes():
    return [m for _, m in LOG["notes"]]


def errors():
    return [m for icon, m in LOG["notes"] if icon == "error"]
