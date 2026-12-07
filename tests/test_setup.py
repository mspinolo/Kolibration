"""The step-by-step setup and the single steps opened from the list."""
import support as s
from resources.lib import catalog

STEPS = catalog.setup()["steps"]
N = len(STEPS)


def headings():
    return [h for h, _ in s.LOG["text"]]


def menus():
    """(labels, preselect) of every select() shown."""
    return [(q[2], q[3]) for q in s.LOG["questions"] if q[0] == "select"]


def heading(n, step_id):
    st = [x for x in STEPS if x["id"] == step_id][0]
    return s.L("step_heading", n, N, s.L_id(st["title"]))


def test_walk_through_every_step_with_next():
    # each menu: "Next" is the first option without a pattern, the second with one; the last step offers Finish
    s.ANSWERS[:] = [1 if "pattern" in st else 0 for st in STEPS]
    s.run("?action=setup", handle=-1)
    assert headings() == [heading(n + 1, st["id"]) for n, st in enumerate(STEPS)]
    assert s.LOG["played"] == [], "patterns play only when asked"
    assert ("info", s.L("setup_done")) in s.LOG["notes"]
    first, last = menus()[0][0], menus()[-1][0]
    assert first == [s.L("next", s.L_id(STEPS[1]["title"])), s.L("read_again")], "no Previous on the first step"
    assert last == [s.L("finish"), s.L("previous", s.L_id(STEPS[-2]["title"])), s.L("read_again")]


def test_menu_of_a_pattern_step():
    s.ANSWERS[:] = [0, 0, 0, 0]  # Next through mode, automatic, processing, motion; then Back on "range"
    s.run("?action=setup", handle=-1)
    labels, preselect = menus()[-1]
    assert headings()[-1] == heading(5, "range")
    assert labels == [s.L("show_pattern"), s.L("next", s.L_id(STEPS[5]["title"])),
                      s.L("previous", s.L_id(STEPS[3]["title"])), s.L("read_again")]
    assert preselect == 0


def test_show_the_pattern_then_come_back_to_the_same_step():
    s.install_pack(s.pack_dir())
    s.ANSWERS[:] = [0, 0, 0, 0, 0]  # ... then "Show the pattern" on the range step, then Back
    s.run("?action=setup", handle=-1)
    assert s.LOG["playlist"][1][1].endswith("P01_sdr_levels_2160p.mp4")
    labels, preselect = menus()[-1]
    assert labels[0] == s.L("show_pattern") and preselect == 1, "after the pattern, Next is preselected"
    assert headings()[-1] == heading(5, "range"), "the step text is not shown again after the pattern"
    assert s.PLAYER["played_checks"] > 3, "the setup waited until the pattern stopped"


def test_previous_and_read_again():
    s.ANSWERS[:] = [0, 0, 1, 2]  # Next, Next, Previous (back to step 2), Read again on step 2, then Back
    s.run("?action=setup", handle=-1)
    assert headings() == [heading(1, "mode"), heading(2, "automatic"), heading(3, "processing"),
                          heading(2, "automatic"), heading(2, "automatic")]


def test_back_leaves_the_setup_at_once():
    s.run("?action=setup", handle=-1)
    assert headings() == [heading(1, "mode")] and len(menus()) == 1 and s.LOG["notes"] == []


def test_single_step_from_the_list():
    s.install_pack(s.sdr_dir(), files=s.SDR_FILES)
    s.ANSWERS[:] = [0, 1]  # Show the pattern, then Close
    s.run("?action=step&id=brightness", handle=5)
    assert s.LOG["end"] == [False], "the directory is closed before the dialogs"
    assert headings() == [heading(8, "brightness")]
    assert menus()[0][0] == [s.L("show_pattern"), s.L("close"), s.L("read_again")]
    assert s.LOG["playlist"][1][1].endswith("S02_sdr_pluge_2160p.mp4")
    assert ("info", s.L("setup_done")) not in s.LOG["notes"]


def test_single_step_without_a_pattern():
    s.ANSWERS[:] = [0]
    s.run("?action=step&id=motion", handle=-1)
    assert menus()[0][0] == [s.L("close"), s.L("read_again")]


def step_text(step_id):
    s.ANSWERS[:] = []
    s.run("?action=step&id=" + step_id, handle=-1)
    return s.LOG["text"][0][1]


def test_samsung_range_step_text():
    text = step_text("range")
    for line in ("[B]%s[/B]" % s.L("h_tv", "Samsung The Frame 2019 (LS03R)"),
                 "- HDMI Black Level: Low for a limited-range player",
                 "    Settings > General > External Device Manager",
                 "    " + s.L("why", "must match the range the player sends"),
                 "- Input Signal Plus: On for the Beelink's HDMI input",
                 "[B]%s[/B]" % s.L("h_kodi"), "- Use limited colour range",
                 "[B]%s[/B]" % s.L("h_how"), "bars from 17 to 32",
                 s.L("pattern_note", "P01"), s.L("tv_unverified")):
        assert line in text, line


def test_lg_steps_use_the_lg_menus():
    s.SETTINGS["tv_profile"] = "1"
    text = step_text("backlight")
    assert "- OLED Pixel Brightness: comfortable for your room" in text
    assert "    Settings > Picture > Brightness" in text
    s.LOG["text"].clear()
    text = step_text("automatic")
    assert "Energy Saving Step: Off" in text and "Motion Lighting" not in text, "Samsung-only items are left out"
    assert "Peak Brightness: Off" in text


def test_generic_profile_has_no_unverified_note():
    s.SETTINGS["tv_profile"] = "2"
    assert s.L("tv_unverified") not in step_text("contrast")


def test_step_without_settings_for_this_tv_says_so():
    from resources.lib import texts
    t = texts.Texts(lambda i: s.L_id(i))
    profile = {"id": "x", "name": "X", "verified": True, "settings": []}
    text = t.step_text(STEPS[4], profile, catalog.setup()["why"], {})
    assert s.L("not_on_tv") in text and s.L("h_kodi") not in text
