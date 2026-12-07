# Kolibration pattern set `hdr` — verification report

Generated: 2026-12-07 21:51 UTC

**Overall: PASS**

- Check 1 (maths vs colour-science and published values, spec consistency, self-tests of the checks): **PASS** — 2191 passed, 2 warnings in 22.03s

| Pattern | Format | Check 2 decoded values | Check 3 metadata | Max error (level / detail) | Decoders bit-identical |
|---|---|---|---|---|---|
| H02_hdr10_pluge_2160p.mp4 | 3840x2160 10-bit hdr10-2160p-md1000 | PASS | PASS | 0 / 0 | yes (libde265 (C path)) |
| H04_hdr10_highlights_md1000_2160p.mp4 | 3840x2160 10-bit hdr10-2160p-md1000 | PASS | PASS | 0 / 0 | yes (libde265 (C path)) |
| H04_hdr10_highlights_md4000_2160p.mp4 | 3840x2160 10-bit hdr10-2160p-md4000 | PASS | PASS | 0 / 0 | yes (libde265 (C path)) |
| H04_hdr10_highlights_md10000_2160p.mp4 | 3840x2160 10-bit hdr10-2160p-md10000 | PASS | PASS | 0 / 0 | yes (libde265 (C path)) |
| H06_hdr10_grey_steps_2160p.mp4 | 3840x2160 10-bit hdr10-2160p-md1000 | PASS | PASS | 0 / 1 | yes (libde265 (C path)) |
| H07_hdr10_gamut_2160p.mp4 | 3840x2160 10-bit hdr10-2160p-md1000 | PASS | PASS | 0 / 0 | yes (libde265 (C path)) |
| H09_hdr10_channel_clipping_2160p.mp4 | 3840x2160 10-bit hdr10-2160p-md1000 | PASS | PASS | 0 / 0 | yes (libde265 (C path)) |

Check 2 decodes every frame with FFmpeg and with an independent decoder (openh264 for
H.264, libde265 C path for HEVC), requires both outputs to be bit-identical, for HEVC
also requires every decoded picture to match the encoder's MD5 picture-hash SEI, and
compares every measured pixel (luma and chroma) with the reference frames:
zero tolerance for flat level regions, explicit tolerance for fine detail: H06_hdr10_grey_steps_2160p `ramp` ±1, 0 elsewhere.
Check 3 verifies container/stream metadata (ffprobe, MediaInfo), hardware-friendly
profile and level, keyframe count and, for HDR10, the ST 2086 and MaxCLL/MaxFALL SEI
messages in front of every keyframe. Full details: `report.json`.
