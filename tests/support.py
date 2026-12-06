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
with open(os.path.join(ADDON_DIR, "resources", "data", "images.json"), encoding="utf-8") as _fh:
    IMAGES = json.load(_fh)
IMAGE_NAMES = [p["file"] for p in IMAGES["patterns"]]
IMAGE_FILES = {n: (b"\x89PNG\r\n\x1a\n fake image " + n.encode()) * 40 for n in IMAGE_NAMES}
with open(os.path.join(ADDON_DIR, "resources", "data", "sdr.json"), encoding="utf-8") as _fh:
    SDR = json.load(_fh)
SDR_NAMES = [p["file"] for p in SDR["patterns"]]
SDR_FILES = {n: (b"\x00\x00\x00\x18ftypisom fake sdr " + n.encode()) * 50 for n in SDR_NAMES}
with open(os.path.join(ADDON_DIR, "resources", "data", "hdr.json"), encoding="utf-8") as _fh:
    HDR = json.load(_fh)
HDR_NAMES = [p["file"] for p in HDR["patterns"]]
HDR_FILES = {n: (b"\x00\x00\x00\x18ftypisom fake hdr " + n.encode()) * 50 for n in HDR_NAMES}


def sums_text(files):
    return "".join("%s  %s\n" % (hashlib.sha256(data).hexdigest(), name) for name, data in sorted(files.items()))


# -- fake pattern server -------------------------------------------------------------------------

SERVER = {"files": {}, "image_files": {}, "sdr_files": {}, "hdr_files": {}, "sums": None, "mode": {}, "requests": [], "delay": 0.0}


def reset_server():
    SERVER.update(files=dict(FILES), image_files=dict(IMAGE_FILES), sdr_files=dict(SDR_FILES),
                  hdr_files=dict(HDR_FILES), sums=None, mode={},
                  requests=[], delay=0.0)


class _Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        name = self.path.rsplit("/", 1)[-1]
        files = (SERVER["image_files"] if self.path.startswith("/packs/images/")
                 else SERVER["sdr_files"] if self.path.startswith("/packs/sdr/")
                 else SERVER["hdr_files"] if self.path.startswith("/packs/hdr/") else SERVER["files"])
        SERVER["requests"].append(name)
        mode = SERVER["mode"].get(name)
        if mode == "slow" or SERVER["delay"]:
            time.sleep(SERVER["delay"] or 3)
        if name == "SHA256SUMS":
            sums = SERVER["sums"] if SERVER["sums"] is not None and files is SERVER["files"] else None
            body = (sums if sums is not None else sums_text(files)).encode()
        elif name in files and mode != "404":
            body = files[name]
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
IMAGE_SERVER_URL = "http://127.0.0.1:%d/packs/images/" % _httpd.server_address[1]
SDR_SERVER_URL = "http://127.0.0.1:%d/packs/sdr/" % _httpd.server_address[1]
HDR_SERVER_URL = "http://127.0.0.1:%d/packs/hdr/" % _httpd.server_address[1]
reset_server()

# -- packs on disk -------------------------------------------------------------------------------------


def pack_dir():
    return os.path.join(PROFILE, "packs", PROBE["pack"])


def image_dir():
    return os.path.join(PROFILE, "packs", IMAGES["pack"])


def sdr_dir():
    return os.path.join(PROFILE, "packs", SDR["pack"])


def hdr_dir():
    return os.path.join(PROFILE, "packs", HDR["pack"])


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


def use_beelink_debugfs(tmp_path):
    """Make hdmi.read() find the real i915_display_info captured on the owner's Beelink (1080p60)."""
    from resources.lib import hdmi
    d = tmp_path / "0"
    d.mkdir()
    data = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "i915_beelink_1080p60.txt")
    d.joinpath("i915_display_info").write_text(open(data).read())
    hdmi.PATTERN = str(tmp_path / "*" / "i915_display_info")
