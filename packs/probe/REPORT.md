# Kolibration pattern set `probe` — verification report

Generated: 2026-12-07 21:40 UTC

**Overall: PASS**

- Check 1 (maths vs colour-science and published values, spec consistency, self-tests of the checks): **PASS** — 2191 passed, 2 warnings in 21.37s

| Pattern | Format | Check 2 decoded values | Check 3 metadata | Max error (level / detail) | Decoders bit-identical |
|---|---|---|---|---|---|
| P01_sdr_levels_2160p.mp4 | 3840x2160 8-bit sdr-2160p | PASS | PASS | 0 / 0 | yes (openh264 (Cisco)) |
| P02_sdr_geometry_2160p.mp4 | 3840x2160 8-bit sdr-2160p | PASS | PASS | 0 / 0 | yes (openh264 (Cisco)) |
| P03_sdr_geometry_1080p.mp4 | 1920x1080 8-bit sdr-1080p | PASS | PASS | 0 / 0 | yes (openh264 (Cisco)) |
| P04_hdr10_levels_2160p.mp4 | 3840x2160 10-bit hdr10-2160p | PASS | PASS | 0 / 0 | yes (libde265 (C path)) |
| P05_cadence_1080p.mp4 | 1920x1080 8-bit sdr-1080p | PASS | PASS | 0 / 0 | yes (openh264 (Cisco)) |

Check 2 decodes every frame with FFmpeg and with an independent decoder (openh264 for
H.264, libde265 C path for HEVC), requires both outputs to be bit-identical, for HEVC
also requires every decoded picture to match the encoder's MD5 picture-hash SEI, and
compares every measured pixel (luma and chroma) with the reference frames:
zero tolerance for flat level regions, explicit tolerance for fine detail, 0 in this set.
Check 3 verifies container/stream metadata (ffprobe, MediaInfo), hardware-friendly
profile and level, keyframe count and, for HDR10, the ST 2086 and MaxCLL/MaxFALL SEI
messages in front of every keyframe. Full details: `report.json`.
