"""Main menu, the list of setup steps and routing."""
import support as s
from resources.lib import catalog


def test_root_menu():
    s.run("")
    items = s.LOG["items"]
    assert [i["label"] for i in items] == [s.L("root_setup"), s.L("root_steps"), s.L("root_check"),
                                           s.L("root_download"), s.L("root_support")]
    assert [i["folder"] for i in items] == [False, True, False, False, False], "only the step list is a folder"
    assert [i["url"] for i in items] == [s.BASE + "?action=" + a for a in
                                         ("setup", "steps", "check_kodi", "download", "support")]
    assert all(i["art"]["icon"].endswith("icon.png") for i in items)
    assert s.LOG["end"] == [True]


def test_step_list_samsung():
    s.run("?action=steps")
    items = s.LOG["items"]
    steps = catalog.setup()["steps"]
    assert len(items) == len(steps) == 14, "every step applies to The Frame 2019"
    assert [i["label"] for i in items] == ["%d. %s" % (n + 1, s.L_id(st["title"])) for n, st in enumerate(steps)]
    assert [i["url"] for i in items] == [s.BASE + "?action=step&id=" + st["id"] for st in steps]
    assert all(not i["folder"] and len(i["plot"]) > 80 for i in items)
    assert s.LOG["category"] == [s.L("tv_title", "Samsung The Frame 2019 (LS03R)")]
    assert s.LOG["content"] == ["videos"] and s.LOG["end"] == [True]


def test_step_list_skips_steps_the_tv_does_not_have():
    s.SETTINGS["tv_profile"] = "2"  # generic: no motion-lighting style extras, but every pattern step stays
    s.run("?action=steps")
    ids = [i["url"].rsplit("=", 1)[1] for i in s.LOG["items"]]
    pattern_steps = [st["id"] for st in catalog.setup()["steps"] if "pattern" in st]
    assert set(pattern_steps) <= set(ids)
    from resources.lib import catalog as c
    generic = c.tv_profile(2)
    known = {x["id"] for x in generic["settings"]}
    for st in catalog.setup()["steps"]:
        assert (st["id"] in ids) == bool(st.get("pattern") or known & set(st["tv"])), st["id"]


def test_action_reached_as_directory_is_closed_first():
    """Kodi may open an action item as a directory (handle >= 0): it is closed before any dialog."""
    s.run("?action=support", handle=5)
    assert s.LOG["end"] == [False] and len(s.LOG["text"]) == 1


def test_action_run_as_script_does_not_touch_the_directory():
    s.run("?action=support", handle=-1)
    assert s.LOG["end"] == []


def test_unknown_action_and_step_are_logged():
    s.run("?action=nope", handle=-1)
    s.run("?action=step&id=nope", handle=-1)
    warnings = [m for lvl, m in s.LOG["klog"] if lvl == 2]
    assert any("unknown action 'nope'" in m for m in warnings)
    assert any("unknown step 'nope'" in m for m in warnings)
    assert s.LOG["played"] == [] and s.LOG["text"] == []


def test_missing_handle_is_tolerated():
    from resources.lib import plugin
    plugin.run([s.BASE])
    assert len(s.LOG["items"]) == 5
