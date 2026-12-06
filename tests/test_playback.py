"""Showing instructions and playing a pattern in a loop."""
import os

import support as s


def test_pattern_shows_instructions_then_plays_in_a_loop():
    s.install_pack(s.pack_dir())
    s.run("?action=pattern&id=P01", handle=-1)
    assert s.LOG["text"][0][0].startswith("P01") and "below black" in s.LOG["text"][0][1]
    path = os.path.join(s.pack_dir(), "P01_sdr_levels_2160p.mp4")
    assert s.LOG["playlist"] == [("clear",), ("add", path, s.LOG["text"][0][0])]
    assert len(s.LOG["played"]) == 1, "the playlist is played once"
    assert s.LOG["builtin"] == ["PlayerControl(RepeatOne)"], "repeat-one set after playback started"
    assert s.LOG["yesno"] == [], "pack present: no download question"
    assert s.errors() == []


def test_play_skips_instructions():
    s.install_pack(s.pack_dir())
    s.run("?action=play&id=P04", handle=-1)
    assert s.LOG["text"] == []
    assert s.LOG["playlist"][1][1].endswith("P04_hdr10_levels_2160p.mp4")
    assert s.LOG["builtin"] == ["PlayerControl(RepeatOne)"]


def test_instructions_only():
    s.run("?action=instructions&id=P02", handle=-1)
    assert len(s.LOG["text"]) == 1 and "overscan" in s.LOG["text"][0][1]
    assert s.LOG["played"] == [] and s.LOG["yesno"] == []


def test_waits_for_playback_to_start():
    s.install_pack(s.pack_dir())
    s.PLAYER["start_after"] = 5
    s.run("?action=play&id=P01", handle=-1)
    assert s.MONITOR["waits"] >= 3 and s.LOG["builtin"] == ["PlayerControl(RepeatOne)"]


def test_playback_that_never_starts_is_reported():
    s.install_pack(s.pack_dir())
    s.PLAYER["start_after"] = None
    s.run("?action=play&id=P01", handle=-1)
    assert s.errors() == [s.L("playback_failed")]
    assert s.LOG["builtin"] == [], "no repeat without playback"


def test_abort_while_waiting_stops_quietly():
    s.install_pack(s.pack_dir())
    s.PLAYER["start_after"] = None
    s.MONITOR["abort"] = True
    s.run("?action=play&id=P01", handle=-1)
    assert s.LOG["builtin"] == [] and s.errors() == []


def test_corrupted_local_copy_is_downloaded_again_before_playing():
    s.install_pack(s.pack_dir(), corrupt=("P03_sdr_geometry_1080p.mp4",))
    s.run("?action=play&id=P03", handle=-1)
    assert s.LOG["yesno"] == [s.L("pack_missing")]
    assert "P03_sdr_geometry_1080p.mp4" in s.SERVER["requests"]
    assert "P01_sdr_levels_2160p.mp4" not in s.SERVER["requests"], "intact files are not downloaded again"
    assert s.LOG["played"] and s.LOG["builtin"] == ["PlayerControl(RepeatOne)"]
