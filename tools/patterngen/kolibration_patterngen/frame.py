"""Frame model: Y'CbCr 4:2:0 planes built directly in code values.

Patterns are drawn straight into narrow-range Y'CbCr code values. Every region
whose values matter is registered with its expected values and a tolerance, so
that Check 2 can compare the decoded video against it pixel by pixel.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from .signal import VideoFormat, luma_max_valid, luma_min_valid

FONT_CANDIDATES = [
    Path(__file__).with_name("fonts") / "DejaVuSans.ttf",
    Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
]

# Measured "level" regions are aligned to this grid, and their interior is
# measured with this margin, so that no transform block that straddles an edge
# (H.264 macroblocks: 16 px; HEVC transform units: up to 32 px) is measured.
LEVEL_GRID = 32
LEVEL_MARGIN = 32
# Text must stay at least this far from any measured region.
TEXT_CLEARANCE = 32


@dataclass
class Region:
    name: str
    kind: str  # "level" (flat, zero tolerance) or "geometry" (fine detail)
    x0: int
    y0: int
    x1: int
    y1: int
    tolerance: int
    margin: int
    luma: int | None = None  # nominal luma for flat regions
    cb: int | None = None    # nominal chroma for flat regions (None = neutral)
    cr: int | None = None

    def interior(self) -> tuple[int, int, int, int]:
        m = self.margin
        return self.x0 + m, self.y0 + m, self.x1 - m, self.y1 - m


@dataclass
class Frame:
    fmt: VideoFormat
    background: int
    y: np.ndarray = field(init=False)
    cb: np.ndarray = field(init=False)
    cr: np.ndarray = field(init=False)
    regions: list[Region] = field(default_factory=list, init=False)
    text_boxes: list[tuple[int, int, int, int]] = field(default_factory=list, init=False)

    def __post_init__(self) -> None:
        f = self.fmt
        self._check_luma(self.background)
        self.y = np.full((f.height, f.width), self.background, np.uint16)
        self.cb = np.full((f.height // 2, f.width // 2), f.neutral, np.uint16)
        self.cr = np.full((f.height // 2, f.width // 2), f.neutral, np.uint16)

    # -- helpers -------------------------------------------------------------

    def _check_luma(self, value: int) -> None:
        lo, hi = luma_min_valid(self.fmt.bits), luma_max_valid(self.fmt.bits)
        if not lo <= value <= hi:
            raise ValueError(f"luma {value} outside valid range {lo}..{hi}")

    def _check_rect(self, x0: int, y0: int, x1: int, y1: int, grid: int) -> None:
        f = self.fmt
        if not (0 <= x0 < x1 <= f.width and 0 <= y0 < y1 <= f.height):
            raise ValueError(f"rect {(x0, y0, x1, y1)} outside the frame")
        for v, limit in ((x0, f.width), (x1, f.width), (y0, f.height), (y1, f.height)):
            if v % grid and v != limit:
                raise ValueError(f"rect {(x0, y0, x1, y1)} not aligned to {grid} px")

    # -- drawing -------------------------------------------------------------

    def flat(self, name: str, x0: int, y0: int, x1: int, y1: int, luma: int,
             measure: bool = True, cb: int | None = None, cr: int | None = None) -> None:
        """Flat rectangle, grey (neutral chroma) unless cb/cr are given, measured with zero tolerance."""
        self._check_luma(luma)
        self._check_rect(x0, y0, x1, y1, LEVEL_GRID)
        self.y[y0:y1, x0:x1] = luma
        n = self.fmt.neutral
        cb_v, cr_v = (n if cb is None else cb), (n if cr is None else cr)
        for c in (cb_v, cr_v):
            self._check_luma(c)  # same valid range for chroma
        self.cb[y0 // 2:y1 // 2, x0 // 2:x1 // 2] = cb_v
        self.cr[y0 // 2:y1 // 2, x0 // 2:x1 // 2] = cr_v
        if measure:
            if (x1 - x0) <= 2 * LEVEL_MARGIN or (y1 - y0) <= 2 * LEVEL_MARGIN:
                raise ValueError(f"region {name} too small to measure")
            self.regions.append(Region(name, "level", x0, y0, x1, y1, 0, LEVEL_MARGIN, luma, cb_v, cr_v))

    def colour(self, name: str, x0: int, y0: int, x1: int, y1: int, ycbcr: tuple[int, int, int],
               measure: bool = True) -> None:
        """Flat colour rectangle from Y'CbCr code values."""
        self.flat(name, x0, y0, x1, y1, ycbcr[0], measure, ycbcr[1], ycbcr[2])

    def detail(self, name: str, x0: int, y0: int, luma: np.ndarray, tolerance: int) -> None:
        """Fine-detail luma block (gratings, borders), measured with an explicit tolerance."""
        h, w = luma.shape
        self._check_rect(x0, y0, x0 + w, y0 + h, 2)
        lo, hi = luma_min_valid(self.fmt.bits), luma_max_valid(self.fmt.bits)
        if luma.min() < lo or luma.max() > hi:
            raise ValueError(f"detail {name} has values outside {lo}..{hi}")
        self.y[y0:y0 + h, x0:x0 + w] = luma
        self.regions.append(Region(name, "geometry", x0, y0, x0 + w, y0 + h, tolerance, 0))

    def text(self, text: str, x: int, y: int, size: int, luma: int, anchor: str = "la") -> None:
        """Anti-aliased text, blended in luma only. Text is never measured."""
        self._check_luma(luma)
        font = _font(size)
        probe = ImageDraw.Draw(Image.new("L", (1, 1)))
        bx0, by0, bx1, by1 = probe.textbbox((x, y), text, font=font, anchor=anchor)
        if bx0 < 0 or by0 < 0 or bx1 > self.fmt.width or by1 > self.fmt.height:
            raise ValueError(f"text {text[:40]!r} does not fit in the frame")
        bx0, by0 = max(int(bx0) - 2, 0), max(int(by0) - 2, 0)
        bx1, by1 = min(int(bx1) + 2, self.fmt.width), min(int(by1) + 2, self.fmt.height)
        mask_img = Image.new("L", (bx1 - bx0, by1 - by0), 0)
        ImageDraw.Draw(mask_img).text((x - bx0, y - by0), text, font=font, fill=255, anchor=anchor)
        mask = np.asarray(mask_img, dtype=np.float64) / 255.0
        area = self.y[by0:by1, bx0:bx1].astype(np.float64)
        blended = np.floor(area + (luma - area) * mask + 0.5)
        self.y[by0:by1, bx0:bx1] = blended.astype(np.uint16)
        self.text_boxes.append((bx0, by0, bx1, by1))

    # -- validation and export -------------------------------------------------

    def validate(self) -> None:
        """Text must not touch any measured region, and measured regions must not overlap."""
        for tb in self.text_boxes:
            for r in self.regions:
                c = TEXT_CLEARANCE
                if tb[0] < r.x1 + c and tb[2] > r.x0 - c and tb[1] < r.y1 + c and tb[3] > r.y0 - c:
                    raise ValueError(f"text box {tb} too close to region {r.name}")
        for i, a in enumerate(self.regions):
            for b in self.regions[i + 1:]:
                if a.x0 < b.x1 and a.x1 > b.x0 and a.y0 < b.y1 and a.y1 > b.y0:
                    raise ValueError(f"regions {a.name} and {b.name} overlap")
        for r in self.regions:
            if r.kind == "level":
                x0, y0, x1, y1 = r.interior()
                block = self.y[y0:y1, x0:x1]
                n = self.fmt.neutral
                cbs = self.cb[y0 // 2:y1 // 2, x0 // 2:x1 // 2]
                crs = self.cr[y0 // 2:y1 // 2, x0 // 2:x1 // 2]
                if not ((block == r.luma).all() and (cbs == (n if r.cb is None else r.cb)).all()
                        and (crs == (n if r.cr is None else r.cr)).all()):
                    raise ValueError(f"region {r.name} was overdrawn")

    def tolerance_maps(self) -> tuple[np.ndarray, np.ndarray]:
        """Per-pixel tolerance for luma and chroma: -1 = not measured."""
        f = self.fmt
        ty = np.full((f.height, f.width), -1, np.int16)
        tc = np.full((f.height // 2, f.width // 2), -1, np.int16)
        for r in self.regions:
            x0, y0, x1, y1 = r.interior()
            ty[y0:y1, x0:x1] = r.tolerance
            # Chroma is neutral everywhere in grey patterns: measure the same area.
            tc[y0 // 2:(y1 + 1) // 2, x0 // 2:(x1 + 1) // 2] = r.tolerance
        return ty, tc

    def raw_bytes(self) -> bytes:
        dtype = np.uint8 if self.fmt.bits == 8 else np.dtype("<u2")
        return b"".join(p.astype(dtype).tobytes() for p in (self.y, self.cb, self.cr))


_FONT_CACHE: dict[int, ImageFont.FreeTypeFont] = {}


def _font(size: int) -> ImageFont.FreeTypeFont:
    if size not in _FONT_CACHE:
        for path in FONT_CANDIDATES:
            if path.exists():
                _FONT_CACHE[size] = ImageFont.truetype(str(path), size)
                break
        else:
            raise FileNotFoundError("DejaVuSans.ttf not found")
    return _FONT_CACHE[size]
