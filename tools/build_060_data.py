"""One-off generator for the 0.6.0 data: strings.po, setup.json, tv_profiles.json, probe.json, sdr.json.

Kept in tools/ as the record of how the setup texts were assembled; the files it writes are the source of
truth from now on (edit them directly, not this script).
"""
import json
import os
import re
import sys

ADDON = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "plugin.video.kolibration")
RES = os.path.join(ADDON, "resources")
PO = os.path.join(RES, "language", "resource.language.en_gb", "strings.po")

old = dict((int(i), t) for i, t in re.findall(r'msgctxt "#(\d+)"\nmsgid "(.*)"', open(PO, encoding="utf-8").read()))
KEEP = [30000, 30001, 30002, 30003, 30004, 30005, 30006, 30007, 30010, 30011, 30012, 30013, 30014, 30015, 30016,
        30101, 30104] + list(range(30130, 30146)) + [30147, 30148] + list(range(30150, 30183)) + list(range(30190, 30196))
S = {i: old[i] for i in KEEP if i in old}
S.update({
    30006: "Download the patterns now",
    30100: "Set up my TV (step by step)",
    30102: "TV settings one by one",
    30103: "Download or update the patterns",
    30130: "The patterns are missing or incomplete on this device. Download them now?",
    30131: "Downloading the patterns",
    30133: "Patterns downloaded and verified (%s files)",
    30147: "All patterns downloaded and verified (%s files)",
    30173: "Off: Kodi renders full range and the graphics driver decides the HDMI range. The Range step of the "
           "setup shows whether the TV and Kodi agree.",
    30174: "On: Kodi renders limited range (16-235). The Range step of the setup shows whether the TV and Kodi agree.",
    30191: "Probe patterns (P01, P02): %s",
    30196: "Calibration patterns (S02-S11): %s",
    # wizard
    30300: "Step %s of %s: %s",
    30301: "Show the pattern",
    30302: "Next: %s",
    30303: "Previous: %s",
    30304: "Read the instructions again",
    30305: "Finish",
    30306: "Close",
    30307: "Setup finished. You can adjust any setting again from TV settings one by one.",
    30310: "Settings on %s",
    30311: "In Kodi",
    30312: "How to adjust",
    30313: "Pattern: %s. It loops until you press Back.",
    30314: "Why: %s",
    30315: "Not on this TV: skipped.",
})

