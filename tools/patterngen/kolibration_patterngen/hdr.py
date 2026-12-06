"""HDR10 calibration patterns (plan §4.2): 3840x2160, 23.976 fps, BT.2020, PQ, narrow range, 10 bit.

Sources: SMPTE ST 2084 / ITU-R BT.2100 (PQ), ITU-R BT.2111 (PQ narrow-range PLUGE levels: -2 % = 48,
+2 % = 80, +4 % = 99 at 10 bit), ITU-R BT.2408 (HDR reference white 203 cd/m²), ITU-R BT.2020 and SMPTE
EG 432-1 / Display P3 primaries for the gamut patches. Colours are defined as linear light per channel in
cd/m², converted to BT.2020 primaries when needed, PQ-encoded per channel, then converted to Y'CbCr with the
BT.2020 non-constant-luminance matrix.
"""

from __future__ import annotations

from dataclasses import replace

import numpy as np

from .frame import Frame
from .images import P3_PRIMARIES, SRGB_PRIMARIES, rgb_to_xyz_matrix
from .patterns import FRAMES, Pattern
from .signal import (HDR10_2160P, HDR10Metadata, _round_half_up, pq_code_to_nits, pq_inverse_eotf,
                     pq_nits_to_code, rgb_to_ycbcr_codes)

BLACK, WHITE = HDR10_2160P.black, HDR10_2160P.white  # 64, 940
LABEL = pq_nits_to_code(50)
REFERENCE_WHITE = 203.0  # cd/m², ITU-R BT.2408
BT2020_PRIMARIES = ((0.708, 0.292), (0.170, 0.797), (0.131, 0.046))


def metadata(peak: int) -> HDR10Metadata:
    """P3-D65 mastering display with this peak (cd/m²), MaxCLL = peak, MaxFALL 400."""
    base = HDR10_2160P.hdr10
    assert base is not None
    return replace(base, max_luminance=peak * 10_000, max_cll=peak, max_fall=400)


def fmt_with(peak: int):
    return replace(HDR10_2160P, key=f"hdr10-2160p-md{peak}", hdr10=metadata(peak))


def pq_rgb(nits: tuple[float, float, float]) -> tuple[float, float, float]:
    """Linear light per channel in cd/m² -> PQ R'G'B' (E' in [0, 1])."""
    return tuple(pq_inverse_eotf(n) for n in nits)  # type: ignore[return-value]


def pq_ycc(nits: tuple[float, float, float]) -> tuple[int, int, int]:
    return rgb_to_ycbcr_codes(pq_rgb(nits), "bt2020nc", 10)


def to_bt2020(primaries) -> np.ndarray:
    """Linear RGB in `primaries` (D65) -> linear RGB in BT.2020 primaries."""
    return np.linalg.inv(rgb_to_xyz_matrix(BT2020_PRIMARIES)) @ rgb_to_xyz_matrix(primaries)


def _nits_label(n: float) -> str:
    return f"{n:g}"


def _header(fr: Frame, number: str, name: str, line: str, md: HDR10Metadata) -> None:
    fr.text(f"KOLIBRATION {number}  |  {name}  |  3840x2160  23.976 fps  BT.2020  PQ  limited range 10 bit",
            64, 56, 48, LABEL)
    fr.text(line, 64, 120, 36, LABEL)
    fr.text(f"HDR10 metadata: mastering display P3-D65, peak {md.max_luminance // 10_000} cd/m²; "
            f"MaxCLL {md.max_cll}, MaxFALL {md.max_fall}", 64, 172, 36, LABEL)


def _static(pattern_id: str, title: str, fmt, fr: Frame, notes: dict) -> Pattern:
    fr.validate()
    return Pattern(pattern_id, title, fmt, [fr], [0] * FRAMES, notes)


# --- H02 HDR PLUGE ---------------------------------------------------------------------------------------------

PLUGE = {"-2%": 48, "+2%": 80, "+4%": 99}
PLUGE_STEPS = [64, 66, 68, 70, 72, 74, 76, 78, 80, 84, 88, 99]


