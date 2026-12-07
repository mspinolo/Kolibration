# Kolibration — knowledge base

Technical facts gathered while building the project. **[verified]** = run or checked by the session that
wrote it; **[source]** = taken from documentation or forum posts, not yet tested here; **[unverified]** =
assumption that needs real Kodi or real hardware.

## 1. Kodi facts used by the add-on
- **[source]** Kodi 21 setting locations (Kodi wiki, Settings/System/Display and Settings/Player/Videos):
  *Use limited colour range (16-235)*, *Whitelist*, *Dithering* are in Settings > System > Display at level
  Expert; *Adjust display refresh rate* is in Settings > Player > Videos at level Standard, options Off /
  Always / On start/stop / On start. Stored in `resources/data/kodi_settings.json`.
- **[verified, owner's Kodi]** Setting ids and values from `guisettings.xml` (2026-12-06):
  `videoplayer.adjustrefreshrate` = 2 (On start/stop), `videoscreen.whitelist` = comma-separated mode ids
  such as `0384002160023.97602pstd` (`%05i%05i%09.5f` + `pstd`/`istd`), `videoscreen.limitedrange`,
  `videoscreen.whitelistpulldown`, `videoscreen.whitelistdoublerefreshrate`, `videoscreen.screenmode`.
- **[unverified]** Through JSON-RPC `Settings.GetSettingValue` the whitelist is expected as a list of
  strings; `kodi_check` also accepts the comma-separated form. `videoscreen.dither` may not exist on every
  platform: it is optional and skipped when unreadable.
- **[unverified]** A non-folder plugin item without `IsPlayable` is run as a script (`handle = -1`). If Kodi
  opens it as a directory instead, the add-on closes it with `endOfDirectory(succeeded=False)`.
- **[owner report, 2026-12-06]** With 0.1.0, after playing patterns and leaving them, Kodi's menu was very
  bright with wrong colours. Cause (deduced from the code, consistent with LibreELEC forum reports that the
  display stays in HDR while Kodi is still in a playback state): leaving with Back keeps the video playing in
  the background, and 0.1.0 looped it forever with `PlayerControl(RepeatOne)`, so the TV stayed in the
  pattern's mode (4K 23.976 Hz, HDR after P04). `RepeatOne` is also a playlist setting that can affect the
  user's other videos.
- **[unverified in real Kodi]** Since 0.1.1 the plugin no longer changes the repeat mode: it writes the
  pattern path to the Home-window property `kolibration.pattern`, and the service (`service.py`,
  `resources/lib/guard.py`) seeks back to 0 just before the end and stops playback about 1 s after the
  full-screen video is left (`VideoPlayer.IsFullscreen | Window.IsActive(fullscreenvideo)`). To confirm in the
  field: no visible glitch at the loop point, OSD and info dialogs do not stop the pattern, Back stops it.
- **[unverified in real Kodi]** 0.2.0: the guard also emits CAPTURE (3 s of full-screen playback: the
  service reads i915 debugfs once) and ASK (the pattern was watched and then stopped, by Stop, by Back or at
  an error; not when another video takes over or playback never started). The service then asks the
  pattern's questions with `Dialog().select/multiselect` and saves `results.json` / `results.txt` in the
  add-on data folder (`/storage/.kodi/userdata/addon_data/plugin.video.kolibration/` on LibreELEC, reachable
  over the LibreELEC SMB share *Userdata*).
- **[unverified]** Whether 0.1.0's `RepeatOne` persists across Kodi restarts (Kodi stores playlist repeat
  states). If a normal video restarts at its end, set repeat off in the player OSD.
- **[source]** Kodi 21 picture settings (Kodi wiki, Settings/Player/Pictures): *Amount of time to display
  each image* (Basic), *Use pan and zoom effects* (Standard), *Randomise* (Basic), *High quality
  downscaling* (Standard), all in Settings > Player > Pictures. Only `slideshow.staytime` is confirmed as a
  setting id (forum post quoting settings.xml); the keys `slideshow.displayeffects` and
  `slideshow.highqualitydownscaling` in `kodi_settings.json` are **[unverified]** and only used to show the
  name and path, never read through JSON-RPC.