# -- setup steps: id, title, text (what and how), hint (shown when the pattern starts, <= 120 chars) --------------
STEPS = [
    ("mode", None, ["picture_mode", "apply_settings"], [],
     "Picture mode",
     "Start from the most accurate preset. Every later step fine-tunes this mode, so choose it first; the "
     "settings you change are kept for this picture mode and this HDMI input.",
     None),
    ("automatic", None, ["eco_sensor", "power_saving", "motion_lighting", "adaptive_brightness", "dynamic_contrast",
                         "hdr_plus", "peak_brightness", "motion_eye_care"], [],
     "Automatic adjustments off",
     "These features change brightness and contrast on their own, depending on the room light or on the picture. "
     "Turn them off: otherwise the patterns in the next steps look different from one minute to the next.",
     None),
    ("processing", None, ["noise_reduction", "mpeg_nr", "smooth_gradation", "super_resolution", "film_mode",
                          "game_mode"], [],
     "Picture processing off",
     "Noise reduction and enhancement filters remove fine detail and add artefacts to clean sources such as Kodi. "
     "Turn them off; you can try a low level later for poor-quality broadcasts.",
     None),
    ("motion", None, ["motion", "motion_extra"], ["videoplayer.adjustrefreshrate"],
     "Motion",
     "Motion interpolation makes films look like video (the soap-opera effect) and adds delay. With Kodi switching "
     "the TV to the film's own refresh rate, films move as they were shot.",
     None),
    ("range", "P01", ["hdmi_black_level", "input_signal_plus"], ["videoscreen.limitedrange"],
     "Black and white range (HDMI)",
     "Kodi and the TV must agree on where black and white are in the HDMI signal. Top half: the bars from 17 to 32 "
     "must flash slightly above black (the ones below 16 usually stay invisible). Bottom half: the bars from 216 "
     "to 234 must flash slightly below white. If no bar flashes "
     "near black, or black looks grey, change HDMI Black Level (or Video Range) and look again. Keep Brightness and "
     "Contrast for the next steps.",
     "Range: bars from 17 flash above black, up to 234 below white. Change HDMI black level if not."),
    ("size", "P02", ["picture_size"], ["videoscreen.whitelist"],
     "Picture size (no overscan)",
     "The TV must show the whole picture without enlarging it. On the pattern you must see all four thin white "
     "lines of the outer frame on every side, and the fine grids in the centre must look like sharp lines, not grey or patterned.",
     "Size: the outer white frame visible on all sides, fine grids sharp. Back returns to the setup."),
    ("backlight", "S07", ["backlight"], [],
     "Backlight (light output)",
     "Backlight sets how much light the screen gives; it does not change black level or contrast on its own. Set "
     "it so that the white step is bright but not glaring in your room: lower in a dark room, higher in daylight.",
     "Backlight: white step bright but comfortable for your room."),
    ("brightness", "S02", ["brightness"], [],
     "Brightness (black level)",
     "Brightness sets black. Lower it until the -2% bars disappear into the background while the +2% bars stay "
     "just visible. Kodi usually cuts everything below black, so the -2% bars may never appear: then lower "
     "Brightness until step 17 merges with black, keeping 20 visible.",
     "Brightness: +2% bars just visible, -2% bars invisible. Back returns to the setup."),
    ("contrast", "S03", ["contrast"], [],
     "Contrast (white level)",
     "Contrast sets white. Raise it until the bars up to 234 start to merge with the background, then lower it until "
     "every bar is distinct again in all four rows. Bars above 235 usually look like the background: that is "
     "normal. Then go back to the Brightness step once, the two interact slightly.",
     "Contrast: every bar up to 234 distinct from the background in all four rows."),
    ("sharpness", "P02", ["sharpness"], [],
     "Sharpness",
     "Sharpness adds edge enhancement; a 4K source needs none. Look at the fine lines and the white frame: lower "
     "Sharpness until no light or dark halo outlines them, but stop before the finest grid turns grey.",
     "Sharpness: no halos around lines and edges, finest grid still sharp."),
    ("colour", "S04", ["colour", "tint", "rgb_only"], [],
     "Colour and Tint",
     "With the TV's blue-only mode on, the bars become shades of blue. Adjust Colour until the outer bars (grey and "
     "blue) match the short bars below them, then Tint until cyan and magenta match theirs. Without a blue-only "
     "mode, leave Colour and Tint at the picture mode's defaults: adjusting them by eye usually makes things worse.",
     "Colour/Tint: with blue only, each top bar matches the short bar under it."),
    ("colour_tone", "S07", ["colour_tone"], [],
     "Colour tone (white point)",
     "Films are made for a white slightly warmer than most TVs show by default. Choose the warm setting given "
     "above; the greys of the pattern must look neutral, with no green or pink cast.",
     "Colour tone: greys neutral, no green or pink cast."),
    ("gamma", "S11", ["gamma"], [],
     "Gamma",
     "Gamma sets how quickly the picture rises from black to white. From a few metres, find the square that blends "
     "into its lined surround: aim for 2.4 in a dark room, 2.2 in a lit room. Change the TV's Gamma one step at a "
     "time and look again.",
     "Gamma: step back until one square blends into its lines; aim for 2.4 (dark room) or 2.2."),
    ("finish", None, ["colour_space", "white_balance", "local_dimming"], [],
     "Last settings",
     "Colour space on Auto shows normal (BT.709) colours as they were made. White balance and colour management need "
     "a meter: leave them at their defaults. Local dimming, where present, is a matter of taste.",
     None),
]

