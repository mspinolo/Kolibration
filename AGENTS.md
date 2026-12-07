# AGENTS.md — start here

Orientation for any AI agent (or human) picking up this repository. Read this first, then
[`docs/PLAN.md`](docs/PLAN.md) (goals, phases, decisions) and [`docs/knowledge.md`](docs/knowledge.md)
(technical facts, what is verified and what is not).

## What this is
**Kolibration** (add-on id `plugin.video.kolibration`): a Kodi 21 "Omega" (Python 3) add-on that sets up
a TV step by step (every picture setting, in order, with test pattern videos generated and verified by
this project). Since 0.6.0 it is a simple setup, not a series of tests with a report (owner's decision,
2026-12-07, plan §11). Owner: Michele (`mspinolo`).
Test setup: Beelink Gemini N (Intel N4100) with LibreELEC 12.2.1 / Kodi 21, Samsung The Frame 2019 43";
an LG OLED48G66LS (G6 2026) will follow. The repository and the add-on are **English only**; the owner
writes in Italian.

## Current status (keep this section honest and up to date)
- Add-on **0.6.0**: *Set up my TV* (14 SDR steps: where each TV setting is, the value to start from, why,
  and a pattern with a one-line hint where one helps), *TV settings one by one*, *Check Kodi settings*,
  download, support info. Uses P01, P02 (probe pack) and S02, S03, S04, S07, S11 (sdr pack). The earlier
  test menus (probe, Phase 2 SDR/HDR, photos), the questions and Results were removed in 0.6.0; the
  generator still builds and publishes every pack.
  repository add-on `repository.kolibration` **1.0.0**. Licence GPL-3.0.
  The owner installed 0.1.0 from the repository and it works; 0.1.1 fixed patterns left playing in the
  background (knowledge.md §1), 0.1.2 the service declaration rejected by kodi-addon-checker.
- Roadmap: field test of the SDR setup on the Samsung; then the HDR setup (same style, using the HDR10
  pack); LG menu paths to confirm when the TV arrives.
- Verified in automation: add-on tests with simulated `xbmc*` modules and a fake pattern server (pytest,
  `tests/`), Hypothesis properties, static checks, tests against the unpacked zip, coverage ≥ 95 %,
  pyflakes, mypy+Kodistubs; mutation checks (17 injected bugs on 0.2.0, 14 on 0.3.0's image features, 5 + 6 on 0.4.0, 5 + 5 on 0.5.0, 6 on 0.5.1, 13 on 0.6.0, all caught, see knowledge.md §4).
- Pattern generator (`tools/patterngen`): triple check passes for the probe, SDR, HDR and image sets (see
  its README); `repo.yml` publishes them under `packs/probe/`, `packs/sdr/`, `packs/hdr/`, `packs/images/`.
- `kodi-addon-checker` needs internet (official add-on lists): it runs in CI only. Check the CI result
  before claiming it passes. First CI run (2026-12-06) green, checker included; v0.1.0 released and the
  Kodi repository + probe pattern pack published on the `repo` branch (knowledge.md §3).
- **Not verified in real Kodi yet**: the setup (dialogs, waiting while a pattern plays), the service (loop
  by seeking, stop when the full-screen video is left), reading i915 debugfs from Kodi, every TV menu path. Verified by the owner: installing from the
  repository, the add-on UI, downloading the patterns. Field results go in `docs/VALIDATION.md`.

## Repository map
```
plugin.video.kolibration/  the add-on exactly as Kodi sees it (this folder is what gets zipped)
  addon.xml  default.py  service.py  resources/{settings.xml, icon.png, fanart.jpg, language/, data/*.json
  (setup.json steps, probe.json and sdr.json pattern files, kodi_settings.json, tv_profiles.json),
  lib/{plugin, service_main, texts, guard, catalog, packs, kodi_check, hdmi}.py}
repository.kolibration/    the repository add-on (points at the `repo` branch), icon, fanart
tests/                     kodi_mocks.py (fake xbmc) · support.py (fake pattern server, helpers) · conftest.py ·
                           test_*.py · data/ (real i915_display_info output from the owner's Beelink)
tools/                     build_zip.py · build_repo.py · test_zip.py · render_assets.py (artwork with Pillow) ·
                           build_060_data.py (how the 0.6.0 setup texts and TV profiles were assembled)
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
  `STR` table in `texts.py` (`Texts.L()`); never hard-code UI text, and leave no unused string. Each setup
  step (`resources/data/setup.json`) has a title, a text and, with a pattern, a hint of at most 120 characters;
  every TV setting has a one-line reason (`why`). TV profiles list "Menu label: recommended value" and the
  menu path, in the menus' own English labels. `tests/test_static.py` enforces this.
- Only `plugin.py` and `service_main.py` import Kodi modules; `texts`, `guard`, `catalog`, `packs`,
  `kodi_check`, `hdmi` stay pure and unit-tested. Never change Kodi's player state for the user (repeat, shuffle, ...):
  no builtins.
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
1. Field test of the SDR setup on the Samsung (checklist in `docs/VALIDATION.md`): menu paths, recommended
   values, the patterns in each step, and the items listed as not verified above.
2. The HDR setup in the same style (HDR10 pack H02-H09 and P04).
3. Confirm the LG G6 menu paths when the TV arrives (`resources/data/tv_profiles.json`, then `verified`).
