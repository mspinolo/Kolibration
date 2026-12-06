"""Phase 2 SDR set: Check 1 (maths against colour-science and the ITU documents) and a chroma self-test of Check 2."""

import colour
import numpy as np
import pytest

from kolibration_patterngen import checks, phase2 as P
from kolibration_patterngen.encode import encode
from kolibration_patterngen.frame import Frame
from kolibration_patterngen.patterns import FRAMES, Pattern
from kolibration_patterngen.signal import SDR_1080P, rgb_to_ycbcr_codes, rgb_to_ycbcr_float

K = {"bt709": colour.WEIGHTS_YCBCR["ITU-R BT.709"], "bt2020nc": colour.WEIGHTS_YCBCR["ITU-R BT.2020"]}
RGBS = [(r, g, b) for r in (0, 0.25, 0.75, 1) for g in (0, 0.5, 1) for b in (0, 0.3, 1)] + [(1.087, 0, 0), (0, 0, 1.087)]


@pytest.fixture(scope="module")
def sdr():
    return {p.pattern_id[:3]: p for p in P.sdr_set()}


@pytest.mark.parametrize("matrix", ["bt709", "bt2020nc"])
def test_ycbcr_float_matches_colour(matrix):
    for rgb in RGBS:
        ours = np.array(rgb_to_ycbcr_float(rgb, matrix))
        ref = colour.RGB_to_YCbCr(np.array(rgb), K=K[matrix], in_bits=10, in_legal=False, in_int=False,
                                  out_legal=False, out_int=False)
        assert np.abs(ours - ref).max() < 1e-12, rgb


@pytest.mark.parametrize("matrix,bits", [("bt709", 8), ("bt709", 10), ("bt2020nc", 10)])
def test_ycbcr_codes_match_colour(matrix, bits):
    for rgb in RGBS:
        ref = colour.RGB_to_YCbCr(np.array(rgb), K=K[matrix], out_bits=bits, out_legal=True,
                                  out_int=False) * (2 ** bits - 1)  # normalised codes -> codes
        ours = np.array(rgb_to_ycbcr_codes(rgb, matrix, bits))
        assert np.abs(ours - ref).max() <= 0.5 + 1e-9, rgb  # only the final rounding differs


def test_bt814_pluge_values():
    # ITU-R BT.814 (HDTV): black 16, slightly darker 12, slightly lighter 20, peak white 235 (8 bit);
    # +4 % is 99 at 10 bit in ITU-R BT.2111, i.e. 24.75 -> 25 at 8 bit.
    assert P.PLUGE == {"-2%": 12, "+2%": 20, "+4%": 25} and P.BLACK == 16 and P.WHITE == 235
    assert P.PLUGE["+4%"] == round(99 / 4)


def test_percent_codes():
    assert [P.percent_code(p) for p in (0, 50, 100)] == [16, 126, 235]
    for p in range(101):
        assert abs(P.percent_code(p) - (16 + 2.19 * p)) <= 0.5


def test_75_percent_bars():
    bars = P.sdr_colour_bars().notes["bars_75_ycbcr"]
    for name, rgb in P.BAR_COLOURS:
        ref = colour.RGB_to_YCbCr(0.75 * np.array(rgb, float), K=K["bt709"], out_bits=8, out_legal=True,
                                  out_int=False) * 255
        assert np.abs(np.array(bars[name]) - ref).max() <= 0.5, name
    assert bars["yellow"] == [168, 44, 136] and bars["grey"] == [180, 128, 128]


def test_colour_regions_decode_back_to_their_rgb(sdr):
    """Every colour code, converted back with colour-science, is the intended R'G'B' within quantisation."""
    for name, mask in P.CLIP_ROWS:
        for v, codes in zip(P.CLIP_BARS, sdr["S03"].notes["rows_ycbcr"][name]):
            rgb = colour.YCbCr_to_RGB(np.array(codes), K=K["bt709"], in_bits=8, in_legal=True, in_int=True)
            want = np.array([(v - 16) / 219 if m else 0 for m in mask])
            assert np.abs(rgb - want).max() < 1.5 / 219, (name, v)
    for name, mask in P.SAT_COLOURS:
        for s, codes in zip(P.SATURATIONS, sdr["S08"].notes["ycbcr"][name]):
            rgb = colour.YCbCr_to_RGB(np.array(codes), K=K["bt709"], in_bits=8, in_legal=True, in_int=True)
            assert np.abs(rgb - np.array(P.saturation_rgb(mask, s))).max() < 1.5 / 219, (name, s)


