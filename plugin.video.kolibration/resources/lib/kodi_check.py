# -*- coding: utf-8 -*-
"""Kodi settings that change what reaches the TV: read through JSON-RPC and evaluated.

`evaluate(values)` is pure: `values` maps a setting id to its value, or to an Unreadable
instance when JSON-RPC refused it. It returns findings (status, setting id, message key, args);
plugin.py turns them into localised text.
"""
import json
import re

OK, CHECK, INFO, UNKNOWN = "ok", "check", "info", "unknown"

SETTINGS = (
    "videoplayer.adjustrefreshrate",
    "videoscreen.whitelist",
    "videoscreen.whitelistpulldown",
    "videoscreen.whitelistdoublerefreshrate",
    "videoscreen.limitedrange",
    "videoscreen.dither",
    "videoscreen.screenmode",
)
OPTIONAL = {"videoscreen.dither"}  # not present on every platform: skipped when unreadable

# Kodi: ADJUST_REFRESHRATE_OFF / ALWAYS / ON_STARTSTOP / ON_START
REFRESH_MODES = {0: "off", 1: "always", 2: "on_start_stop", 3: "on_start"}

# Kodi resolution ids: "%05i%05i%09.5f%s" -> width, height, refresh, "pstd" / "istd" / 3D suffixes
_MODE = re.compile(r"^(\d{5})(\d{5})(\d{3}\.\d{5})([pi])(\w*)$")

NEEDED_MODES = ((3840, 2160), (1920, 1080))
PATTERN_RATE = 24000.0 / 1001.0


class Unreadable(object):
    def __init__(self, reason):
        self.reason = reason

    def __repr__(self):
        return "Unreadable(%r)" % self.reason


def parse_mode(text):
    """'0384002160023.97602pstd' -> (3840, 2160, 23.97602, 'p') or None."""
    m = _MODE.match((text or "").strip())
    if not m:
        return None
    return int(m.group(1)), int(m.group(2)), float(m.group(3)), m.group(4)


def describe_mode(text):
    mode = parse_mode(text)
    if mode is None:
        return text or "?"
    w, h, r, scan = mode
    return "%dx%d%s @ %.3f Hz" % (w, h, scan, r)


def _whitelist_items(value):
    if isinstance(value, (list, tuple)):
        items = value
    else:
        items = str(value or "").split(",")
    return [str(i).strip() for i in items if str(i).strip()]


def read(execute_jsonrpc):
    """Read every setting in SETTINGS; failures become Unreadable values."""
    values = {}
    for i, setting in enumerate(SETTINGS):
        req = {"jsonrpc": "2.0", "id": i + 1, "method": "Settings.GetSettingValue",
               "params": {"setting": setting}}
        try:
            resp = json.loads(execute_jsonrpc(json.dumps(req)))
        except Exception as exc:
            values[setting] = Unreadable(str(exc))
            continue
        if "result" in resp and "value" in resp["result"]:
            values[setting] = resp["result"]["value"]
        else:
            values[setting] = Unreadable(str(resp.get("error", {}).get("message") or resp.get("error") or "no result"))
    return values


def evaluate(values):
    findings = []

    def add(status, setting, key, *args):
        findings.append((status, setting, key, args))

    def unreadable(setting):
        v = values.get(setting)
        if isinstance(v, Unreadable) or setting not in values:
            if setting not in OPTIONAL:
                add(UNKNOWN, setting, "unknown", getattr(v, "reason", "missing"))
            return True
        return False

    s = "videoplayer.adjustrefreshrate"
    if not unreadable(s):
        try:
            mode = REFRESH_MODES.get(int(values[s]))
        except (TypeError, ValueError):
            mode = None
        if mode is None:
            add(UNKNOWN, s, "unknown", repr(values[s]))
        elif mode == "off":
            add(CHECK, s, "refresh_off")
        else:
            add(OK, s, "refresh_ok", mode)

    s = "videoscreen.whitelist"
    if not unreadable(s):
        items = _whitelist_items(values[s])
        modes = [m for m in (parse_mode(i) for i in items) if m]
        if not items:
            add(CHECK, s, "whitelist_empty")
        else:
            missing = []
            for w, h in NEEDED_MODES:
                if not any(m[0] == w and m[1] == h and m[3] == "p" and abs(m[2] - PATTERN_RATE) < 0.01
                           for m in modes):
                    missing.append("%dx%d @ 23.976 Hz" % (w, h))
            for name in missing:
                add(CHECK, s, "whitelist_missing", name)
            if any(m[0] == 4096 for m in modes):
                add(CHECK, s, "whitelist_4096")
            if not missing and not any(m[0] == 4096 for m in modes):
                add(OK, s, "whitelist_ok")

    for s, key in (("videoscreen.whitelistpulldown", "pulldown_on"),
                   ("videoscreen.whitelistdoublerefreshrate", "double_on")):
        if not unreadable(s):
            if values[s] is True:
                add(CHECK, s, key)
            else:
                add(OK, s, "off")

    s = "videoscreen.limitedrange"
    if not unreadable(s):
        add(INFO, s, "limited_on" if values[s] is True else "limited_off")

    s = "videoscreen.dither"
    if not unreadable(s):
        if values[s] is True:
            add(INFO, s, "dither_on")
        else:
            add(OK, s, "off")

    s = "videoscreen.screenmode"
    if not unreadable(s):
        add(INFO, s, "gui_mode", describe_mode(str(values[s])))

    return findings
