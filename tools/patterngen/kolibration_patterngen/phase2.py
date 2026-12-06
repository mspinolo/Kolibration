"""Phase 2 SDR calibration patterns (plan §4.1): 3840x2160, 23.976 fps, BT.709, narrow range, 8 bit.

Values come from ITU-R BT.709 (Y'CbCr from R'G'B'), ITU-R BT.814 (PLUGE: 12 / 16 / 20 at 8 bit, i.e.
-2 % / 0 % / +2 %; +4 % = 99 at 10 bit in ITU-R BT.2111, 25 at 8 bit) and the definitions in each
builder. Every measured region holds exact code values; Check 2 compares them with zero tolerance.
"""

from __future__ import annotations

import numpy as np

from .frame import Frame
from .patterns import FRAMES, Pattern, _grating
from .signal import SDR_2160P, _round_half_up, rgb_to_ycbcr_codes

FMT = SDR_2160P
BLACK, WHITE = FMT.black, FMT.white
LABEL = 126  # label luma on black


def percent_code(p: float) -> int:
    """Narrow-range 8-bit luma for p percent of white: Round(16 + 219 p / 100)."""
    return _round_half_up(16 + 219 * p / 100)


def ycc(rgb: tuple[float, float, float]) -> tuple[int, int, int]:
    return rgb_to_ycbcr_codes(rgb, "bt709", 8)


def ycc_from_codes(r: int, g: int, b: int) -> tuple[int, int, int]:
    """R'G'B' given as 8-bit narrow-range code values (16 = black, 235 = white)."""
    return ycc(tuple((c - 16) / 219 for c in (r, g, b)))  # type: ignore[arg-type]


def _header(fr: Frame, number: str, name: str, line: str) -> None:
    fr.text(f"KOLIBRATION {number}  |  {name}  |  3840x2160  23.976 fps  BT.709  limited range 8 bit",
            64, 64, 56, LABEL)
    fr.text(line, 64, 140, 40, LABEL)


def _static(pattern_id: str, title: str, fr: Frame, notes: dict) -> Pattern:
    fr.validate()
    return Pattern(pattern_id, title, FMT, [fr], [0] * FRAMES, notes)


# --- S02 PLUGE ------------------------------------------------------------------------------------------------------------

PLUGE = {"-2%": 12, "+2%": 20, "+4%": 25}
PLUGE_STEPS = [12, 14, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25]


def sdr_pluge() -> Pattern:
    fr = Frame(FMT, BLACK)
    _header(fr, "S02", "PLUGE (ITU-R BT.814)",
            "Bars: -2% (12), +2% (20), +4% (25) on black (16). Centre: white (235). Bottom: steps 12-25.")
    bars = [("-2%", 384), ("+2%", 768), ("+4%", 1152), ("+4%", 2432), ("+2%", 2816), ("-2%", 3200)]
    for i, (name, x) in enumerate(bars):
        fr.flat(f"pluge-{i}", x, 448, x + 256, 1472, PLUGE[name])
        fr.text(name, x + 128, 384, 48, LABEL, anchor="mm")
    fr.flat("white", 1664, 704, 2176, 1216, WHITE)
    for i, v in enumerate(PLUGE_STEPS):
        x = 192 + i * 288
        fr.flat(f"step-{i}", x, 1664, x + 256, 1984, v)
        fr.text(str(v), x + 128, 1600, 40, LABEL, anchor="mm")
    fr.flat("background", 1664, 1344, 2176, 1504, BLACK)
    return _static("S02_sdr_pluge_2160p", "SDR PLUGE", fr,
                   {"pluge_codes": PLUGE, "steps": PLUGE_STEPS, "white": WHITE, "background": BLACK})


# --- S03 white clipping, also per channel ------------------------------------------------------------------------

CLIP_BARS = [216, 220, 224, 228, 230, 231, 232, 233, 234, 240, 245, 254]
CLIP_ROWS = [("grey", (1, 1, 1)), ("red", (1, 0, 0)), ("green", (0, 1, 0)), ("blue", (0, 0, 1))]


def clip_colour(mask: tuple[int, int, int], code: int) -> tuple[int, int, int]:
    """The channels in `mask` at `code`, the others at black (16)."""
    return ycc_from_codes(*(code if m else 16 for m in mask))