- **[source]** Builtins (Kodi wiki, List of built-in functions): `ShowPicture(picture)` (v13+) opens one
  picture; `SlideShow(dir[,recursive][,[not]random][,pause][,beginslide=...])`, where `random`/`notrandom`
  override the Randomise setting for that slideshow only. Kolibration 0.3.0 uses only these two builtins
  (enforced by `tests/test_static.py`).
- **[source]** Kodi's slideshow crops pictures whose aspect ratio differs from the screen's by up to 20 %
  (advancedsettings `slideshow/blackbarcompensation`); the test images are exactly 16:9, so it does not apply.
- **[unverified in real Kodi]** 0.3.0: the service treats a property with `"kind": "image"` as a picture: it
  watches `Window.IsActive(slideshow)` (picture viewer, window 12007), captures the HDMI mode after 3 s and
  asks the image's questions 1 s after the viewer closes. Moving to the next picture in the viewer is
  assumed not to close the window even briefly (a short gap under 1 s is tolerated).
- **[source]** Kodi trademark policy: no "Kodi" in the name of add-ons or add-on repositories not hosted in
  the official repository; a notice that Kodi is a trademark of the XBMC Foundation.

## 2. The Beelink Gemini N (Intel N4100) with LibreELEC 12.2.1
- **[verified, owner's box]** `i915_display_info` (debugfs) shows the real HDMI mode: GUI at 1920x1080 60 Hz,
  `bpp=36` (12 bit per channel), `dither=no`, `port_clock=222750`. The TV offers 3840x2160 at 23.976–60 Hz.
  A copy is in `tests/data/i915_beelink_1080p60.txt`; `resources/lib/hdmi.py` parses it.
- **[source, LibreELEC forum]** Gemini Lake has native HDMI 2.0; the Intel driver sends RGB (no 4:2:2) and
  normally limited range to a TV; 4K at 24/25/30 Hz can be 12-bit, 4K 50/60 Hz only 8-bit. Hence all patterns
  are 23.976 fps.
- **[unverified]** Whether Kodi (running as root) can read debugfs without mounting it first.

## 3. The Kodi repository
- Same design as the owner's kodiprism project: `repository.kolibration/addon.xml` points at
  `https://raw.githubusercontent.com/mspinolo/Kolibration/repo/` (`addons.xml`, `addons.xml.md5`,
  `<id>/<id>-<version>.zip`, artwork). The `repo` branch is one orphan commit, force-pushed by `repo.yml`.
- Differences from kodiprism: `release.yml` also runs on pushes to `main` that change the add-on's
  `addon.xml` and creates the release when the tag does not exist yet (cloud agent sessions cannot push tags
  or create releases); `repo.yml` also generates the probe pattern pack, runs the triple check and publishes
  it under `packs/probe/` (plus `SHA256SUMS`, `REPORT.md`, `manifest.json`, the CC0 text).
- **[unverified]** raw.githubusercontent.com may cache for a few minutes after a publication.
- **[verified, 2026-12-06]** First publication: push of 0.1.0 to `main` -> Release run 47640673143 created
  v0.1.0 (assets: the add-on zip and `repository.kolibration-1.0.0.zip`) and published the `repo` branch;
  CI run 47640673050 green (tests on Python 3.8/3.11/3.13, coverage, lint, `kodi-addon-checker --branch omega`
  for both add-ons, pattern triple check). Downloaded from raw.githubusercontent.com: `addons.xml.md5` matches
  `addons.xml`, both zips and the artwork are served, `packs/probe/SHA256SUMS` matches the four videos, and
  `packs.download()` fetched and verified the pack from the real address.
- **[verified, 2026-12-06]** The pattern videos encoded on the GitHub runner are **not byte-identical** to the
  ones encoded in the agent sandbox (same FFmpeg 6.1.1 package, different hardware), but both pass the triple
  check: the published files were re-checked in the sandbox (Checks 2 and 3) with zero error, bit-identical
  decoders and matching HEVC picture hashes. Consequence: hashes are only meaningful per publication; the
  add-on always verifies against the `SHA256SUMS` published with the files.

## 4. How the add-on tests are organised [verified]
- `tests/kodi_mocks.py` installs fake `xbmc*` modules (settings, dialogs, playlist, player that "starts"
  after N checks, JSON-RPC backed by a dict); `tests/support.py` runs a local HTTP server that serves a fake
  pattern pack and can corrupt, truncate, delay or 404 single files, or send a hostile `SHA256SUMS`.
- Independence: every test passes alone in its own process (100/100) and in shuffled orders
  (`KOLIBRATION_SHUFFLE=<seed>`).
- Mutation checks: six injected bugs on 0.1.0, each caught: download without hash check, `/` accepted
  in `SHA256SUMS` names, 4096x2160 modes not flagged, no repeat-one, local folder not verified, stale
  `SHA256SUMS` kept during an update (this one survived at first and led to
  `test_cancelled_update_leaves_no_stale_sums`). On 0.1.1, eleven mutants, all caught, including: the plugin
  not handing the pattern to the service, the guard never stopping or never looping, the service ignoring
  STOP, the guard touching the user's own videos, and the plugin calling Kodi's repeat again. On 0.2.0,
  seventeen mutants, all caught, adding: questions after another video, no questions after Stop, HDMI mode
  never captured, questions asked when disabled, instructions without the TV section, a cancelled answer
  recorded as an answer, results growing without limit. On 0.3.0, fourteen mutants on the image features,
  all caught: slideshow without `notrandom`, no questions after closing an image, questions without the 1 s
  grace, guard state kept across targets, image pack read from the probe address or the probe folder, picture
  viewer not watched, results without the images, images sent to the video player, no guard property, no
  Kodi section in the instructions, no image pack status, HDMI mode never captured for images, the second
  pack downloaded after the first failed. In the generator, five mutants on `images.py`; the PNG size check
  survived at first and led to `test_check3_rejects_the_wrong_size`. On 0.4.0, six generator mutants (BT.709
  Kb, PLUGE +2 % value, chroma not drawn, chroma not validated, gamma exponent, Cr divisor) and five add-on
  mutants (SDR pack address or folder, SDR pack missing from the catalogue, SDR menu showing the probe list,
  no SDR status in Support info): all caught. On 0.5.0, five add-on mutants (HDR pack address or folder,
  HDR pack missing from the catalogue, HDR menu showing the SDR list, no HDR status) and five generator
  mutants (see the 0.5.0 commit): all caught.
- `tools/test_zip.py` reruns the functional tests against the unpacked release zip
  (`KOLIBRATION_ADDON_DIR`) and checks that no pattern video is inside the zip.
- `kodi-addon-checker` hung in the sandbox (it downloads the official lists): CI only. Its **schema
  validation works offline**: `tests/test_static.py::test_addon_xml_passes_the_checker_schema_validation`
  runs it (skipped when the checker is not installed). **[verified]** The Omega schema for `xbmc.service`
  allows only `point`, `id`, `name`, `library`: `start="login"` made 0.1.1 fail the checker (CI run
  47671109006); fixed in 0.1.2.

## 5. Pattern generator
- **[verified]** Image pack (`--set images`): colour-science's sRGB matrix is the 4-decimal one published in
  IEC 61966-2-1, ours is the exact normalised primary matrix (difference < 5e-5); the 8-bit sRGB → Display P3
  conversion matches colour-science to the final rounding (≤ 0.5 code values); LittleCMS reads both
  generated ICC profiles, and converting I07's pixels back to sRGB with LittleCMS gives the same result as the
  exact inverse maths (≤ 1); 8-bit P3 cannot hold every sRGB value, so the round trip differs by up to 3.
  Pillow and FFmpeg decode every PNG to exactly the reference pixels.
- **[verified]** Phase 2 SDR set (0.4.0): x264 at QP 1 keeps flat colour patches (Y, Cb and Cr), the
  continuous 16-235 ramp and 1-pixel line surrounds exact: Check 2 passes with zero tolerance on all seven
  patterns. colour-science's `RGB_to_YCbCr(..., out_int=False)` returns codes divided by 2^n - 1, not codes.
  75 % yellow comes out at Y'CbCr 168/44/136 (8 bit).
- **[verified]** HDR set (0.5.0): x265 at QP 0 (not `lossless=1`) keeps flat 10-bit patches, colour
  included, exact; on the 64-723 PQ ramp (about 5 pixels per code) it leaves ±1 errors in places, identical
  in FFmpeg and libde265 and matching the in-stream MD5 hashes, so they are encoder rounding, not decoding.
  The ramp region alone has tolerance 1. Linear BT.709 -> BT.2020 matches ITU-R BT.2087 to 1e-4; P3 red
  (0.680, 0.320) lies just outside the BT.2020 red-green edge (blue component −0.0012).
- **[verified]** Frame text that runs off the frame was silently clipped (the first HDR headers lost their
  metadata at the right edge, seen on a contact sheet). `Frame.text` now raises when text does not fit;
  the probe, SDR and image sets were unaffected.
- **[source]** Samsung e-Manuals (2019-2023 models): HDR+ Mode in Settings > Picture > Expert Settings;
  Gamma offers HLG / ST.2084 / BT.1886 levels depending on the input; Colour Space Auto / Native / Custom.
  Not yet checked on the owner's The Frame 2019.
- **[verified]** Review of 0.5.0 (2026-12-07): `results.load` keeps every entry but *Results* shows only
  the latest per pattern, so an all-"not answered" entry hid real answers; fixed in 0.5.1 by recording
  nothing when the first question is dismissed. AGENTS.md still said 0.4.0 after the 0.5.0 release.
- **[source]** 0.6.0 TV profiles. Samsung: a 2019 e-Manual of the same platform (Q75R, QA55Q75RAWXXY) lists
  in Settings > Picture > Expert Settings: Backlight, Brightness, Contrast, Sharpness, Color, Tint (G/R),
  Apply Picture Settings, Digital Clean View, Auto Motion Plus Settings, Local Dimming (model dependent),
  Contrast Enhancer, Film Mode (1080i only), Color Tone, White Balance, Gamma, RGB Only Mode, Color Space
  Settings, Reset Picture; Settings > General > Eco Solution: Ambient Light Detection, Minimum Backlight,
  Power Saving Mode, Motion Lighting; Settings > General > Intelligent Mode Settings: Adaptive Brightness;
  External Device Manager: Game Mode, Input Signal Plus, HDMI Black Level (RGB 4:4:4 only). HDR+ Mode from
  Samsung support pages. LG: 2025-2026 OLED menu names from FlatpanelsHD's G6/C6 list and reviewers
  (Energy Saving Step, Aspect Ratio / Just Scan, OLED Pixel Brightness, Adjust Contrast, Black Level, Auto
  Dynamic Contrast, Peak Brightness, Gamma, Video Range, Motion Eye Care, Colour Depth, Tint, Colour Gamut,
  Sharpness, Super Resolution, Noise Reduction, MPEG Noise Reduction, Smooth Gradation, TruMotion, OLED
  Motion); the menu paths for the G6 are **[unverified]**.
- **[verified]** Mutation testing pitfall: a mutant with the same length as the original, written within the
  same second as the restored file, can run from a stale `__pycache__` and look like a survivor. Run mutants
  with `python -B` / `PYTHONDONTWRITEBYTECODE=1`. A stale cache can only fake survivors, never kills, so
  earlier "caught" results stand.
- **[source]** ITU-R BT.814 (HDTV PLUGE): peak white 235/940, black 16/64, slightly lighter 20/80, slightly
  darker 12/48 (8/10 bit); ITU-R BT.2111 tables list −2 % 48, +2 % 80, +4 % 99 (10 bit, narrow range).
- **[verified]** The image pack built by CI (v0.3.0, `packs/images/`) and the one built in the development
  sandbox have identical pixels, identical filtered image data and identical ICC profiles, but different
  file hashes: only the zlib compression differs (different zlib builds). Two builds on the same machine
  are byte-identical. Checks compare decoded content, never file hashes across machines.

See `tools/patterngen/README.md` and the plan, §5. Key findings: x264 QP 1 without trellis/deadzone and x265
QP 0 without RDOQ/SAO/AQ/psy keep flat areas and 1-pixel detail exact; flashing patterns need a keyframe at
every state change; libde265's `-c` option did not report a deliberately corrupted picture, so Check 2
compares the encoder's MD5 picture hashes itself.
