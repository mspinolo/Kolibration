"""Image pack: Check 1 (maths against colour-science and LittleCMS) and proof that the image checks can fail."""

import io
import struct
import zlib

import colour
import numpy as np
import pytest
from PIL import Image, ImageCms

from kolibration_patterngen import images as I
from kolibration_patterngen.__main__ import _ffmpeg_png


@pytest.fixture(scope="module")
def image_set():
    return {p.pattern_id: p for p in I.image_set()}


# --- Check 1: maths ---------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("name,primaries", [("sRGB", I.SRGB_PRIMARIES), ("Display P3", I.P3_PRIMARIES)])
def test_rgb_to_xyz_matrix_matches_colour(name, primaries):
    space = colour.RGB_COLOURSPACES[name]
    exact = colour.normalised_primary_matrix(space.primaries, space.whitepoint)
    assert np.abs(I.rgb_to_xyz_matrix(primaries) - exact).max() < 1e-9
    # colour-science stores the matrix as published (IEC 61966-2-1 gives 4 decimals for sRGB)
    assert np.abs(I.rgb_to_xyz_matrix(primaries) - space.matrix_RGB_to_XYZ).max() < 5e-5


def test_srgb_curves_match_colour():
    v = np.linspace(0, 1, 4097)
    assert np.abs(I.srgb_eotf(v) - colour.models.eotf_sRGB(v)).max() < 1e-12
    assert np.abs(I.srgb_oetf(v) - colour.models.eotf_inverse_sRGB(v)).max() < 1e-12


def test_srgb_to_p3_matches_colour_science():
    rgb = np.array([c for _, c in I.COLOURS] + [(v, v, v) for v in range(0, 256, 15)], dtype=np.uint8)
    ours = I.srgb8_to_p3_8(rgb[None])[0].astype(float)
    ref = np.clip(colour.RGB_to_RGB(rgb / 255.0, colour.RGB_COLOURSPACES["sRGB"],
                                    colour.RGB_COLOURSPACES["Display P3"], apply_cctf_decoding=True,
                                    apply_cctf_encoding=True), 0, 1) * 255
    assert np.abs(ours - ref).max() <= 0.5 + 1e-9  # only the final rounding differs
    greys = rgb[len(I.COLOURS):]
    assert (I.srgb8_to_p3_8(greys[None])[0] == greys).all()  # same white and curve: greys unchanged


def test_bradford_matches_colour():
    ref = colour.adaptation.matrix_chromatic_adaptation_VonKries(
        colour.xy_to_XYZ(I.D65), np.array(I.D50_XYZ), transform="Bradford")
    assert np.abs(I.bradford(I.xy_to_XYZ(*I.D65), np.array(I.D50_XYZ)) - ref).max() < 1e-9


@pytest.mark.parametrize("icc,name", [(I.SRGB_ICC, I.SRGB_NAME), (I.P3_ICC, I.P3_NAME)])
def test_icc_profiles_are_read_by_littlecms(icc, name):
    prof = ImageCms.ImageCmsProfile(io.BytesIO(icc))
    assert ImageCms.getProfileDescription(prof).strip() == name
    assert struct.unpack(">I", icc[:4])[0] == len(icc)
    assert icc[36:40] == b"acsp" and icc[12:20] == b"mntrRGB "


def test_own_srgb_profile_agrees_with_littlecms_builtin():
    """Pixels converted from our sRGB profile to LittleCMS's own sRGB stay (almost) unchanged."""
    a = np.stack(np.meshgrid(np.arange(0, 256, 5), np.arange(0, 256, 5), [0, 128, 255]), -1).reshape(1, -1, 3)
    a = a.astype(np.uint8)
    tr = ImageCms.buildTransform(ImageCms.ImageCmsProfile(io.BytesIO(I.SRGB_ICC)), ImageCms.createProfile("sRGB"),
                                 "RGB", "RGB", renderingIntent=1)
    out = np.asarray(ImageCms.applyTransform(Image.fromarray(a, "RGB"), tr)).astype(int)
    assert np.abs(out - a).max() <= 1


