# -*- coding: utf-8 -*-
"""Static data shipped with the add-on: pattern lists, Kodi setting locations, TV menu paths."""
import json
import os

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")


def _load(name):
    with open(os.path.join(DATA_DIR, name), encoding="utf-8") as fh:
        return json.load(fh)


def probe():
    """The Phase 1 probe pack: {"pack": "probe", "patterns": [...]}."""
    return _load("probe.json")


def images():
    """The test images for photos and slideshows: {"pack": "images", "patterns": [...]}."""
    return _load("images.json")


def sdr():
    """The Phase 2 SDR calibration patterns: {"pack": "sdr", "patterns": [...]}."""
    return _load("sdr.json")


def hdr():
    """The Phase 2 HDR10 calibration patterns: {"pack": "hdr", "patterns": [...]}."""
    return _load("hdr.json")


def packs():
    """Every pack, in catalogue order: probe patterns, Phase 2 SDR and HDR10 patterns, test images."""
    return [probe(), sdr(), hdr(), images()]


def pack_named(name):
    for pack in packs():
        if pack["pack"] == name:
            return pack
    raise KeyError(name)


def all_patterns():
    return [p for pack in packs() for p in pack["patterns"]]


def is_image(p):
    return p["file"].endswith(".png")


def pack_of(p):
    for pack in packs():
        if any(q["id"] == p["id"] for q in pack["patterns"]):
            return pack
    raise KeyError(p["id"])


def pattern(pattern_id):
    for p in all_patterns():
        if p["id"] == pattern_id:
            return p
    return None


def pattern_by_file(name):
    for p in all_patterns():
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
