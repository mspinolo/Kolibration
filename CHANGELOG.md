# Changelog

All notable changes to the Kolibration add-on (`plugin.video.kolibration`) are recorded here.
The repository add-on (`repository.kolibration`) has its own version in its `addon.xml`.

## [0.6.0] - 2026-12-07
### Changed
- The add-on is now a simple TV setup instead of a series of tests with a report. *Set up my TV* walks
  through every picture setting in order: picture mode; automatic adjustments off (room-light sensor,
  energy saving, dynamic contrast, HDR+ Mode...); processing off (noise reduction, Film Mode...); motion;
  HDMI black level (P01); picture size (P02); backlight; brightness (PLUGE S02); contrast (S03); sharpness
  (P02); colour and tint (S04 with blue-only mode); colour tone (S07); gamma (S11); colour space, white
  balance and local dimming. Each step shows where the setting is on the TV, the value to start from and
  why, and plays its pattern with a one-line hint; Back returns to the step. *TV settings one by one*
  opens a single step.
- TV profiles rewritten with recommended values: Samsung The Frame 2019 (from a 2019 Samsung e-Manual of
  the same platform and Samsung support pages), LG OLED G6 2026 (menu names of the 2025-2026 LG OLEDs),
  generic TV. None is confirmed on the TV yet.
- Only the patterns the setup uses are downloaded: P01 and P02 from the probe pack, S02, S03, S04, S07 and
  S11 from the SDR pack.
### Removed
- The probe, Phase 2 SDR and HDR10 and photo/slideshow menus, the questions after each pattern, *Results*
  and the *Ask what you saw* setting; the separate *Where to find the TV settings* page and the TV
  preparation checklist (both are now setup steps). The HDR10 and image packs are still generated and
  published for later use.

## [0.5.1] - 2026-12-07
### Fixed
- Pressing Back on the first question after a pattern or image saved an entry with every answer "not
  answered", which replaced the earlier real answers in *Results* (only the latest entry per pattern is
  shown). Now nothing is recorded and the other questions are not asked; Back on a later question still
  records that one as not answered.
- `results.txt` contained Kodi's `[B]...[/B]` markup; it is now plain text.
- H04: the answer list missed five patch values (1100, 1300, 1400, 3000, 6000 cd/m²). S02: the answer
  "16" (the black background itself) is gone. P04 writes cd/m² like the other patterns.
- Settings named after the old single pack: now *Probe / SDR / HDR pattern folder and address* and *Test
  image folder and address*; the *Phase 1* category is *Results*; folder errors no longer speak of "the
  pattern folder"; P02 refers to *Support info* for the HDMI mode.
- *Support info* shows the folder of every pack, not only the probe folder (useful with local folders).
- *Download or update all the pattern packs*: one notification at the end instead of one per pack; with
  local folders it says there is nothing to download.
- Pattern generator: the verification report stated "tolerance 0 in this set" also for the HDR set (H06
  ramp ±1) and described video decoders in the image report; the manifest labelled I07 as sRGB and left out
  the chroma of colour regions; Check 2 leaked a file handle per pattern.

## [0.5.0] - 2026-12-06
### Added
- *Phase 2: HDR10 calibration patterns* (3840x2160, 23.976 fps, BT.2020, PQ, 10 bit, HEVC Main10 with
  ST 2086 / CTA-861.3 metadata), generated and verified like the other packs: H02 HDR PLUGE (ITU-R BT.2111
  levels 48/64/80/99, reference white 203 cd/m² per ITU-R BT.2408, steps 64-99 with cd/m²), H04 highlights
  100-10000 cd/m² in three files that differ only in metadata (mastering peak and MaxCLL 1000, 4000, 10000),
  H06 PQ grey steps and ramp, H07 the same colours with BT.709, P3 and BT.2020 primaries, H09 highlight
  clipping per colour.
- Pattern generator: HDR maths checked against colour-science and the BT.709 -> BT.2020 matrix of ITU-R
  BT.2087. Check 2 keeps zero tolerance on every patch; the PQ ramp of H06 allows ±1 code (x265 at QP 0
  is near-lossless).