def hdr_pluge() -> Pattern:
    fmt = fmt_with(1000)
    fr = Frame(fmt, BLACK)
    _header(fr, "H02", "HDR PLUGE (ITU-R BT.2111 levels)",
            "Bars: -2% (48), +2% (80), +4% (99) on black (64). Centre: reference white 203 cd/m². "
            "Bottom: 10-bit codes with cd/m².", fmt.hdr10)
    for i, (name, x) in enumerate([("-2%", 384), ("+2%", 768), ("+4%", 1152), ("+4%", 2432), ("+2%", 2816),
                                   ("-2%", 3200)]):
        fr.flat(f"pluge-{i}", x, 448, x + 256, 1472, PLUGE[name])
        fr.text(name, x + 128, 384, 48, LABEL, anchor="mm")
    white = pq_nits_to_code(REFERENCE_WHITE)
    fr.flat("reference-white", 1664, 704, 2176, 1216, white)
    fr.flat("background", 1664, 1344, 2176, 1504, BLACK)
    for i, v in enumerate(PLUGE_STEPS):
        x = 192 + i * 288
        fr.flat(f"step-{i}", x, 1664, x + 256, 1984, v)
        fr.text(str(v), x + 128, 1568, 36, LABEL, anchor="mm")
        fr.text(f"{pq_code_to_nits(v):.4f}", x + 128, 1616, 28, LABEL, anchor="mm")
    return _static("H02_hdr10_pluge_2160p", "HDR PLUGE", fmt, fr,
                   {"pluge_codes": PLUGE, "steps": PLUGE_STEPS,
                    "steps_nits": [round(pq_code_to_nits(v), 6) for v in PLUGE_STEPS],
                    "reference_white_code": white})


# --- H04 highlights with three metadata variants ------------------------------------------------------------------

HIGHLIGHT_ROWS = [[100, 200, 300, 400, 500, 600, 700, 800, 900, 1000],
                  [1100, 1200, 1300, 1400, 1500, 2000, 3000, 4000, 6000, 10000]]
METADATA_PEAKS = [1000, 4000, 10000]


def hdr_highlights(peak: int) -> Pattern:
    fmt = fmt_with(peak)
    fr = Frame(fmt, BLACK)
    _header(fr, "H04", "HIGHLIGHTS / TONE MAPPING",
            f"Grey patches in cd/m² on black. This file says the content peaks at {peak} cd/m²: compare with "
            "the other metadata versions.", fmt.hdr10)
    codes = []
    for r, row in enumerate(HIGHLIGHT_ROWS):
        y0 = 448 + r * 768
        codes.append([pq_nits_to_code(n) for n in row])
        for i, (n, v) in enumerate(zip(row, codes[-1])):
            x = 192 + i * 352
            fr.flat(f"r{r}-{n}", x, y0, x + 288, y0 + 448, v)
            fr.text(_nits_label(n), x + 144, y0 - 64, 40, LABEL, anchor="mm")
    return _static(f"H04_hdr10_highlights_md{peak}_2160p", f"HDR highlights, metadata {peak}", fmt, fr,
                   {"rows_nits": HIGHLIGHT_ROWS, "rows_codes": codes, "metadata_peak": peak,
                    "max_cll": peak, "max_fall": 400})


# --- H06 PQ grey steps and ramp --------------------------------------------------------------------------------------

STEP_ROWS = [[0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10, 25, 50, 100],
             [100, 150, 203, 300, 400, 500, 600, 700, 800, 900, 1000]]
RAMP = (160, 1824, 3680, 2016)
RAMP_TOP_NITS = 1000
RAMP_TOLERANCE = 1  # code values, ramp region only


def pq_ramp_values(width: int, top: int) -> np.ndarray:
    """Codes from 64 to `top`, evenly spaced in code value across `width` columns."""
    return np.array([_round_half_up(BLACK + (top - BLACK) * i / (width - 1)) for i in range(width)], np.uint16)


def hdr_grey_steps() -> Pattern:
    fmt = fmt_with(1000)
    fr = Frame(fmt, BLACK)
    _header(fr, "H06", "PQ GREY STEPS AND RAMP",
            "Rows: steps in cd/m². Bottom: continuous ramp from black to 1000 cd/m² (codes 64-723).", fmt.hdr10)
    codes = []
    for r, row in enumerate(STEP_ROWS):
        y0 = 384 + r * 704
        codes.append([pq_nits_to_code(n) for n in row])
        for i, (n, v) in enumerate(zip(row, codes[-1])):
            x = 160 + i * 320
            fr.flat(f"row{r}-{i}", x, y0, x + 320, y0 + 512, v)
            fr.text(_nits_label(n), x + 160, y0 - 64, 40, LABEL, anchor="mm")
    x0, y0, x1, y1 = RAMP
    top = pq_nits_to_code(RAMP_TOP_NITS)
    # x265 at QP 0 is near-lossless: on this 10-bit ramp (about 5 pixels per code) it leaves ±1 errors
    # (Check 2, 2026-12-06), invisible and unable to hide banding. Every flat patch stays at zero tolerance.
    fr.detail("ramp", x0, y0, np.tile(pq_ramp_values(x1 - x0, top), (y1 - y0, 1)), RAMP_TOLERANCE)
    return _static("H06_hdr10_grey_steps_2160p", "HDR grey steps and ramp", fmt, fr,
                   {"rows_nits": STEP_ROWS, "rows_codes": codes, "ramp_codes": [BLACK, top]})


