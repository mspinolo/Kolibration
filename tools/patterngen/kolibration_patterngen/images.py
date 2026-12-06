"""Image pack for photos and slideshows: PNG, 8-bit RGB, full range.

Photos in Kodi go through the GUI (picture viewer), not the video player: full-range RGB, sRGB transfer
curve as encoded, no colour management, GUI resolution. These images test that path, in Kodi and through
PhotoPrism + kodiprism. Reference arrays are kept in memory and compared with the decoded files (Check 2);
PNG is lossless, so every pixel must match.
"""

from __future__ import annotations

import io
import struct
import zlib
from dataclasses import dataclass, field

import numpy as np
from PIL import Image, ImageCms, ImageDraw

from .frame import _font

# --- colour maths (own implementation; Check 1 compares it with colour-science and LittleCMS) -----------

D65 = (0.3127, 0.3290)
D50_XYZ = (0.9642, 1.0, 0.8249)  # ICC profile connection space white
SRGB_PRIMARIES = ((0.640, 0.330), (0.300, 0.600), (0.150, 0.060))
P3_PRIMARIES = ((0.680, 0.320), (0.265, 0.690), (0.150, 0.060))
BRADFORD = np.array([[0.8951, 0.2664, -0.1614], [-0.7502, 1.7135, 0.0367], [0.0389, -0.0685, 1.0296]])


def xy_to_XYZ(x: float, y: float) -> np.ndarray:
    return np.array([x / y, 1.0, (1 - x - y) / y])


def rgb_to_xyz_matrix(primaries, white=D65) -> np.ndarray:
    """Normalised primary matrix (SMPTE RP 177): linear RGB -> XYZ, white maps to Y = 1."""
    p = np.column_stack([xy_to_XYZ(*c) for c in primaries])
    s = np.linalg.solve(p, xy_to_XYZ(*white))
    return p * s


def bradford(src_white_XYZ, dst_white_XYZ) -> np.ndarray:
    ws, wd = BRADFORD @ src_white_XYZ, BRADFORD @ dst_white_XYZ
    return np.linalg.inv(BRADFORD) @ np.diag(wd / ws) @ BRADFORD


def srgb_eotf(v: np.ndarray) -> np.ndarray:
    """IEC 61966-2-1 decoding: non-linear [0,1] -> linear."""
    v = np.asarray(v, dtype=np.float64)
    return np.where(v <= 0.04045, v / 12.92, ((v + 0.055) / 1.055) ** 2.4)


def srgb_oetf(v: np.ndarray) -> np.ndarray:
    v = np.asarray(v, dtype=np.float64)
    return np.where(v <= 0.0031308, v * 12.92, 1.055 * np.power(np.maximum(v, 0), 1 / 2.4) - 0.055)


def srgb8_to_p3_8(rgb: np.ndarray) -> np.ndarray:
    """8-bit sRGB -> 8-bit Display P3 (same transfer curve, P3 primaries, D65), rounding half up."""
    lin = srgb_eotf(rgb / 255.0)
    m = np.linalg.inv(rgb_to_xyz_matrix(P3_PRIMARIES)) @ rgb_to_xyz_matrix(SRGB_PRIMARIES)
    p3 = srgb_oetf(np.clip(lin @ m.T, 0, 1))
    return np.floor(p3 * 255 + 0.5).astype(np.uint8)


def gamma_patch_value(gamma: float | None) -> int:
    """8-bit value whose light equals half of full white for a display with this gamma (None = sRGB curve)."""
    v = float(srgb_oetf(0.5)) if gamma is None else 0.5 ** (1 / gamma)
    return int(np.floor(v * 255 + 0.5))


# --- a minimal ICC v2 display profile (matrix + tone curves) -----------------------------------------------


def _s15f16(v: float) -> bytes:
    return struct.pack(">i", int(round(v * 65536)))


def _xyz_tag(xyz) -> bytes:
    return b"XYZ " + b"\0" * 4 + b"".join(_s15f16(c) for c in xyz)


def _text_tag(text: str) -> bytes:
    return b"text" + b"\0" * 4 + text.encode("ascii") + b"\0"


