# Changelog

All notable changes to the Kolibration add-on (`plugin.video.kolibration`) are recorded here.
The repository add-on (`repository.kolibration`) has its own version in its `addon.xml`.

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
