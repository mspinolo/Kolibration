# Field validation

Results of playing the generated patterns on real hardware. Automated checks
(Check 1–3) are in each pattern set's `REPORT.md`; this file records what
happens after the file leaves the generator: Kodi, the HDMI link and the TV.

## Phase 1 — probe set on the Samsung The Frame 2019

### Setup

| Item | Value |
|---|---|
| Player | Beelink Gemini N (Intel N4100, UHD 600), LibreELEC 12.2.1 (Kodi 21), HDMI-A-2 |
| TV | Samsung The Frame 2019, 43" (LS03R) |
| Pattern set | `probe` (P01–P04), see SHA256SUMS in the package |
| Kodi `videoplayer.adjustrefreshrate` | On start/stop |
| Kodi whitelist | 3840×2160 and 1920×1080 at 23.976–60 Hz (4096×2160 modes: _to be removed_) |
| Kodi "Use limited colour range" | _round 1: off_ |
| TV Picture Mode | _to fill_ |
| TV Input Signal Plus (HDMI port) | _to fill_ |
| TV HDMI Black Level | _to fill_ |

### Installation (add-on 0.1.0)

| Check | Result |
|---|---|
| `repository.kolibration` installs from zip | Yes (owner, 2026-12-06) |
| Kolibration installs from the repository | Yes (0.1.0, owner, 2026-12-06) |
| First pattern: download question, progress, "downloaded and verified" | |
| Instructions shown, then the pattern plays in a loop | |
| 0.1.1: the loop point has no visible glitch | |
| 0.1.1: Back from a pattern stops it within about 1 s; the menu is back to its normal mode (no HDR, normal brightness) | |
| 0.1.1: opening the OSD or the info over a pattern does not stop it | |
| *Check Kodi settings* report matches the real settings | |
| *Support info* shows the HDMI mode (i915 debugfs) | |
| Samsung menu paths in *Where to find the TV settings* are right | |

### Results

For each clip, record the HDMI mode during playback (*Support info* in the add-on once the clip is
looping, or `grep -E 'uapi: enable=yes|pipe src=|port_clock=' /sys/kernel/debug/dri/0/i915_display_info | head -3`
over SSH) and the observations below.

| Clip | HDMI mode / bpp / port clock | Observations | Verdict |
|---|---|---|---|
| P01 SDR levels 2160p | | Top: which bars flash at the current brightness? Do bars 4–15 appear when TV brightness is raised a lot? Bottom: which bars flash (216–254)? | |
| P02 SDR geometry 2160p | | Gratings crisp or grey/moiré? Border lines visible per side (0–4)? Overscan outlines visible? | |
| P03 SDR geometry 1080p | | Output switched to 1080p 23.976? Gratings crisp? Border lines per side? | |
| P04 HDR10 levels 2160p | | HDR badge on the TV? Top: first visible bar? Bottom: highest patch still distinct from its neighbour? | |
| P05 Cadence 1080p | | Even rhythm, smooth (interpolation) or irregular long-short rhythm (3:2 pulldown)? | |

From 0.2.0 the add-on asks these questions itself when a pattern stops and records the HDMI mode: paste
the content of *Phase 1 results* (or `results.txt` from the add-on data folder) here.

### Conclusions

_To fill after the test: actual output range and bit depth, Kodi and TV
settings to use, consequences for the pattern design._

## LG OLED48G66LS

_Not owned yet. Repeat the Phase 1 tests when available._