def _desc_tag(text: str) -> bytes:
    a = text.encode("ascii") + b"\0"
    return (b"desc" + b"\0" * 4 + struct.pack(">I", len(a)) + a + b"\0" * 4 + b"\0" * 4 + b"\0" * 2 + b"\0"
            + b"\0" * 67)


def _curve_tag(n: int = 1024) -> bytes:
    xs = np.linspace(0, 1, n)
    ys = np.floor(srgb_eotf(xs) * 65535 + 0.5).astype(">u2")
    return b"curv" + b"\0" * 4 + struct.pack(">I", n) + ys.tobytes()


def icc_profile(description: str, primaries, white=D65) -> bytes:
    """ICC v2.1 'mntr' RGB profile: primaries adapted to D50 with Bradford, sRGB tone curves."""
    m = bradford(xy_to_XYZ(*white), np.array(D50_XYZ)) @ rgb_to_xyz_matrix(primaries, white)
    tags = [
        (b"desc", _desc_tag(description)),
        (b"cprt", _text_tag("CC0 1.0 - Kolibration project")),
        (b"wtpt", _xyz_tag(D50_XYZ)),
        (b"rXYZ", _xyz_tag(m[:, 0])), (b"gXYZ", _xyz_tag(m[:, 1])), (b"bXYZ", _xyz_tag(m[:, 2])),
        (b"rTRC", _curve_tag()),
    ]
    # gTRC and bTRC share the rTRC data (allowed by the ICC format)
    offset = 128 + 4 + 12 * (len(tags) + 2)
    table, data, positions = [], b"", {}
    for sig, body in tags:
        while len(data) % 4:
            data += b"\0"
        positions[sig] = (offset + len(data), len(body))
        table.append((sig,) + positions[sig])
        data += body
    table += [(b"gTRC",) + positions[b"rTRC"], (b"bTRC",) + positions[b"rTRC"]]
    tag_table = struct.pack(">I", len(table)) + b"".join(sig + struct.pack(">II", o, n) for sig, o, n in table)
    size = 128 + len(tag_table) + len(data)
    header = (struct.pack(">I", size) + b"\0" * 4 + struct.pack(">I", 0x02100000) + b"mntrRGB XYZ "
              + struct.pack(">HHHHHH", 2026, 12, 6, 0, 0, 0) + b"acsp" + b"\0" * 4 + b"\0" * 4
              + b"\0" * 4 + b"\0" * 4 + b"\0" * 8 + struct.pack(">I", 0)
              + b"".join(_s15f16(c) for c in D50_XYZ) + b"\0" * 4 + b"\0" * 16 + b"\0" * 28)
    assert len(header) == 128
    return header + tag_table + data


SRGB_NAME, P3_NAME = "Kolibration sRGB", "Kolibration Display P3"
SRGB_ICC = icc_profile(SRGB_NAME, SRGB_PRIMARIES)
P3_ICC = icc_profile(P3_NAME, P3_PRIMARIES)


# --- image patterns ------------------------------------------------------------------------------------------------------


@dataclass
class ImagePattern:
    pattern_id: str
    title: str
    rgb: np.ndarray            # (h, w, 3) uint8, exactly what the PNG must decode to
    icc: bytes
    icc_name: str
    notes: dict = field(default_factory=dict)

    @property
    def filename(self) -> str:
        return f"{self.pattern_id}.png"

    def png_bytes(self) -> bytes:
        buf = io.BytesIO()
        # no date/time or software chunks: the file is reproducible from the code
        Image.fromarray(self.rgb, "RGB").save(buf, "PNG", icc_profile=self.icc, optimize=False, compress_level=9)
        return buf.getvalue()


def _canvas(w: int, h: int, value: int) -> tuple[Image.Image, ImageDraw.ImageDraw]:
    img = Image.new("RGB", (w, h), (value, value, value))
    return img, ImageDraw.Draw(img)


def _text(d: ImageDraw.ImageDraw, xy, text: str, size: int, value, anchor: str = "la") -> None:
    fill = (value, value, value) if isinstance(value, int) else value
    d.text(xy, text, font=_font(size), fill=fill, anchor=anchor)


