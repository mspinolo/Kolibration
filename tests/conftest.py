"""pytest wiring: fake Kodi modules on the path, shared state reset before every test."""
import os
import shutil
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
pytest.register_assert_rewrite("support")

import kodi_mocks  # noqa: E402  -- installs the fake xbmc* modules before the add-on is imported

assert kodi_mocks.ADDON_DIR


@pytest.fixture(autouse=True)
def clean_state():
    """Every test starts from the same Kodi, add-on settings, fake server and empty profile."""
    import support as s
    from resources.lib import hdmi
    s.SETTINGS.clear()
    s.SETTINGS.update(kodi_mocks.DEFAULT_SETTINGS, pack_url=s.SERVER_URL, image_pack_url=s.IMAGE_SERVER_URL,
                      sdr_pack_url=s.SDR_SERVER_URL, hdr_pack_url=s.HDR_SERVER_URL)
    for k in s.LOG:
        s.LOG[k].clear()
    s.YESNO["value"] = True
    del s.ANSWERS[:]
    for name in ("results.json", "results.txt"):
        if os.path.exists(os.path.join(s.PROFILE, name)):
            os.remove(os.path.join(s.PROFILE, name))
    s.PROGRESS.update(cancel_after=None, updates=0)
    s.PLAYER.update({"start_after": 1, "checks": 0, "playing": False, "file": None, "time": 0.0, "total": 0.0,
                     "stops": 0, "seeks": [], "raise": False})
    s.MONITOR.update(abort=False, waits=0, ticks=None, hook=None)
    s.COND.update(fullscreen=True, slideshow=False)
    s.WINDOW.clear()
    s.KODI_SETTINGS.clear()
    s.KODI_SETTINGS.update({k: (list(v) if isinstance(v, list) else v)
                            for k, v in kodi_mocks.DEFAULT_KODI_SETTINGS.items()})
    s.RPC.update(calls=[], fail=False, garbage=False)
    s.reset_server()
    shutil.rmtree(os.path.join(s.PROFILE, "packs"), ignore_errors=True)
    hdmi.PATTERN = os.path.join(HERE, "no-such-dir", "*", "i915_display_info")
    yield


def pytest_collection_modifyitems(config, items):
    """KOLIBRATION_SHUFFLE=<seed> runs the tests in a random (reproducible) order, to prove they are independent."""
    seed = os.environ.get("KOLIBRATION_SHUFFLE")
    if seed:
        import random
        random.Random(seed).shuffle(items)
