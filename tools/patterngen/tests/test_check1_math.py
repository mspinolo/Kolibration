"""Check 1 — maths and specs.

The generator's own signal maths (kolibration_patterngen.signal) is compared with
the independent `colour-science` implementation and with well-known published
anchor values. The pattern specs are then checked for internal consistency.
"""

from fractions import Fraction

import colour
import numpy as np
import pytest

from kolibration_patterngen import signal
from kolibration_patterngen.patterns import (
    FLASH_HALF_PERIOD,
    FRAMES,
    probe_hdr10_levels,
    probe_sdr_levels,
    probe_set,
)

NITS_GRID = sorted(set(np.geomspace(1e-4, 10000, 400).tolist() + [0.0, 0.005, 0.1, 1, 50, 100, 203,
                                                                   400, 600, 800, 1000, 1500, 2000,
                                                                   4000, 10000]))


# -- transfer function vs colour-science ------------------------------------


@pytest.mark.parametrize("nits", NITS_GRID)
def test_pq_inverse_eotf_matches_colour(nits):
    ours = signal.pq_inverse_eotf(nits)
    theirs = float(colour.models.eotf_inverse_ST2084(nits))
    assert ours == pytest.approx(theirs, abs=1e-12)


@pytest.mark.parametrize("code", range(64, 941))
def test_pq_eotf_matches_colour(code):
    e = signal.dequantise_luma_narrow(code, 10)
    ours = signal.pq_eotf(e)
    theirs = float(colour.models.eotf_ST2084(e))
    assert ours == pytest.approx(theirs, rel=1e-10, abs=1e-12)


@pytest.mark.parametrize("nits", NITS_GRID)
def test_pq_quantisation_matches_colour(nits):
    e = float(colour.models.eotf_inverse_ST2084(nits))
    theirs = int(colour.models.full_to_legal(e, 10, out_int=True))
    assert signal.pq_nits_to_code(nits, 10) == theirs


@pytest.mark.parametrize("nits", NITS_GRID)
def test_pq_round_trip_within_half_step(nits):
    code = signal.pq_nits_to_code(nits, 10)
    e_back = signal.dequantise_luma_narrow(code, 10)
    assert abs(e_back - signal.pq_inverse_eotf(nits)) <= 0.5 / 876 + 1e-12


# -- published anchors ---------------------------------------------------------


@pytest.mark.parametrize("nits,code", [(0, 64), (100, 509), (1000, 723), (10000, 940)])
def test_pq_published_anchor_codes(nits, code):
    # Widely published HDR10 narrow-range 10-bit values (e.g. ITU-R BT.2100 limits,
    # and the common 100 / 1000 cd/m² reference levels).
    assert signal.pq_nits_to_code(nits, 10) == code


def test_bt709_bt2100_code_ranges():
    assert (signal.luma_black(8), signal.luma_white(8), signal.chroma_neutral(8)) == (16, 235, 128)
    assert (signal.luma_black(10), signal.luma_white(10), signal.chroma_neutral(10)) == (64, 940, 512)
    assert (signal.luma_min_valid(8), signal.luma_max_valid(8)) == (1, 254)
    assert (signal.luma_min_valid(10), signal.luma_max_valid(10)) == (4, 1019)


def test_frame_rate_is_23_976():
    for p in probe_set():
        assert p.fmt.fps == Fraction(24000, 1001)


# -- pattern spec consistency ------------------------------------------------


def test_every_state_validates_and_regions_hold_declared_values():
    for p in probe_set():
        assert len(p.schedule) == FRAMES
        assert set(p.schedule) == set(range(len(p.states)))
        for st in p.states:
            st.validate()
            for r in st.regions:
                if r.kind == "level":
                    x0, y0, x1, y1 = r.interior()
                    assert (st.y[y0:y1, x0:x1] == r.luma).all()
                assert (st.cb == p.fmt.neutral).all() and (st.cr == p.fmt.neutral).all()


def test_flash_schedule_and_keyframes():
    for p in (probe_sdr_levels(), probe_hdr10_levels()):
        expected = [(i // FLASH_HALF_PERIOD) % 2 for i in range(FRAMES)]
        assert p.schedule == expected
        # Every state change must fall on a keyframe.
        changes = [i for i in range(1, FRAMES) if p.schedule[i] != p.schedule[i - 1]]
        assert all(i % p.gop == 0 for i in changes)


def test_sdr_levels_values():
    p = probe_sdr_levels()
    on = {r.name: r.luma for r in p.states[0].regions}
    off = {r.name: r.luma for r in p.states[1].regions}
    assert [on[f"top-{i}"] for i in range(10)] == p.notes["top_codes"]
    assert [on[f"bottom-{i}"] for i in range(10)] == p.notes["bottom_codes"]
    assert all(off[f"top-{i}"] == 16 for i in range(10))
    assert all(off[f"bottom-{i}"] == 235 for i in range(10))
    assert on["top-background"] == 16 and on["bottom-background"] == 235
    # Below-black and above-white bars really are outside the nominal range.
    assert sum(v < 16 for v in p.notes["top_codes"]) == 5
    assert sum(v > 235 for v in p.notes["bottom_codes"]) == 5


def test_hdr10_levels_values_recomputed_with_colour():
    p = probe_hdr10_levels()
    on = {r.name: r.luma for r in p.states[0].regions}
    for i, nits in enumerate(p.notes["bottom_nominal_nits"]):
        e = float(colour.models.eotf_inverse_ST2084(nits))
        assert on[f"bottom-{i}"] == int(colour.models.full_to_legal(e, 10, out_int=True))
    assert [on[f"top-{i}"] for i in range(10)] == p.notes["top_codes"]
    assert sum(v < 64 for v in p.notes["top_codes"]) == 4
    md = p.fmt.hdr10
    assert md.x265_master_display() == "G(13250,34500)B(7500,3000)R(34000,16000)WP(15635,16450)L(10000000,1)"
    # P3-D65 chromaticities in 0.00002 units.
    assert (md.red, md.green, md.blue, md.white_point) == (
        (round(0.680 / 0.00002), round(0.320 / 0.00002)),
        (round(0.265 / 0.00002), round(0.690 / 0.00002)),
        (round(0.150 / 0.00002), round(0.060 / 0.00002)),
        (round(0.3127 / 0.00002), round(0.3290 / 0.00002)),
    )


def test_cadence_pattern():
    from kolibration_patterngen.patterns import CADENCE_BAR_STEP, CADENCE_BOXES, CADENCE_STEPS, probe_cadence
    p = probe_cadence()
    assert p.fmt.fps == Fraction(24000, 1001) and (p.fmt.width, p.fmt.height) == (1920, 1080)
    assert p.schedule == [i % CADENCE_STEPS for i in range(FRAMES)]
    assert CADENCE_STEPS % CADENCE_BOXES == 0, "every box is lit equally often"
    for k, st in enumerate(p.states):
        regions = {r.name: r for r in st.regions}
        assert regions["bar"].x0 == k * CADENCE_BAR_STEP and regions["bar"].luma == 235
        assert regions["box-lit"].x0 == (k % CADENCE_BOXES) * 160 and regions["box-lit"].luma == 235
        # exactly one box at white, the others at the grey label level
        row = st.y[800, :]
        assert sum(1 for b in range(CADENCE_BOXES) if row[b * 160 + 64] == 235) == 1
    # consecutive frames really differ (the motion is in the file, one step per frame)
    assert all(p.states[i].regions[0].x0 != p.states[i + 1].regions[0].x0 for i in range(CADENCE_STEPS - 1))
