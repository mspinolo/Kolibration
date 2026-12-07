# Kolibration pattern set `sdr` — verification report

Generated: 2026-12-07 21:43 UTC

**Overall: PASS**

- Check 1 (maths vs colour-science and published values, spec consistency, self-tests of the checks): **PASS** — 2191 passed, 2 warnings in 22.62s

| Pattern | Format | Check 2 decoded values | Check 3 metadata | Max error (level / detail) | Decoders bit-identical |
|---|---|---|---|---|---|
| S02_sdr_pluge_2160p.mp4 | 3840x2160 8-bit sdr-2160p | PASS | PASS | 0 / 0 | yes (openh264 (Cisco)) |
| S03_sdr_white_clipping_2160p.mp4 | 3840x2160 8-bit sdr-2160p | PASS | PASS | 0 / 0 | yes (openh264 (Cisco)) |
| S04_sdr_colour_bars_2160p.mp4 | 3840x2160 8-bit sdr-2160p | PASS | PASS | 0 / 0 | yes (openh264 (Cisco)) |
| S07_sdr_grey_steps_2160p.mp4 | 3840x2160 8-bit sdr-2160p | PASS | PASS | 0 / 0 | yes (openh264 (Cisco)) |
| S08_sdr_saturation_2160p.mp4 | 3840x2160 8-bit sdr-2160p | PASS | PASS | 0 / 0 | yes (openh264 (Cisco)) |
| S09_sdr_uniformity_2160p.mp4 | 3840x2160 8-bit sdr-2160p | PASS | PASS | 0 / 0 | yes (openh264 (Cisco)) |
| S11_sdr_eye_gamma_2160p.mp4 | 3840x2160 8-bit sdr-2160p | PASS | PASS | 0 / 0 | yes (openh264 (Cisco)) |

Check 2 decodes every frame with FFmpeg and with an independent decoder (openh264 for
H.264, libde265 C path for HEVC), requires both outputs to be bit-identical, for HEVC
also requires every decoded picture to match the encoder's MD5 picture-hash SEI, and
compares every measured pixel (luma and chroma) with the reference frames:
zero tolerance for flat level regions, explicit tolerance for fine detail, 0 in this set.
Check 3 verifies container/stream metadata (ffprobe, MediaInfo), hardware-friendly
profile and level, keyframe count and, for HDR10, the ST 2086 and MaxCLL/MaxFALL SEI
messages in front of every keyframe. Full details: `report.json`.
