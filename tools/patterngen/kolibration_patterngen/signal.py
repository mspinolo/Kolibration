"""Signal maths: transfer functions, quantisation and video format descriptions.

Everything here is implemented directly from the ITU-R / SMPTE formulas, without
third-party colour libraries. Check 1 (tests/test_check1_math.py) recomputes the
same values with the independent `colour-science` library and with published
anchor values.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from fractions import Fraction

# --- SMPTE ST 2084 (PQ), as specified in ITU-R BT.2100 Table 4 -------------

PQ_M1 = 2610 / 16384
PQ_M2 = 2523 / 4096 * 128
PQ_C1 = 3424 / 4096
PQ_C2 = 2413 / 4096 * 32
PQ_C3 = 2392 / 4096 * 32
PQ_PEAK = 10000.0  # cd/m²


def pq_inverse_eotf(luminance: float) -> float:
    """Absolute luminance in cd/m² -> non-linear PQ signal E' in [0, 1]."""
    if luminance < 0:
        raise ValueError("luminance must be >= 0")
    y = min(luminance / PQ_PEAK, 1.0)
    ym1 = y**PQ_M1
    return ((PQ_C1 + PQ_C2 * ym1) / (1 + PQ_C3 * ym1)) ** PQ_M2


def pq_eotf(signal: float) -> float:
    """Non-linear PQ signal E' in [0, 1] -> absolute luminance in cd/m²."""
    if not 0.0 <= signal <= 1.0:
        raise ValueError("signal must be in [0, 1]")
    ep = signal ** (1 / PQ_M2)
    return PQ_PEAK * (max(ep - PQ_C1, 0.0) / (PQ_C2 - PQ_C3 * ep)) ** (1 / PQ_M1)


# --- Narrow-range ("limited") quantisation, ITU-R BT.709 / BT.2100 ---------


def _round_half_up(x: float) -> int:
    # ITU "Round(x) = Sign(x) * Floor(|x| + 0.5)"; inputs here are positive.
    return int(math.floor(x + 0.5))


def quantise_luma_narrow(signal: float, bits: int) -> int:
    """E' in [0, 1] -> narrow-range luma code value: Round((219 E' + 16) 2^(n-8))."""
    return _round_half_up((219.0 * signal + 16.0) * 2 ** (bits - 8))


def dequantise_luma_narrow(code: int, bits: int) -> float:
    """Narrow-range luma code value -> E' (may fall outside [0, 1] for BTB/WTW)."""
    return (code / 2 ** (bits - 8) - 16.0) / 219.0


def luma_black(bits: int) -> int:
    return 16 << (bits - 8)


def luma_white(bits: int) -> int:
    return 235 << (bits - 8)


def chroma_neutral(bits: int) -> int:
    return 128 << (bits - 8)


def luma_min_valid(bits: int) -> int:
    """Lowest code value allowed in the picture (codes below are timing reference)."""
    return 1 << (bits - 8)


def luma_max_valid(bits: int) -> int:
    """Highest code value allowed in the picture (codes above are timing reference)."""
    # 8 bit: 254 (255 reserved). 10 bit: 1019 (1020-1023 reserved).
    return (255 << (bits - 8)) - 1


# --- R'G'B' -> Y'CbCr, ITU-R BT.709 / BT.2020 (non-constant luminance) ------

# Luma coefficients (Kr, Kb): BT.709 Table 3 item 3.2, BT.2020 Table 4.
LUMA_COEFFICIENTS = {"bt709": (0.2126, 0.0722), "bt2020nc": (0.2627, 0.0593)}


def rgb_to_ycbcr_float(rgb: tuple[float, float, float], matrix: str) -> tuple[float, float, float]:
    """Non-linear R'G'B' (1.0 = nominal white, may exceed [0, 1]) -> E'Y, E'CB, E'CR."""
    kr, kb = LUMA_COEFFICIENTS[matrix]
    r, g, b = rgb
    y = kr * r + (1 - kr - kb) * g + kb * b
    return y, (b - y) / (2 * (1 - kb)), (r - y) / (2 * (1 - kr))


