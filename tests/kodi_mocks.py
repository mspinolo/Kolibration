"""Fake xbmc / xbmcgui / xbmcplugin / xbmcaddon / xbmcvfs modules.

Importing this module installs the fakes in sys.modules and puts the add-on directory on
sys.path, so `from resources.lib import plugin` works outside Kodi. State the tests read or
steer lives in the module-level dicts below; tests/conftest.py resets them before every test.
"""
import json
import os
import re
import sys
import tempfile
import types

# KOLIBRATION_ADDON_DIR lets tools/test_zip.py run the same tests against the unpacked release zip
ADDON_DIR = os.environ.get("KOLIBRATION_ADDON_DIR") or os.path.normpath(os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "plugin.video.kolibration"))
sys.path.insert(0, ADDON_DIR)
PROFILE = tempfile.mkdtemp(prefix="kolibration-profile-")

DEFAULT_SETTINGS = {"pattern_source": "0", "local_folder": "", "pack_url": "", "timeout": "5", "tv_profile": "0",
                    "local_sdr_folder": "", "sdr_pack_url": ""}
SETTINGS = dict(DEFAULT_SETTINGS)
LOG = {"items": [], "notes": [], "end": [], "klog": [], "text": [], "yesno": [], "progress": [],
       "played": [], "playlist": [], "builtin": [], "category": [], "content": [], "questions": []}
YESNO = {"value": True}                          # answer of Dialog().yesno()
ANSWERS = []  # scripted answers for select (int, -1 = cancel); when they run out, select() is cancelled (-1)
PROGRESS = {"cancel_after": None, "updates": 0}  # DialogProgress.iscanceled() after N updates
PLAYER = {"start_after": 1, "checks": 0, "playing": False,  # isPlayingVideo() turns True after N checks
          "plays_for": 3, "played_checks": 0,  # ...and False again after N more checks (None: plays forever)
          "file": None, "time": 0.0, "total": 0.0, "stops": 0, "seeks": [], "raise": False}  # service view
MONITOR = {"abort": False, "waits": 0, "ticks": None, "hook": None}  # ticks: abort after N waits; hook(n) per wait
COND = {"fullscreen": True}  # full-screen video shown
WINDOW = {}  # Home window (10000) properties
INFO = {"System.BuildVersion": "21.2 (test)", "System.OSVersionInfo": "LibreELEC (test)",
        "System.ScreenResolution": "1920x1080 @ 60.00Hz - Full Screen"}
DEFAULT_KODI_SETTINGS = {
    "videoplayer.adjustrefreshrate": 2,
    "videoscreen.whitelist": ["0384002160023.97602pstd", "0384002160060.00000pstd", "0192001080023.97602pstd",
                              "0192001080060.00000pstd"],
    "videoscreen.whitelistpulldown": False,
    "videoscreen.whitelistdoublerefreshrate": False,
    "videoscreen.limitedrange": False,
    "videoscreen.screenmode": "0192001080060.00000pstd",
}
KODI_SETTINGS = dict(DEFAULT_KODI_SETTINGS)
RPC = {"calls": [], "fail": False, "garbage": False}


def _mod(name):
    m = types.ModuleType(name)
    sys.modules[name] = m
    return m


# -- xbmc -----------------------------------------------------------------------------------
x = _mod("xbmc")
x.LOGDEBUG, x.LOGINFO, x.LOGWARNING, x.LOGERROR = 0, 1, 2, 3
x.PLAYLIST_VIDEO = 1
x.log = lambda msg, level=1: LOG["klog"].append((level, msg))
x.executebuiltin = lambda cmd, wait=False: LOG["builtin"].append(cmd)
x.getInfoLabel = lambda key: INFO.get(key, "")
x.getCondVisibility = lambda cond: COND["fullscreen"] if ("Fullscreen" in cond or "fullscreenvideo" in cond) else False


def _rpc(raw):
    req = json.loads(raw)
    RPC["calls"].append((req["method"], req.get("params")))
    if RPC["garbage"]:
        return "not json"
    if req["method"] == "Settings.GetSettingValue":
        name = req["params"]["setting"]
        if RPC["fail"] or name not in KODI_SETTINGS:
            return json.dumps({"id": req["id"], "jsonrpc": "2.0",
                               "error": {"code": -32602, "message": "Invalid params."}})
        return json.dumps({"id": req["id"], "jsonrpc": "2.0", "result": {"value": KODI_SETTINGS[name]}})
    return json.dumps({"error": {"code": -32601, "message": "Method not found."}})


x.executeJSONRPC = _rpc


class Monitor(object):
    def abortRequested(self):
        return MONITOR["abort"]

    def waitForAbort(self, timeout=-1):
        MONITOR["waits"] += 1
        if MONITOR["hook"] is not None:
            MONITOR["hook"](MONITOR["waits"])
        if MONITOR["ticks"] is not None and MONITOR["waits"] > MONITOR["ticks"]:
            return True
        return MONITOR["abort"]


class PlayList(object):
    def __init__(self, kind):
        assert kind == x.PLAYLIST_VIDEO
        self.kind = kind

    def clear(self):
        LOG["playlist"].append(("clear",))

    def add(self, url, listitem=None, index=-1):
        LOG["playlist"].append(("add", url, listitem.label if listitem else None))