# -- why each setting matters (one line, shown under the recommended value) --------------------------------------
WHY = {
    "picture_mode": "the most accurate preset, closest to how films are mastered",
    "apply_settings": "keeps these changes on the Kodi input only",
    "eco_sensor": "the room-light sensor changes brightness on its own",
    "power_saving": "reduces brightness to save energy",
    "motion_lighting": "dims the picture when it moves",
    "adaptive_brightness": "changes brightness with the room light",
    "dynamic_contrast": "changes contrast with each scene and crushes shadow detail",
    "hdr_plus": "makes normal (SDR) video look like HDR, changing brightness and gamma",
    "peak_brightness": "boosts bright areas of normal (SDR) video",
    "motion_eye_care": "dims bright areas automatically",
    "noise_reduction": "smooths away fine detail",
    "mpeg_nr": "smooths away fine detail",
    "smooth_gradation": "smooths away fine detail",
    "super_resolution": "adds artificial sharpening to 4K sources",
    "film_mode": "only for interlaced (1080i) sources; Kodi sends progressive video",
    "game_mode": "trades picture quality for low delay",
    "motion": "motion interpolation creates the soap-opera effect",
    "motion_extra": "flickers the picture to reduce blur and makes it darker",
    "hdmi_black_level": "must match the range the player sends",
    "input_signal_plus": "allows 4K at full colour on this HDMI input",
    "picture_size": "shows every pixel without enlarging the picture",
    "backlight": "sets light output only; adapt it to the room",
    "brightness": "sets black",
    "contrast": "sets white",
    "sharpness": "edge enhancement; a 4K source needs none",
    "colour": "sets saturation",
    "tint": "sets the balance between red and green",
    "rgb_only": "shows only one colour channel, to judge Colour and Tint",
    "colour_tone": "sets the colour of white",
    "gamma": "sets how fast the picture rises from black",
    "colour_space": "Auto follows the signal (BT.709 for normal video)",
    "white_balance": "fine white point adjustment that needs a meter",
    "local_dimming": "deeper blacks in dark scenes, may add halos around bright objects",
}
SETTING_IDS = list(WHY)