def test_saturation_steps_are_distinct(sdr):
    for name, row in sdr["S08"].notes["ycbcr"].items():
        assert all(a != b for a, b in zip(row, row[1:])), name


def test_chroma_codes_in_the_valid_range(sdr):
    for p in sdr.values():
        for st in p.states:
            for plane in (st.y, st.cb, st.cr):
                assert 1 <= plane.min() and plane.max() <= 254, p.pattern_id


def test_gamma_patch_codes():
    assert [P.gamma_code(g) for g in P.VIDEO_GAMMAS] == [165, 171, 176, 180, 184]
    for g in P.VIDEO_GAMMAS:
        v = P.gamma_code(g)
        assert abs(((v - 16) / 219) ** g - 0.5) < 0.5 * g / 219  # within half a code value


def test_eye_gamma_surround_alternates_black_and_white(sdr):
    st = sdr["S11"].states[0]
    top = next(r for r in st.regions if r.name == "lines-top-0")
    block = st.y[top.y0:top.y1, top.x0:top.x1]
    assert (block[0::2] == 235).all() and (block[1::2] == 16).all()


def test_grey_steps_and_ramp(sdr):
    notes = sdr["S07"].notes
    assert notes["steps_codes"] == [16, 38, 60, 82, 104, 126, 147, 169, 191, 213, 235]
    assert notes["near_black_codes"] == [16, 18, 20, 23, 25, 27, 29, 31, 34, 36, 38]
    ramp = P.ramp_values(3520)
    assert ramp[0] == 16 and ramp[-1] == 235 and (np.diff(ramp.astype(int)) >= 0).all()
    assert set(np.diff(ramp.astype(int))) == {0, 1}


def test_uniformity_schedule(sdr):
    p = sdr["S09"]
    assert len(p.schedule) == FRAMES and p.schedule.count(0) == p.schedule.count(1) == FRAMES // 2
    assert p.gop == FRAMES // 2 and [st.background for st in p.states] == [27, 126]


def test_every_state_validates(sdr):
    assert sorted(sdr) == ["S02", "S03", "S04", "S07", "S08", "S09", "S11"]
    for p in sdr.values():
        assert p.filename.startswith(p.pattern_id[:3] + "_sdr_")
        for st in p.states:
            st.validate()
            assert any(r.kind == "level" for r in st.regions)


def test_frame_rejects_invalid_chroma():
    fr = Frame(SDR_1080P, 16)
    with pytest.raises(ValueError):
        fr.colour("bad", 0, 0, 128, 128, (100, 0, 128))
    fr.colour("ok", 0, 0, 128, 128, (100, 1, 254))
    fr.cb[30, 30] = 2  # inside the measured interior (luma 32..96 -> chroma 16..48)
    with pytest.raises(ValueError, match="overdrawn"):
        fr.validate()


def test_check2_rejects_a_chroma_error(tmp_path):
    """A colour patch whose reference chroma is off by one code value must fail Check 2."""
    fr = Frame(SDR_1080P, 16)
    fr.colour("red", 256, 256, 768, 768, P.ycc((0.75, 0, 0)))
    fr.validate()
    p = Pattern("TCOL", "t", SDR_1080P, [fr], [0] * 24, gop=12)
    video = tmp_path / "t.mp4"
    encode(p, video)
    ty, tc = fr.tolerance_maps()
    ref = tmp_path / "ref.npz"
    arrays = dict(schedule=np.array(p.schedule, np.int16), y0=fr.y, cb0=fr.cb, cr0=fr.cr, ty0=ty, tc0=tc)
    np.savez_compressed(ref, **arrays)
    assert checks.check2_decode(p, video, ref, tmp_path / "w")["passed"]
    arrays["cr0"] = fr.cr.copy()
    arrays["cr0"][200, 200] += 1
    np.savez_compressed(ref, **arrays)
    r = checks.check2_decode(p, video, ref, tmp_path / "w2")
    assert not r["passed"] and r["violations"] == 24
