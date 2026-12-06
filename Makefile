PY ?= python3

.PHONY: test test-zip coverage lint build repo assets decoders patterns-test patterns check clean
test:
	$(PY) -m pytest -q

test-zip:
	$(PY) tools/test_zip.py

coverage:
	rm -f .coverage .coverage.*
	$(PY) -m coverage run -p --source=plugin.video.kolibration --omit=*/default.py,*/service.py -m pytest -q
	$(PY) -m coverage combine -q
	$(PY) -m coverage report -m --fail-under=95

lint:
	$(PY) -m pyflakes plugin.video.kolibration tests tools/*.py tools/patterngen/kolibration_patterngen tools/patterngen/tests
	$(PY) -m mypy --ignore-missing-imports --check-untyped-defs plugin.video.kolibration/resources

build:
	$(PY) tools/build_zip.py
	$(PY) tools/build_zip.py repository.kolibration

repo: build
	$(PY) tools/build_repo.py dist/repo dist/plugin.video.kolibration-*.zip dist/repository.kolibration-*.zip

assets:
	$(PY) tools/render_assets.py

# Pattern generator (needs ffmpeg with x264/x265, mediainfo, libde265 and openh264: see tools/patterngen/README.md)
decoders:
	cd tools/patterngen && ./build_decoders.sh

patterns-test: decoders
	cd tools/patterngen && $(PY) -m pytest -q -p no:cacheprovider tests

patterns: decoders
	cd tools/patterngen && $(PY) -m kolibration_patterngen generate --set probe --out out/probe
	cd tools/patterngen && $(PY) -m kolibration_patterngen verify --set probe --out out/probe
	cd tools/patterngen && $(PY) -m kolibration_patterngen generate --set sdr --out out/sdr
	cd tools/patterngen && $(PY) -m kolibration_patterngen verify --set sdr --out out/sdr
	cd tools/patterngen && $(PY) -m kolibration_patterngen generate --set hdr --out out/hdr
	cd tools/patterngen && $(PY) -m kolibration_patterngen verify --set hdr --out out/hdr
	cd tools/patterngen && $(PY) -m kolibration_patterngen generate --set images --out out/images
	cd tools/patterngen && $(PY) -m kolibration_patterngen verify --set images --out out/images

check: test test-zip lint repo

clean:
	rm -rf dist .mypy_cache .pytest_cache .coverage .coverage.* .hypothesis tools/patterngen/out tools/patterngen/build
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