def image_levels() -> ImagePattern:
    w, h = 3840, 2160
    top = [1, 2, 3, 4, 6, 8, 10, 12, 16, 20]
    bottom = [230, 235, 240, 244, 247, 249, 251, 252, 253, 254]
    img, d = _canvas(w, h, 0)
    d.rectangle([0, 1152, w - 1, h - 1], fill=(255, 255, 255))
    _text(d, (64, 64), "KOLIBRATION IMAGE I01  |  LEVELS  |  3840x2160  sRGB  full range 0-255", 56, 128)
    _text(d, (64, 140), "Top: steps on black (0). Bottom: steps on white (255). Numbers = 8-bit RGB values.", 40, 128)
    for i, (vt, vb) in enumerate(zip(top, bottom)):
        x0 = 32 + i * 384
        d.rectangle([x0, 320, x0 + 319, 959], fill=(vt, vt, vt))
        _text(d, (x0 + 160, 240), str(vt), 48, 128, "mm")
        d.rectangle([x0, 1344, x0 + 319, 1983], fill=(vb, vb, vb))
        _text(d, (x0 + 160, 1248), str(vb), 48, 128, "mm")
    return ImagePattern("I01_levels_2160p", "Levels", np.asarray(img).copy(), SRGB_ICC, SRGB_NAME,
                        {"top": top, "bottom": bottom})


