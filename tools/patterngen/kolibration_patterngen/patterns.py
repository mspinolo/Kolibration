"""Pattern definitions.

Each builder returns a Pattern: one or more frame states (fully drawn Y'CbCr
frames with their measured regions) and a schedule saying which state is shown
on each frame. Flashing patterns alternate two states.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .frame import Frame
from .signal import (
    HDR10_2160P,
    SDR_1080P,
    SDR_2160P,
    VideoFormat,
    pq_code_to_nits,
    pq_nits_to_code,
)

FRAMES = 240  # 10.01 s at 23.976 fps
FLASH_HALF_PERIOD = 12  # 0.5 s on, 0.5 s off


@dataclass
class Pattern:
    pattern_id: str
    title: str
    fmt: VideoFormat
    states: list[Frame]
    schedule: list[int]
    notes: dict = field(default_factory=dict)
    # Keyframe interval. Flashing patterns start every state with a keyframe so
    # that no frame is ever predicted from the opposite state.
    gop: int = 48

    @property
    def filename(self) -> str:
        return f"{self.pattern_id}.mp4"


def _flash_schedule() -> list[int]:
    return [(i // FLASH_HALF_PERIOD) % 2 for i in range(FRAMES)]


# Shared layout for the two "levels" patterns (3840x2160, everything on a 32 px grid).
BAR_X0 = 32
BAR_PITCH = 384
BAR_W = 320
TOP_BARS = (320, 960)
TOP_BG_SAMPLE = (32, 992, 3808, 1120)
BOTTOM_ZONE_Y0 = 1152
BOTTOM_BARS = (1344, 1984)
BOTTOM_BG_SAMPLE = (32, 2016, 3808, 2144)
LABEL_TOP_Y = 240
LABEL_BOTTOM_Y = 1248


def _bar_x(i: int) -> tuple[int, int]:
    x0 = BAR_X0 + i * BAR_PITCH
    return x0, x0 + BAR_W


def _levels_frames(fmt: VideoFormat, title: str, subtitle: str, label_luma: int,
                   top_bg: int, top_values: list[int], top_labels: list[str],
                   bottom_bg: int, bottom_values: list[int], bottom_labels: list[str],
                   bottom_flash: bool) -> list[Frame]:
    states = []
    for on in (True, False):
        fr = Frame(fmt, top_bg)
        fr.flat("bottom-zone", 0, BOTTOM_ZONE_Y0, fmt.width, fmt.height, bottom_bg, measure=False)
        fr.text(title, 64, 64, 56, label_luma)
        fr.text(subtitle, 64, 140, 40, label_luma)
        for i, (v, lab) in enumerate(zip(top_values, top_labels)):
            x0, x1 = _bar_x(i)
            fr.flat(f"top-{i}", x0, TOP_BARS[0], x1, TOP_BARS[1], v if on else top_bg)
            fr.text(lab, (x0 + x1) // 2, LABEL_TOP_Y, 48, label_luma, anchor="mm")
        for i, (v, lab) in enumerate(zip(bottom_values, bottom_labels)):
            x0, x1 = _bar_x(i)
            shown = v if (on or not bottom_flash) else bottom_bg
            fr.flat(f"bottom-{i}", x0, BOTTOM_BARS[0], x1, BOTTOM_BARS[1], shown)
            fr.text(lab, (x0 + x1) // 2, LABEL_BOTTOM_Y, 48, label_luma, anchor="mm")
        fr.flat("top-background", *TOP_BG_SAMPLE, top_bg)
        fr.flat("bottom-background", *BOTTOM_BG_SAMPLE, bottom_bg)
        fr.validate()
        states.append(fr)
    return states


def probe_sdr_levels() -> Pattern:
    """P01: below-black / above-white bars. Tests the level chain, brightness and contrast."""
    fmt = SDR_2160P
    top = [4, 8, 12, 14, 15, 17, 18, 20, 24, 32]
    bottom = [216, 224, 230, 233, 234, 236, 238, 240, 245, 254]
    states = _levels_frames(
        fmt,
        "KOLIBRATION PROBE 01  |  SDR LEVELS  |  3840x2160  23.976 fps  BT.709  limited range 8 bit",
        "Top: bars on black (16). Bottom: bars on white (235). Numbers = 8-bit code values. Bars flash once per second.",
        126,
        16, top, [str(v) for v in top],
        235, bottom, [str(v) for v in bottom],
        bottom_flash=True,
    )
    return Pattern("P01_sdr_levels_2160p", "SDR levels", fmt, states, _flash_schedule(),
                   {"top_codes": top, "bottom_codes": bottom, "background": [16, 235]},
                   gop=FLASH_HALF_PERIOD)


def probe_hdr10_levels() -> Pattern:
    """P04: PQ near-black bars (flashing) and static highlight patches in cd/m²."""
    fmt = HDR10_2160P
    top = [32, 48, 56, 60, 68, 72, 76, 80, 88, 96]
    nits = [100, 203, 400, 600, 800, 1000, 1500, 2000, 4000, 10000]
    bottom = [pq_nits_to_code(n) for n in nits]
    label_luma = pq_nits_to_code(50)
    states = _levels_frames(
        fmt,
        "KOLIBRATION PROBE 04  |  HDR10 LEVELS  |  3840x2160  23.976 fps  BT.2020  PQ  limited range 10 bit",
        "Top: flashing bars on black (64), numbers = 10-bit code values. "
        "Bottom: static patches, numbers = cd/m². Metadata: P3-D65 1000 cd/m², MaxCLL 1000, MaxFALL 400.",
        label_luma,
        64, top, [str(v) for v in top],
        64, bottom, [f"{n}" for n in nits],
        bottom_flash=False,
    )
    return Pattern(
        "P04_hdr10_levels_2160p", "HDR10 levels", fmt, states, _flash_schedule(),
        {
            "top_codes": top,
            "top_nits": [round(pq_code_to_nits(c), 6) for c in top],
            "bottom_nominal_nits": nits,
            "bottom_codes": bottom,
            "bottom_actual_nits": [round(pq_code_to_nits(c), 3) for c in bottom],
            "label_code": label_luma,
        },
        gop=FLASH_HALF_PERIOD,
    )


def _grating(kind: str, size: int, lo: int, hi: int) -> np.ndarray:
    yy, xx = np.mgrid[0:size, 0:size]
    if kind == "v1":
        on = xx % 2 == 0
    elif kind == "h1":
        on = yy % 2 == 0
    elif kind == "v2":
        on = (xx // 2) % 2 == 0
    elif kind == "h2":
        on = (yy // 2) % 2 == 0
    elif kind == "chk1":
        on = (xx + yy) % 2 == 0
    else:
        raise ValueError(kind)
    return np.where(on, hi, lo).astype(np.uint16)


def probe_sdr_geometry(fmt: VideoFormat, pattern_id: str, number: str) -> Pattern:
    """P02/P03: 1-pixel border, overscan outlines and fine gratings."""
    w, h = fmt.width, fmt.height
    s = w / 3840
    black, white = fmt.black, fmt.white
    label = 126
    fr = Frame(fmt, black)

    # Border: four 1-px white rings at insets 0, 2, 4, 6.
    ring = np.full((h, w), black, np.uint16)
    for k in (0, 2, 4, 6):
        ring[k, k:w - k] = white
        ring[h - 1 - k, k:w - k] = white
        ring[k:h - k, k] = white
        ring[k:h - k, w - 1 - k] = white
    fr.detail("border-top", 0, 0, ring[0:8, :], 0)
    fr.detail("border-bottom", 0, h - 8, ring[h - 8:h, :], 0)
    fr.detail("border-left", 0, 8, ring[8:h - 8, 0:8], 0)
    fr.detail("border-right", w - 8, 8, ring[8:h - 8, w - 8:w], 0)

    # Overscan outlines (not measured).
    for p in (1, 2, 3, 5):
        dx, dy = round(w * p / 100), round(h * p / 100)
        fr.y[dy, dx:w - dx] = white
        fr.y[h - 1 - dy, dx:w - dx] = white
        fr.y[dy:h - dy, dx] = white
        fr.y[dy:h - dy, w - 1 - dx] = white

    # Gratings.
    block, gap = int(448 * s), int(64 * s)
    kinds = [("v1", "1 px vertical"), ("h1", "1 px horizontal"), ("v2", "2 px vertical"),
             ("h2", "2 px horizontal"), ("chk1", "1 px checkerboard")]
    row_w = 5 * block + 4 * gap
    x = (w - row_w) // 2
    y = h // 2 - block // 2
    for kind, name in kinds:
        fr.detail(f"grating-{kind}", x, y, _grating(kind, block, black, white), 0)
        label_dy = int(72 * s) + (16 if s < 1 else 0)
        fr.text(name, x + block // 2, y + block + label_dy, int(36 * s), label, anchor="mm")
        x += block + gap

    fr.text(f"KOLIBRATION PROBE {number}  |  SDR GEOMETRY  |  {w}x{h}  23.976 fps  BT.709",
            w // 2, int(h * 0.20), int(56 * s), label, anchor="mm")
    fr.text("Fine grids must show crisp lines. Grey patches or moire = the video is being scaled.",
            w // 2, int(h * 0.20 + 80 * s), int(40 * s), label, anchor="mm")
    fr.text("Outer border = 4 white lines (count them). Outlines from the edge inward = 1%, 2%, 3%, 5%.",
            w // 2, int(h * 0.20 + 140 * s), int(40 * s), label, anchor="mm")

    bg = (round(1408 * s), round(1600 * s), round(2432 * s), round(1792 * s))
    fr.flat("background", *bg, black)
    fr.validate()
    return Pattern(pattern_id, f"SDR geometry {w}x{h}", fmt, [fr], [0] * FRAMES,
                   {"grating_levels": [black, white], "border_insets": [0, 2, 4, 6],
                    "overscan_outlines_percent": [1, 2, 3, 5]})


CADENCE_STEPS = 48          # bar positions: the whole pattern repeats every 48 frames (2.002 s)
CADENCE_BAR_STEP = 32       # px per frame
CADENCE_BOXES = 12          # ticker: one box lit per frame, left to right


def probe_cadence() -> Pattern:
    """P05: a bar moving one step per frame and a 12-box ticker, 1920x1080 at 23.976 fps.

    At a true 23.976 Hz output every frame is shown once: smooth motion, each box lit for the same time.
    At 59.94 Hz (3:2 pulldown) frames are shown alternately 3 and 2 times: a visibly uneven, jerky motion.
    """
    fmt = SDR_1080P
    black, white, grey = fmt.black, fmt.white, 126
    bar_y, bar_w = (224, 640), 128
    box_y, box_w, box_pitch = (736, 864), 128, 160
    states = []
    for k in range(CADENCE_STEPS):
        fr = Frame(fmt, black)
        fr.text("KOLIBRATION PROBE 05  |  CADENCE  |  1920x1080  23.976 fps  BT.709", fmt.width // 2, 64, 36,
                grey, anchor="mm")
        fr.text("At 23.976 Hz the bar moves evenly and every box is lit for the same time. "
                "Uneven, jerky motion = 3:2 pulldown (59.94 Hz).", fmt.width // 2, 120, 24, grey, anchor="mm")
        x0 = k * CADENCE_BAR_STEP
        fr.flat("bar", x0, bar_y[0], x0 + bar_w, bar_y[1], white)
        lit = k % CADENCE_BOXES
        for b in range(CADENCE_BOXES):
            bx = b * box_pitch
            fr.flat("box-lit" if b == lit else "box-%d" % b, bx, box_y[0], bx + box_w, box_y[1],
                    white if b == lit else grey, measure=(b == lit))
            fr.text(str(b + 1), bx + box_w // 2, box_y[1] + 48, 28, grey, anchor="mm")
        fr.flat("background", 640, 992, 1280, 1080, black)
        fr.validate()
        states.append(fr)
    schedule = [i % CADENCE_STEPS for i in range(FRAMES)]
    return Pattern("P05_cadence_1080p", "Cadence", fmt, states, schedule,
                   {"bar_step_px": CADENCE_BAR_STEP, "positions": CADENCE_STEPS, "boxes": CADENCE_BOXES},
                   gop=FLASH_HALF_PERIOD)


def probe_set() -> list[Pattern]:
    return [
        probe_sdr_levels(),
        probe_sdr_geometry(SDR_2160P, "P02_sdr_geometry_2160p", "02"),
        probe_sdr_geometry(SDR_1080P, "P03_sdr_geometry_1080p", "03"),
        probe_hdr10_levels(),
        probe_cadence(),
    ]


def _image_set():
    from .images import image_set
    return image_set()


def _sdr_set():
    from .phase2 import sdr_set
    return sdr_set()


def _hdr_set():
    from .hdr import hdr_set
    return hdr_set()


SETS = {"probe": probe_set, "images": _image_set, "sdr": _sdr_set, "hdr": _hdr_set}