def test_p3_profile_inverts_our_conversion_like_the_exact_maths():
    """LittleCMS + our P3 profile must undo srgb8_to_p3_8 exactly as the exact inverse maths does."""
    src = np.array([[c for _, c in I.COLOURS]], dtype=np.uint8)
    p3 = I.srgb8_to_p3_8(src)
    tr = ImageCms.buildTransform(ImageCms.ImageCmsProfile(io.BytesIO(I.P3_ICC)), ImageCms.createProfile("sRGB"),
                                 "RGB", "RGB", renderingIntent=1)
    lcms = np.asarray(ImageCms.applyTransform(Image.fromarray(p3, "RGB"), tr)).astype(int)
    m = np.linalg.inv(I.rgb_to_xyz_matrix(I.SRGB_PRIMARIES)) @ I.rgb_to_xyz_matrix(I.P3_PRIMARIES)
    exact = np.floor(I.srgb_oetf(np.clip(I.srgb_eotf(p3 / 255.0) @ m.T, 0, 1)) * 255 + 0.5).astype(int)
    assert np.abs(lcms - exact).max() <= 1
    assert np.abs(exact - src).max() <= 3  # 8-bit P3 cannot hold every sRGB value exactly


def test_gamma_patch_values():
    # light of the patch = half of white, for each gamma; sRGB from the IEC 61966-2-1 curve
    assert [I.gamma_patch_value(g) for g in I.GAMMAS] == [174, 180, 186, 191, 195, 188]
    for g, v in zip(I.GAMMAS[:-1], [174, 180, 186, 191, 195]):
        assert abs((v / 255) ** g - 0.5) < 0.5 * g / 255  # within half a code value
    assert abs(colour.models.eotf_sRGB(188 / 255) - 0.5) < 0.005


# --- the images themselves ---------------------------------------------------------------------------------------------


def test_levels_image_values(image_set):
    a = image_set["I01_levels_2160p"].rgb
    assert a.shape == (2160, 3840, 3)
    for i, (t, b) in enumerate(zip(image_set["I01_levels_2160p"].notes["top"],
                                   image_set["I01_levels_2160p"].notes["bottom"])):
        x = 32 + i * 384
        assert (a[340:940, x + 20:x + 300] == t).all()
        assert (a[1364:1964, x + 20:x + 300] == b).all()
    assert (a[1000:1100, 100:3700] == 0).all() and (a[2040:2150, 100:3700] == 255).all()


@pytest.mark.parametrize("pid,w,h", [("I02_resolution_2160p", 3840, 2160), ("I03_resolution_1080p", 1920, 1080)])
def test_resolution_image_gratings_and_border(image_set, pid, w, h):
    a = image_set[pid].rgb[..., 0]
    assert a.shape == (h, w)
    assert list(a[h // 2, :8]) == [255, 0, 255, 0, 255, 0, 255, 0]
    s = w / 3840
    block, gap = int(448 * s), int(64 * s)
    x, y = (w - (5 * block + 4 * gap)) // 2, h // 2 - block // 2
    g = a[y:y + block, x:x + block]
    assert (g[:, 0::2] == 255).all() and (g[:, 1::2] == 0).all()
    c = a[y:y + block, x + 4 * (block + gap):x + 5 * block + 4 * gap]
    assert (c[0::2, 0::2] == 255).all() and (c[0::2, 1::2] == 0).all() and (c[1::2, 0::2] == 0).all()
    assert set(np.unique(image_set[pid].rgb[y:y + block, x:x + 5 * block + 4 * gap])) == {0, 255}


@pytest.mark.parametrize("pid,w", [("I04_gamma_2160p", 3840), ("I05_gamma_1080p", 1920)])
def test_gamma_image_patches(image_set, pid, w):
    a = image_set[pid].rgb[..., 0]
    h = a.shape[0]
    s = w / 3840
    tile, gap = int(512 * s), int(64 * s)
    x0, y0 = (w - (len(I.GAMMAS) * tile + (len(I.GAMMAS) - 1) * gap)) // 2, h // 2 - tile // 2
    for i, v in enumerate(image_set[pid].notes["patch_values"]):
        x = x0 + i * (tile + gap)
        q = tile // 4
        assert (a[y0 + q + 2:y0 + 3 * q - 2, x + q + 2:x + 3 * q - 2] == v).all()
        surround = a[y0:y0 + q - 1, x:x + tile]
        assert (surround[0::2] == 255).all() and (surround[1::2] == 0).all()  # mean light = half of white


def test_colour_images_are_the_same_picture(image_set):
    s, p = image_set["I06_colour_srgb"], image_set["I07_colour_p3_icc"]
    assert s.icc_name == I.SRGB_NAME and p.icc_name == I.P3_NAME
    patch = (slice(400, 780), slice(0, 3840))
    assert (I.srgb8_to_p3_8(s.rgb[patch]) == p.rgb[patch]).all()
    assert (s.rgb[400:800, 400] != p.rgb[400:800, 400]).any()


def test_png_is_reproducible(image_set):
    ip = image_set["I03_resolution_1080p"]
    assert ip.png_bytes() == ip.png_bytes()


# --- the image checks can fail -----------------------------------------------------------------------------------------


def _rechunk(data: bytes, edit) -> bytes:
    out = data[:8]
    for kind, body in edit(I.png_chunks(data)):
        out += struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body) & 0xFFFFFFFF)
    return out


