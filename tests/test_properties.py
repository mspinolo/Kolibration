"""Property-based tests (Hypothesis): invariants over many generated inputs."""
import os

from hypothesis import given, settings
from hypothesis import strategies as st

from resources.lib import hdmi, kodi_check, packs


@given(st.text(max_size=2000))
@settings(max_examples=300, deadline=None)
def test_parse_sums_never_escapes_the_folder(text):
    try:
        sums = packs.parse_sums(text)
    except packs.PackError as exc:
        assert exc.kind == "list"
        return
    for name in sums:
        assert "/" not in name and "\\" not in name and not name.startswith(".")
        assert os.path.basename(name) == name and name != "SHA256SUMS"
        assert len(sums[name]) == 64 and sums[name] == sums[name].lower()


values = st.one_of(st.none(), st.booleans(), st.integers(), st.text(max_size=40),
                   st.lists(st.text(max_size=30), max_size=8))


@given(st.dictionaries(st.sampled_from(kodi_check.SETTINGS), values))
@settings(max_examples=300, deadline=None)
def test_evaluate_never_raises_and_always_reports(vals):
    fs = kodi_check.evaluate(vals)
    reported = {f[1] for f in fs}
    assert set(kodi_check.SETTINGS) - kodi_check.OPTIONAL <= reported, "every mandatory setting gets a finding"
    assert all(f[0] in (kodi_check.OK, kodi_check.CHECK, kodi_check.INFO, kodi_check.UNKNOWN) for f in fs)


@given(st.integers(1, 99999), st.integers(1, 99999), st.floats(0, 999.99999), st.sampled_from("pi"))
def test_mode_round_trip(w, h, r, scan):
    text = "%05i%05i%09.5f%sstd" % (w, h, r, scan)
    pw, ph, pr, ps = kodi_check.parse_mode(text)
    assert (pw, ph, ps) == (w, h, scan) and abs(pr - r) < 1e-5


@given(st.text(max_size=3000))
@settings(max_examples=300, deadline=None)
def test_hdmi_parse_never_raises(text):
    info = hdmi.parse(text)
    assert info is None or info["width"] > 0
