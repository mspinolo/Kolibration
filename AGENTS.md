# AGENTS.md — start here

Orientation for any AI agent (or human) picking up this repository. Read this first, then
[`docs/PLAN.md`](docs/PLAN.md) (goals, phases, decisions) and [`docs/knowledge.md`](docs/knowledge.md)
(technical facts, what is verified and what is not).

## What this is
**Kolibration** (add-on id `plugin.video.kolibration`): a Kodi 21 "Omega" (Python 3) add-on for TV
calibration with test pattern videos generated and verified by this project. Owner: Michele (`mspinolo`).
Test setup: Beelink Gemini N (Intel N4100) with LibreELEC 12.2.1 / Kodi 21, Samsung The Frame 2019 43";
an LG OLED48G66LS (G6 2026) will follow. The repository and the add-on are **English only**; the owner
writes in Italian.

## Current status (keep this section honest and up to date)
- Add-on **0.5.1** (Phase 1: five probe patterns, TV preparation, structured instructions, results with
  questions and HDMI capture; 0.3.0: seven test images for photos and slideshows in Kodi's picture viewer;
  0.4.0: seven Phase 2 SDR calibration patterns S02-S11; 0.5.0: seven HDR10 patterns H02-H09),
  repository add-on `repository.kolibration` **1.0.0**. Licence GPL-3.0.
  The owner installed 0.1.0 from the repository and it works; 0.1.1 fixed patterns left playing in the
  background (knowledge.md §1), 0.1.2 the service declaration rejected by kodi-addon-checker.
- Roadmap (plan §9): the guided procedure (Phase 4) after the field results; HLG and ITU-R BT.2111 bars
  only if their exact values can be sourced.
- Verified in automation: add-on tests with simulated `xbmc*` modules and a fake pattern server (pytest,
  `tests/`), Hypothesis properties, static checks, tests against the unpacked zip, coverage ≥ 95 %,
  pyflakes, mypy+Kodistubs; mutation checks (17 injected bugs on 0.2.0, 14 on 0.3.0's image features, 5 + 6 on 0.4.0, 5 + 5 on 0.5.0, 6 on 0.5.1, all caught, see knowledge.md §4).
- Pattern generator (`tools/patterngen`): triple check passes for the probe, SDR, HDR and image sets (see
  its README); `repo.yml` publishes them under `packs/probe/`, `packs/sdr/`, `packs/hdr/`, `packs/images/`.
- `kodi-addon-checker` needs internet (official add-on lists): it runs in CI only. Check the CI result
  before claiming it passes. First CI run (2026-12-06) green, checker included; v0.1.0 released and the
  Kodi repository + probe pattern pack published on the `repo` branch (knowledge.md §3).
- **Not verified in real Kodi yet**: the service (loop by seeking, stop when the full-screen video is left,
  questions when a pattern stops or an image is closed), `ShowPicture`/`SlideShow` from the plugin, reading
  i915 debugfs from Kodi, the Phase 1 measurements. Verified by the owner: installing from the
  repository, the add-on UI, downloading the patterns. Field results go in `docs/VALIDATION.md`.

## Repository map
```
plugin.video.kolibration/  the add-on exactly as Kodi sees it (this folder is what gets zipped)
  addon.xml  default.py  service.py  resources/{settings.xml, icon.png, fanart.jpg, language/, data/*.json
  (probe.json videos, sdr.json and hdr.json Phase 2 videos, images.json test images, kodi_settings.json, tv_profiles.json),
  lib/{plugin, service_main, texts, guard, results, catalog, packs, kodi_check, hdmi}.py}
repository.kolibration/    the repository add-on (points at the `repo` branch), icon, fanart
tests/                     kodi_mocks.py (fake xbmc) · support.py (fake pattern server, helpers) · conftest.py ·
                           test_*.py · data/ (real i915_display_info output from the owner's Beelink)
tools/                     build_zip.py · build_repo.py · test_zip.py · render_assets.py (artwork with Pillow)
tools/patterngen/          pattern generator + triple check (own README and tests)
docs/                      PLAN.md · VALIDATION.md (field tests) · knowledge.md
.github/workflows/         ci.yml · release.yml (auto release on version change) · repo.yml (Kodi repository)
```

## Commands
```
make test        # add-on pytest suite (KOLIBRATION_SHUFFLE=<seed> for a random order)
make test-zip    # build the zip, unpack it elsewhere, run the functional tests against that copy
make coverage    # fails below 95 %
make lint        # pyflakes + mypy (pip install pyflakes mypy Kodistubs)
make build       # dist/plugin.video.kolibration-<v>.zip and dist/repository.kolibration-<v>.zip
make repo        # dist/repo: the repo branch content without the pattern pack
make assets      # re-render icon.png / fanart.jpg
make patterns-test / make patterns   # pattern generator: Check 1 / generate + triple check
make check       # test, test-zip, lint, repo
```

## Conventions and rules
- Python must stay compatible with Kodi's interpreter (≥ 3.8 syntax). Use the InfoTag API, never `setInfo`.
- UI strings: ids 30000–31999 in `resources/language/resource.language.en_gb/strings.po`, used through the
  `STR` table in `texts.py` (`Texts.L()`); never hard-code UI text. Each pattern has six consecutive texts
  (purpose, expect, adjust, record, mistakes, hint) and its questions in `resources/data/probe.json`. Kodi and TV menu paths are data
  (`resources/data/*.json`), in the menus' own English labels. `tests/test_static.py` enforces this.
- Only `plugin.py` and `service_main.py` import Kodi modules; `texts`, `guard`, `results`, `catalog`, `packs`,
  `kodi_check`, `hdmi` stay pure and unit-tested. Never change Kodi's player state for the user (repeat, shuffle, ...):
  the only builtins allowed are `ShowPicture` and `SlideShow(...,notrandom)`.
- Bump `version` in `addon.xml`, update `<news>` and add a `## [x.y.z]` entry to `CHANGELOG.md` together
  (enforced). Pushing a new version to `main` creates the release and republishes the Kodi repository.
- Change `repository.kolibration/` only with a version bump of its addon.xml, then run *Kodi repository*.
  Never name a branch `repo/...`: it blocks the `repo` branch the Kodi repository is served from.
- Pattern videos and test images are never committed and never go inside the add-on zip: `repo.yml` generates
  and verifies them, then publishes them under `packs/<name>/` on the `repo` branch (probe, sdr, hdr, images).
- Tests start from the clean state of `tests/conftest.py`; shared fakes go in `tests/support.py`. A new test
  must pass alone and in a shuffled run. When you add a behaviour, break it on purpose once and check that a
  test fails.
- When you learn or verify something non-obvious, record it in `docs/knowledge.md`, marking it
  `[verified]` only if you ran it yourself.
- Kodi trademark: the names of the add-on and of any installable repository must not contain "Kodi".

## Open items (highest value first)
1. Phase 1 field test on the Samsung (checklist in `docs/VALIDATION.md`), including installing from the
   repository and the items listed as not verified above.
2. The guided procedure built on the field results (Phase 4).
3. Record the LG webOS 26 menu paths when the TV arrives (`resources/data/tv_profiles.json`).