@pytest.fixture(scope="module")
def small():
    return I.image_resolution(1920, 1080, "T03", "T03")


def test_good_png_passes(small):
    assert I.check_png(small, small.png_bytes(), _ffmpeg_png)["passed"]


def test_check2_rejects_one_wrong_pixel(small):
    bad = small.rgb.copy()
    bad[540, 960, 1] ^= 1
    buf = io.BytesIO()
    Image.fromarray(bad).save(buf, "PNG", icc_profile=small.icc)
    r = I.check_png(small, buf.getvalue(), _ffmpeg_png)
    assert not r["check2"] and not r["passed"] and r["check3"]


def test_check2_rejects_an_undecodable_file(small):
    data = bytearray(small.png_bytes())
    data[len(data) // 2] ^= 0xFF
    with pytest.raises(AssertionError, match="CRC"):
        I.check_png(small, bytes(data), _ffmpeg_png)


@pytest.mark.parametrize("edit,why", [
    (lambda ch: [c for c in ch if c[0] != b"iCCP"], "no profile"),
    (lambda ch: ch[:1] + [(b"gAMA", struct.pack(">I", 45455))] + ch[1:], "gAMA chunk"),
    (lambda ch: ch[:1] + [(b"tEXt", b"Software\0x")] + ch[1:], "text chunk"),
])
def test_check3_rejects_metadata_changes(small, edit, why):
    r = I.check_png(small, _rechunk(small.png_bytes(), edit), _ffmpeg_png)
    assert r["check2"] and not r["check3"], why


def test_check3_rejects_the_wrong_profile(small):
    buf = io.BytesIO()
    Image.fromarray(small.rgb).save(buf, "PNG", icc_profile=I.P3_ICC)
    r = I.check_png(small, buf.getvalue(), _ffmpeg_png)
    assert r["check2"] and not r["icc_matches"] and not r["check3"]


def test_check3_rejects_16_bit(small):
    buf = io.BytesIO()
    Image.fromarray(small.rgb[..., 0].astype(np.uint16) * 257).save(buf, "PNG")
    r = I.check_png(small, buf.getvalue(), _ffmpeg_png)
    assert not r["passed"]


def test_check3_rejects_the_wrong_size(small):
    buf = io.BytesIO()
    Image.fromarray(small.rgb[:, :1918]).save(buf, "PNG", icc_profile=small.icc)
    r = I.check_png(small, buf.getvalue(), _ffmpeg_png)
    assert r["size"] == [1918, 1080] and not r["check3"] and not r["check2"]
