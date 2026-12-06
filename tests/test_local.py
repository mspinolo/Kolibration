"""Patterns from a local or network folder chosen in the settings."""
import os
import tempfile

import support as s


def local(**kw):
    folder = tempfile.mkdtemp(prefix="kolibration-local-")
    s.install_pack(folder, **kw)
    s.SETTINGS.update(pattern_source="1", local_folder=folder)
    return folder


def test_plays_from_the_local_folder():
    folder = local()
    s.run("?action=play&id=P02", handle=-1)
    assert s.LOG["playlist"][1][1] == os.path.join(folder, "P02_sdr_geometry_2160p.mp4")
    assert s.SERVER["requests"] == [] and s.LOG["yesno"] == []


def test_no_folder_chosen():
    s.SETTINGS.update(pattern_source="1", local_folder="")
    s.run("?action=play&id=P01", handle=-1)
    assert s.errors() == [s.L("err_no_folder")] and s.LOG["played"] == []


def test_folder_without_sums_is_not_trusted():
    local(with_sums=False)
    s.run("?action=play&id=P01", handle=-1)
    assert s.errors() == [s.L("err_local_unverified")] and s.LOG["played"] == []


def test_missing_file():
    files = dict(s.FILES)
    del files["P04_hdr10_levels_2160p.mp4"]
    folder = local(files=files)
    with open(os.path.join(folder, "SHA256SUMS"), "w") as fh:
        fh.write(s.sums_text(s.FILES))
    s.run("?action=play&id=P04", handle=-1)
    assert s.errors() == [s.L("err_local_missing", "P04_hdr10_levels_2160p.mp4")]


def test_modified_file_is_refused():
    local(corrupt=("P01_sdr_levels_2160p.mp4",))
    s.run("?action=play&id=P01", handle=-1)
    assert s.errors() == [s.L("err_local_hash", "P01_sdr_levels_2160p.mp4")]
    assert s.LOG["played"] == [] and s.LOG["yesno"] == [], "local mode never downloads"


def test_broken_sums_file():
    folder = local()
    with open(os.path.join(folder, "SHA256SUMS"), "w") as fh:
        fh.write("garbage\n")
    s.run("?action=play&id=P01", handle=-1)
    assert s.errors() == [s.L("err_list")]
