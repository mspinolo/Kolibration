# Kolibration pattern set `images` — verification report

Generated: 2026-12-07 21:51 UTC

**Overall: PASS**

- Check 1 (maths vs colour-science and published values, spec consistency, self-tests of the checks): **PASS** — 2191 passed, 2 warnings in 23.03s

| Pattern | Format | Check 2 decoded values | Check 3 metadata | Max error (level / detail) | Decoders bit-identical |
|---|---|---|---|---|---|
| I01_levels_2160p.png | 3840x2160 8-bit png-srgb | PASS | PASS | 0 / 0 | yes (Pillow, FFmpeg) |
| I02_resolution_2160p.png | 3840x2160 8-bit png-srgb | PASS | PASS | 0 / 0 | yes (Pillow, FFmpeg) |
| I03_resolution_1080p.png | 1920x1080 8-bit png-srgb | PASS | PASS | 0 / 0 | yes (Pillow, FFmpeg) |
| I04_gamma_2160p.png | 3840x2160 8-bit png-srgb | PASS | PASS | 0 / 0 | yes (Pillow, FFmpeg) |
| I05_gamma_1080p.png | 1920x1080 8-bit png-srgb | PASS | PASS | 0 / 0 | yes (Pillow, FFmpeg) |
| I06_colour_srgb.png | 3840x2160 8-bit png-srgb | PASS | PASS | 0 / 0 | yes (Pillow, FFmpeg) |
| I07_colour_p3_icc.png | 3840x2160 8-bit png-display-p3 | PASS | PASS | 0 / 0 | yes (Pillow, FFmpeg) |

- `Kolibration-images.zip` contains exactly the checked files: **yes**

Check 2 decodes every PNG with Pillow and with FFmpeg and requires every pixel of both to
equal the reference image. Check 3 reads the PNG structure: size, 8-bit RGB, chunk CRCs,
exactly one iCCP chunk equal to the expected profile, no gAMA/cHRM/sRGB/text/time chunks.
Full details: `report.json`.
