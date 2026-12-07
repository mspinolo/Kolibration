"""Unit tests of the pure modules: packs, kodi_check, hdmi, catalog."""
import hashlib
import json
import os

import pytest

import support as s
from resources.lib import catalog, hdmi, kodi_check, packs

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
H = hashlib.sha256(b"x").hexdigest()


# -- packs ----------------------------------------------------------------------------------------


def test_parse_sums_formats():
    assert packs.parse_sums("%s  a.mp4\n%s *b.mp4\n\n" % (H, H.upper())) == {"a.mp4": H, "b.mp4": H}


@pytest.mark.parametrize("bad", ["", "\n\n", "%s  ../a" % H, "%s  a/b" % H, "%s  .hidden" % H, "%s  ." % H,
                                 "%s  a b" % H, "%s a" % H[:-1], "%s  a\n%s  a" % (H, H), "%s  SHA256SUMS" % H,
                                 "%s  %s" % (H, "x" * 200)],
                         ids=["empty", "blank", "dotdot", "slash", "hidden", "dot", "space", "short-hash",
                              "duplicate", "sums-itself", "too-long"])
def test_parse_sums_refuses(bad):
    with pytest.raises(packs.PackError) as exc:
        packs.parse_sums(bad)
    assert exc.value.kind == "list"


def test_status_counts(tmp_path):
    folder = str(tmp_path / "p")
    assert packs.status(folder, s.NAMES) == (0, 2)
    s.install_pack(folder, corrupt=("P01_sdr_levels_2160p.mp4",))
    assert packs.status(folder, s.NAMES) == (1, 2)
    with open(os.path.join(folder, "SHA256SUMS"), "w") as fh:
        fh.write("broken")
    assert packs.status(folder, s.NAMES) == (0, 2)


def test_check_file_kinds(tmp_path):
    folder = str(tmp_path / "p")
    with pytest.raises(packs.PackError) as e:
        packs.check_file(folder, "P01_sdr_levels_2160p.mp4")
    assert e.value.kind == "unverified"
    s.install_pack(folder, files={"P01_sdr_levels_2160p.mp4": b"abc"})
    with pytest.raises(packs.PackError) as e:
        packs.check_file(folder, "P02_sdr_geometry_2160p.mp4")
    assert e.value.kind == "missing"
    with open(os.path.join(folder, "P02_sdr_geometry_2160p.mp4"), "wb") as fh:
        fh.write(b"not listed")
    with pytest.raises(packs.PackError) as e:
        packs.check_file(folder, "P02_sdr_geometry_2160p.mp4")
    assert e.value.kind == "mismatch", "a file absent from SHA256SUMS is never trusted"
    assert packs.check_file(folder, "P01_sdr_levels_2160p.mp4").endswith("P01_sdr_levels_2160p.mp4")


def test_download_adds_trailing_slash(tmp_path):
    url = s.SERVER_URL.rstrip("/")
    from urllib.request import urlopen
    assert packs.download(url, str(tmp_path / "d"), s.NAMES[:1], urlopen, timeout=5) == 1


# -- kodi_check -----------------------------------------------------------------------------------------


def test_parse_mode():
    assert kodi_check.parse_mode("0384002160023.97602pstd") == (3840, 2160, 23.97602, "p")
    assert kodi_check.parse_mode("0192001080059.94006istd") == (1920, 1080, 59.94006, "i")
    for bad in ("", "DESKTOP", "384002160023.97602pstd", None):
        assert kodi_check.parse_mode(bad) is None
    assert kodi_check.describe_mode("DESKTOP") == "DESKTOP"


def findings(**values):
    base = {k: (list(v) if isinstance(v, list) else v) for k, v in s.KODI_SETTINGS.items()}
    base.update(values)
    return kodi_check.evaluate(base)


def keys(fs, setting):
    return [(f[0], f[2]) for f in fs if f[1] == setting]


def test_refresh_modes():
    for value, expected in ((0, ("check", "refresh_off")), (1, ("ok", "refresh_ok")), (2, ("ok", "refresh_ok")),
                            (3, ("ok", "refresh_ok")), (9, ("unknown", "unknown")), ("x", ("unknown", "unknown"))):
        assert keys(findings(**{"videoplayer.adjustrefreshrate": value}), "videoplayer.adjustrefreshrate") == [expected]


