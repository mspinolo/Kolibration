# -*- coding: utf-8 -*-
"""Pattern guard: loops a Kolibration pattern and stops it as soon as the user leaves it.

Why: a pattern left playing in the background (Back instead of Stop) keeps the TV in the
pattern's video mode (4K 23.976 Hz, HDR for HDR patterns), so Kodi's menu looks far too bright
with wrong colours. Kodi's own "repeat one" would also stay set for the user's other videos.
So the add-on does not use Kodi's repeat: the service seeks back to the start just before the
end, and stops playback when the full-screen video is no longer shown.

The guard is a pure state machine: `step()` receives what the service observed and returns
the actions to perform. The service (service_main.py) does the Kodi calls.
"""
import json

PROPERTY = "kolibration.pattern"   # Home-window property: JSON {"path": ..., "since": epoch seconds}
LEAVE_GRACE = 1.0                  # seconds out of full screen before the pattern is stopped
START_GRACE = 20.0                 # seconds allowed for playback to start after the plugin asked for it
LOOP_MARGIN = 0.75                 # seek back to 0 when less than this many seconds are left

STOP, SEEK_START, CLEAR = "stop", "seek_start", "clear"


def encode(path, since):
    return json.dumps({"path": path, "since": since})


def decode(text):
    """Property text -> (path, since) or None for an empty or malformed value."""
    if not text:
        return None
    try:
        data = json.loads(text)
        return str(data["path"]), float(data["since"])
    except (ValueError, KeyError, TypeError):
        return None


class Guard(object):
    def __init__(self):
        self.away_since = None

    def step(self, now, target, playing_file, fullscreen, position, total):
        """One observation -> list of actions (STOP, SEEK_START, CLEAR).

        target: decode()d property or None; playing_file: path of the video being played or None;
        fullscreen: the full-screen video window is shown; position/total: seconds.
        """
        if target is None:
            self.away_since = None
            return []
        path, since = target
        if playing_file != path:
            self.away_since = None
            if playing_file is not None or now - since > START_GRACE:
                return [CLEAR]  # another video, or the pattern ended / was stopped / never started
            return []           # still starting
        if not fullscreen:
            if self.away_since is None:
                self.away_since = now
            if now - self.away_since >= LEAVE_GRACE:
                self.away_since = None
                return [STOP, CLEAR]
            return []
        self.away_since = None
        if total > 0 and total - position <= LOOP_MARGIN:
            return [SEEK_START]
        return []
