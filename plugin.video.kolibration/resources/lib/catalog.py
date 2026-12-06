# -*- coding: utf-8 -*-
"""Static data shipped with the add-on: pattern list, Kodi setting locations, TV menu paths."""
import json
import os

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")


def _load(name):
    with open(os.path.join(DATA_DIR, name), encoding="utf-8") as fh:
        return json.load(fh)


def probe():
    """The Phase 1 probe pack: {"pack": "probe", "patterns": [...]}."""
    return _load("probe.json")


def pattern(pattern_id):
    for p in probe()["patterns"]:
        if p["id"] == pattern_id:
            return p
    return None


def pattern_by_file(name):
    for p in probe()["patterns"]:
        if p["file"] == name:
            return p
    return None


def kodi_setting_locations():
    data = _load("kodi_settings.json")
    data.pop("_comment", None)
    return data


def tv_profiles():
    return _load("tv_profiles.json")["profiles"]


def tv_prep():
    """Setting ids of the TV preparation checklist."""
    return _load("tv_profiles.json")["prep"]


def tv_profile(index):
    profiles = tv_profiles()
    if not 0 <= index < len(profiles):
        index = len(profiles) - 1  # the generic profile is last
    return profiles[index]
