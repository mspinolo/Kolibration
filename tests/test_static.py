"""Offline static checks of the add-on package (no Kodi, no network).

This does NOT replace `kodi-addon-checker --branch omega`, which needs internet access to the
official Kodi repository and runs in CI (.github/workflows/ci.yml).
"""
import json
import os
import re
import xml.etree.ElementTree as ET

import pytest

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
ADDON = os.path.join(ROOT, "plugin.video.kolibration")
RES = os.path.join(ADDON, "resources")
LANG = os.path.join(RES, "language")

addon = ET.parse(os.path.join(ADDON, "addon.xml")).getroot()
settings = ET.parse(os.path.join(RES, "settings.xml")).getroot()
code = open(os.path.join(RES, "lib", "plugin.py"), encoding="utf-8").read()
po_text = open(os.path.join(LANG, "resource.language.en_gb", "strings.po"), encoding="utf-8").read()
PO = {int(i): en for i, en in re.findall(r'msgctxt "#(\d+)"\nmsgid "(.*)"\nmsgstr ""', po_text)}
probe = json.load(open(os.path.join(RES, "data", "probe.json"), encoding="utf-8"))


def test_addon_identity():
    assert addon.get("id") == os.path.basename(ADDON) == "plugin.video.kolibration"
    assert addon.get("name") == "Kolibration"
    assert "kodi" not in addon.get("name").lower(), "Kodi trademark policy: no 'Kodi' in the add-on name"
    desc = addon.findtext(".//description") or ""
    assert "not affiliated with or endorsed by the XBMC Foundation" in desc, "trademark notice"
    assert addon.find("requires/import[@addon='xbmc.python']").get("version") == "3.0.1"
    ext = addon.find("extension[@point='xbmc.python.pluginsource']")
    assert ext.get("library") == "default.py" and ext.findtext("provides") == "video"


def test_entry_points_are_thin():
    for name in ("default.py", "service.py"):
        lines = [ln for ln in open(os.path.join(ADDON, name), encoding="utf-8").read().splitlines()
                 if ln.strip() and not ln.strip().startswith("#")]
        assert len(lines) <= 15, name


def test_service_extension():
    ext = addon.find("extension[@point='xbmc.service']")
    assert ext is not None and ext.get("library") == "service.py"
    assert ext.get("start") is None, "the Omega schema has no 'start' attribute: Kodi starts services at login"
    assert "executebuiltin" not in code, "the add-on never changes Kodi's player state through builtins (repeat...)"


def test_only_english():
    assert os.listdir(LANG) == ["resource.language.en_gb"], "the add-on ships in English only"
    assert all(e.get("lang") == "en_GB" for e in addon.iter() if e.get("lang"))


def test_strings_po_is_well_formed():
    ids = re.findall(r'msgctxt "#(\d+)"', po_text)
    assert len(ids) == len(set(ids)), "no duplicate string ids"
    assert all(30000 <= int(i) <= 31999 for i in ids), "add-on string ids are 30000-31999"
    assert len(PO) == len(ids), "every entry has an English msgid and an empty msgstr"
    assert all(PO.values()), "no empty English text"


TEXTS = open(os.path.join(RES, "lib", "texts.py"), encoding="utf-8").read()
SERVICE = open(os.path.join(RES, "lib", "service_main.py"), encoding="utf-8").read()
STR_IDS = dict(re.findall(r'"([a-z0-9_]+)": (30\d{3})', TEXTS[TEXTS.index("STR = {"):TEXTS.index("STATUS_KEY")]))
ALL_CODE = code + TEXTS + SERVICE


def test_ui_strings_exist():
    used = {int(i) for i in STR_IDS.values()}
    for p in probe["patterns"]:
        used |= {p["title"]} | {p["text"] + k for k in range(6)}
        for q in p["questions"]:
            used |= {q["text"]} | {o["label"] for o in q["options"] if "label" in o}
            assert q["type"] in ("select", "multi") and q["options"]
            assert all(("label" in o) != ("value" in o) for o in q["options"])
    assert used <= set(PO), "every string id used exists (missing: %s)" % sorted(used - set(PO))
    called = set(re.findall(r'\bL\("([a-z0-9_]+)"', ALL_CODE))
    prefixes = {k for k in called if k.endswith("_")}  # keys built at run time, e.g. L("mode_" + name)
    assert (called - prefixes) <= set(STR_IDS), "L() keys are declared in STR (missing: %s)" % sorted(
        called - prefixes - set(STR_IDS))
    assert prefixes == {"mode_"}
    from resources.lib import kodi_check
    for mode in set(kodi_check.REFRESH_MODES.values()) - {"off"}:
        assert "mode_" + mode in STR_IDS, "refresh mode %s has a label" % mode


def test_no_hard_coded_ui_text():
    for name, text in (("plugin.py", code), ("service_main.py", SERVICE), ("texts.py", TEXTS)):
        assert not re.search(r'notify\("', text), name + ": notifications use L()"
        assert not re.search(r'textviewer\("', text), name + ": dialog headings use L()"
        assert not re.search(r'add_item\("', text), name + ": list labels use L()"
        for literal in re.findall(r'(?:select|multiselect|yesno|notification)\("([^"]*)"', text):
            words = re.sub(r"%[sd]", "", literal).replace("Kolibration", "")
            assert not re.search(r"[A-Za-z]", words), "%s: dialog text %r must come from strings.po" % (name, literal)


