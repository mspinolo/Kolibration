# -*- coding: utf-8 -*-
"""Pattern guard: loops a Kolibration pattern and stops it as soon as the user leaves it.

Why: a pattern left playing in the background (Back instead of Stop) keeps the TV in the
pattern's video mode (4K 23.976 Hz, HDR for HDR patterns), so Kodi's menu looks far too bright
with wrong colours. Kodi's own "repeat one" would also stay set for the user's other videos.
So the add-on does not use Kodi's repeat: the service seeks back to the start just before the
end, and stops playback when the full-screen video is no longer shown.

Test images (kind IMAGE) are shown by Kodi's picture viewer: nothing loops or has to be
stopped, the guard only notices when the image is closed, to ask what the user saw.

The guard is a pure state machine: `step()` / `step_image()` receive what the service observed
and return the actions to perform. The service (service_main.py) does the Kodi calls.
"""
import json

PROPERTY = "kolibration.pattern"   # Home-window property: JSON {"path": ..., "since": epoch seconds, "kind": ...}
VIDEO, IMAGE = "video", "image"
LEAVE_GRACE = 1.0                  # seconds out of full screen before the pattern is stopped
START_GRACE = 20.0                 # seconds allowed for playback to start after the plugin asked for it
LOOP_MARGIN = 0.75                 # seek back to 0 when less than this many seconds are left
CAPTURE_AFTER = 3.0                # seconds of full-screen playback before the HDMI mode is recorded

STOP, SEEK_START, CLEAR = "stop", "seek_start", "clear"
CAPTURE = "capture"  # record the real HDMI mode now (the TV has settled on the pattern's mode)
ASK = "ask"          # the pattern was watched and has stopped: ask the user what they saw


def encode(path, since, kind=VIDEO):
    return json.dumps({"path": path, "since": since, "kind": kind})


def decode(text):
    """Property text -> (path, since, kind) or None for an empty or malformed value."""
    if not text:
        return None
    try:
        data = json.loads(text)
        kind = data.get("kind", VIDEO)
        if kind not in (VIDEO, IMAGE):
            return None
        return str(data["path"]), float(data["since"]), kind
    except (ValueError, KeyError, TypeError, AttributeError):
        return None


class Guard(object):
    def __init__(self):
        self.reset()

    def reset(self):
        self.current = None      # (path, since) the state below belongs to
        self.away_since = None
        self.started_at = None   # first time the pattern was seen playing
        self.captured = False

    def _follow(self, target):
        """Start from a clean state for each new target; False when there is nothing to watch."""
        if target is None or tuple(target[:2]) != self.current:
            self.reset()
        if target is None:
            return False
        self.current = tuple(target[:2])
        return True

    def step(self, now, target, playing_file, fullscreen, position, total):
        """One observation -> list of actions (STOP, SEEK_START, CLEAR, CAPTURE, ASK).

        target: decode()d property or None; playing_file: path of the video being played or None;
        fullscreen: the full-screen video window is shown; position/total: seconds.
        """
        if not self._follow(target):
            return []
        path, since = target[0], target[1]
        if playing_file != path:
            started = self.started_at is not None
            if playing_file is not None:
                self.reset()
                return [CLEAR]          # another video took over: nothing to ask
            if started:
                self.reset()
                return [CLEAR, ASK]     # the pattern was watched, then stopped (Stop key, end, error)
            if now - since > START_GRACE:
                self.reset()
                return [CLEAR]          # never started
            return []                   # still starting
        if self.started_at is None:
            self.started_at = now
        if not fullscreen:
            if self.away_since is None:
                self.away_since = now
            if now - self.away_since >= LEAVE_GRACE:
                self.reset()
                return [STOP, CLEAR, ASK]
            return []
        self.away_since = None
        actions = []
        if not self.captured and now - self.started_at >= CAPTURE_AFTER:
            self.captured = True
            actions.append(CAPTURE)
        if total > 0 and total - position <= LOOP_MARGIN:
            actions.append(SEEK_START)
        return actions

    def step_image(self, now, target, shown):
        """One observation of a test image -> list of actions (CLEAR, CAPTURE, ASK).

        shown: Kodi's picture viewer (slideshow window) is open.
        """
        if not self._follow(target):
            return []
        if not shown:
            if self.started_at is None:
                if now - target[1] > START_GRACE:
                    self.reset()
                    return [CLEAR]      # the picture viewer never opened
                return []
            if self.away_since is None:
                self.away_since = now
            if now - self.away_since >= LEAVE_GRACE:
                self.reset()
                return [CLEAR, ASK]     # the image was looked at, then closed
            return []
        self.away_since = None
        if self.started_at is None:
            self.started_at = now
        if not self.captured and now - self.started_at >= CAPTURE_AFTER:
            self.captured = True
            return [CAPTURE]
        return []
