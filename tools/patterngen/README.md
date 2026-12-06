# Kolibration pattern generator

Generates the Kolibration test pattern videos and verifies them with the
**triple check** described in [docs/PLAN.md](../../docs/PLAN.md#52-triple-check-plus-field-validation).

Patterns are drawn directly in narrow-range Y'CbCr code values (no colour
conversion at encode time), encoded with x264 (SDR) or x265 (HDR10), and only
released if all three automated checks pass.

## Requirements

- Python ≥ 3.11 with the packages in `requirements.txt`
- FFmpeg with `libx264` and `libx265`
- MediaInfo
- libde265 command-line decoder (`dec265`, Debian/Ubuntu: `libde265-examples`)
- openh264 development files (Debian/Ubuntu: `libopenh264-dev`) and a C compiler

```sh
pip install -r requirements.txt
./build_decoders.sh
```

## Usage

```sh
# Generate the videos and the reference frames
python -m kolibration_patterngen generate --set probe --out out/probe

# Run Check 1 (pytest) + Check 2 + Check 3, write REPORT.md, report.json, SHA256SUMS
python -m kolibration_patterngen verify --set probe --out out/probe

# Phase 2 SDR calibration patterns (S02-S11, colour patches measured in Y, Cb and Cr)
python -m kolibration_patterngen generate --set sdr --out out/sdr
python -m kolibration_patterngen verify --set sdr --out out/sdr

# Phase 2 HDR10 patterns (HEVC Main10, PQ, ST 2086 metadata; H04 in three metadata versions)
python -m kolibration_patterngen generate --set hdr --out out/hdr
python -m kolibration_patterngen verify --set hdr --out out/hdr

# Test images for photos and slideshows (PNG) and Kolibration-images.zip
python -m kolibration_patterngen generate --set images --out out/images
python -m kolibration_patterngen verify --set images --out out/images
```

For the image set the checks are: **Check 1** compares the colour maths (primary matrices, sRGB curve,
sRGB → Display P3, Bradford adaptation, gamma patch values) with colour-science, and the generated ICC
profiles with LittleCMS; **Check 2** decodes every PNG with Pillow and with FFmpeg, and every pixel of both
must equal the reference image; **Check 3** reads the PNG structure (size, 8-bit RGB, chunk CRCs, exactly one
iCCP chunk equal to the expected profile, no gAMA/cHRM/sRGB/text/time chunks). `tests/test_images.py` also
proves that a wrong pixel, a missing or wrong profile, extra chunks, the wrong size or a 16-bit file are
rejected.

`verify` exits with a non-zero status if any check fails.

## The three checks

1. **Check 1 — maths and specs** (`tests/`): the generator's PQ and quantisation
   maths is compared with the independent `colour-science` library and with
   published anchor values; pattern specs are checked for internal
   consistency. `tests/test_checks_catch_errors.py` also proves that Checks 2
   and 3 reject deliberately damaged videos.
2. **Check 2 — decoded bitstream**: every frame is decoded by FFmpeg and by an
   independent decoder (openh264 for H.264; libde265 without SIMD for HEVC).
   Both outputs must be bit-identical; for HEVC every decoded picture must also
   match the MD5 picture hash that the encoder writes into the stream; and
   every measured pixel must match the reference frame: zero tolerance for flat
   level regions, explicit tolerance for fine detail.
3. **Check 3 — metadata and conformance**: ffprobe and MediaInfo fields
   (codec, profile, level, bit depth, range, primaries, transfer, matrix, frame
   rate, frame count), keyframe count, and for HDR10 the ST 2086 mastering
   display and MaxCLL/MaxFALL SEI messages in front of every keyframe.

## Encoding notes

- Profiles stay hardware-decodable: H.264 High and HEVC Main10, levels ≤ 5.1.
  Lossless modes are not used because they need profiles that players rarely
  decode in hardware.
- Very fine quantisation (x264 QP 1 without trellis/deadzone, x265 QP 0 without
  RDOQ, SAO, AQ or psycho-visual tuning) keeps flat areas and 1-pixel detail
  exact after decoding.
- Flashing patterns place a keyframe at every state change, so no frame is
  predicted from the opposite state (that prediction left ±1–2 code errors in
  the first HDR10 attempt, caught by Check 2).
- No B-frames; 23.976 fps; neutral chroma for grey patterns.

## Licences

- Code: GPL-3.0 (see repository `LICENSE`).
- Generated pattern videos and test images: CC0 1.0 (see repository `LICENSES/CC0-1.0.txt`).
- `kolibration_patterngen/fonts/DejaVuSans.ttf`: Bitstream Vera / DejaVu
  licence, see `kolibration_patterngen/fonts/LICENSE-DejaVu.txt`.
