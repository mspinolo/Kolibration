"""0.3.0: test images for photos and slideshows, shown with Kodi's picture viewer."""
import os
import tempfile

import support as s
from resources.lib import catalog, guard, results, service_main

T0 = 7000.0
SAMSUNG = "Samsung The Frame 2019 (LS03R)"


def text():
    assert len(s.LOG["text"]) == 1, s.LOG["text"]
    return s.LOG["text"][0]


def image_path(name, folder=None):
    return os.path.join(folder or s.image_dir(), name)


# -- listing and instructions ---------------------------------------------------------------------------------------------


def test_image_list():
    s.run("?action=images")
    items = s.LOG["items"]
    assert items[0]["label"] == s.L("slideshow") and items[0]["url"] == s.BASE + "?action=slideshow"
    assert [i["label"][:3] for i in items[1:]] == ["I01", "I02", "I03", "I04", "I05", "I06", "I07"]
    assert [i["url"] for i in items[1:]] == [s.BASE + "?action=image&id=I0%d" % n for n in range(1, 8)]
    for n, item in enumerate(items[1:], 1):
        assert not item["folder"] and len(item["plot"]) > 100
        assert item["ctx"] == [(s.L("show_no_instr"), "RunPlugin(%s?action=show&id=I0%d)" % (s.BASE, n)),
                               (s.L("show_instr"), "RunPlugin(%s?action=instructions&id=I0%d)" % (s.BASE, n))]
    assert s.LOG["category"] == [s.L("root_images")] and s.LOG["end"] == [True]


def test_image_instructions_name_the_kodi_settings():
    s.run("?action=instructions&id=I02", handle=-1)
    heading, body = text()
    assert heading.startswith("I02")
    kodi = body.index("[B]%s[/B]" % s.L("h_kodi"))
    assert body.index("[B]%s[/B]" % s.L("h_adjust")) < kodi < body.index("[B]%s[/B]" % s.L("h_tv", SAMSUNG))
    for line in ("- Resolution", s.L("where", "Settings > System > Display > General", "Basic"),
                 "- Use pan and zoom effects", "- High quality downscaling",
                 s.L("where", "Settings > Player > Pictures", "Standard"),
                 "- Picture Size 16:9 Standard, Fit to Screen: on: Settings > Picture > Picture Size Settings"):
        assert line in body, line


def test_probe_instructions_have_no_kodi_section():
    s.run("?action=instructions&id=P01", handle=-1)
    assert s.L("h_kodi") not in text()[1]


def test_colour_instructions_without_kodi_settings():
    s.run("?action=instructions&id=I07", handle=-1)
    body = text()[1]
    assert s.L("h_kodi") not in body and "- Colour Tone: Warm 2" in body


# -- showing images -------------------------------------------------------------------------------------------------------


def test_show_downloads_the_image_pack_then_opens_the_picture_viewer():
    s.run("?action=show&id=I03", handle=-1)
    assert s.LOG["yesno"] == [s.L("pack_missing")]
    assert sorted(set(s.SERVER["requests"])) == sorted(s.IMAGE_NAMES + ["SHA256SUMS"]), "only the image pack"
    path = image_path("I03_resolution_1080p.png")
    assert s.LOG["builtin"] == ['ShowPicture("%s")' % path]
    assert guard.decode(s.WINDOW[guard.PROPERTY])[0::2] == (path, guard.IMAGE)
    assert ("info", s.L("download_ok", 7)) in s.LOG["notes"]
    hints = [m for icon, m in s.LOG["notes"] if icon == "info" and m.startswith("I02/I03")]
    assert len(hints) == 1 and len(hints[0]) <= 120
    assert s.LOG["played"] == [], "no video playback for an image"


def test_show_without_download_does_nothing():
    s.YESNO["value"] = False
    s.run("?action=show&id=I01", handle=-1)
    assert s.LOG["builtin"] == [] and guard.PROPERTY not in s.WINDOW and s.SERVER["requests"] == []


def test_selecting_an_image_shows_instructions_then_the_image():
    s.install_pack(s.image_dir(), files=s.IMAGE_FILES)
    s.run("?action=image&id=I01", handle=-1)
    assert text()[0].startswith("I01")
    assert s.LOG["builtin"] == ['ShowPicture("%s")' % image_path("I01_levels_2160p.png")]
    assert s.SERVER["requests"] == [], "a verified pack is not downloaded again"


def test_play_or_pattern_actions_on_an_image_open_the_picture_viewer():
    s.install_pack(s.image_dir(), files=s.IMAGE_FILES)
    s.run("?action=play&id=I04", handle=-1)
    s.run("?action=pattern&id=I05", handle=-1)
    assert [b.split("/")[-1] for b in s.LOG["builtin"]] == ['I04_gamma_2160p.png")', 'I05_gamma_1080p.png")']
    assert s.LOG["played"] == []


def test_corrupt_image_is_not_shown():
    s.install_pack(s.image_dir(), files=s.IMAGE_FILES, corrupt=("I06_colour_srgb.png",))
    s.YESNO["value"] = False
    s.run("?action=show&id=I06", handle=-1)
    assert s.LOG["builtin"] == [] and s.LOG["yesno"] == [s.L("pack_missing")]


