# Field validation

Results of playing the generated patterns on real hardware. Automated checks
(Check 1–3) are in each pattern set's `REPORT.md`; this file records what
happens after the file leaves the generator: Kodi, the HDMI link and the TV.

## 0.6.0 — SDR setup on the Samsung The Frame 2019

For each step of *Set up my TV*: is the menu path right, is the recommended value available, does the
pattern show what the step says? Write the value you end up with.

| Step | Menu path right? | Value chosen | Pattern as described? | Notes |
|---|---|---|---|---|
| 1 Picture mode | | | — | |
| 2 Automatic adjustments off | | | — | |
| 3 Picture processing off | | | — | |
| 4 Motion | | | — | |
| 5 Black and white range (P01) | | HDMI Black Level = | | |
| 6 Picture size (P02) | | | | |
| 7 Backlight (S07) | | | | |
| 8 Brightness (S02) | | | | |
| 9 Contrast (S03) | | | | |
| 10 Sharpness (P02) | | | | |
| 11 Colour and Tint (S04) | | | | |
| 12 Colour tone (S07) | | | | |
| 13 Gamma (S11) | | | | |
| 14 Last settings | | | — | |

Add-on behaviour: does the setup come back after Back on each pattern? Do patterns loop? Does Kodi's menu
look normal after leaving a pattern?

The sections below are from the earlier test-based versions (0.1-0.5) and stay for reference.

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

### Phase 2 SDR patterns (0.4.0)

Do these after Phase 1 (P01-P03 must pass: right range, 3840x2160 output, no overscan).

| Pattern | Observations (answers are saved in Results) | Settings found | Verdict |
|---|---|---|---|
| S02 PLUGE | Do the -2% bars ever appear? First visible step? | Brightness = | |
| S03 White clipping | Last distinct bar in grey / red / green / blue | Contrast = | |
| S04 Colour bars | Blue-only mode available? Bars match? | Colour = , Tint = | |
| S07 Grey steps | First 1% step visible, bands or tint in the ramp | Gamma = , Colour Tone = | |
| S08 Saturation | Last steps merging, hue shifts | | |
| S09 Uniformity | Clouding, corners, bands at 5% and 50% | | |
| S11 Gamma by eye | Square that blends | Gamma = | |

### Phase 2 HDR10 patterns (0.5.0)

First P04 must make the TV switch to HDR (badge or HDR picture mode). HDR settings are separate from SDR.

| Pattern | Observations (answers are saved in Results) | Settings found | Verdict |
|---|---|---|---|
| H02 HDR PLUGE | TV in HDR? +2% visible? First visible step | Brightness (HDR) = | |
| H04 highlights 1000 / 4000 / 10000 | Last distinct patch for each metadata version | ST.2084 = , HDR+ Mode = | |
| H06 PQ grey | Merging steps, bands or tint in the ramp | | |
| H07 gamut | Columns that look the same, hue shifts | Colour Space = | |
| H09 per colour | Rows that stop changing before grey | | |

### Photo and slideshow test images (0.3.0)

Kodi's GUI on the Beelink is 1920x1080 60 Hz: pictures are expected to be shown at that resolution.

| Image / check | Observations | Verdict |
|---|---|---|
| Download of the image pack (7 files) | | |
| I01 levels: first step visible on black, last step distinct from white | | |
| I02 resolution 3840x2160: grids crisp or grey/moire (expected grey with a 1080p GUI)? Border lines | | |
| I03 resolution 1920x1080: grids crisp? Border lines per side? | | |
| I04 / I05 gamma: which square blends into its lines? Lines crisp? | | |
| I06 / I07 colour: do they look the same? (I07 duller = no colour management) | | |
| Slideshow: order I01 → I07, pan and zoom effects on or off, transitions | | |
| Questions asked when the picture viewer closes; HDMI mode recorded (1920x1080 @ 60 Hz expected) | | |
| `Kolibration-images.zip` in a PhotoPrism album, viewed with kodiprism: same answers as in Kolibration? | | |

From 0.2.0 the add-on asks these questions itself when a pattern stops and records the HDMI mode: paste
the content of *Results* (or `results.txt` from the add-on data folder) here.

### Conclusions

_To fill after the test: actual output range and bit depth, Kodi and TV
settings to use, consequences for the pattern design._

## LG OLED48G66LS

_Not owned yet. Repeat the Phase 1 tests when available._
