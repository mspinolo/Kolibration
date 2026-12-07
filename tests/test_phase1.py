"""0.2.0 features: TV preparation, structured instructions, hint, Phase 1 results (questions + HDMI capture)."""
import json
import os

import support as s
from resources.lib import guard, results, service_main

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
P01 = "/storage/.kodi/userdata/addon_data/plugin.video.kolibration/packs/probe/P01_sdr_levels_2160p.mp4"
T0 = 5000.0


def text():
    assert len(s.LOG["text"]) == 1, s.LOG["text"]
    return s.LOG["text"][0]


# -- preparation and instructions -----------------------------------------------------------------------------


def test_prepare_the_samsung():
    s.run("?action=prep", handle=-1)
    heading, body = text()
    assert heading == s.L("prep_title", "Samsung The Frame 2019 (LS03R)")
    assert body.startswith(s.L("prep_intro"))
    for path in ("Settings > General > Eco Solution", "Settings > General > External Device Manager > Input Signal Plus",
                 "Settings > Picture > Expert Settings > Auto Motion Plus Settings", "Settings > Picture > Picture Mode"):
        assert path in body, path
    assert s.L("tv_unverified") in body and body.rstrip().endswith(s.L("prep_kodi"))


def test_prepare_the_lg_and_a_generic_tv():
    s.SETTINGS["tv_profile"] = "1"
    s.run("?action=prep", handle=-1)
    assert s.L("tv_empty") in text()[1]
    s.LOG["text"].clear()
    s.SETTINGS["tv_profile"] = "2"
    s.run("?action=prep", handle=-1)
    body = text()[1]
    assert "Ambient light sensor and energy saving: off" in body and s.L("tv_unverified") not in body


def test_instructions_are_structured_and_tv_specific():
    s.run("?action=instructions&id=P01", handle=-1)
    heading, body = text()
    assert heading.startswith("P01")
    order = [body.index("[B]%s[/B]" % h) for h in (s.L("h_purpose"), s.L("h_expect"), s.L("h_adjust"),
                                                       s.L("h_tv", "Samsung The Frame 2019 (LS03R)"),
                                                       s.L("h_record"), s.L("h_mistakes"))]
    assert order == sorted(order), "sections in a fixed order"
    assert "- Brightness: Settings > Picture > Expert Settings" in body
    assert "- Contrast: Settings > Picture > Expert Settings" in body
    assert "Input Signal Plus" not in body, "only the settings this pattern needs"


def test_hdr_instructions_name_the_hdmi_setting():
    s.run("?action=instructions&id=P04", handle=-1)
    assert "Input Signal Plus (HDMI UHD Color)" in text()[1]


def test_instructions_for_a_tv_without_paths():
    s.SETTINGS["tv_profile"] = "1"
    s.run("?action=instructions&id=P05", handle=-1)
    assert s.L("tv_empty") in text()[1]


def test_hint_when_the_pattern_starts():
    s.install_pack(s.pack_dir())
    s.run("?action=play&id=P05", handle=-1)
    hints = [m for icon, m in s.LOG["notes"] if icon == "info"]
    assert len(hints) == 1 and hints[0].startswith("P05 cadence")


# -- results: the service asks when a watched pattern stops -------------------------------------------------------------


def watch(stop_at_tick, how="stop", total_ticks=None, path=P01):
    """The pattern plays full screen from tick 1; at `stop_at_tick` the user stops it ('stop'), leaves it with
    Back ('back') or starts another video ('other')."""
    s.WINDOW[guard.PROPERTY] = guard.encode(path, T0)
    s.PLAYER.update(file=path, time=0.0, total=10.01)
    s.MONITOR["waits"] = 0
    s.COND["fullscreen"] = True

    def hook(n):
        clock.now = T0 + n * service_main.TICK
        if n == stop_at_tick:
            if how == "stop":
                s.PLAYER["file"] = None
            elif how == "back":
                s.COND["fullscreen"] = False
            elif how == "other":
                s.PLAYER.update(file="/movie.mkv", total=7200.0)

    class Clock(object):
        now = T0

        def __call__(self):
            return self.now

    clock = Clock()
    s.MONITOR.update(ticks=total_ticks or stop_at_tick + 30, hook=hook)
    service_main.run(clock=clock)


def saved():
    return results.load(s.PROFILE)


def test_answers_and_hdmi_mode_are_saved(tmp_path):
    s.use_beelink_debugfs(tmp_path)
    s.ANSWERS[:] = [[5, 6, 7], 2, [0, 1, 2, 3, 4]]
    watch(stop_at_tick=50)  # 5 s of playback: HDMI captured after 3 s
    [e] = saved()
    assert e["pattern"] == "P01" and e["tv"] == "Samsung The Frame 2019 (LS03R)" and e["version"] == "9.9.9"
    assert [a["answer"] for a in e["answers"]] == ["17, 18, 20", "No, never", "216, 224, 230, 233, 234"]
    assert e["hdmi"] == "1920x1080 @ 60.000 Hz, 12 bit per channel, no dithering, port clock 222.750 MHz"
    assert any(line.startswith("[%s]" % s.L("st_ok")) for line in e["kodi"]), "Kodi settings check stored"
    assert [q[0] for q in s.LOG["questions"]] == ["multi", "select", "multi"]
    assert s.LOG["questions"][0][1].startswith("P01") and s.LOG["questions"][0][2][5] == "17"
    assert ("info", s.L("results_saved")) in s.LOG["notes"]
    summary = open(os.path.join(s.PROFILE, results.TEXT), encoding="utf-8").read()
    assert "17, 18, 20" in summary and "port clock 222.750 MHz" in summary
    assert "[B]" not in summary and "[/B]" not in summary, "results.txt is plain text"
    assert summary.startswith("P01") and "[%s]" % s.L("st_ok") in summary, "only the markup goes"


