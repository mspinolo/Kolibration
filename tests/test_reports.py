"""Kodi settings check, TV settings and support info as the user sees them."""
import os

import support as s


def text():
    assert len(s.LOG["text"]) == 1
    return s.LOG["text"][0]


def test_kodi_check_with_the_owner_settings():
    """The values read from the owner's guisettings.xml on 2026-12-06, including the 4096x2160 modes."""
    s.KODI_SETTINGS["videoscreen.whitelist"] = [
        "0409602160060.00000pstd", "0409602160023.97602pstd", "0384002160023.97602pstd", "0384002160024.00000pstd",
        "0192001080060.00000pstd", "0192001080023.97602pstd"]
    s.run("?action=check_kodi", handle=-1)
    heading, body = text()
    assert heading == s.L("check_title")
    assert "[%s] %s" % (s.L("st_ok"), s.L("refresh_ok", s.L("mode_on_start_stop"))) in body
    assert "[%s] %s" % (s.L("st_check"), s.L("whitelist_4096")) in body
    assert "[%s] %s" % (s.L("st_info"), s.L("limited_off")) in body
    assert s.L("where", "Settings > System > Display > General", "Expert") in body, "where to find limited range"
    assert s.L("where", "Settings > Player > Videos", "Standard") in body
    assert "[B]Use limited colour range (16-235)[/B]" in body
    assert s.L("gui_mode", "1920x1080p @ 60.000 Hz") in body
    assert body.rstrip().endswith(s.L("osd_note"))
    assert "Dithering" not in body, "optional setting missing on this platform: not shown"


def test_kodi_check_problems_are_flagged():
    s.KODI_SETTINGS.update({"videoplayer.adjustrefreshrate": 0, "videoscreen.whitelist": [],
                            "videoscreen.whitelistpulldown": True, "videoscreen.limitedrange": True,
                            "videoscreen.dither": True})
    s.run("?action=check_kodi", handle=-1)
    body = text()[1]
    for key in ("refresh_off", "whitelist_empty", "pulldown_on", "limited_on", "dither_on"):
        assert s.L(key) in body, key
    assert "[B]Dithering[/B]" in body


def test_kodi_check_when_json_rpc_fails():
    s.RPC["fail"] = True
    s.run("?action=check_kodi", handle=-1)
    body = text()[1]
    assert body.count("[%s]" % s.L("st_unknown")) == 6, "every mandatory setting reported as unknown"
    assert "Invalid params." in body


def test_tv_settings_samsung():
    s.run("?action=tv_settings", handle=-1)
    heading, body = text()
    assert heading == s.L("tv_title", "Samsung The Frame 2019 (LS03R)")
    assert "Settings > General > External Device Manager > Input Signal Plus" in body
    assert "Settings > General > External Device Manager > HDMI Black Level" in body
    assert "Settings > Picture > Expert Settings" in body
    assert body.rstrip().endswith(s.L("tv_unverified")), "paths not yet confirmed on the real TV"


def test_tv_settings_lg_not_yet_available():
    s.SETTINGS["tv_profile"] = "1"
    s.run("?action=tv_settings", handle=-1)
    heading, body = text()
    assert "OLED48G66LS" in heading and body == s.L("tv_empty")


def test_tv_settings_generic_and_out_of_range():
    for value in ("2", "7"):
        for k in s.LOG:
            s.LOG[k].clear()
        s.SETTINGS["tv_profile"] = value
        s.run("?action=tv_settings", handle=-1)
        heading, body = text()
        assert heading == s.L("tv_title", "Other TV"), "generic profile (also the fallback for unknown indexes)"
        assert s.L("tv_unverified") not in body, "generic advice is not a model-specific claim"
        assert "Just Scan" in body


def test_tv_settings_unreadable_value_uses_the_default():
    s.SETTINGS["tv_profile"] = "x"
    s.run("?action=tv_settings", handle=-1)
    assert "Samsung" in text()[0]


def test_support_info_without_hdmi_data():
    s.run("?action=support", handle=-1)
    heading, body = text()
    assert heading == s.L("support_title")
    assert "Kolibration 9.9.9" in body and "Kodi 21.2 (test)" in body
    assert s.L("hdmi", s.L("hdmi_na")) in body
    assert s.L("pack_status", s.L("files_verified", 0, 5)) in body
    assert s.L("source", s.L("src_download")) in body
    assert any("support info" in m for _, m in s.LOG["klog"]), "also written to the Kodi log"


def test_support_info_with_hdmi_data_and_pack(tmp_path):
    from resources.lib import hdmi
    d = tmp_path / "0"
    d.mkdir()
    src = os.path.join(os.path.dirname(__file__), "data", "i915_beelink_1080p60.txt")
    (d / "i915_display_info").write_text(open(src).read())
    hdmi.PATTERN = str(tmp_path / "*" / "i915_display_info")
    s.install_pack(s.pack_dir(), corrupt=("P04_hdr10_levels_2160p.mp4",))
    s.run("?action=support", handle=-1)
    body = text()[1]
    assert s.L("hdmi", "1920x1080 @ 60.000 Hz, 12 bit per channel, no dithering, port clock 222.750 MHz") in body
    assert s.L("pack_status", s.L("files_verified", 4, 5)) in body