# -- TV profiles: id -> (menu label = recommended value, path) ---------------------------------------------------
SAMSUNG = {
    "picture_mode": ("Picture Mode: Movie", "Settings > Picture > Picture Mode"),
    "apply_settings": ("Apply Picture Settings: Current Source", "Settings > Picture > Expert Settings"),
    "eco_sensor": ("Ambient Light Detection: Off", "Settings > General > Eco Solution"),
    "power_saving": ("Power Saving Mode: Off", "Settings > General > Eco Solution"),
    "motion_lighting": ("Motion Lighting: Off", "Settings > General > Eco Solution"),
    "adaptive_brightness": ("Adaptive Brightness: Off", "Settings > General > Intelligent Mode Settings"),
    "dynamic_contrast": ("Contrast Enhancer: Off", "Settings > Picture > Expert Settings"),
    "hdr_plus": ("HDR+ Mode: Off", "Settings > Picture > Expert Settings"),
    "noise_reduction": ("Digital Clean View: Off", "Settings > Picture > Expert Settings"),
    "film_mode": ("Film Mode: Off (shown only with 1080i signals)", "Settings > Picture > Expert Settings"),
    "game_mode": ("Game Mode: Off", "Settings > General > External Device Manager"),
    "motion": ("Auto Motion Plus: Off", "Settings > Picture > Expert Settings > Auto Motion Plus Settings"),
    "motion_extra": ("LED Clear Motion: Off", "Settings > Picture > Expert Settings > Auto Motion Plus Settings"),
    "hdmi_black_level": ("HDMI Black Level: Low for a limited-range player (the usual Kodi case), Normal for full "
                         "range; the pattern decides", "Settings > General > External Device Manager"),
    "input_signal_plus": ("Input Signal Plus: On for the Beelink's HDMI input",
                          "Settings > General > External Device Manager"),
    "picture_size": ("Picture Size: 16:9 Standard, Fit to Screen: On", "Settings > Picture > Picture Size Settings"),
    "backlight": ("Backlight: comfortable for your room", "Settings > Picture > Expert Settings"),
    "brightness": ("Brightness: start from the default", "Settings > Picture > Expert Settings"),
    "contrast": ("Contrast: start from the default", "Settings > Picture > Expert Settings"),
    "sharpness": ("Sharpness: start at 0", "Settings > Picture > Expert Settings"),
    "colour": ("Colour: start from the default", "Settings > Picture > Expert Settings"),
    "tint": ("Tint (G/R): centre (default)", "Settings > Picture > Expert Settings"),
    "rgb_only": ("RGB Only Mode: Blue while you adjust, then Off", "Settings > Picture > Expert Settings"),
    "colour_tone": ("Colour Tone: Warm2", "Settings > Picture > Expert Settings"),
    "gamma": ("Gamma: BT.1886, level 0 in a dark room, or 2.2 in a lit room", "Settings > Picture > Expert Settings"),
    "colour_space": ("Colour Space: Auto", "Settings > Picture > Expert Settings > Colour Space Settings"),
    "white_balance": ("White Balance: leave at the defaults", "Settings > Picture > Expert Settings"),
    "local_dimming": ("Local Dimming (only on some models): Standard, or to taste", "Settings > Picture > Expert Settings"),
}
LG = {
    "picture_mode": ("Picture Mode: Filmmaker Mode", "Settings > Picture > Mode Select"),
    "eco_sensor": ("Energy Saving Step: Off", "Settings > General > OLED Care > Device Self Care > Energy Saving"),
    "dynamic_contrast": ("Auto Dynamic Contrast: Off", "Settings > Picture > Brightness"),
    "peak_brightness": ("Peak Brightness: Off", "Settings > Picture > Brightness"),
    "motion_eye_care": ("Motion Eye Care: Off", "Settings > Picture > Brightness"),
    "noise_reduction": ("Noise Reduction: Off", "Settings > Picture > Clarity"),
    "mpeg_nr": ("MPEG Noise Reduction: Off", "Settings > Picture > Clarity"),
    "smooth_gradation": ("Smooth Gradation: Off", "Settings > Picture > Clarity"),
    "super_resolution": ("Super Resolution: Off", "Settings > Picture > Clarity"),
    "motion": ("TruMotion: Off", "Settings > Picture > Clarity"),
    "motion_extra": ("OLED Motion: Off", "Settings > Picture > Clarity"),
    "hdmi_black_level": ("Video Range: Auto; Limited or Full only if the pattern says the TV and Kodi disagree",
                         "Settings > Picture > Brightness"),
    "input_signal_plus": ("HDMI Deep Colour: 4K for the Beelink's HDMI input",
                          "Settings > General > Devices > HDMI Settings"),
    "picture_size": ("Aspect Ratio: 16:9, Just Scan: On", "Settings > Picture > Aspect Ratio Settings"),
    "backlight": ("OLED Pixel Brightness: comfortable for your room", "Settings > Picture > Brightness"),
    "brightness": ("Black Level: start at 50", "Settings > Picture > Brightness"),
    "contrast": ("Adjust Contrast: start at 85", "Settings > Picture > Brightness"),
    "sharpness": ("Sharpness: start at 10", "Settings > Picture > Clarity"),
    "colour": ("Colour Depth: 50", "Settings > Picture > Colour"),
    "tint": ("Tint: 0", "Settings > Picture > Colour"),
    "colour_tone": ("Colour Temperature: leave Filmmaker Mode's warm default", "Settings > Picture > Colour"),
    "gamma": ("Gamma: BT.1886 in a dark room, 2.2 in a lit room", "Settings > Picture > Brightness"),
    "colour_space": ("Colour Gamut: Auto Detect", "Settings > Picture > Colour"),
    "white_balance": ("White Balance: leave at the defaults", "Settings > Picture > Colour"),
}
GENERIC = {
    "picture_mode": ("Picture mode: Filmmaker Mode, Movie or Cinema", "Picture settings"),
    "eco_sensor": ("Room light sensor and energy saving: off", "General or Eco settings"),
    "dynamic_contrast": ("Dynamic contrast: off", "Picture settings > Expert or Advanced"),
    "noise_reduction": ("Noise reduction: off", "Picture settings > Expert or Advanced"),
    "motion": ("Motion interpolation (motion smoothing): off", "Picture settings > Expert or Advanced"),
    "hdmi_black_level": ("HDMI black level / RGB range: auto; change it only if the pattern says so",
                         "Picture or External device settings"),
    "input_signal_plus": ("HDMI enhanced format / UHD colour: on for the player's input",
                          "General or External device settings"),
    "picture_size": ("Picture size: Just Scan, Fit to Screen or Original", "Picture settings > Picture size"),
    "backlight": ("Backlight or OLED light: comfortable for your room", "Picture settings"),
    "brightness": ("Brightness (black level): start from the default", "Picture settings"),
    "contrast": ("Contrast (white level): start from the default", "Picture settings"),
    "sharpness": ("Sharpness: start at the lowest value", "Picture settings"),
    "colour": ("Colour (saturation): default", "Picture settings"),
    "tint": ("Tint: default (centre)", "Picture settings"),
    "rgb_only": ("Blue only / RGB only mode (if present): Blue while you adjust, then Off", "Picture settings > Expert or Advanced"),
    "colour_tone": ("Colour temperature: Warm", "Picture settings"),
    "gamma": ("Gamma: 2.4 / BT.1886 in a dark room, 2.2 in a lit room", "Picture settings > Expert or Advanced"),
    "colour_space": ("Colour space / gamut: Auto", "Picture settings > Expert or Advanced"),
    "white_balance": ("White balance: leave at the defaults", "Picture settings > Expert or Advanced"),
}


