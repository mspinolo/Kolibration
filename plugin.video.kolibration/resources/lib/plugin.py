# -*- coding: utf-8 -*-
"""Kolibration: routing and user interface."""
import os
import time
from urllib.parse import parse_qsl, urlencode
from urllib.request import urlopen

import xbmc
import xbmcaddon
import xbmcgui
import xbmcplugin
import xbmcvfs

from resources.lib import catalog, guard, hdmi, kodi_check, packs, texts

ADDON_ID = "plugin.video.kolibration"
ADDON = xbmcaddon.Addon()

T = texts.Texts(ADDON.getLocalizedString)
# pack name -> (setting with the download address, setting with the local folder)
PACK_SETTINGS = {"probe": ("pack_url", "local_folder"), "sdr": ("sdr_pack_url", "local_sdr_folder")}
PLAY_WAIT_STEPS, PLAY_WAIT_SECONDS = 40, 0.25
STOP_POLL_SECONDS = 0.5


def L(key, *args):
    return T.L(key, *args)


def log(msg, level=xbmc.LOGINFO):
    xbmc.log("[%s] %s" % (ADDON_ID, msg), level)


def notify(msg, error=True):
    icon = xbmcgui.NOTIFICATION_ERROR if error else xbmcgui.NOTIFICATION_INFO
    xbmcgui.Dialog().notification("Kolibration", msg, icon, 6000)
    log(msg, xbmc.LOGWARNING if error else xbmc.LOGINFO)


def s(key):
    return ADDON.getSetting(key)


def s_int(key, default):
    try:
        return int(s(key))
    except (TypeError, ValueError):
        return default


