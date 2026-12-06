"""Main menu, probe pattern list and routing."""
import support as s


def test_root_menu():
    s.run("")
    items = s.LOG["items"]
    assert [i["label"] for i in items] == [s.L("prep_item"), s.L("root_probe"), s.L("root_sdr"),
                                           s.L("root_hdr"), s.L("root_images"), s.L("root_check"), s.L("root_tv"), s.L("results"),
                                           s.L("root_download"), s.L("root_support")]
    assert [i["folder"] for i in items] == [False, True, True, True, True, False, False, False, False, False], \
        "only the pattern and image lists are folders"
    assert [i["url"] for i in items] == [s.BASE + "?action=" + a for a in
                                         ("prep", "probe", "sdr", "hdr", "images", "check_kodi", "tv_settings", "results",
                                          "download", "support")]
    assert items[7]["ctx"] == [(s.L("results_clear"), "RunPlugin(%s?action=clear_results)" % s.BASE)]
    assert all(i["art"]["icon"].endswith("icon.png") for i in items)
    assert s.LOG["end"] == [True]


def test_probe_list():
    s.run("?action=probe")
    items = s.LOG["items"]
    assert len(items) == 5
    assert [i["label"][:3] for i in items] == ["P01", "P02", "P03", "P04", "P05"]
    assert all(not i["folder"] for i in items), "patterns are actions, not folders"
    assert [i["url"] for i in items] == [s.BASE + "?action=pattern&id=P0%d" % n for n in range(1, 6)]
    assert all(i["plot"] and len(i["plot"]) > 100 and "[CR][CR]" in i["plot"] for i in items), \
        "purpose and expected result shown as plot"
    for i, item in enumerate(items, 1):
        labels = [c[0] for c in item["ctx"]]
        assert labels == [s.L("play_no_instr"), s.L("show_instr")]
        assert item["ctx"][0][1] == "RunPlugin(%s?action=play&id=P0%d)" % (s.BASE, i)
        assert item["ctx"][1][1] == "RunPlugin(%s?action=instructions&id=P0%d)" % (s.BASE, i)
    assert s.LOG["content"] == ["videos"] and s.LOG["category"] == [s.L("root_probe")]
    assert s.LOG["end"] == [True]


def test_hdr_pattern_is_labelled():
    s.run("?action=probe")
    assert "HDR10" in s.LOG["items"][3]["label"] and "HDR10" in s.LOG["items"][3]["plot"]


def test_action_reached_as_directory_is_closed():
    """Kodi may open an action item as a directory (handle >= 0): close it, so no spinner stays."""
    s.run("?action=tv_settings", handle=5)
    assert s.LOG["end"] == [False]


def test_action_run_as_script_does_not_touch_the_directory():
    s.run("?action=tv_settings", handle=-1)
    assert s.LOG["end"] == []


def test_unknown_action_and_pattern_are_logged():
    s.run("?action=nope", handle=-1)
    s.run("?action=pattern&id=P99", handle=-1)
    warnings = [m for lvl, m in s.LOG["klog"] if lvl == 2]
    assert any("unknown action 'nope'" in m for m in warnings)
    assert any("unknown pattern id 'P99'" in m for m in warnings)
    assert s.LOG["played"] == [] and s.LOG["text"] == []


def test_missing_handle_is_tolerated():
    from resources.lib import plugin
    plugin.run([s.BASE])
    assert len(s.LOG["items"]) == 10