def sdr_white_clipping() -> Pattern:
    fr = Frame(FMT, BLACK)
    _header(fr, "S03", "WHITE CLIPPING",
            "Each row: bars on a background of 235 in that channel. Numbers = 8-bit code of the channel.")
    rows = {}
    for r, (name, mask) in enumerate(CLIP_ROWS):
        y0 = 288 + r * 448
        fr.colour(f"{name}-band", 0, y0 + 96, 3840, y0 + 416, clip_colour(mask, 235), measure=False)
        rows[name] = [list(clip_colour(mask, v)) for v in CLIP_BARS]
        for i, v in enumerate(CLIP_BARS):
            x = 32 + i * 320
            fr.colour(f"{name}-{v}", x, y0 + 160, x + 256, y0 + 352, clip_colour(mask, v))
            fr.text(str(v), x + 128, y0 + 48, 40, LABEL, anchor="mm")
    return _static("S03_sdr_white_clipping_2160p", "SDR white clipping", fr,
                   {"bars": CLIP_BARS, "background": 235, "rows_ycbcr": rows})


# --- S04 colour bars and blue-only check -----------------------------------------------------------------------------

BAR_COLOURS = [("grey", (1, 1, 1)), ("yellow", (1, 1, 0)), ("cyan", (0, 1, 1)), ("green", (0, 1, 0)),
               ("magenta", (1, 0, 1)), ("red", (1, 0, 0)), ("blue", (0, 0, 1))]
REVERSE = ["blue", None, "magenta", None, "cyan", None, "grey"]  # None = black


def _bar_x(i: int) -> tuple[int, int]:
    return i * 544, (i + 1) * 544 if i < 6 else 3840


def sdr_colour_bars() -> Pattern:
    fr = Frame(FMT, BLACK)
    _header(fr, "S04", "75% COLOUR BARS",
            "With the TV's blue-only mode, each top bar matches the short bar below it when colour and tint are right.")
    values = {name: ycc(tuple(0.75 * c for c in rgb)) for name, rgb in BAR_COLOURS}
    for i, (name, _) in enumerate(BAR_COLOURS):
        x0, x1 = _bar_x(i)
        fr.colour(f"bar-{name}", x0, 224, x1, 1472, values[name])
        rev = REVERSE[i]
        fr.colour(f"reverse-{i}", x0, 1472, x1, 1664, values[rev] if rev else (BLACK, 128, 128))
    fr.flat("white-100", 0, 1664, 1088, 2160, WHITE)
    fr.flat("black", 1088, 1664, 2176, 2160, BLACK)
    for i, (name, code) in enumerate((("-2%", 12), ("+2%", 20), ("+4%", 25))):
        x = 2176 + i * 544
        fr.flat(f"pluge-{name}", x, 1664, x + 544 if i < 2 else 3840, 2160, code)
    return _static("S04_sdr_colour_bars_2160p", "SDR colour bars", fr,
                   {"bars_75_ycbcr": {k: list(v) for k, v in values.items()}, "reverse_row": REVERSE,
                    "bottom": ["white 235", "black 16", "-2% 12", "+2% 20", "+4% 25"]})


# --- S07 grey steps and ramp -------------------------------------------------------------------------------------

STEP_PERCENTS = list(range(0, 101, 10))
NEAR_BLACK_PERCENTS = list(range(0, 11))
RAMP = (160, 1824, 3680, 2016)


def ramp_values(width: int) -> np.ndarray:
    return np.array([_round_half_up(16 + 219 * i / (width - 1)) for i in range(width)], np.uint16)


def sdr_grey_steps() -> Pattern:
    fr = Frame(FMT, BLACK)
    _header(fr, "S07", "GREY STEPS AND RAMP",
            "Row 1: 0-100% in 10% steps. Row 2: near black, 0-10% in 1% steps. Bottom: continuous ramp 16-235.")
    rows = []
    for r, percents in enumerate((STEP_PERCENTS, NEAR_BLACK_PERCENTS)):
        y0 = 384 + r * 704
        codes = [percent_code(p) for p in percents]
        rows.append(codes)
        for i, (p, v) in enumerate(zip(percents, codes)):
            x = 160 + i * 320
            fr.flat(f"row{r}-{p}", x, y0, x + 320, y0 + 512, v)
            fr.text(f"{p}%", x + 160, y0 - 64, 40, LABEL, anchor="mm")
    x0, y0, x1, y1 = RAMP
    ramp = np.tile(ramp_values(x1 - x0), (y1 - y0, 1))
    fr.detail("ramp", x0, y0, ramp, 0)
    return _static("S07_sdr_grey_steps_2160p", "SDR grey steps and ramp", fr,
                   {"steps_percent": STEP_PERCENTS, "steps_codes": rows[0], "near_black_percent": NEAR_BLACK_PERCENTS,
                    "near_black_codes": rows[1], "ramp": "16 + 219 * i / 3519, rounded, i = column"})


# --- S08 saturation ramps ---------------------------------------------------------------------------------------