class Plugin(object):
    def __init__(self, argv):
        self.base = argv[0]
        self.handle = int(argv[1]) if len(argv) > 1 and argv[1].lstrip("-").isdigit() else -1
        query = argv[2] if len(argv) > 2 else ""
        self.params = dict(parse_qsl(query[1:] if query.startswith("?") else query))

    def url(self, **kw):
        return self.base + "?" + urlencode(kw)

    # -- pattern files ----------------------------------------------------------

    def local_mode(self):
        return s_int("pattern_source", 0) == 1

    def folder(self, pack=None):
        """Folder of a pack (default: the probe patterns): the add-on's own copy or the user's folder."""
        pack = pack or catalog.probe()
        if self.local_mode():
            path = s(PACK_SETTINGS[pack["pack"]][1])
            return xbmcvfs.translatePath(path) if path else ""
        profile = xbmcvfs.translatePath(ADDON.getAddonInfo("profile"))
        return os.path.join(profile, "packs", pack["pack"])

    def pack_message(self, err):
        local = self.local_mode()
        if err.kind == "network":
            return L("err_network", err.detail)
        if err.kind == "list":
            return L("err_list")
        if err.kind == "not_offered":
            return L("err_not_offered", err.detail)
        if err.kind == "cancelled":
            return L("err_cancelled")
        if err.kind == "missing":
            return L("err_local_missing", err.detail)
        if err.kind == "unverified":
            return L("err_local_unverified")
        if err.kind == "mismatch":
            return L("err_local_hash", err.detail) if local else L("err_hash", err.detail)
        return str(err)

    def download(self, pack=None, announce=True):
        """Download and verify a pack; the number of files, or 0 on failure (already reported)."""
        pack = pack or catalog.probe()
        names = [p["file"] for p in pack["patterns"]]
        url = s(PACK_SETTINGS[pack["pack"]][0])
        dialog = xbmcgui.DialogProgress()
        dialog.create("Kolibration", L("downloading"))

        def progress(i, total, name):
            if dialog.iscanceled():
                return False
            dialog.update(int(100 * i / max(total, 1)), L("download_file", i + 1, total, name))
            return True

        try:
            count = packs.download(url, self.folder(pack), names, urlopen,
                                   timeout=s_int("timeout", 30), progress=progress)
        except packs.PackError as err:
            dialog.close()
            notify(self.pack_message(err))
            return 0
        dialog.close()
        if announce:
            notify(L("download_ok", count), error=False)
        return count

    def download_all(self):
        """Every pack in turn (probe, SDR), one notification at the end."""
        total = 0
        for pack in catalog.packs():
            count = self.download(pack, announce=False)
            if not count:
                return False  # the failure was reported; the following packs are left alone
            total += count
        notify(L("download_all_ok", total), error=False)
        return True

    def pattern_path(self, pattern):
        """Verified local path of the pattern file, downloading its pack if needed and accepted."""
        pack = catalog.pack_of(pattern)
        folder = self.folder(pack)
        if self.local_mode() and not folder:
            notify(L("err_no_folder"))
            return None
        try:
            return packs.check_file(folder, pattern["file"])
        except packs.PackError as err:
            if self.local_mode():
                notify(self.pack_message(err))
                return None
        if not xbmcgui.Dialog().yesno("Kolibration", L("pack_missing")):
            return None
        if not self.download(pack):
            return None
        try:
            return packs.check_file(folder, pattern["file"])
        except packs.PackError as err:
            notify(self.pack_message(err))
            return None

    # -- playback -----------------------------------------------------------------

    def play(self, pattern, title, hint):
        """Start the pattern in a loop (the service loops and stops it); True once it plays."""
        path = self.pattern_path(pattern)
        if not path:
            return False
        li = xbmcgui.ListItem(title, path=path)
        li.getVideoInfoTag().setTitle(title)
        # The service loops the pattern and stops it when the user leaves it (guard.py):
        # Kodi's own repeat is not used, so nothing changes for the user's other videos.
        xbmcgui.Window(10000).setProperty(guard.PROPERTY, guard.encode(path, time.time()))
        playlist = xbmc.PlayList(xbmc.PLAYLIST_VIDEO)
        playlist.clear()
        playlist.add(path, li)
        player = xbmc.Player()
        player.play(playlist)
        monitor = xbmc.Monitor()
        for _ in range(PLAY_WAIT_STEPS):
            if player.isPlayingVideo():
                break
            if monitor.waitForAbort(PLAY_WAIT_SECONDS):
                return False
        if not player.isPlayingVideo():
            xbmcgui.Window(10000).clearProperty(guard.PROPERTY)
            notify(L("playback_failed"))
            return False
        notify(hint, error=False)
        log("playing %s in a loop" % pattern["file"])
        return True

    def wait_until_stopped(self):
        """Block while the pattern plays: the setup comes back when the user leaves it."""
        player, monitor = xbmc.Player(), xbmc.Monitor()
        while player.isPlayingVideo():
            if monitor.waitForAbort(STOP_POLL_SECONDS):
                return False
        return True

    def profile(self):
        return catalog.tv_profile(s_int("tv_profile", 0))

    # -- the setup ------------------------------------------------------------------

    def step_text(self, step):
        return T.step_text(step, self.profile(), catalog.setup()["why"], catalog.kodi_setting_locations())

    def show_pattern(self, step):
        pattern = catalog.pattern(step["pattern"])
        if self.play(pattern, T.step_title(step), self.addon_text(step["hint"])):
            self.wait_until_stopped()

    def addon_text(self, string_id):
        return ADDON.getLocalizedString(string_id)

    def setup(self, start=0, single=False):
        """The step-by-step setup (single=False) or one step on its own (single=True, from the list)."""
        steps = catalog.steps_for(self.profile())
        index = max(0, min(start, len(steps) - 1))
        dialog = xbmcgui.Dialog()
        while True:
            step = steps[index]
            heading = T.step_heading(index + 1, len(steps), step)
            dialog.textviewer(heading, self.step_text(step))
            preselect = 0
            while True:
                options = []
                if step.get("pattern"):
                    options.append(("show", L("show_pattern")))
                if single:
                    options.append(("close", L("close")))
                elif index + 1 < len(steps):
                    options.append(("next", L("next", T.step_title(steps[index + 1]))))
                else:
                    options.append(("finish", L("finish")))
                if not single and index > 0:
                    options.append(("previous", L("previous", T.step_title(steps[index - 1]))))
                options.append(("read", L("read_again")))
                choice = dialog.select(heading, [label for _, label in options], preselect=preselect)
                if choice < 0:
                    return index  # Back: leave the setup where it is
                action = options[choice][0]
                if action == "show":
                    self.show_pattern(step)
                    if xbmc.Monitor().abortRequested():
                        return index  # Kodi is closing: no more dialogs
                    preselect = 1  # after the pattern, the next step is the likely choice
                elif action == "read":
                    dialog.textviewer(heading, self.step_text(step))
                elif action in ("close", "finish"):
                    if action == "finish":
                        notify(L("setup_done"), error=False)
                    return index
                else:
                    index += 1 if action == "next" else -1
                    break

    # -- listings -----------------------------------------------------------------

    def add_item(self, label, url, folder, plot=None):
        li = xbmcgui.ListItem(label)
        icon = ADDON.getAddonInfo("icon")
        li.setArt({"icon": icon, "thumb": icon, "fanart": ADDON.getAddonInfo("fanart")})
        if plot:
            tag = li.getVideoInfoTag()
            tag.setTitle(label)
            tag.setPlot(plot)
        xbmcplugin.addDirectoryItem(self.handle, url, li, isFolder=folder)

    def root(self):
        self.add_item(L("root_setup"), self.url(action="setup"), False)
        self.add_item(L("root_steps"), self.url(action="steps"), True)
        for key, action in (("root_check", "check_kodi"), ("root_download", "download"),
                            ("root_support", "support")):
            self.add_item(L(key), self.url(action=action), False)
        xbmcplugin.endOfDirectory(self.handle, cacheToDisc=False)

    def steps_list(self):
        profile = self.profile()
        xbmcplugin.setPluginCategory(self.handle, L("tv_title", profile["name"]))
        xbmcplugin.setContent(self.handle, "videos")
        for n, step in enumerate(catalog.steps_for(profile)):
            label = "%d. %s" % (n + 1, T.step_title(step))
            self.add_item(label, self.url(action="step", id=step["id"]), False, plot=T.plot(step))
        xbmcplugin.endOfDirectory(self.handle, cacheToDisc=False)

    # -- reports ------------------------------------------------------------------

    def check_kodi(self):
        values = kodi_check.read(xbmc.executeJSONRPC)
        findings = kodi_check.evaluate(values)
        where = catalog.kodi_setting_locations()
        lines = []
        for setting in kodi_check.SETTINGS:
            mine = [f for f in findings if f[1] == setting]
            if not mine:
                continue
            loc = where.get(setting, {"name": setting, "path": "?", "level": "?"})
            lines.append("[B]%s[/B]" % loc["name"])
            for finding in mine:
                lines.append(T.finding_line(finding))
            lines.append(L("where", loc["path"], loc["level"]))
            lines.append("")
        lines.append(L("osd_note"))
        text = "\n".join(lines)
        log("Kodi settings check:\n" + text)
        xbmcgui.Dialog().textviewer(L("check_title"), text)
        return findings

    def pack_status(self, pack):
        folder = self.folder(pack)
        names = [p["file"] for p in pack["patterns"]]
        ok, total = packs.status(folder, names) if folder else (0, len(names))
        return L("files_verified", ok, total)

    def support_text(self):
        tv = catalog.tv_profile(s_int("tv_profile", 0))["name"]
        out = hdmi.describe(hdmi.read())
        lines = [
            "Kolibration %s" % ADDON.getAddonInfo("version"),
            "Kodi %s" % xbmc.getInfoLabel("System.BuildVersion"),
            xbmc.getInfoLabel("System.OSVersionInfo"),
            "System.ScreenResolution: %s" % xbmc.getInfoLabel("System.ScreenResolution"),
            L("hdmi", out or L("hdmi_na")),
            L("tv_model", tv),
            L("source", L("src_local") if self.local_mode() else L("src_download")),
        ]
        for key, pack in (("pack_status", catalog.probe()), ("sdr_pack_status", catalog.sdr())):
            lines += [L(key, self.pack_status(pack)), "    " + L("pattern_folder", self.folder(pack) or "-")]
        return "\n".join(lines)

    def support(self):
        text = self.support_text()
        log("support info:\n" + text)
        xbmcgui.Dialog().textviewer(L("support_title"), text)

    # -- routing --------------------------------------------------------------------

    def dispatch(self):
        action = self.params.get("action")
        if action is None:
            return self.root()
        if action == "steps":
            return self.steps_list()
        if self.handle >= 0:
            # an action reached as a directory item: close it first so Kodi shows no spinner while
            # the setup's dialogs and patterns are on screen
            xbmcplugin.endOfDirectory(self.handle, succeeded=False)
        if action == "setup":
            self.setup()
        elif action == "step":
            ids = [st["id"] for st in catalog.steps_for(self.profile())]
            if self.params.get("id") in ids:
                self.setup(ids.index(self.params["id"]), single=True)
            else:
                log("unknown step %r" % self.params.get("id"), xbmc.LOGWARNING)
        elif action == "check_kodi":
            self.check_kodi()
        elif action == "download":
            if self.local_mode():
                notify(L("local_no_download"), error=False)
            else:
                self.download_all()
        elif action == "support":
            self.support()
        else:
            log("unknown action %r" % action, xbmc.LOGWARNING)


def run(argv):
    Plugin(argv).dispatch()
