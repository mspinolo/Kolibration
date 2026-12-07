# -*- coding: utf-8 -*-
"""Static data shipped with the add-on: setup steps, pattern files, Kodi setting locations, TV menu paths."""
import json
import os

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")


def _load(name):
    with open(os.path.join(DATA_DIR, name), encoding="utf-8") as fh:
        return json.load(fh)


def probe():
    """Probe patterns used by the setup (range and picture size): {"pack": "probe", "patterns": [...]}."""
    return _load("probe.json")


def sdr():
    """SDR calibration patterns used by the setup: {"pack": "sdr", "patterns": [...]}."""
    return _load("sdr.json")


def packs():
    return [probe(), sdr()]


def pattern(pattern_id):
    for pack in packs():
        for p in pack["patterns"]:
            if p["id"] == pattern_id:
                return p
    return None


def pack_of(p):
    for pack in packs():
        if any(q["id"] == p["id"] for q in pack["patterns"]):
            return pack
    raise KeyError(p["id"])


def setup():
    """{"steps": [...], "why": {tv setting id: string id}}."""
    return _load("setup.json")


def kodi_setting_locations():
    data = _load("kodi_settings.json")
    data.pop("_comment", None)
    return data


def tv_profiles():
    return _load("tv_profiles.json")["profiles"]


def tv_profile(index):
    profiles = tv_profiles()
    if not 0 <= index < len(profiles):
        index = len(profiles) - 1  # the generic profile is last
    return profiles[index]


def steps_for(profile):
    """The setup steps that apply to this TV: a step without a pattern and without any of the TV's settings
    is skipped (e.g. motion processing that the TV does not have)."""
    ids = {s["id"] for s in profile["settings"]}
    return [st for st in setup()["steps"] if st.get("pattern") or ids & set(st["tv"])]
