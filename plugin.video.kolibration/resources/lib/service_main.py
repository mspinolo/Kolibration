# -*- coding: utf-8 -*-
"""Kolibration service: runs the pattern guard (see guard.py) while Kodi is running.

Besides looping and stopping patterns, it records the real HDMI mode while a pattern plays and,
when the pattern stops or the image is closed, asks what the user saw (Results, see results.py).
"""
import os
import time

import xbmc
import xbmcaddon
import xbmcgui
import xbmcvfs

from resources.lib import catalog, guard, hdmi, kodi_check, results, texts

ADDON_ID = "plugin.video.kolibration"
TICK = 0.1  # seconds between observations
FULLSCREEN = "VideoPlayer.IsFullscreen | Window.IsActive(fullscreenvideo)"
PICTURE_VIEWER = "Window.IsActive(slideshow)"  # Kodi's picture viewer (window id 12007)
HOME = 10000


def log(msg, level=xbmc.LOGINFO):
    xbmc.log("[%s] %s" % (ADDON_ID, msg), level)


def observe(player):
    """(playing file or None, position, total) without raising when playback changes underneath."""
    try:
        if not player.isPlayingVideo():
            return None, 0.0, 0.0
        return player.getPlayingFile(), player.getTime(), player.getTotalTime()
    except RuntimeError:  # Kodi raises when nothing is playing any more
        return None, 0.0, 0.0


def setting_int(addon, key, default):
    try:
        return int(addon.getSetting(key))
    except (TypeError, ValueError):
        return default


def ask(addon, T, pattern):
    """Ask the pattern's questions; returns [(question text, answer text)], or None when the user
    dismisses the first question (Back): nothing is recorded then, and earlier results stay as they are."""
    dialog = xbmcgui.Dialog()
    heading = T.title(pattern)
    answers = []  # type: list
    for q in pattern.get("questions", []):
        text = addon.getLocalizedString(q["text"])
        labels = [T.option_label(o) for o in q["options"]]
        if q["type"] == "multi":
            chosen = dialog.multiselect("%s - %s" % (heading, text), labels)
            chosen = None if chosen is None else list(chosen)
        else:
            idx = dialog.select("%s - %s" % (heading, text), labels)
            chosen = None if idx < 0 else [idx]
        if chosen is None and not answers:
            return None
        answers.append((text, T.answer_text(q, chosen)))
    return answers


def record(addon, T, path, hdmi_text, clock):
    pattern = catalog.pattern_by_file(os.path.basename(path))
    if pattern is None or addon.getSetting("ask_questions") == "false":
        return None
    answers = ask(addon, T, pattern)
    if not answers:
        log("questions for %s dismissed: nothing recorded" % pattern["id"])
        return None
    findings = kodi_check.evaluate(kodi_check.read(xbmc.executeJSONRPC))
    tv = catalog.tv_profile(setting_int(addon, "tv_profile", 0))["name"]
    folder = xbmcvfs.translatePath(addon.getAddonInfo("profile"))
    entries = results.load(folder)
    entries.append(results.entry(pattern["id"], time.strftime("%Y-%m-%d %H:%M", time.localtime(clock())), answers,
                                 hdmi_text, [T.finding_line(f) for f in findings], tv,
                                 addon.getAddonInfo("version")))
    results.save(folder, entries, T.results_summary(entries, catalog.all_patterns()))
    xbmcgui.Dialog().notification("Kolibration", T.L("results_saved"), xbmcgui.NOTIFICATION_INFO, 4000)
    log("results recorded for %s" % pattern["id"])
    return pattern["id"]


def run(clock=time.time):
    monitor = xbmc.Monitor()
    player = xbmc.Player()
    home = xbmcgui.Window(HOME)
    addon = xbmcaddon.Addon()
    T = texts.Texts(addon.getLocalizedString)
    g = guard.Guard()
    captured = {}  # pattern path -> HDMI mode text recorded while it played
    log("service started")
    while not monitor.waitForAbort(TICK):
        target = guard.decode(home.getProperty(guard.PROPERTY))
        if target is None:
            continue  # nothing to watch: the common case costs one property read per tick
        if target[2] == guard.IMAGE:
            actions = g.step_image(clock(), target, bool(xbmc.getCondVisibility(PICTURE_VIEWER)))
        else:
            playing, position, total = observe(player)
            fullscreen = bool(xbmc.getCondVisibility(FULLSCREEN))
            actions = g.step(clock(), target, playing, fullscreen, position, total)
        for action in actions:
            if action == guard.STOP:
                log("pattern left (not full screen): stopping it")
                player.stop()
            elif action == guard.SEEK_START:
                player.seekTime(0.0)
            elif action == guard.CLEAR:
                home.clearProperty(guard.PROPERTY)
            elif action == guard.CAPTURE:
                captured[target[0]] = hdmi.describe(hdmi.read())
                log("HDMI output while playing %s: %s" % (os.path.basename(target[0]), captured[target[0]]))
            elif action == guard.ASK:
                record(addon, T, target[0], captured.pop(target[0], None), clock)
    home.clearProperty(guard.PROPERTY)
    log("service stopped")