SATURATIONS = [25, 50, 60, 70, 80, 90, 95, 100]
SAT_COLOURS = [("red", (1, 0, 0)), ("green", (0, 1, 0)), ("blue", (0, 0, 1)),
               ("cyan", (0, 1, 1)), ("magenta", (1, 0, 1)), ("yellow", (1, 1, 0))]
SAT_STIMULUS = 0.75


def saturation_rgb(mask: tuple[int, int, int], s: int) -> tuple[float, float, float]:
    """75 % stimulus: the colour's channels at 0.75, the others at 0.75 (1 - s/100)."""
    return tuple(SAT_STIMULUS if m else SAT_STIMULUS * (1 - s / 100) for m in mask)  # type: ignore[return-value]


def sdr_saturation() -> Pattern:
    fr = Frame(FMT, BLACK)
    _header(fr, "S08", "SATURATION STEPS",
            "Each row goes from 25% to 100% saturation at 75% level. All steps must stay distinct.")
    table = {}
    for i, s in enumerate(SATURATIONS):
        fr.text(f"{s}%", 128 + i * 448 + 192, 304, 40, LABEL, anchor="mm")
    for r, (name, mask) in enumerate(SAT_COLOURS):
        y0 = 352 + r * 288
        table[name] = []
        for i, s in enumerate(SATURATIONS):
            v = ycc(saturation_rgb(mask, s))
            table[name].append(list(v))
            x = 128 + i * 448
            fr.colour(f"{name}-{s}", x, y0, x + 384, y0 + 224, v)
    return _static("S08_sdr_saturation_2160p", "SDR saturation steps", fr,
                   {"saturation_percent": SATURATIONS, "stimulus": SAT_STIMULUS, "ycbcr": table})


# --- S09 uniformity ------------------------------------------------------------------------------------------------

UNIFORMITY = [5, 50]


def sdr_uniformity() -> Pattern:
    states = []
    for p in UNIFORMITY:
        v = percent_code(p)
        fr = Frame(FMT, v)
        fr.flat("field", 0, 0, 3840, 2016, v)
        fr.text(f"S09 uniformity {p}% (code {v})", 64, 2064, 32, min(v + 12, 254) if p < 20 else v - 24)
        fr.validate()
        states.append(fr)
    half = FRAMES // 2
    return Pattern("S09_sdr_uniformity_2160p", "SDR uniformity", FMT, states, [0] * half + [1] * half,
                   {"percent": UNIFORMITY, "codes": [percent_code(p) for p in UNIFORMITY], "seconds_each": 5},
                   gop=half)


# --- S11 eye gamma (video) ---------------------------------------------------------------------------------------

VIDEO_GAMMAS = [1.8, 2.0, 2.2, 2.4, 2.6]


def gamma_code(g: float) -> int:
    """Patch whose light equals the 16/235 line average for a display with a pure power gamma g."""
    return _round_half_up(16 + 219 * 0.5 ** (1 / g))


def sdr_eye_gamma() -> Pattern:
    fr = Frame(FMT, BLACK)
    _header(fr, "S11", "GAMMA BY EYE",
            "From a few metres, find the square that blends into its lined surround: that is the TV's gamma. "
            "Films: 2.4 (BT.1886).")
    tile, inner, gap = 576, 256, 128
    x0 = (3840 - (5 * tile + 4 * gap)) // 2
    y0 = 768
    lines = _grating("h1", tile, BLACK, WHITE)
    q = (tile - inner) // 2
    codes = []
    for i, g in enumerate(VIDEO_GAMMAS):
        x = x0 + i * (tile + gap)
        fr.detail(f"lines-top-{i}", x, y0, lines[:q], 0)
        fr.detail(f"lines-bottom-{i}", x, y0 + q + inner, lines[q + inner:], 0)
        fr.detail(f"lines-left-{i}", x, y0 + q, lines[q:q + inner, :q], 0)
        fr.detail(f"lines-right-{i}", x + q + inner, y0 + q, lines[q:q + inner, q + inner:], 0)
        v = gamma_code(g)
        codes.append(v)
        fr.flat(f"patch-{g}", x + q, y0 + q, x + q + inner, y0 + q + inner, v)
        fr.text(f"{g:.1f}", x + tile // 2, y0 + tile + 96, 56, 200, anchor="mm")
        fr.text(f"code {v}", x + tile // 2, y0 + tile + 168, 32, LABEL, anchor="mm")
    return _static("S11_sdr_eye_gamma_2160p", "SDR gamma by eye", fr,
                   {"gammas": VIDEO_GAMMAS, "patch_codes": codes, "lines": [BLACK, WHITE]})


def sdr_set() -> list[Pattern]:
    return [sdr_pluge(), sdr_white_clipping(), sdr_colour_bars(), sdr_grey_steps(), sdr_saturation(),
            sdr_uniformity(), sdr_eye_gamma()]
