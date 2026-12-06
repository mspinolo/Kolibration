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

from resources.lib import catalog, guard, hdmi, kodi_check, packs, results, texts

ADDON_ID = "plugin.video.kolibration"
ADDON = xbmcaddon.Addon()

T = texts.Texts(ADDON.getLocalizedString)
PLAY_WAIT_STEPS, PLAY_WAIT_SECONDS = 40, 0.25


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

    def folder(self):
        if self.local_mode():
            path = s("local_folder")
            return xbmcvfs.translatePath(path) if path else ""
        profile = xbmcvfs.translatePath(ADDON.getAddonInfo("profile"))
        return os.path.join(profile, "packs", catalog.probe()["pack"])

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

    def download(self):
        names = [p["file"] for p in catalog.probe()["patterns"]]
        dialog = xbmcgui.DialogProgress()
        dialog.create("Kolibration", L("downloading"))

        def progress(i, total, name):
            if dialog.iscanceled():
                return False
            dialog.update(int(100 * i / max(total, 1)), L("download_file", i + 1, total, name))
            return True

        try:
            count = packs.download(s("pack_url"), self.folder(), names, urlopen,
                                   timeout=s_int("timeout", 30), progress=progress)
        except packs.PackError as err:
            dialog.close()
            notify(self.pack_message(err))
            return False
        dialog.close()
        notify(L("download_ok", count), error=False)
        return True

    def pattern_path(self, pattern):
        """Verified local path of the pattern file, downloading the pack if needed and accepted."""
        folder = self.folder()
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
        if not self.download():
            return None
        try:
            return packs.check_file(folder, pattern["file"])
        except packs.PackError as err:
            notify(self.pack_message(err))
            return None

    # -- playback -----------------------------------------------------------------

    def play(self, pattern):
        path = self.pattern_path(pattern)
        if not path:
            return False
        title = T.title(pattern)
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
        notify(T.pattern_text(pattern, texts.HINT), error=False)
        log("playing %s in a loop" % pattern["file"])
        return True

    def profile(self):
        return catalog.tv_profile(s_int("tv_profile", 0))

    def instructions(self, pattern):
        xbmcgui.Dialog().textviewer(T.title(pattern), T.instructions(pattern, self.profile()))

    # -- listings -----------------------------------------------------------------

    def add_item(self, label, url, folder, plot=None, context=None):
        li = xbmcgui.ListItem(label)
        icon = ADDON.getAddonInfo("icon")
        li.setArt({"icon": icon, "thumb": icon, "fanart": ADDON.getAddonInfo("fanart")})
        if plot:
            tag = li.getVideoInfoTag()
            tag.setTitle(label)
            tag.setPlot(plot)
        if context:
            li.addContextMenuItems(context)
        xbmcplugin.addDirectoryItem(self.handle, url, li, isFolder=folder)

    def root(self):
        self.add_item(L("prep_item"), self.url(action="prep"), False)
        self.add_item(L("root_probe"), self.url(action="probe"), True)
        for key, action in (("root_check", "check_kodi"), ("root_tv", "tv_settings")):
            self.add_item(L(key), self.url(action=action), False)
        self.add_item(L("results"), self.url(action="results"), False,
                      context=[(L("results_clear"), "RunPlugin(%s)" % self.url(action="clear_results"))])
        for key, action in (("root_download", "download"), ("root_support", "support")):
            self.add_item(L(key), self.url(action=action), False)
        xbmcplugin.endOfDirectory(self.handle, cacheToDisc=False)

    def probe_list(self):
        xbmcplugin.setPluginCategory(self.handle, L("root_probe"))
        xbmcplugin.setContent(self.handle, "videos")
        for p in catalog.probe()["patterns"]:
            ctx = [(L("play_no_instr"), "RunPlugin(%s)" % self.url(action="play", id=p["id"])),
                   (L("show_instr"), "RunPlugin(%s)" % self.url(action="instructions", id=p["id"]))]
            self.add_item(T.title(p), self.url(action="pattern", id=p["id"]), False, plot=T.plot(p), context=ctx)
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

    def prep(self):
        profile = self.profile()
        xbmcgui.Dialog().textviewer(L("prep_title", profile["name"]), T.prep(profile, catalog.tv_prep()))

    def data_folder(self):
        return xbmcvfs.translatePath(ADDON.getAddonInfo("profile"))

    def show_results(self):
        folder = self.data_folder()
        text = T.results_summary(results.load(folder), catalog.probe()["patterns"])
        if results.load(folder):
            text += "\n\n" + L("results_file", os.path.join(folder, results.TEXT))
        xbmcgui.Dialog().textviewer(L("results"), text)

    def clear_results(self):
        if xbmcgui.Dialog().yesno("Kolibration", L("results_clear_q")):
            results.clear(self.data_folder())

    def tv_settings(self):
        profile = self.profile()
        lines = []
        for item in profile["settings"]:
            lines.append("[B]%s[/B]" % item["name"])
            lines.append("    " + item["path"])
        if not profile["settings"]:
            lines.append(L("tv_empty"))
        elif not profile.get("verified") and profile["id"] != "generic":
            lines += ["", L("tv_unverified")]
        xbmcgui.Dialog().textviewer(L("tv_title", profile["name"]), "\n".join(lines))

    def support_text(self):
        folder = self.folder()
        names = [p["file"] for p in catalog.probe()["patterns"]]
        ok, total = packs.status(folder, names) if folder else (0, len(names))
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
            L("pattern_folder", folder or "-"),
            L("pack_status", L("files_verified", ok, total)),
        ]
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
        if action == "probe":
            return self.probe_list()
        pattern = catalog.pattern(self.params.get("id", ""))
        if action in ("pattern", "play", "instructions") and pattern is None:
            log("unknown pattern id %r" % self.params.get("id"), xbmc.LOGWARNING)
        elif action == "pattern":
            self.instructions(pattern)
            self.play(pattern)
        elif action == "play":
            self.play(pattern)
        elif action == "instructions":
            self.instructions(pattern)
        elif action == "check_kodi":
            self.check_kodi()
        elif action == "prep":
            self.prep()
        elif action == "results":
            self.show_results()
        elif action == "clear_results":
            self.clear_results()
        elif action == "tv_settings":
            self.tv_settings()
        elif action == "download":
            if self.local_mode():
                notify(L("pattern_folder", self.folder() or "-"), error=False)
            else:
                self.download()
        elif action == "support":
            self.support()
        else:
            log("unknown action %r" % action, xbmc.LOGWARNING)
        if self.handle >= 0:
            # an action reached as a directory: close it so Kodi shows no spinner
            xbmcplugin.endOfDirectory(self.handle, succeeded=False)


def run(argv):
    Plugin(argv).dispatch()
