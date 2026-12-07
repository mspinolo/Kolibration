"""The pattern guard (pure state machine) and the service that runs it inside Kodi."""
import support as s
from resources.lib import guard, service_main

PATH = "/storage/.kodi/userdata/addon_data/plugin.video.kolibration/packs/probe/P01_sdr_levels_2160p.mp4"
T0 = 1000.0


# -- guard.Guard: pure decisions -----------------------------------------------------------------------


def test_nothing_to_watch():
    g = guard.Guard()
    assert g.step(T0, None, None, False, 0, 0) == []
    assert g.step(T0, None, "/movie.mkv", False, 0, 0) == [], "the user's own videos are never touched"


def test_waits_for_the_start_then_gives_up():
    g = guard.Guard()
    target = (PATH, T0)
    assert g.step(T0 + 1, target, None, False, 0, 0) == [], "playback is still starting"
    assert g.step(T0 + guard.START_GRACE + 0.1, target, None, False, 0, 0) == [guard.CLEAR]


def test_loops_before_the_end():
    g = guard.Guard()
    target = (PATH, T0)
    assert g.step(T0 + 2, target, PATH, True, 5.0, 10.01) == []
    assert g.step(T0 + 4, target, PATH, True, 10.01 - guard.LOOP_MARGIN + 0.01, 10.01) == [guard.SEEK_START]
    assert g.step(T0 + 7, target, PATH, True, 0.0, 0.0) == [], "unknown length: no seek"
    assert g.step(T0 + 8, target, PATH, True, 9.9, 10.01) == [guard.SEEK_START]


def test_leaving_full_screen_stops_after_the_grace_period():
    g = guard.Guard()
    target = (PATH, T0)
    assert g.step(T0 + 5.0, target, PATH, False, 3.0, 10.0) == []
    assert g.step(T0 + 5.5, target, PATH, False, 3.5, 10.0) == []
    assert g.step(T0 + 6.0, target, PATH, False, 4.0, 10.0) == [guard.STOP, guard.CLEAR]


def test_brief_dialog_over_the_video_does_not_stop_it():
    g = guard.Guard()
    target = (PATH, T0)
    assert g.step(T0 + 5.0, target, PATH, False, 3.0, 10.0) == []
    assert g.step(T0 + 5.5, target, PATH, True, 3.5, 10.0) == [], "back to full screen: timer reset"
    assert g.step(T0 + 6.2, target, PATH, False, 4.2, 10.0) == []
    assert g.step(T0 + 7.0, target, PATH, False, 5.0, 10.0) == []


def test_other_video_or_stop_clears():
    g = guard.Guard()
    target = (PATH, T0)
    assert g.step(T0 + 3, target, "/movie.mkv", True, 1, 100) == [guard.CLEAR], "user started another video"
    assert g.step(T0 + 30, target, None, True, 0, 0) == [guard.CLEAR], "pattern stopped or finished"


def test_property_round_trip_and_garbage():
    assert guard.decode(guard.encode(PATH, T0)) == (PATH, T0)
    assert guard.decode('{"path": "a", "since": 1, "kind": "video"}') == ("a", 1.0), "0.5 properties still work"
    for bad in ("", "x", "{}", '{"path": "a"}', '{"path": "a", "since": "never"}', "[1, 2]", "null"):
        assert guard.decode(bad) is None


# -- service_main.run: the Kodi side ----------------------------------------------------------------------


class Clock(object):
    def __init__(self, start=T0):
        self.now = start

    def __call__(self):
        return self.now


def scenario(script, ticks):
    """Run the service for `ticks` ticks; script(tick, clock) changes the world before each observation."""
    clock = Clock()

    def hook(n):
        clock.now = T0 + n * service_main.TICK
        script(n, clock)

    s.MONITOR.update(ticks=ticks, hook=hook)
    service_main.run(clock=clock)


def test_service_idle_without_a_pattern():
    scenario(lambda n, c: None, 20)
    assert s.PLAYER["stops"] == 0 and s.PLAYER["seeks"] == []
    assert any("service started" in m for _, m in s.LOG["klog"])


def test_service_stops_a_pattern_left_with_back():
    s.WINDOW[guard.PROPERTY] = guard.encode(PATH, T0)
    s.PLAYER.update(file=PATH, time=2.0, total=10.01)

    def script(n, clock):
        if n == 10:
            s.COND["fullscreen"] = False  # the user pressed Back: the video goes on in the background

    scenario(script, 40)
    assert s.PLAYER["stops"] == 1, "stopped once, about a second after leaving full screen"
    assert guard.PROPERTY not in s.WINDOW
    assert any("stopping it" in m for _, m in s.LOG["klog"])


def test_service_loops_the_pattern():
    s.WINDOW[guard.PROPERTY] = guard.encode(PATH, T0)
    s.PLAYER.update(file=PATH, time=0.0, total=10.01)

    watched = []

    def script(n, clock):
        s.PLAYER["time"] = min(s.PLAYER["time"] + service_main.TICK, s.PLAYER["total"])
        watched.append(guard.PROPERTY in s.WINDOW)

    scenario(script, 250)  # 25 s of playback
    assert len(s.PLAYER["seeks"]) == 2 and set(s.PLAYER["seeks"]) == {0.0}
    assert s.PLAYER["stops"] == 0 and all(watched), "still guarded while it loops"


def test_service_clears_after_stop_and_ignores_the_next_video():
    s.WINDOW[guard.PROPERTY] = guard.encode(PATH, T0)
    s.PLAYER.update(file=PATH, time=1.0, total=10.01)

    def script(n, clock):
        if n == 5:
            s.PLAYER["file"] = None             # user pressed Stop
        if n == 8:
            s.PLAYER.update(file="/movie.mkv", time=0.0, total=7200.0)
            s.COND["fullscreen"] = False        # a movie playing in the background is none of our business

    scenario(script, 60)
    assert guard.PROPERTY not in s.WINDOW and s.PLAYER["stops"] == 0 and s.PLAYER["seeks"] == []


def test_service_survives_kodi_raising_during_a_change():
    s.WINDOW[guard.PROPERTY] = guard.encode(PATH, T0)
    s.PLAYER["raise"] = True
    scenario(lambda n, c: None, 5)
    assert s.PLAYER["stops"] == 0


def test_service_clears_the_property_on_exit():
    s.WINDOW[guard.PROPERTY] = guard.encode(PATH, T0)
    s.PLAYER.update(file=PATH, time=1.0, total=10.01)
    scenario(lambda n, c: None, 3)
    assert guard.PROPERTY not in s.WINDOW, "Kodi shutting down: nothing stale left behind"
    assert any("service stopped" in m for _, m in s.LOG["klog"])


def test_a_new_pattern_starts_from_a_clean_state():
    g = guard.Guard()
    old, new = (PATH, T0), (PATH, T0 + 50)
    assert g.step(T0 + 5.0, old, PATH, False, 3.0, 10.0) == []
    assert g.step(T0 + 6.2, new, PATH, False, 4.2, 10.0) == [], "the away timer of the old pattern is not reused"
