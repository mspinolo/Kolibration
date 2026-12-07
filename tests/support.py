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
with open(os.path.join(ADDON_DIR, "resources", "data", "sdr.json"), encoding="utf-8") as _fh:
    SDR = json.load(_fh)
SDR_NAMES = [p["file"] for p in SDR["patterns"]]
SDR_FILES = {n: (b"\x00\x00\x00\x18ftypisom fake sdr " + n.encode()) * 50 for n in SDR_NAMES}


def sums_text(files):
    return "".join("%s  %s\n" % (hashlib.sha256(data).hexdigest(), name) for name, data in sorted(files.items()))


# -- fake pattern server -------------------------------------------------------------------------

SERVER = {"files": {}, "sdr_files": {}, "sums": None, "mode": {}, "requests": [], "delay": 0.0}


def reset_server():
    SERVER.update(files=dict(FILES), sdr_files=dict(SDR_FILES), sums=None, mode={}, requests=[], delay=0.0)


class _Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        name = self.path.rsplit("/", 1)[-1]
        files = SERVER["sdr_files"] if self.path.startswith("/packs/sdr/") else SERVER["files"]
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
SDR_SERVER_URL = "http://127.0.0.1:%d/packs/sdr/" % _httpd.server_address[1]
reset_server()

# -- packs on disk -------------------------------------------------------------------------------------


def pack_dir():
    return os.path.join(PROFILE, "packs", PROBE["pack"])



def sdr_dir():
    return os.path.join(PROFILE, "packs", SDR["pack"])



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


STEP_OF = {"P01": "range", "P02": "size", "S02": "brightness", "S03": "contrast", "S04": "colour",
           "S07": "backlight", "S11": "gamma"}


def show(pattern_id, handle=-1):
    """Open the setup step that uses this pattern on its own and choose "Show the pattern" once."""
    ANSWERS[:] = [0]
    return run("?action=step&id=" + STEP_OF[pattern_id], handle=handle)


def L(key, *args):
    from resources.lib import plugin
    return plugin.L(key, *args)


def L_id(string_id):
    """English text of a string id."""
    return km.PO[string_id]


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