def test_placeholders_match_the_calls():
    """L(key, args...) must pass as many arguments as the English text has %s / %d."""
    for key, nargs in re.findall(r'\bL\("([a-z0-9_]+)"((?:,[^()]*?(?:\([^()]*(?:\([^()]*\))?[^()]*\))?[^()]*?)*)\)',
                                 ALL_CODE):
        if key.endswith("_"):
            continue
        text = PO[int(STR_IDS[key])]
        expected = len(re.findall(r"%[sd]", text))
        given = 0 if not nargs.strip() else len([a for a in re.split(r",(?![^(]*\))", nargs) if a.strip()])
        assert given == expected, "L(%r) passes %d argument(s), the text has %d" % (key, given, expected)


def test_pattern_texts_are_complete():
    """Every pattern has its six texts, and its hint is short enough for a notification."""
    for p in probe["patterns"]:
        texts = [PO[p["text"] + k] for k in range(6)]
        assert all(len(t) > 20 for t in texts), p["id"]
        assert len(texts[5]) <= 120, "%s: the hint must fit a notification" % p["id"]
        assert p["tv"], "%s names the TV settings it needs" % p["id"]


def test_settings_labels_exist():
    used = {int(el.get("label")) for el in settings.iter() if (el.get("label") or "").isdigit()}
    used |= {int(el.text) for el in settings.iter("heading") if (el.text or "").strip().isdigit()}
    assert used and used <= set(PO), "settings labels exist in strings.po (missing: %s)" % sorted(used - set(PO))


def test_settings_read_by_code_are_declared():
    ids = {el.get("id") for el in settings.iter("setting")}
    referenced = set(re.findall(r'\bs(?:_int)?\("([a-z_]+)"', code))
    assert referenced and referenced <= ids, "settings read by plugin.py are declared (missing: %s)" % sorted(referenced - ids)


def test_settings_button_is_routed():
    for el in settings.iter("data"):
        m = re.search(r"action=([a-z_]+)", el.text or "")
        assert m and 'action == "%s"' % m.group(1) in code


def test_tv_profiles_match_the_settings_list():
    options = [int(o.get("label")) for o in settings.find(".//setting[@id='tv_profile']").iter("option")]
    profiles = json.load(open(os.path.join(RES, "data", "tv_profiles.json")))["profiles"]
    assert len(options) == len(profiles)
    for label_id, profile in zip(options, profiles):
        assert PO[label_id].split()[0] in profile["name"], "option %s matches profile %s" % (PO[label_id], profile["id"])
    assert profiles[-1]["id"] == "generic", "the generic profile is last (fallback)"


def test_pattern_files_match_the_generator():
    """probe.json must name exactly the files tools/patterngen produces for the probe set."""
    src = open(os.path.join(ROOT, "tools", "patterngen", "kolibration_patterngen", "patterns.py"),
               encoding="utf-8").read()
    generated = sorted(re.findall(r'"(P\d\d_[a-z0-9_]+)"', src))
    assert sorted(p["file"][:-4] for p in probe["patterns"]) == generated
    assert all(p["file"].endswith(".mp4") for p in probe["patterns"])


def test_pack_url_points_at_the_repository_branch():
    default = settings.find(".//setting[@id='pack_url']").findtext("default")
    repo = ET.parse(os.path.join(ROOT, "repository.kolibration", "addon.xml")).getroot()
    datadir = repo.find(".//datadir").text
    assert default == datadir + "packs/%s/" % probe["pack"]
    assert default.startswith("https://")


def test_artwork():
    Image = pytest.importorskip("PIL.Image")
    for folder in (RES, os.path.join(ROOT, "repository.kolibration")):
        icon = Image.open(os.path.join(folder, "icon.png"))
        fan = Image.open(os.path.join(folder, "fanart.jpg"))
        assert icon.size == (512, 512) and icon.mode == "RGB", "icon.png is 512x512 RGB (no transparency)"
        assert fan.size == (1920, 1080)
    assets = addon.find(".//assets")
    assert os.path.isfile(os.path.join(ADDON, assets.findtext("icon")))
    assert os.path.isfile(os.path.join(ADDON, assets.findtext("fanart")))


def test_license_matches():
    lic = open(os.path.join(ROOT, "LICENSE"), encoding="utf-8").read(200)
    assert "GNU GENERAL PUBLIC LICENSE" in lic and "Version 3" in lic
    assert addon.findtext(".//license") == "GPL-3.0-only"


def test_version_in_changelog_and_news():
    changelog = open(os.path.join(ROOT, "CHANGELOG.md"), encoding="utf-8").read()
    version = addon.get("version")
    assert "## [%s]" % version in changelog, "CHANGELOG.md has an entry for %s" % version
    assert (addon.findtext(".//news") or "").startswith(version + ":"), "<news> describes this version"


def test_no_print_or_xbmc_log_outside_the_logger():
    for name in os.listdir(os.path.join(RES, "lib")):
        if name.endswith(".py"):
            text = open(os.path.join(RES, "lib", name), encoding="utf-8").read()
            assert "print(" not in text, name
            if name not in ("plugin.py", "service_main.py"):
                assert "xbmc" not in text.replace("xbmc.python", ""), "%s stays independent of Kodi" % name


def test_addon_xml_passes_the_checker_schema_validation():
    """The schema part of kodi-addon-checker (Omega) works offline: run it here too, not only in CI."""
    sv = pytest.importorskip("kodi_addon_checker.schema_validation")
    from kodi_addon_checker.report import Report
    for folder in (ADDON, os.path.join(ROOT, "repository.kolibration")):
        report = Report(os.path.basename(folder))
        sv.schemas(report, ET.parse(os.path.join(folder, "addon.xml")).getroot(), "omega")
        assert report.problem_count == 0, "%s/addon.xml fails the Omega schemas (see the printed errors)" % folder