def test_whitelist_rules():
    wl = "videoscreen.whitelist"
    assert keys(findings(), wl) == [("ok", "whitelist_ok")]
    assert keys(findings(**{wl: "0384002160023.97602pstd,0192001080023.97602pstd"}), wl) == [("ok", "whitelist_ok")]
    assert keys(findings(**{wl: []}), wl) == [("check", "whitelist_empty")]
    only_60 = findings(**{wl: ["0384002160060.00000pstd", "0192001080060.00000pstd"]})
    assert [f[3] for f in only_60 if f[1] == wl] == [("3840x2160 @ 23.976 Hz",), ("1920x1080 @ 23.976 Hz",)]
    with_4096 = findings(**{wl: s.KODI_SETTINGS[wl] + ["0409602160023.97602pstd"]})
    assert keys(with_4096, wl) == [("check", "whitelist_4096")]
    interlaced = findings(**{wl: ["0384002160023.97602pstd", "0192001080023.97602istd"]})
    assert ("check", "whitelist_missing") in keys(interlaced, wl), "interlaced modes do not count"


def test_unreadable_values():
    fs = kodi_check.evaluate({"videoplayer.adjustrefreshrate": kodi_check.Unreadable("boom")})
    assert ("unknown", "videoplayer.adjustrefreshrate", "unknown", ("boom",)) in fs
    assert len([f for f in fs if f[0] == "unknown"]) == len(kodi_check.SETTINGS) - len(kodi_check.OPTIONAL)


def test_read_handles_garbage():
    s.RPC["garbage"] = True
    import xbmc
    values = kodi_check.read(xbmc.executeJSONRPC)
    assert all(isinstance(v, kodi_check.Unreadable) for v in values.values())


# -- hdmi ---------------------------------------------------------------------------------------------------


def test_hdmi_parses_the_real_beelink_output():
    info = hdmi.parse(open(os.path.join(DATA, "i915_beelink_1080p60.txt")).read())
    assert info == {"width": 1920, "height": 1080, "refresh": pytest.approx(60.0), "dither": False, "bpp": 36,
                    "bits_per_channel": 12, "port_clock": 222750}


def test_hdmi_4k_23976():
    text = open(os.path.join(DATA, "i915_beelink_1080p60.txt")).read()
    text = text.replace('mode="1920x1080": 60 148500 1920 2008 2052 2200 1080 1084 1089 1125',
                        'mode="3840x2160": 24 296703 3840 5116 5204 5500 2160 2168 2178 2250')
    text = text.replace("port_clock=222750", "port_clock=445054")
    info = hdmi.parse(text)
    assert (info["width"], info["height"], info["bits_per_channel"]) == (3840, 2160, 12)
    assert info["refresh"] == pytest.approx(24000 / 1001, abs=1e-3)
    assert hdmi.describe(info) == "3840x2160 @ 23.976 Hz, 12 bit per channel, no dithering, port clock 445.054 MHz"


def test_hdmi_nothing_active():
    text = open(os.path.join(DATA, "i915_beelink_1080p60.txt")).read().replace("active=yes", "active=no")
    assert hdmi.parse(text) is None and hdmi.parse("") is None and hdmi.parse("garbage") is None
    assert hdmi.describe(None) is None


def test_hdmi_read_skips_unreadable(tmp_path):
    (tmp_path / "0").mkdir()
    (tmp_path / "0" / "i915_display_info").write_text("nothing useful")
    (tmp_path / "1").mkdir()
    (tmp_path / "1" / "i915_display_info").write_text(open(os.path.join(DATA, "i915_beelink_1080p60.txt")).read())
    assert hdmi.read(str(tmp_path / "*" / "i915_display_info"))["width"] == 1920
    assert hdmi.read(str(tmp_path / "none" / "*")) is None


# -- catalog --------------------------------------------------------------------------------------------------


def test_catalog():
    assert [p["id"] for p in catalog.probe()["patterns"]] == ["P01", "P02"]
    assert [p["id"] for p in catalog.sdr()["patterns"]] == ["S02", "S03", "S04", "S07", "S11"]
    assert catalog.pattern("S04")["file"] == "S04_sdr_colour_bars_2160p.mp4" and catalog.pattern("nope") is None
    assert catalog.pack_of(catalog.pattern("S11"))["pack"] == "sdr"
    with pytest.raises(KeyError):
        catalog.pack_of({"id": "nope"})
    assert set(kodi_check.SETTINGS) <= set(catalog.kodi_setting_locations()), "every checked setting has a location"
    assert catalog.tv_profile(99)["id"] == "generic" and catalog.tv_profile(-1)["id"] == "generic"
    assert json.dumps(catalog.tv_profiles())


def test_steps_for_skips_steps_without_settings_or_pattern():
    steps = catalog.setup()["steps"]
    nothing = {"id": "x", "settings": []}
    assert [st["id"] for st in catalog.steps_for(nothing)] == [st["id"] for st in steps if "pattern" in st], \
        "a TV with no known settings still gets every pattern step"
    only_mode = {"id": "x", "settings": [{"id": "picture_mode", "name": "a: b", "path": "c"}]}
    assert catalog.steps_for(only_mode)[0]["id"] == "mode"
    assert [st["id"] for st in catalog.steps_for(catalog.tv_profile(0))] == [st["id"] for st in steps]
