"""0.5.0: Phase 2 HDR10 calibration patterns."""
import os
import tempfile

import support as s
from resources.lib import results

IDS = ["H02", "H04a", "H04b", "H04c", "H06", "H07", "H09"]


def test_hdr_list():
    s.run("?action=hdr")
    items = s.LOG["items"]
    assert [i["url"] for i in items] == [s.BASE + "?action=pattern&id=" + i for i in IDS]
    assert [i["label"][:3] for i in items] == ["H02", "H04", "H04", "H04", "H06", "H07", "H09"]
    assert len({i["label"] for i in items}) == 7, "the three metadata versions have their own titles"
    assert s.LOG["category"] == [s.L("root_hdr")]


def test_play_downloads_only_the_hdr_pack():
    s.run("?action=play&id=H04b", handle=-1)
    assert sorted(set(s.SERVER["requests"])) == sorted(s.HDR_NAMES + ["SHA256SUMS"])
    assert s.LOG["playlist"][1][1] == os.path.join(s.hdr_dir(), "H04_hdr10_highlights_md4000_2160p.mp4")


def test_hdr_instructions_name_the_hdr_settings():
    s.run("?action=instructions&id=H02", handle=-1)
    [(heading, body)] = s.LOG["text"]
    assert heading.startswith("H02")
    for line in ("- HDR+ Mode: off: Settings > Picture > Expert Settings",
                 "- Gamma: ST.2084 level (shown while HDR plays)",
                 "- Colour Space: Auto: Settings > Picture > Expert Settings > Colour Space Settings",
                 "- Adjust display refresh rate"):
        assert line in body, line


def test_hdr_from_a_local_folder():
    folder = tempfile.mkdtemp(prefix="kolibration-hdr-")
    s.install_pack(folder, files=s.HDR_FILES)
    s.SETTINGS.update(pattern_source="1", local_hdr_folder=folder)
    s.run("?action=play&id=H07", handle=-1)
    assert s.LOG["playlist"][1][1] == os.path.join(folder, "H07_hdr10_gamut_2160p.mp4") and s.SERVER["requests"] == []


def test_questions_after_an_hdr_pattern():
    from test_phase1 import watch
    s.install_pack(s.hdr_dir(), files=s.HDR_FILES)
    s.ANSWERS[:] = [[1]]
    watch(stop_at_tick=40, path=os.path.join(s.hdr_dir(), "H07_hdr10_gamut_2160p.mp4"))
    s.ANSWERS[:] = [3]
    watch(stop_at_tick=40, path=os.path.join(s.hdr_dir(), "H04_hdr10_highlights_md10000_2160p.mp4"))
    entries = results.load(s.PROFILE)
    assert [e["pattern"] for e in entries] == ["H07", "H04c"]
    assert entries[0]["answers"][0]["answer"] == "P3 and BT.2020"
    assert entries[1]["answers"][0]["answer"] == "600"


def test_support_lists_the_hdr_pack():
    s.run("?action=support", handle=-1)
    assert s.L("hdr_pack_status", s.L("files_verified", 0, 7)) in s.LOG["text"][0][1]


def test_support_lists_every_pack_folder():
    folders = {}
    for key in ("local_folder", "local_sdr_folder", "local_hdr_folder", "local_image_folder"):
        folders[key] = tempfile.mkdtemp(prefix="kolibration-%s-" % key)
    s.SETTINGS.update(pattern_source="1", **folders)
    s.run("?action=support", handle=-1)
    body = s.LOG["text"][0][1]
    for f in folders.values():
        assert "    " + s.L("pattern_folder", f) in body


def test_download_stops_at_the_first_failing_pack():
    s.SERVER["mode"]["H07_hdr10_gamut_2160p.mp4"] = "404"
    s.run("?action=download", handle=-1)
    assert s.errors() and not any(m == s.L("download_all_ok", 26) for _, m in s.LOG["notes"])
    assert not any(n.startswith("I0") for n in s.SERVER["requests"]), "the image pack is not attempted"