# --- H07 gamut: BT.709, P3 and BT.2020 colours in the BT.2020 container -----------------------------------------

GAMUT_COLOURS = [("red", (1, 0, 0)), ("green", (0, 1, 0)), ("blue", (0, 0, 1)),
                 ("cyan", (0, 1, 1)), ("magenta", (1, 0, 1)), ("yellow", (1, 1, 0))]
GAMUTS = [("BT.709", SRGB_PRIMARIES), ("P3-D65", P3_PRIMARIES), ("BT.2020", BT2020_PRIMARIES)]
GAMUT_NITS = 100.0  # linear light of each "on" channel


def gamut_nits(mask: tuple[int, int, int], primaries) -> tuple[float, float, float]:
    """Linear BT.2020 cd/m² of a colour defined in `primaries`. P3 red lies just outside BT.2020 (blue
    component -0.12 % of red): that one negative component is clipped to zero."""
    lin = to_bt2020(primaries) @ (np.array(mask, float) * GAMUT_NITS)
    return tuple(float(max(v, 0.0)) for v in lin)  # type: ignore[return-value]


def hdr_gamut() -> Pattern:
    fmt = fmt_with(1000)
    fr = Frame(fmt, BLACK)
    _header(fr, "H07", "GAMUT IN THE BT.2020 CONTAINER",
            "Each row: the same colour with BT.709, P3 and BT.2020 primaries (100 cd/m² per channel). "
            "Where two columns look the same, the TV has reached its gamut.", fmt.hdr10)
    table = {}
    for c, (gname, _) in enumerate(GAMUTS):
        fr.text(gname, 448 + c * 1152 + 384, 280, 48, LABEL, anchor="mm")
    for r, (name, mask) in enumerate(GAMUT_COLOURS):
        y0 = 352 + r * 288
        table[name] = {}
        for c, (gname, prim) in enumerate(GAMUTS):
            nits = gamut_nits(mask, prim)
            v = pq_ycc(nits)
            table[name][gname] = {"bt2020_nits": [round(n, 4) for n in nits], "ycbcr": list(v)}
            x = 448 + c * 1152
            fr.colour(f"{name}-{gname}", x, y0, x + 768, y0 + 224, v)
    return _static("H07_hdr10_gamut_2160p", "HDR gamut", fmt, fr, {"nits_per_channel": GAMUT_NITS, "colours": table})


# --- H09 per-channel clipping -------------------------------------------------------------------------------------

CHANNEL_NITS = [500, 700, 800, 900, 1000, 1200, 1500, 2000, 4000, 10000]
CHANNEL_ROWS = [("grey", (1, 1, 1)), ("red", (1, 0, 0)), ("green", (0, 1, 0)), ("blue", (0, 0, 1))]


def channel_ycc(mask: tuple[int, int, int], nits: float) -> tuple[int, int, int]:
    return pq_ycc(tuple(nits if m else 0.0 for m in mask))  # type: ignore[arg-type]


def hdr_channel_clipping() -> Pattern:
    fmt = fmt_with(1000)
    fr = Frame(fmt, BLACK)
    _header(fr, "H09", "HIGHLIGHT CLIPPING PER COLOUR",
            "Each row: one channel (or all three) at the cd/m² shown, the others at zero. Steps merge where "
            "the TV clips or tone-maps.", fmt.hdr10)
    rows = {}
    for i, n in enumerate(CHANNEL_NITS):
        fr.text(_nits_label(n), 192 + i * 352 + 144, 352, 40, LABEL, anchor="mm")
    for r, (name, mask) in enumerate(CHANNEL_ROWS):
        y0 = 448 + r * 416
        rows[name] = []
        for i, n in enumerate(CHANNEL_NITS):
            v = channel_ycc(mask, n)
            rows[name].append(list(v))
            x = 192 + i * 352
            fr.colour(f"{name}-{n}", x, y0, x + 288, y0 + 320, v)
    return _static("H09_hdr10_channel_clipping_2160p", "HDR clipping per colour", fmt, fr,
                   {"nits": CHANNEL_NITS, "ycbcr": rows})


def hdr_set() -> list[Pattern]:
    return ([hdr_pluge()] + [hdr_highlights(p) for p in METADATA_PEAKS]
            + [hdr_grey_steps(), hdr_gamut(), hdr_channel_clipping()])