def profile(pid, name, table, verified, note):
    return {"id": pid, "name": name, "verified": verified, "source": note,
            "settings": [{"id": k, "name": v[0], "path": v[1]} for k, v in table.items()]}


def main():
    setup = {"_comment": "SDR setup steps, in order. 'pattern' is a pattern id (probe.json / sdr.json); 'tv' lists "
                         "TV setting ids (tv_profiles.json), 'kodi' Kodi setting ids (kodi_settings.json).",
             "steps": []}
    for n, (sid, pattern, tv, kodi, title, text, hint) in enumerate(STEPS):
        base = 30400 + 10 * n
        S[base], S[base + 1] = title, text
        step = {"id": sid, "title": base, "text": base + 1, "tv": tv, "kodi": kodi}
        if pattern:
            assert hint and len(hint) <= 120, sid
            S[base + 2] = hint
            step["pattern"] = pattern
            step["hint"] = base + 2
        setup["steps"].append(step)
    why_ids = {}
    for n, sid in enumerate(SETTING_IDS):
        S[30600 + n] = WHY[sid]
        why_ids[sid] = 30600 + n
    setup["why"] = why_ids
    for steps_ids in (s[2] for s in STEPS):
        assert all(i in WHY for i in steps_ids), steps_ids
    for table in (SAMSUNG, LG, GENERIC):
        assert set(table) <= set(WHY), set(table) - set(WHY)
    profiles = {"_comment": "TV menu paths and recommended values (menus' own English labels). 'verified' becomes "
                            "true once checked on the TV itself.",
                "profiles": [
                    profile("samsung_frame_2019", "Samsung The Frame 2019 (LS03R)", SAMSUNG, False,
                            "Samsung 2019 e-Manual (same platform) and Samsung support pages"),
                    profile("lg_g6_2026", "LG OLED evo G6 2026 (OLED48G66LS)", LG, False,
                            "LG 2025-2026 OLED menus as listed by reviewers and LG help pages"),
                    profile("generic", "Other TV", GENERIC, False, "generic names"),
                ]}
    probe = {"pack": "probe", "patterns": [{"id": "P01", "file": "P01_sdr_levels_2160p.mp4"},
                                           {"id": "P02", "file": "P02_sdr_geometry_2160p.mp4"}]}
    sdr = {"pack": "sdr", "patterns": [{"id": p, "file": f} for p, f in (
        ("S02", "S02_sdr_pluge_2160p.mp4"), ("S03", "S03_sdr_white_clipping_2160p.mp4"),
        ("S04", "S04_sdr_colour_bars_2160p.mp4"), ("S07", "S07_sdr_grey_steps_2160p.mp4"),
        ("S11", "S11_sdr_eye_gamma_2160p.mp4"))]}
    data = os.path.join(RES, "data")
    for name, obj in (("setup.json", setup), ("tv_profiles.json", profiles), ("probe.json", probe), ("sdr.json", sdr)):
        with open(os.path.join(data, name), "w", encoding="utf-8") as fh:
            json.dump(obj, fh, indent=1, ensure_ascii=False)
            fh.write("\n")
    for name in ("hdr.json", "images.json"):
        if os.path.exists(os.path.join(data, name)):
            os.remove(os.path.join(data, name))
    head = open(PO, encoding="utf-8").read().split('msgctxt "#')[0]
    body = "\n".join('msgctxt "#%d"\nmsgid "%s"\nmsgstr ""\n' % (i, S[i].replace('"', '\\"')) for i in sorted(S))
    with open(PO, "w", encoding="utf-8") as fh:
        fh.write(head + body)
    print("strings:", len(S), "steps:", len(setup["steps"]))


if __name__ == "__main__":
    sys.exit(main())