def test_leaving_with_back_also_asks():
    watch(stop_at_tick=40, how="back")
    assert s.PLAYER["stops"] == 1
    [e] = saved()
    assert e["hdmi"] is None, "no Intel debugfs here: nothing recorded"
    summary = open(os.path.join(s.PROFILE, results.TEXT), encoding="utf-8").read()
    assert s.L("results_hdmi", s.L("not_recorded")) in summary


def test_skipped_later_questions_are_recorded_as_not_answered():
    s.ANSWERS[:] = [[0], -1, None]
    watch(stop_at_tick=40)
    assert [a["answer"] for a in saved()[0]["answers"]] == ["4", s.L("not_answered"), s.L("not_answered")]


def test_dismissing_the_first_question_records_nothing_and_keeps_earlier_results():
    s.ANSWERS[:] = [[5], 2, [0]]
    watch(stop_at_tick=40)
    s.ANSWERS[:] = [None, 0, [1]]
    watch(stop_at_tick=40)
    [e] = saved()
    assert e["answers"][0]["answer"] == "17", "the earlier answers are not replaced by an empty entry"
    assert len(s.LOG["questions"]) == 4, "after Back on the first question, the others are not asked"
    assert s.LOG["notes"].count(("info", s.L("results_saved"))) == 1


def test_no_questions_when_disabled_or_not_watched():
    s.SETTINGS["ask_questions"] = "false"
    watch(stop_at_tick=40)
    assert saved() == [] and s.LOG["questions"] == []
    s.SETTINGS["ask_questions"] = "true"
    watch(stop_at_tick=40, how="other")
    assert saved() == [] and s.LOG["questions"] == [], "another video took over: nothing to ask"


def test_no_questions_when_the_pattern_never_started():
    s.WINDOW[guard.PROPERTY] = guard.encode(P01, T0)

    def hook(n):
        pass

    s.MONITOR.update(ticks=10, hook=hook)
    service_main.run(clock=lambda: T0 + 60)
    assert saved() == [] and s.LOG["questions"] == [] and guard.PROPERTY not in s.WINDOW


def test_unknown_file_is_not_asked_about():
    watch(stop_at_tick=40, path="/elsewhere/not_a_pattern.mp4")
    assert saved() == [] and s.LOG["questions"] == []


def test_results_menu_shows_the_latest_entry_per_pattern():
    s.run("?action=results", handle=-1)
    assert text()[1] == s.L("results_none")
    s.LOG["text"].clear()
    s.ANSWERS[:] = [[0], 0, [0]]
    watch(stop_at_tick=40)
    s.ANSWERS[:] = [[9], 1, [9]]
    watch(stop_at_tick=40)
    assert len(saved()) == 2
    s.run("?action=results", handle=-1)
    heading, body = text()
    assert heading == s.L("results")
    assert "32" in body and "Some of them" in body and "Yes, all of them" not in body, "only the latest answers"
    assert body.rstrip().endswith(s.L("results_file", os.path.join(s.PROFILE, results.TEXT)))


def test_clear_results_asks_first():
    watch(stop_at_tick=40)
    s.YESNO["value"] = False
    s.run("?action=clear_results", handle=-1)
    assert len(saved()) == 1
    s.YESNO["value"] = True
    s.run("?action=clear_results", handle=-1)
    assert saved() == [] and not os.path.exists(os.path.join(s.PROFILE, results.TEXT))
    assert s.LOG["yesno"] == [s.L("results_clear_q")] * 2


# -- results storage ------------------------------------------------------------------------------------------------------


def test_load_tolerates_damaged_files(tmp_path):
    folder = str(tmp_path)
    assert results.load(folder) == []
    for content in ("not json", "{}", "[1, 2]", '[{"pattern": "P01"}]'):
        open(os.path.join(folder, results.JSON), "w").write(content)
        assert results.load(folder) == [], content
    good = results.entry("P01", "t", [("q", "a")], None, [], "tv", "v")
    open(os.path.join(folder, results.JSON), "w").write(json.dumps([good, 3]))
    assert results.load(folder) == [good]


def test_only_the_newest_entries_are_kept(tmp_path):
    folder = str(tmp_path / "new")
    entries = [results.entry("P01", str(i), [], None, [], "tv", "v") for i in range(results.KEEP + 5)]
    results.save(folder, entries, "summary")
    kept = results.load(folder)
    assert len(kept) == results.KEEP and kept[0]["time"] == "5"
    assert not [n for n in os.listdir(folder) if n.endswith(".part")]