- Samsung profile: HDR+ Mode, ST.2084 level and Colour Space (menu paths from Samsung e-Manuals, not yet
  checked on the owner's TV). The pack is published under `packs/hdr/`; new settings for its address and
  local folder.

## [0.4.0] - 2026-12-06
### Added
- *Phase 2: SDR calibration patterns* (3840x2160, 23.976 fps, BT.709, 8 bit), generated and verified like the
  probe set (Check 2 with zero tolerance, chroma included): S02 PLUGE (ITU-R BT.814 levels 12/16/20 and +4 %
  = 25, white patch, steps 12-25), S03 white clipping in grey, red, green and blue (bars 216-254 on 235),
  S04 75 % colour bars with the reverse blue bars for blue-only mode, S07 grey steps (10 %), near-black steps
  (1 %) and a continuous ramp, S08 saturation steps for six colours, S09 uniformity (5 % then 50 % grey),
  S11 gamma by eye for video (1.8-2.6). Instructions, TV menu paths, Kodi settings and questions for each.
- Pattern generator: colour patches (R'G'B' to Y'CbCr, BT.709 and BT.2020, checked against colour-science),
  chroma measured by Check 2; new self-test proving a one-code chroma error is caught.
- The pack is published under `packs/sdr/`; *Download or update the pattern pack* downloads it too. New
  settings: calibration pattern address and folder.
### Not yet
- HDR10 variants (metadata 1000/4000/10000 cd/m², gamut, per-channel clipping) move to 0.5.0.

## [0.3.0] - 2026-12-06
### Added
- *Photo and slideshow test images* (I01-I07, PNG, sRGB, full range), generated and verified by the pattern
  generator (`--set images`: maths against colour-science and LittleCMS, every pixel decoded by Pillow and
  FFmpeg, PNG structure and colour profile): levels on black and white, resolution gratings at 3840x2160 and
  1920x1080, gamma by eye at both sizes, colour patches and ramps in sRGB and the same picture in Display P3
  with an embedded ICC profile (shows whether a viewer applies colour profiles).
- The images open in Kodi's picture viewer (`ShowPicture`), or all together in a slideshow in a fixed order
  (`SlideShow(...,notrandom)`, the Randomise setting is not changed). Instructions name the Kodi settings that
  matter for pictures (interface resolution, pan and zoom effects, high quality downscaling).
- Questions when an image is closed, saved in *Results* with the HDMI mode captured while it was shown.
- The image pack is published on the repository branch (`packs/images/`, with `Kolibration-images.zip` for
  photo servers such as PhotoPrism) and attached to the release. *Download or update the pattern pack*
  downloads both packs. New settings: image pack address, local image folder.
### Changed
- *Phase 1 results* is now *Results* (probe patterns and test images).

## [0.2.0] - 2026-12-06
### Added
- P05 cadence pattern (1920x1080, 23.976 fps): a bar moving one step per frame and a 12-box ticker. An
  irregular long-short rhythm shows 3:2 pulldown, i.e. Kodi did not switch the output to 23.976 Hz.
- *Prepare the TV first*: a checklist (picture mode, ambient light sensor, dynamic contrast, motion
  interpolation, HDMI settings, picture size) with the menu paths of the chosen TV.
- *Phase 1 results*: when a probe pattern stops, a few quick questions (setting *Ask what you saw when a
  pattern stops*). The answers are saved with the real HDMI mode recorded while the pattern played (Intel
  GPUs) and the Kodi settings check, in `results.json` and as readable text in `results.txt` in the add-on's
  data folder. Context menu: *Clear the results*.
- A one-line hint when a pattern starts.
### Changed
- Instructions rewritten with the same structure for every pattern: what it is for, what you should see,
  what to adjust, where on your TV, what to write down, common mistakes.
- TV profiles list one entry per setting (brightness, contrast, sharpness, ...), so each pattern shows only
  the settings it needs.

## [0.1.2] - 2026-12-06
### Fixed
- The service declaration in `addon.xml` had a `start="login"` attribute that the Kodi Omega add-on schema does
  not allow (kodi-addon-checker failed in CI). Kodi starts services at login anyway: no change in behaviour.
  A new offline test runs the checker's schema validation, so this is caught before CI.

## [0.1.1] - 2026-12-06
### Fixed
- Leaving a pattern with Back left it playing in the background, in a loop: the TV stayed in the pattern's
  video mode (4K 23.976 Hz, HDR after the HDR10 pattern) and Kodi's menu looked far too bright, with wrong
  colours. A new background service now stops a pattern about one second after its full-screen view is left.
- 0.1.0 looped patterns with Kodi's "repeat one" (`PlayerControl(RepeatOne)`), a playlist setting that also
  affects the user's other videos. Patterns are now looped by the service (seek to the start just before the
  end) and Kodi's repeat mode is never changed.

## [0.1.0] - 2026-12-06
First version, for Phase 1 of the plan (checking the playback chain before calibrating).
- Phase 1 probe patterns: SDR levels 2160p, SDR geometry 2160p and 1080p, HDR10 levels 2160p.
  Each shows its instructions, then plays in a loop (repeat one).
- The patterns are downloaded from the Kolibration repository (`repo` branch, `packs/probe/`) and verified
  with SHA-256 before use; a local or network folder with a SHA256SUMS file can be used instead.
- *Check Kodi settings*: refresh-rate switching, whitelist (missing 23.976 Hz modes, 4096x2160 modes),
  3:2 pulldown and double refresh rates, limited colour range, dithering, menu resolution, each with the
  place in Kodi's settings where it is changed and the settings level needed to see it.
- *Where to find the TV settings*: menu paths for the Samsung The Frame 2019 (to be confirmed on the TV),
  a placeholder for the LG OLED evo G6 2026 and a generic profile.
- *Support info*: versions, pattern pack status and, on Intel GPUs with debugfs, the real HDMI output mode
  (resolution, refresh rate, bits per channel, dithering, pixel clock).
