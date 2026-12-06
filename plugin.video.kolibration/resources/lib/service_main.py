# -*- coding: utf-8 -*-
"""Kolibration service: runs the pattern guard (see guard.py) while Kodi is running."""
import time

import xbmc
import xbmcgui

from resources.lib import guard

ADDON_ID = "plugin.video.kolibration"
TICK = 0.1  # seconds between observations
FULLSCREEN = "VideoPlayer.IsFullscreen | Window.IsActive(fullscreenvideo)"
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


def run(clock=time.time):
    monitor = xbmc.Monitor()
    player = xbmc.Player()
    home = xbmcgui.Window(HOME)
    g = guard.Guard()
    log("service started")
    while not monitor.waitForAbort(TICK):
        target = guard.decode(home.getProperty(guard.PROPERTY))
        if target is None:
            continue  # nothing to watch: the common case costs one property read per tick
        playing, position, total = observe(player)
        fullscreen = bool(xbmc.getCondVisibility(FULLSCREEN))
        for action in g.step(clock(), target, playing, fullscreen, position, total):
            if action == guard.STOP:
                log("pattern left (not full screen): stopping it")
                player.stop()
            elif action == guard.SEEK_START:
                player.seekTime(0.0)
            elif action == guard.CLEAR:
                home.clearProperty(guard.PROPERTY)
    home.clearProperty(guard.PROPERTY)
    log("service stopped")
