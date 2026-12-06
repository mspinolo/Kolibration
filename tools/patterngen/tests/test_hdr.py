"""HDR10 set: Check 1 (maths against colour-science and the ITU documents)."""

import colour
import numpy as np
import pytest

from kolibration_patterngen import hdr as H
from kolibration_patterngen.patterns import FRAMES
from kolibration_patterngen.signal import pq_code_to_nits

K2020 = colour.WEIGHTS_YCBCR["ITU-R BT.2020"]


@pytest.fixture(scope="module")
def hdr():
    return {p.pattern_id: p for p in H.hdr_set()}


def ref_pq_ycc(nits):
    e = colour.models.eotf_inverse_ST2084(np.array(nits, float))
    return colour.RGB_to_YCbCr(e, K=K2020, out_bits=10, out_legal=True, out_int=False) * 1023


def test_pq_ycc_matches_colour_science():
    for nits in [(0, 0, 0), (100, 100, 100), (203, 203, 203), (1000, 0, 0), (0, 1000, 0), (0, 0, 10000),
                 (32.9, 91.95, 8.8), (10000, 10000, 10000), (0.05, 0.05, 0.05)]:
        assert np.abs(np.array(H.pq_ycc(nits)) - ref_pq_ycc(nits)).max() <= 0.5 + 1e-6, nits


def test_bt709_to_bt2020_matrix_matches_itu_bt2087():
    # ITU-R BT.2087 Table / equation for linear BT.709 -> BT.2020 RGB (4 decimals)
    bt2087 = np.array([[0.6274, 0.3293, 0.0433], [0.0691, 0.9195, 0.0114], [0.0164, 0.0880, 0.8956]])
    assert np.abs(H.to_bt2020(H.SRGB_PRIMARIES) - bt2087).max() < 1e-4


def test_p3_to_bt2020_matrix_matches_colour():
    ref = colour.matrix_RGB_to_RGB(colour.RGB_COLOURSPACES["Display P3"], colour.RGB_COLOURSPACES["ITU-R BT.2020"])
    assert np.abs(H.to_bt2020(H.P3_PRIMARIES) - ref).max() < 1e-4
    assert np.allclose(H.to_bt2020(H.BT2020_PRIMARIES), np.eye(3))
    for m in (H.to_bt2020(H.SRGB_PRIMARIES), H.to_bt2020(H.P3_PRIMARIES)):
        assert np.allclose(m.sum(axis=1), 1.0, atol=1e-9), "same white point: white stays white"
    assert (H.to_bt2020(H.SRGB_PRIMARIES) >= 0).all(), "BT.709 lies inside BT.2020"
    # P3 red (0.680, 0.320) lies just outside the BT.2020 red-green edge: its blue component is -0.12 %
    p3 = H.to_bt2020(H.P3_PRIMARIES)
    assert [tuple(i) for i in np.argwhere(p3 < 0)] == [(2, 0)] and -0.0013 < p3[2, 0] < -0.0011
    assert H.gamut_nits((1, 0, 0), H.P3_PRIMARIES)[2] == 0.0, "clipped to zero, 0.12 cd/m² at 100 cd/m²"


def test_itu_levels():
    assert H.BLACK == 64 and H.WHITE == 940
    assert H.PLUGE == {"-2%": 48, "+2%": 80, "+4%": 99}  # ITU-R BT.2111, PQ narrow range, 10 bit
    assert H.REFERENCE_WHITE == 203.0  # ITU-R BT.2408
    assert abs(pq_code_to_nits(H.hdr_pluge().notes["reference_white_code"]) - 203) < 1.5


def test_metadata_variants(hdr):
    mds = {p.fmt.hdr10.max_cll: p.fmt.hdr10 for p in hdr.values() if "highlights" in p.pattern_id}
    assert sorted(mds) == [1000, 4000, 10000]
    for peak, md in mds.items():
        assert md.max_luminance == peak * 10_000 and md.max_fall == 400 and md.min_luminance == 1
        assert md.red == (34000, 16000) and md.white_point == (15635, 16450), "P3-D65 mastering display"
    assert len({md.x265_master_display() for md in mds.values()}) == 3
    frames = [p.states[0] for p in hdr.values() if "highlights" in p.pattern_id]
    assert all((f.y[256:] == frames[0].y[256:]).all() for f in frames), "same patches, only metadata and header"
    assert len({p.fmt.key for p in hdr.values() if "highlights" in p.pattern_id}) == 3


def test_highlight_codes_increase(hdr):
    for row in hdr["H04_hdr10_highlights_md1000_2160p"].notes["rows_codes"]:
        assert all(a < b for a, b in zip(row, row[1:]))
    assert hdr["H04_hdr10_highlights_md1000_2160p"].notes["rows_codes"][1][-1] == 940


def test_grey_steps_and_ramp(hdr):
    p = hdr["H06_hdr10_grey_steps_2160p"]
    for row in p.notes["rows_codes"]:
        assert all(a < b for a, b in zip(row, row[1:]))
    ramp = H.pq_ramp_values(3520, 723)
    assert ramp[0] == 64 and ramp[-1] == 723 and set(np.diff(ramp.astype(int))) <= {0, 1}
    assert p.notes["ramp_codes"] == [64, 723]


def test_gamut_patches(hdr):
    colours = hdr["H07_hdr10_gamut_2160p"].notes["colours"]
    for name, mask in H.GAMUT_COLOURS:
        assert colours[name]["BT.2020"]["bt2020_nits"] == [100.0 * m for m in mask]
        y = [colours[name][g]["ycbcr"] for g, _ in H.GAMUTS]
        assert len({tuple(v) for v in y}) == 3, name
    green = colours["green"]
    # saturation grows BT.709 -> P3 -> BT.2020: the red and blue components of green shrink
    assert green["BT.709"]["bt2020_nits"][0] > green["P3-D65"]["bt2020_nits"][0] > green["BT.2020"]["bt2020_nits"][0]


def test_channel_clipping(hdr):
    rows = hdr["H09_hdr10_channel_clipping_2160p"].notes["ycbcr"]
    for name, row in rows.items():
        assert len({tuple(v) for v in row}) == len(row), name
    assert rows["red"][-1] == list(H.channel_ycc((1, 0, 0), 10000))


def test_every_state_validates(hdr):
    assert len(hdr) == 7
    for p in hdr.values():
        assert p.fmt.is_hdr and p.fmt.codec == "hevc" and p.schedule == [0] * FRAMES
        for st in p.states:
            st.validate()
            for plane in (st.y, st.cb, st.cr):
                assert 4 <= plane.min() and plane.max() <= 1019


def test_only_the_pq_ramp_has_a_tolerance(hdr):
    for p in hdr.values():
        for st in p.states:
            for r in st.regions:
                assert r.tolerance == (H.RAMP_TOLERANCE if r.name == "ramp" else 0), (p.pattern_id, r.name)
    assert H.RAMP_TOLERANCE == 1


def test_text_must_fit_in_the_frame():
    from kolibration_patterngen.frame import Frame
    fr = Frame(H.HDR10_2160P, H.BLACK)
    fr.text("fits", 3600, 2000, 48, H.LABEL)
    with pytest.raises(ValueError, match="does not fit"):
        fr.text("this line is far too long " * 10, 64, 64, 48, H.LABEL)
    with pytest.raises(ValueError, match="does not fit"):
        fr.text("bottom", 64, 2150, 48, H.LABEL)
