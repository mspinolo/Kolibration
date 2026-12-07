"""Playing a pattern from a setup step (the service loops it, see test_service.py)."""
import os

import support as s
from resources.lib import guard


def watched():
    """The pattern the plugin handed over to the service, or None."""
    return guard.decode(s.WINDOW.get(guard.PROPERTY, ""))


def test_step_plays_its_pattern_in_a_loop():
    s.install_pack(s.pack_dir())
    s.show("P01")
    path = os.path.join(s.pack_dir(), "P01_sdr_levels_2160p.mp4")
    title = s.L_id(30440)  # title of the range step
    assert s.LOG["playlist"] == [("clear",), ("add", path, title)]
    assert len(s.LOG["played"]) == 1, "the playlist is played once"
    assert s.LOG["builtin"] == [], "Kodi's repeat mode is never touched"
    assert watched()[0] == path, "the service is told which file to loop and guard"
    assert s.LOG["yesno"] == [], "pack present: no download question"
    assert ("info", s.L_id(30442)) in s.LOG["notes"], "the step's one-line hint"
    assert s.errors() == []


def test_waits_for_playback_to_start():
    s.install_pack(s.pack_dir())
    s.PLAYER["start_after"] = 5
    s.show("P01")
    assert s.MONITOR["waits"] >= 3 and watched() is not None and s.errors() == []


def test_playback_that_never_starts_is_reported():
    s.install_pack(s.pack_dir())
    s.PLAYER["start_after"] = None
    s.show("P01")
    assert s.errors() == [s.L("playback_failed")]
    assert watched() is None, "nothing left for the service to guard"


def test_abort_while_waiting_stops_quietly():
    s.install_pack(s.pack_dir())
    s.PLAYER["start_after"] = None
    s.MONITOR["abort"] = True
    s.show("P01")
    assert s.errors() == []


def test_corrupted_local_copy_is_downloaded_again_before_playing():
    s.install_pack(s.pack_dir(), corrupt=("P02_sdr_geometry_2160p.mp4",))
    s.show("P02")
    assert s.LOG["yesno"] == [s.L("pack_missing")]
    assert "P02_sdr_geometry_2160p.mp4" in s.SERVER["requests"]
    assert "P01_sdr_levels_2160p.mp4" not in s.SERVER["requests"], "intact files are not downloaded again"
    assert s.LOG["played"] and watched() is not None


def test_calibration_patterns_come_from_their_own_pack():
    s.show("S02")
    assert s.LOG["playlist"][1][1] == os.path.join(s.sdr_dir(), "S02_sdr_pluge_2160p.mp4")
    assert sorted(set(s.SERVER["requests"])) == sorted(s.SDR_NAMES + ["SHA256SUMS"])


def test_failed_download_from_a_step_does_not_play():
    s.SERVER["mode"]["P01_sdr_levels_2160p.mp4"] = "404"
    s.show("P01")
    assert s.LOG["yesno"] == [s.L("pack_missing")] and len(s.errors()) == 1
    assert s.LOG["played"] == [] and watched() is None


def test_file_still_wrong_after_the_download_is_refused(monkeypatch):
    from resources.lib import packs
    real = packs.check_file
    calls = []

    def always_bad(folder, name):
        calls.append(name)
        if len(calls) < 3:
            raise packs.PackError("mismatch", name)
        return real(folder, name)

    monkeypatch.setattr(packs, "check_file", always_bad)
    s.show("P02")
    assert s.errors()[-1] == s.L("err_hash", "P02_sdr_geometry_2160p.mp4") and s.LOG["played"] == []


def test_kodi_closing_while_a_pattern_plays_ends_the_setup():
    s.install_pack(s.pack_dir())
    s.PLAYER["plays_for"] = None  # the pattern would loop for ever

    def hook(n):
        if n >= 3:
            s.MONITOR["abort"] = True

    s.MONITOR["hook"] = hook
    s.ANSWERS[:] = [0, 0]
    s.run("?action=step&id=range", handle=-1)
    assert s.LOG["played"] and len([q for q in s.LOG["questions"] if q[0] == "select"]) == 1, \
        "Kodi is closing: the setup ends instead of showing its menu again"