class Player(object):
    def play(self, item="", listitem=None, windowed=False, startpos=-1):
        LOG["played"].append(item)
        PLAYER["checks"] = PLAYER["played_checks"] = 0  # a new playback starts

    def isPlayingVideo(self):
        if PLAYER["raise"]:
            raise RuntimeError("Kodi is not playing any media file")
        if PLAYER["file"] is not None:
            return True
        PLAYER["checks"] += 1
        start = PLAYER["start_after"]
        started = start is not None and bool(LOG["played"]) and PLAYER["checks"] >= start
        if started:
            PLAYER["played_checks"] += 1
            limit = PLAYER["plays_for"]
            started = limit is None or PLAYER["played_checks"] <= limit
        PLAYER["playing"] = started
        return started

    def getPlayingFile(self):
        if PLAYER["file"] is None:
            raise RuntimeError("Kodi is not playing any media file")
        return PLAYER["file"]

    def getTime(self):
        return PLAYER["time"]

    def getTotalTime(self):
        return PLAYER["total"]

    def stop(self):
        PLAYER["stops"] += 1
        PLAYER["file"] = None

    def seekTime(self, seconds):
        PLAYER["seeks"].append(seconds)
        PLAYER["time"] = seconds


x.Monitor, x.PlayList, x.Player = Monitor, PlayList, Player

# -- xbmcaddon ------------------------------------------------------------------------------
a = _mod("xbmcaddon")


def _po():
    """{id: English text} read from the add-on's real strings.po."""
    path = os.path.join(ADDON_DIR, "resources", "language", "resource.language.en_gb", "strings.po")
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    un = lambda t: t.replace('\\"', '"').replace("\\\\", "\\")  # noqa: E731
    return {int(i): un(en) for i, en in re.findall(r'msgctxt "#(\d+)"\nmsgid "(.*)"\nmsgstr ""', text)}


PO = _po()


class Addon(object):
    def __init__(self, addon_id=None):
        pass

    def getSetting(self, key):
        return SETTINGS.get(key, "")

    def getLocalizedString(self, string_id):
        return PO.get(string_id, "")

    def getAddonInfo(self, key):
        return {"id": "plugin.video.kolibration", "name": "Kolibration", "profile": PROFILE, "version": "9.9.9",
                "path": ADDON_DIR, "icon": os.path.join(ADDON_DIR, "resources", "icon.png"),
                "fanart": os.path.join(ADDON_DIR, "resources", "fanart.jpg")}.get(key, "")


a.Addon = Addon

# -- xbmcgui --------------------------------------------------------------------------------
g = _mod("xbmcgui")
g.NOTIFICATION_ERROR, g.NOTIFICATION_INFO = "error", "info"


class Tag(object):
    def __init__(self, item):
        self.item = item

    def setTitle(self, t):
        self.item.title = t

    def setPlot(self, t):
        self.item.plot = t


class ListItem(object):
    def __init__(self, label="", label2="", path="", offscreen=False):
        self.label, self.path, self.art, self.ctx = label, path, {}, []
        self.title = self.plot = None

    def setArt(self, art):
        self.art = dict(art)

    def addContextMenuItems(self, items):
        self.ctx = list(items)

    def getVideoInfoTag(self):
        return Tag(self)


class Dialog(object):
    def notification(self, heading, message, icon="info", time=5000, sound=True):
        LOG["notes"].append((icon, message))

    def textviewer(self, heading, text, usemono=False):
        LOG["text"].append((heading, text))

    def yesno(self, heading, message, nolabel="", yeslabel="", autoclose=0, defaultbutton=0):
        LOG["yesno"].append(message)
        return YESNO["value"]

    def select(self, heading, items, autoclose=0, preselect=-1, useDetails=False):
        LOG["questions"].append(("select", heading, list(items), preselect))
        answer = ANSWERS.pop(0) if ANSWERS else -1
        assert isinstance(answer, int) and -1 <= answer < len(items)
        return answer

    def multiselect(self, heading, options, autoclose=0, preselect=None, useDetails=False):
        LOG["questions"].append(("multi", heading, list(options)))
        answer = ANSWERS.pop(0) if ANSWERS else [0]
        assert answer is None or all(0 <= i < len(options) for i in answer)
        return answer


class DialogProgress(object):
    def create(self, heading, message=""):
        LOG["progress"].append(("create", message))

    def update(self, percent, message=""):
        assert 0 <= percent <= 100
        PROGRESS["updates"] += 1
        LOG["progress"].append(("update", percent, message))

    def iscanceled(self):
        n = PROGRESS["cancel_after"]
        return n is not None and PROGRESS["updates"] >= n

    def close(self):
        LOG["progress"].append(("close",))


class Window(object):
    def __init__(self, window_id):
        assert window_id == 10000, "only the Home window is used"

    def getProperty(self, key):
        return WINDOW.get(key, "")

    def setProperty(self, key, value):
        WINDOW[key] = value

    def clearProperty(self, key):
        WINDOW.pop(key, None)


g.ListItem, g.Dialog, g.DialogProgress, g.Window = ListItem, Dialog, DialogProgress, Window

# -- xbmcplugin / xbmcvfs ---------------------------------------------------------------------
p = _mod("xbmcplugin")
p.addDirectoryItem = lambda handle, url, li, isFolder=False, totalItems=0: LOG["items"].append(
    {"label": li.label, "url": url, "folder": isFolder, "plot": li.plot, "ctx": li.ctx, "art": li.art})
p.endOfDirectory = lambda handle, succeeded=True, updateListing=False, cacheToDisc=True: LOG["end"].append(succeeded)
p.setPluginCategory = lambda handle, category: LOG["category"].append(category)
p.setContent = lambda handle, content: LOG["content"].append(content)
v = _mod("xbmcvfs")
v.translatePath = lambda path: path