def image_resolution(w: int, h: int, pattern_id: str, number: str) -> ImagePattern:
    s = w / 3840
    img, d = _canvas(w, h, 0)
    a = np.asarray(img).copy()
    for k in (0, 2, 4, 6):  # 4 white rings
        a[k, k:w - k] = a[h - 1 - k, k:w - k] = 255
        a[k:h - k, k] = a[k:h - k, w - 1 - k] = 255
    for p in (1, 2, 3, 5):  # overscan outlines
        dx, dy = round(w * p / 100), round(h * p / 100)
        a[dy, dx:w - dx] = a[h - 1 - dy, dx:w - dx] = 255
        a[dy:h - dy, dx] = a[dy:h - dy, w - 1 - dx] = 255
    block, gap = int(448 * s), int(64 * s)
    x = (w - (5 * block + 4 * gap)) // 2
    y = h // 2 - block // 2
    yy, xx = np.mgrid[0:block, 0:block]
    for on in (xx % 2 == 0, yy % 2 == 0, (xx // 2) % 2 == 0, (yy // 2) % 2 == 0, (xx + yy) % 2 == 0):
        a[y:y + block, x:x + block] = np.where(on, 255, 0)[..., None]
        x += block + gap
    img = Image.fromarray(a)
    d = ImageDraw.Draw(img)
    x = (w - (5 * block + 4 * gap)) // 2
    for name in ("1 px vertical", "1 px horizontal", "2 px vertical", "2 px horizontal", "1 px checkerboard"):
        _text(d, (x + block // 2, y + block + int(72 * s) + (16 if s < 1 else 0)), name, int(36 * s), 128, "mm")
        x += block + gap
    _text(d, (w // 2, int(h * 0.20)), f"KOLIBRATION IMAGE {number}  |  RESOLUTION  |  {w}x{h}  sRGB", int(56 * s),
          128, "mm")
    _text(d, (w // 2, int(h * 0.20 + 80 * s)),
          "Fine grids must show crisp lines. Grey patches or moire = the picture is being scaled.", int(40 * s),
          128, "mm")
    _text(d, (w // 2, int(h * 0.20 + 140 * s)),
          "Outer border = 4 white lines (count them). Outlines from the edge inward = 1%, 2%, 3%, 5%.",
          int(40 * s), 128, "mm")
    return ImagePattern(pattern_id, f"Resolution {w}x{h}", np.asarray(img).copy(), SRGB_ICC, SRGB_NAME)


GAMMAS = [1.8, 2.0, 2.2, 2.4, 2.6, None]  # None = the sRGB curve


def image_gamma(w: int, h: int, pattern_id: str, number: str) -> ImagePattern:
    """Lines alternating 0/255 (half the light of white) around solid patches for several gammas."""
    s = w / 3840
    img, d = _canvas(w, h, 0)
    a = np.asarray(img).copy()
    tile, gap = int(512 * s), int(64 * s)
    inner = tile // 2
    x0 = (w - (len(GAMMAS) * tile + (len(GAMMAS) - 1) * gap)) // 2
    y0 = h // 2 - tile // 2
    lines = np.where((np.arange(tile) % 2 == 0)[:, None], 255, 0).astype(np.uint8)  # horizontal 1-px lines
    values = []
    for i, g in enumerate(GAMMAS):
        x = x0 + i * (tile + gap)
        a[y0:y0 + tile, x:x + tile] = np.repeat(lines, tile, axis=1)[..., None]
        v = gamma_patch_value(g)
        values.append(v)
        q = (tile - inner) // 2
        a[y0 + q:y0 + q + inner, x + q:x + q + inner] = v
    img = Image.fromarray(a)
    d = ImageDraw.Draw(img)
    for i, g in enumerate(GAMMAS):
        x = x0 + i * (tile + gap)
        label = "sRGB" if g is None else f"{g:.1f}"
        _text(d, (x + tile // 2, y0 + tile + int(80 * s)), label, int(56 * s), 200, "mm")
        _text(d, (x + tile // 2, y0 + tile + int(150 * s)), f"value {values[i]}", int(32 * s), 128, "mm")
    _text(d, (w // 2, int(h * 0.15)), f"KOLIBRATION IMAGE {number}  |  GAMMA  |  {w}x{h}  sRGB", int(56 * s), 128,
          "mm")
    _text(d, (w // 2, int(h * 0.15 + 80 * s)),
          "From a few metres, find the square that blends into its lined surround: that is the gamma of the chain.",
          int(40 * s), 128, "mm")
    _text(d, (w // 2, int(h * 0.15 + 140 * s)),
          "Valid only at native resolution: check the resolution image first.", int(40 * s), 128, "mm")
    return ImagePattern(pattern_id, f"Gamma {w}x{h}", np.asarray(img).copy(), SRGB_ICC, SRGB_NAME,
                        {"gammas": ["sRGB" if g is None else g for g in GAMMAS], "patch_values": values})


COLOURS = [  # name, 8-bit sRGB
    ("red", (255, 0, 0)), ("green", (0, 255, 0)), ("blue", (0, 0, 255)),
    ("cyan", (0, 255, 255)), ("magenta", (255, 0, 255)), ("yellow", (255, 255, 0)),
    ("red 75%", (191, 0, 0)), ("green 75%", (0, 191, 0)), ("blue 75%", (0, 0, 191)),
    ("skin light", (234, 192, 168)), ("skin dark", (141, 85, 60)), ("sky", (110, 160, 215)),
]


def _colour_layout(w: int, h: int, convert) -> np.ndarray:
    img, d = _canvas(w, h, 32)
    cols, size, gap = 6, 448, 96
    x0 = (w - (cols * size + (cols - 1) * gap)) // 2
    for i, (name, rgb) in enumerate(COLOURS):
        r, c = divmod(i, cols)
        x, y = x0 + c * (size + gap), 360 + r * (size + 200)
        d.rectangle([x, y, x + size - 1, y + size - 1], fill=rgb)
        _text(d, (x + size // 2, y + size + 60), name, 44, 200, "mm")
    ramp_y = 360 + 2 * (size + 200)
    ramp = np.linspace(0, 255, w - 2 * x0)
    a = np.asarray(img).copy()
    for k, ch in enumerate((0, 1, 2)):
        band = np.zeros((96, len(ramp), 3))
        band[..., ch] = ramp
        a[ramp_y + k * 112:ramp_y + k * 112 + 96, x0:w - x0] = np.floor(band + 0.5).astype(np.uint8)
    out = convert(a)
    img = Image.fromarray(out)
    return img


def image_colour(p3: bool) -> ImagePattern:
    """I06: colour patches and ramps in sRGB. I07: the same picture converted to Display P3, with a P3 profile.

    A colour-managed viewer shows both identically; one that ignores ICC profiles shows I07 less saturated.
    """
    w, h = 3840, 2160
    img = _colour_layout(w, h, srgb8_to_p3_8 if p3 else (lambda a: a))
    d = ImageDraw.Draw(img)
    which = "Display P3 (ICC profile embedded)" if p3 else "sRGB"
    number = "I07" if p3 else "I06"
    _text(d, (w // 2, 120), f"KOLIBRATION IMAGE {number}  |  COLOUR  |  {which}", 56, 200, "mm")
    _text(d, (w // 2, 200), "I06 and I07 must look identical. I07 duller = colour profiles are ignored.", 40, 200,
          "mm")
    pid = "I07_colour_p3_icc" if p3 else "I06_colour_srgb"
    return ImagePattern(pid, "Colour " + which, np.asarray(img).copy(), P3_ICC if p3 else SRGB_ICC,
                        P3_NAME if p3 else SRGB_NAME)


def image_set() -> list[ImagePattern]:
    return [
        image_levels(),
        image_resolution(3840, 2160, "I02_resolution_2160p", "I02"),
        image_resolution(1920, 1080, "I03_resolution_1080p", "I03"),
        image_gamma(3840, 2160, "I04_gamma_2160p", "I04"),
        image_gamma(1920, 1080, "I05_gamma_1080p", "I05"),
        image_colour(False),
        image_colour(True),
    ]


# --- checks for images ----------------------------------------------------------------------------------------------------


def png_chunks(data: bytes) -> list[tuple[bytes, bytes]]:
    assert data[:8] == b"\x89PNG\r\n\x1a\n", "not a PNG"
    pos, chunks = 8, []
    while pos < len(data):
        n = struct.unpack(">I", data[pos:pos + 4])[0]
        kind, body = data[pos + 4:pos + 8], data[pos + 8:pos + 8 + n]
        crc = struct.unpack(">I", data[pos + 8 + n:pos + 12 + n])[0]
        assert zlib.crc32(kind + body) & 0xFFFFFFFF == crc, f"bad CRC in {kind!r}"
        chunks.append((kind, body))
        pos += 12 + n
    return chunks


def check_png(ip: ImagePattern, data: bytes, ffmpeg_decode) -> dict:
    """Check 2 (two independent decoders, every pixel) and Check 3 (PNG structure, colour profile)."""
    result: dict = {}
    pil = np.asarray(Image.open(io.BytesIO(data)).convert("RGB"))
    ff = ffmpeg_decode(data, ip.rgb.shape[1], ip.rgb.shape[0])
    result["pillow_equals_reference"] = bool(pil.shape == ip.rgb.shape and (pil == ip.rgb).all())
    result["ffmpeg_equals_reference"] = bool(ff is not None and ff.shape == ip.rgb.shape and (ff == ip.rgb).all())
    chunks = png_chunks(data)
    kinds = [k for k, _ in chunks]
    w, h, depth, ctype = struct.unpack(">IIBB", chunks[0][1][:10])
    iccp = dict(chunks).get(b"iCCP")
    icc = zlib.decompress(iccp[iccp.index(b"\0") + 2:]) if iccp else None
    result.update({
        "size": [w, h], "bit_depth": depth, "colour_type": ctype, "chunks": [k.decode() for k in kinds],
        "icc_matches": icc == ip.icc,
        "icc_description": ImageCms.getProfileDescription(ImageCms.ImageCmsProfile(io.BytesIO(icc))).strip()
        if icc else None,
    })
    result["check2"] = result["pillow_equals_reference"] and result["ffmpeg_equals_reference"]
    result["check3"] = (
        kinds[0] == b"IHDR" and kinds[-1] == b"IEND" and depth == 8 and ctype == 2
        and [w, h] == [ip.rgb.shape[1], ip.rgb.shape[0]]
        and kinds.count(b"iCCP") == 1 and result["icc_matches"]
        and not ({b"gAMA", b"cHRM", b"sRGB", b"tIME", b"tEXt", b"iTXt", b"zTXt"} & set(kinds))
        and result["icc_description"] == ip.icc_name
    )
    result["passed"] = result["check2"] and result["check3"]
    return result
