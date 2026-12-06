"""The checks themselves must be able to fail.

These tests deliberately damage a pattern (coarse encoding, wrong metadata, a
reference off by one code value) and assert that Check 2 or Check 3 rejects it.
They use the small 1080p geometry pattern to stay fast.
"""

import subprocess

import numpy as np
import pytest

from kolibration_patterngen import checks
from kolibration_patterngen.encode import encode, ffmpeg_command
from kolibration_patterngen.patterns import probe_sdr_geometry
from kolibration_patterngen.signal import SDR_1080P


@pytest.fixture(scope="module")
def good(tmp_path_factory):
    d = tmp_path_factory.mktemp("good")
    p = probe_sdr_geometry(SDR_1080P, "T03", "03")
    st = p.states[0]
    ty, tc = st.tolerance_maps()
    ref = d / "ref.npz"
    np.savez_compressed(ref, schedule=np.array(p.schedule, np.int16), y0=st.y, cb0=st.cb, cr0=st.cr,
                        ty0=ty, tc0=tc)
    video = d / "T03.mp4"
    encode(p, video)
    return p, video, ref, d


def test_good_pattern_passes(good):
    p, video, ref, d = good
    assert checks.check2_decode(p, video, ref, d / "w")["passed"]
    assert checks.check3_metadata(p, video, d / "w")["passed"]


def test_check2_rejects_coarse_encoding(good):
    p, _, ref, d = good
    bad = d / "coarse.mp4"
    cmd = ffmpeg_command(p, bad)
    cmd[cmd.index("-qp") + 1] = "24"
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    raw = p.states[0].raw_bytes()
    for _ in p.schedule:
        proc.stdin.write(raw)
    proc.stdin.close()
    assert proc.wait() == 0
    r = checks.check2_decode(p, bad, ref, d / "w2")
    assert not r["passed"] and r["violations"] > 0


def test_check2_rejects_reference_off_by_one(good):
    p, video, ref, d = good
    data = dict(np.load(ref))
    r0 = next(r for r in p.states[0].regions if r.kind == "level")
    x0, y0, x1, y1 = r0.interior()
    data["y0"] = data["y0"].copy()
    data["y0"][y0 + 5, x0 + 5] += 1
    bad_ref = d / "bad_ref.npz"
    np.savez_compressed(bad_ref, **data)
    r = checks.check2_decode(p, video, bad_ref, d / "w3")
    assert not r["passed"] and r["violations"] == len(p.schedule)


def test_check3_rejects_wrong_transfer(good):
    p, video, _, d = good
    bad = d / "wrong_trc.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(video), "-c", "copy",
                    "-bsf:v", "h264_metadata=transfer_characteristics=16", str(bad)], check=True)
    r = checks.check3_metadata(p, bad, d / "w4")
    assert not r["passed"] and "color_transfer" in r["mismatches"]


def test_hevc_picture_hash_detects_corruption(tmp_path):
    """A flipped bit inside an HEVC slice must break the MD5 picture-hash comparison."""
    import hashlib

    from kolibration_patterngen.patterns import Pattern
    from kolibration_patterngen.frame import Frame
    from kolibration_patterngen.signal import VideoFormat, HDR10_P3D65_1000

    fmt = VideoFormat("t-hdr", 512, 256, 10, "bt2020", "smpte2084", "bt2020nc", "hevc",
                      hdr10=HDR10_P3D65_1000)
    fr = Frame(fmt, 64)
    fr.flat("patch", 128, 64, 384, 192, 509)
    p = Pattern("THDR", "t", fmt, [fr], [0] * 24, gop=12)
    video = tmp_path / "t.mp4"
    encode(p, video)
    annexb = checks._extract_annexb(video, "hevc", tmp_path)
    good = checks._hevc_picture_md5s(annexb)
    assert len(good) == 24

    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(video), "-f", "rawvideo",
                          "-pix_fmt", "yuv420p10le", "-"], capture_output=True, check=True).stdout
    ysz, csz = 512 * 256 * 2, 256 * 128 * 2
    first = raw[: ysz + 2 * csz]
    assert [hashlib.md5(b).digest() for b in (first[:ysz], first[ysz:ysz + csz], first[ysz + csz:])] == good[0]

    data = bytearray(annexb.read_bytes())
    # first IDR slice: IDR_W_RADL (0x26) or IDR_N_LP (0x28)
    idr = min(i for i in (data.find(b"\x00\x00\x01\x26"), data.find(b"\x00\x00\x01\x28")) if i >= 0)
    assert idr > 0
    data[idr + 40] ^= 0x10
    bad = tmp_path / "bad.hevc"
    bad.write_bytes(bytes(data))
    out = subprocess.run(["ffmpeg", "-v", "quiet", "-i", str(bad), "-f", "rawvideo",
                          "-pix_fmt", "yuv420p10le", "-"], capture_output=True).stdout
    frame = out[: ysz + 2 * csz]
    got = [hashlib.md5(b).digest() for b in (frame[:ysz], frame[ysz:ysz + csz], frame[ysz + csz:])]
    assert got != good[0]
