"""Downloading and verifying the pattern pack from the (fake) pattern server."""
import hashlib
import os

import support as s


def listdir():
    return sorted(os.listdir(s.pack_dir())) if os.path.isdir(s.pack_dir()) else []


def test_missing_pack_asks_before_downloading():
    s.YESNO["value"] = False
    s.run("?action=pattern&id=P01", handle=-1)
    assert s.LOG["yesno"] == [s.L("pack_missing")]
    assert s.SERVER["requests"] == [] and s.LOG["played"] == [] and listdir() == []


def test_accepted_download_then_plays():
    s.run("?action=play&id=P01", handle=-1)
    assert s.SERVER["requests"][0] == "SHA256SUMS"
    assert sorted(s.SERVER["requests"][1:]) == sorted(s.NAMES)
    assert listdir() == sorted(s.NAMES + ["SHA256SUMS"])
    for name in s.NAMES:
        with open(os.path.join(s.pack_dir(), name), "rb") as fh:
            assert fh.read() == s.FILES[name]
    assert (("info", s.L("download_ok", 5))) in s.LOG["notes"]
    assert s.LOG["played"] and s.LOG["builtin"] == []


def test_progress_dialog():
    s.run("?action=download", handle=-1)
    first = s.LOG["progress"][:s.LOG["progress"].index(("close",)) + 1]
    rest = s.LOG["progress"][len(first):]
    sdr = rest[:rest.index(("close",)) + 1]
    rest = rest[len(sdr):]
    hdr = rest[:rest.index(("close",)) + 1]
    second = rest[len(hdr):]
    assert [p[2] for p in hdr if p[0] == "update"][0] == s.L("download_file", 1, 7, s.HDR_NAMES[0])
    assert [p[2] for p in sdr if p[0] == "update"][0] == s.L("download_file", 1, 7, s.SDR_NAMES[0])
    ups = [p for p in first if p[0] == "update"]
    assert first[0] == ("create", s.L("downloading")) and first[-1] == ("close",)
    assert [u[1] for u in ups] == [0, 20, 40, 60, 80]
    assert ups[0][2] == s.L("download_file", 1, 5, s.NAMES[0])
    assert second[0] == ("create", s.L("downloading")) and second[-1] == ("close",), "then the test images"
    assert [p[2] for p in second if p[0] == "update"][0] == s.L("download_file", 1, 7, s.IMAGE_NAMES[0])


def test_cancel_keeps_the_folder_incomplete():
    s.PROGRESS["cancel_after"] = 2
    s.run("?action=download", handle=-1)
    assert s.errors() == [s.L("err_cancelled")]
    assert "SHA256SUMS" not in listdir(), "an incomplete folder never has SHA256SUMS"
    assert not any(n.endswith(".part") for n in listdir())


def test_corrupt_file_is_removed():
    s.SERVER["mode"]["P02_sdr_geometry_2160p.mp4"] = "corrupt"
    s.run("?action=download", handle=-1)
    assert s.errors() == [s.L("err_hash", "P02_sdr_geometry_2160p.mp4")]
    assert "P02_sdr_geometry_2160p.mp4" not in listdir() and "SHA256SUMS" not in listdir()
    assert not any(n.endswith(".part") for n in listdir())


def test_truncated_transfer_fails():
    s.SERVER["mode"]["P01_sdr_levels_2160p.mp4"] = "truncate"
    s.run("?action=download", handle=-1)
    assert len(s.errors()) == 1 and "SHA256SUMS" not in listdir()


def test_http_error():
    s.SERVER["mode"]["P04_hdr10_levels_2160p.mp4"] = "404"
    s.run("?action=download", handle=-1)
    assert s.errors()[0].startswith(s.L("err_network", "")[:10]) and "404" in s.errors()[0]


def test_unreachable_server():
    s.SETTINGS["pack_url"] = "http://127.0.0.1:9/packs/probe/"
    s.run("?action=download", handle=-1)
    assert s.errors()[0].startswith(s.L("err_network", "")[:10])


def test_timeout():
    s.SETTINGS["timeout"] = "1"
    s.SERVER["delay"] = 2.5
    s.run("?action=download", handle=-1)
    assert s.errors()[0].startswith(s.L("err_network", "")[:10])


def test_server_without_a_needed_file():
    del s.SERVER["files"]["P03_sdr_geometry_1080p.mp4"]
    s.run("?action=download", handle=-1)
    assert s.errors() == [s.L("err_not_offered", "P03_sdr_geometry_1080p.mp4")]
    assert s.SERVER["requests"] == ["SHA256SUMS"], "nothing downloaded when the list is incomplete"


def test_hostile_file_list_is_refused():
    digest = hashlib.sha256(b"x").hexdigest()
    for bad in ("%s  ../../evil.py\n" % digest, "%s  /etc/passwd\n" % digest, "nothex  P01.mp4\n", "",
                "%s  SHA256SUMS\n" % digest):
        for k in list(s.LOG):
            s.LOG[k].clear()
        s.SERVER["sums"] = bad
        s.run("?action=download", handle=-1)
        assert s.errors() == [s.L("err_list")], bad
    assert not os.path.exists(os.path.join(s.PROFILE, "packs", "evil.py"))


def test_unsupported_address():
    s.SETTINGS["pack_url"] = "file:///etc/"
    s.run("?action=download", handle=-1)
    assert s.errors()[0].startswith(s.L("err_network", "")[:10])


def test_settings_button_downloads():
    s.run("?action=download", handle=-1)
    assert listdir() == sorted(s.NAMES + ["SHA256SUMS"])


def test_download_action_in_local_mode_only_reports_the_folder():
    s.SETTINGS.update(pattern_source="1", local_folder="/somewhere")
    s.run("?action=download", handle=-1)
    assert s.SERVER["requests"] == [] and s.LOG["notes"] == [("info", s.L("pattern_folder", "/somewhere"))]


def test_written_sums_match_the_files():
    s.run("?action=download", handle=-1)
    from resources.lib import packs
    sums = packs.read_sums(s.pack_dir())
    assert sums == {n: hashlib.sha256(s.FILES[n]).hexdigest() for n in s.NAMES}


def test_cancelled_update_leaves_no_stale_sums():
    """A pack updated on the server, update cancelled halfway: the folder must not claim to be complete."""
    s.install_pack(s.pack_dir())
    s.SERVER["files"] = {n: data + b" v2" for n, data in s.FILES.items()}
    s.PROGRESS["cancel_after"] = 2
    s.run("?action=download", handle=-1)
    assert s.errors() == [s.L("err_cancelled")]
    assert "SHA256SUMS" not in listdir(), "old SHA256SUMS removed as soon as the update starts"
    from resources.lib import packs
    assert packs.status(s.pack_dir(), s.NAMES) == (0, 5)