def test_unknown_image_is_logged():
    s.run("?action=image&id=I99", handle=-1)
    assert any("unknown pattern id 'I99'" in m for _, m in s.LOG["klog"])
    assert s.LOG["builtin"] == [] and s.LOG["text"] == []


def test_images_from_a_local_folder():
    folder = tempfile.mkdtemp(prefix="kolibration-images-")
    s.install_pack(folder, files=s.IMAGE_FILES)
    s.SETTINGS.update(pattern_source="1", local_image_folder=folder)
    s.run("?action=show&id=I07", handle=-1)
    assert s.LOG["builtin"] == ['ShowPicture("%s")' % image_path("I07_colour_p3_icc.png", folder)]
    assert s.SERVER["requests"] == [] and s.LOG["yesno"] == []


def test_local_mode_needs_the_image_folder():
    probe = tempfile.mkdtemp(prefix="kolibration-local-")
    s.install_pack(probe)
    s.SETTINGS.update(pattern_source="1", local_folder=probe, local_image_folder="")
    s.run("?action=show&id=I01", handle=-1)
    assert s.errors() == [s.L("err_no_folder")] and s.LOG["builtin"] == []


def test_local_image_folder_without_sums_is_not_trusted():
    folder = tempfile.mkdtemp(prefix="kolibration-images-")
    s.install_pack(folder, files=s.IMAGE_FILES, with_sums=False)
    s.SETTINGS.update(pattern_source="1", local_image_folder=folder)
    s.run("?action=show&id=I01", handle=-1)
    assert s.errors() == [s.L("err_local_unverified")] and s.LOG["builtin"] == []


def test_slideshow_of_all_images_in_order():
    s.run("?action=slideshow", handle=-1)
    assert s.LOG["yesno"] == [s.L("pack_missing")], "asked once, the whole pack is downloaded"
    assert s.LOG["builtin"] == ['SlideShow("%s",notrandom)' % s.image_dir()]
    assert ("info", s.L("slideshow_hint")) in s.LOG["notes"]
    assert guard.PROPERTY not in s.WINDOW, "a slideshow asks no questions"


def test_slideshow_needs_every_image():
    s.YESNO["value"] = False
    s.run("?action=slideshow", handle=-1)
    assert s.LOG["builtin"] == []


def test_download_action_gets_both_packs():
    s.run("?action=download", handle=-1)
    assert os.path.isfile(os.path.join(s.pack_dir(), "SHA256SUMS"))
    assert os.path.isfile(os.path.join(s.image_dir(), "SHA256SUMS"))
    assert os.path.isfile(os.path.join(s.sdr_dir(), "SHA256SUMS"))
    assert os.path.isfile(os.path.join(s.hdr_dir(), "SHA256SUMS"))
    assert [m for icon, m in s.LOG["notes"] if icon == "info"] == [s.L("download_all_ok", 5 + 7 + 7 + 7)]
    assert len([p for p in s.LOG["progress"] if p == ("close",)]) == 4, "one progress dialog per pack"


def test_download_stops_after_a_failure():
    s.SERVER["mode"]["P03_sdr_geometry_1080p.mp4"] = "404"
    s.run("?action=download", handle=-1)
    assert s.errors() and not os.path.isdir(s.image_dir())
    assert not any(n.startswith("I0") for n in s.SERVER["requests"])


def test_support_lists_the_image_pack():
    s.run("?action=support", handle=-1)
    assert s.L("image_pack_status", s.L("files_verified", 0, 7)) in text()[1]
    s.LOG["text"].clear()
    s.install_pack(s.image_dir(), files=s.IMAGE_FILES)
    s.run("?action=support", handle=-1)
    assert s.L("image_pack_status", s.L("files_verified", 7, 7)) in text()[1]


# -- the service asks when an image is closed ----------------------------------------------------------------------------


def look(open_at, close_at, ticks=None, path=None):
    """The picture viewer is open between two ticks (never, if open_at is None)."""
    path = path or image_path("I01_levels_2160p.png")
    s.WINDOW[guard.PROPERTY] = guard.encode(path, T0, guard.IMAGE)
    s.MONITOR["waits"] = 0

    class Clock(object):
        now = T0

        def __call__(self):
            return self.now

    clock = Clock()

    def hook(n):
        clock.now = T0 + n * service_main.TICK
        s.COND["slideshow"] = open_at is not None and open_at <= n < close_at

    s.MONITOR.update(ticks=ticks or close_at + 30, hook=hook)
    service_main.run(clock=clock)


def test_answers_are_saved_when_the_image_is_closed(tmp_path):
    s.use_beelink_debugfs(tmp_path)
    s.ANSWERS[:] = [2, 4]
    look(open_at=3, close_at=60)
    [e] = results.load(s.PROFILE)
    assert e["pattern"] == "I01" and e["tv"] == SAMSUNG
    assert [a["answer"] for a in e["answers"]] == ["3", "249"]
    assert e["hdmi"].startswith("1920x1080 @ 60.000 Hz"), "the interface mode, captured while the image was shown"
    assert [q[0] for q in s.LOG["questions"]] == ["select", "select"]
    assert s.LOG["questions"][0][1].startswith("I01")
    assert guard.PROPERTY not in s.WINDOW and s.PLAYER["stops"] == 0


