"""0.4.0: Phase 2 SDR calibration patterns."""
import os
import tempfile

import support as s
from resources.lib import results


def test_sdr_list():
    s.run("?action=sdr")
    items = s.LOG["items"]
    assert [i["label"][:3] for i in items] == ["S02", "S03", "S04", "S07", "S08", "S09", "S11"]
    assert [i["url"] for i in items] == [s.BASE + "?action=pattern&id=" + i for i in
                                         ("S02", "S03", "S04", "S07", "S08", "S09", "S11")]
    assert all(len(i["plot"]) > 100 for i in items)
    assert s.LOG["category"] == [s.L("root_sdr")] and s.LOG["content"] == ["videos"]


def test_play_downloads_only_the_sdr_pack():
    s.run("?action=play&id=S02", handle=-1)
    assert sorted(set(s.SERVER["requests"])) == sorted(s.SDR_NAMES + ["SHA256SUMS"])
    assert s.LOG["playlist"][1][1] == os.path.join(s.sdr_dir(), "S02_sdr_pluge_2160p.mp4")
    hints = [m for icon, m in s.LOG["notes"] if icon == "info" and m.startswith("S02 PLUGE")]
    assert len(hints) == 1


def test_pluge_instructions():
    s.run("?action=instructions&id=S02", handle=-1)
    [(heading, body)] = s.LOG["text"]
    assert heading.startswith("S02") and "ITU-R BT.814" in body
    assert "- Use limited colour range (16-235)" in body and "- Brightness: Settings > Picture > Expert Settings" in body


def test_sdr_from_a_local_folder():
    folder = tempfile.mkdtemp(prefix="kolibration-sdr-")
    s.install_pack(folder, files=s.SDR_FILES)
    s.SETTINGS.update(pattern_source="1", local_sdr_folder=folder)
    s.run("?action=play&id=S11", handle=-1)
    assert s.LOG["playlist"][1][1] == os.path.join(folder, "S11_sdr_eye_gamma_2160p.mp4")
    assert s.SERVER["requests"] == []


def test_questions_after_an_sdr_pattern():
    from test_phase1 import watch
    s.install_pack(s.sdr_dir(), files=s.SDR_FILES)
    s.ANSWERS[:] = [1, [0, 2]]
    watch(stop_at_tick=40, path=os.path.join(s.sdr_dir(), "S03_sdr_white_clipping_2160p.mp4"))
    [e] = results.load(s.PROFILE)
    assert e["pattern"] == "S03" and [a["answer"] for a in e["answers"]] == ["233", "Red, Blue"]


def test_support_lists_the_sdr_pack():
    s.run("?action=support", handle=-1)
    assert s.L("sdr_pack_status", s.L("files_verified", 0, 7)) in s.LOG["text"][0][1]