def rgb_to_ycbcr_codes(rgb: tuple[float, float, float], matrix: str, bits: int) -> tuple[int, int, int]:
    """Narrow-range code values: Y = Round((219 E'Y + 16) 2^(n-8)), C = Round((224 E'C + 128) 2^(n-8))."""
    y, cb, cr = rgb_to_ycbcr_float(rgb, matrix)
    k = 2 ** (bits - 8)
    return (_round_half_up((219.0 * y + 16.0) * k), _round_half_up((224.0 * cb + 128.0) * k),
            _round_half_up((224.0 * cr + 128.0) * k))


def rgb_codes_to_float(codes: tuple[int, int, int], bits: int) -> tuple[float, float, float]:
    """Narrow-range R'G'B' code values (black 16, white 235 at 8 bit) -> R'G'B' with 1.0 = white."""
    return tuple(dequantise_luma_narrow(c, bits) for c in codes)  # type: ignore[return-value]


def pq_nits_to_code(luminance: float, bits: int = 10) -> int:
    return quantise_luma_narrow(pq_inverse_eotf(luminance), bits)


def pq_code_to_nits(code: int, bits: int = 10) -> float:
    signal = dequantise_luma_narrow(code, bits)
    return pq_eotf(min(max(signal, 0.0), 1.0))


# --- Format descriptions ----------------------------------------------------


@dataclass(frozen=True)
class HDR10Metadata:
    """SMPTE ST 2086 mastering display colour volume + CTA-861.3 content light level.

    Chromaticities are in units of 0.00002, luminances in units of 0.0001 cd/m²,
    exactly as carried in the HEVC SEI messages (payload types 137 and 144).
    """

    green: tuple[int, int]
    blue: tuple[int, int]
    red: tuple[int, int]
    white_point: tuple[int, int]
    max_luminance: int
    min_luminance: int
    max_cll: int
    max_fall: int

    def x265_master_display(self) -> str:
        g, b, r, wp = self.green, self.blue, self.red, self.white_point
        return (
            f"G({g[0]},{g[1]})B({b[0]},{b[1]})R({r[0]},{r[1]})"
            f"WP({wp[0]},{wp[1]})L({self.max_luminance},{self.min_luminance})"
        )


# Display P3 primaries with D65 white, 1000 cd/m² peak, 0.0001 cd/m² black:
# the most common mastering display description for HDR10 content.
HDR10_P3D65_1000 = HDR10Metadata(
    green=(13250, 34500),
    blue=(7500, 3000),
    red=(34000, 16000),
    white_point=(15635, 16450),
    max_luminance=10_000_000,
    min_luminance=1,
    max_cll=1000,
    max_fall=400,
)


@dataclass(frozen=True)
class VideoFormat:
    key: str
    width: int
    height: int
    bits: int
    primaries: str  # ffmpeg names: bt709, bt2020
    transfer: str  # bt709, smpte2084
    matrix: str  # bt709, bt2020nc
    codec: str  # h264, hevc
    fps: Fraction = Fraction(24000, 1001)
    hdr10: HDR10Metadata | None = None

    @property
    def black(self) -> int:
        return luma_black(self.bits)

    @property
    def white(self) -> int:
        return luma_white(self.bits)

    @property
    def neutral(self) -> int:
        return chroma_neutral(self.bits)

    @property
    def pix_fmt(self) -> str:
        return "yuv420p" if self.bits == 8 else f"yuv420p{self.bits}le"

    @property
    def is_hdr(self) -> bool:
        return self.transfer == "smpte2084"


SDR_2160P = VideoFormat("sdr-2160p", 3840, 2160, 8, "bt709", "bt709", "bt709", "h264")
SDR_1080P = VideoFormat("sdr-1080p", 1920, 1080, 8, "bt709", "bt709", "bt709", "h264")
HDR10_2160P = VideoFormat(
    "hdr10-2160p", 3840, 2160, 10, "bt2020", "smpte2084", "bt2020nc", "hevc",
    hdr10=HDR10_P3D65_1000,
)