def test_questions_wait_until_the_viewer_has_been_closed_for_a_second():
    look(open_at=3, close_at=60, ticks=60 + int(guard.LEAVE_GRACE / service_main.TICK) - 2)
    assert results.load(s.PROFILE) == [] and s.LOG["questions"] == []


def test_no_questions_if_the_viewer_never_opened():
    look(open_at=None, close_at=0, ticks=int(guard.START_GRACE / service_main.TICK) + 5)
    assert results.load(s.PROFILE) == [] and s.LOG["questions"] == [] and guard.PROPERTY not in s.WINDOW


def test_no_image_questions_when_disabled():
    s.SETTINGS["ask_questions"] = "false"
    look(open_at=3, close_at=40)
    assert results.load(s.PROFILE) == [] and s.LOG["questions"] == []


def test_colour_image_questions_and_results_order():
    s.ANSWERS[:] = [1, [0, 2]]
    look(open_at=1, close_at=40, path=image_path("I07_colour_p3_icc.png"))
    s.ANSWERS[:] = [[3], 0, [0], [0]]
    look(open_at=1, close_at=40, path=image_path("I06_colour_srgb.png"))
    s.WINDOW.clear()
    s.ANSWERS[:] = [[0], 0, [0]]
    from test_phase1 import P01, watch
    watch(stop_at_tick=40, path=P01)
    entries = results.load(s.PROFILE)
    assert [e["pattern"] for e in entries] == ["I07", "I06", "P01"]
    assert [a["answer"] for a in entries[0]["answers"]] == ["I07 is duller", "Bands in the ramps, Skin tones look wrong"]
    s.run("?action=results", handle=-1)
    body = text()[1]
    assert body.index("P01") < body.index("I06") < body.index("I07"), "catalogue order: probe patterns, then images"


# -- guard: images ---------------------------------------------------------------------------------------------------------


def test_guard_image_steps():
    g = guard.Guard()
    target = ("/x/I01.png", T0, guard.IMAGE)
    assert g.step_image(T0 + 1, target, False) == [], "the viewer is opening"
    assert g.step_image(T0 + 2, target, True) == []
    assert g.step_image(T0 + 2 + guard.CAPTURE_AFTER, target, True) == [guard.CAPTURE]
    assert g.step_image(T0 + 9, target, True) == [], "captured once"
    assert g.step_image(T0 + 10, target, False) == []
    assert g.step_image(T0 + 10.5, target, True) == [], "next image of a slideshow or a quick reopen"
    assert g.step_image(T0 + 11, target, False) == []
    assert g.step_image(T0 + 11 + guard.LEAVE_GRACE, target, False) == [guard.CLEAR, guard.ASK]
    assert g.step_image(T0 + 30, None, False) == []


def test_guard_never_opened_and_new_targets():
    g = guard.Guard()
    target = ("/x/I01.png", T0, guard.IMAGE)
    assert g.step_image(T0 + guard.START_GRACE + 0.1, target, False) == [guard.CLEAR]
    video = ("/x/P01.mp4", T0, guard.VIDEO)
    assert g.step(T0 + 1, video, "/x/P01.mp4", True, 1, 10) == []
    image = ("/x/I02.png", T0 + 2, guard.IMAGE)
    assert g.step_image(T0 + 3, image, False) == [], "a new target starts clean: the video's state is not reused"
    assert g.step_image(T0 + 3 + guard.LEAVE_GRACE, image, False) == []


def test_catalogue():
    assert [p["id"] for p in catalog.all_patterns()] == ["P01", "P02", "P03", "P04", "P05",
                                                         "S02", "S03", "S04", "S07", "S08", "S09", "S11",
                                                         "H02", "H04a", "H04b", "H04c", "H06", "H07", "H09",
                                                         "I01", "I02", "I03", "I04", "I05", "I06", "I07"]
    assert catalog.pack_of(catalog.pattern("I03"))["pack"] == "images"
    assert catalog.pack_of(catalog.pattern("P03"))["pack"] == "probe"
    assert catalog.pattern_by_file("I07_colour_p3_icc.png")["id"] == "I07"


def test_the_zip_listed_on_the_server_is_not_downloaded():
    """The published SHA256SUMS also lists Kolibration-images.zip (for photo servers): the add-on skips it."""
    s.SERVER["image_files"]["Kolibration-images.zip"] = b"PK fake zip" * 10
    s.run("?action=slideshow", handle=-1)
    assert "Kolibration-images.zip" not in s.SERVER["requests"]
    assert sorted(os.listdir(s.image_dir())) == sorted(s.IMAGE_NAMES + ["SHA256SUMS"])
    assert "Kolibration-images.zip" not in open(os.path.join(s.image_dir(), "SHA256SUMS")).read()
    assert s.LOG["builtin"], "the slideshow still starts"
