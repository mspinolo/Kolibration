# -*- coding: utf-8 -*-
"""Actual HDMI output mode, read from the Intel i915 debugfs file when it is available.

On LibreELEC (Kodi runs as root) /sys/kernel/debug/dri/<n>/i915_display_info shows the mode
the GPU really sends: resolution, pixel clock, bits per pixel. Other GPUs: not available.
"""
import glob
import re

PATTERN = "/sys/kernel/debug/dri/*/i915_display_info"
# "uapi: enable=yes, active=yes, mode="3840x2160": 24 296703 3840 5116 5204 5500 2160 2168 2178 2250 0x40 0x5"
_MODE = re.compile(r'mode="(\d+)x(\d+)":\s+(\d+)\s+(\d+)\s+(\d+)\s+\d+\s+\d+\s+(\d+)\s+(\d+)\s+\d+\s+\d+\s+(\d+)')
_BPP = re.compile(r"dither=(\w+), bpp=(\d+)")
_CLOCK = re.compile(r"port_clock=(\d+)")


def parse(text):
    """First active CRTC -> dict(width, height, refresh, bpp, bits_per_channel, dither, port_clock) or None."""
    for block in re.split(r"\n(?=\[CRTC:)", text):
        if not block.startswith("[CRTC:") or "active=yes" not in block:
            continue
        m = _MODE.search(block)
        if not m:
            continue
        clock_khz, htotal, vtotal = int(m.group(4)), int(m.group(6)), int(m.group(8))
        info = {"width": int(m.group(1)), "height": int(m.group(2)),
                "refresh": clock_khz * 1000.0 / (htotal * vtotal) if htotal and vtotal else 0.0}
        b = _BPP.search(block)
        if b:
            info["dither"] = b.group(1) == "yes"
            info["bpp"] = int(b.group(2))
            info["bits_per_channel"] = int(b.group(2)) // 3
        c = _CLOCK.search(block)
        if c:
            info["port_clock"] = int(c.group(1))
        return info
    return None


def describe(info):
    if not info:
        return None
    text = "%dx%d @ %.3f Hz" % (info["width"], info["height"], info["refresh"])
    if "bits_per_channel" in info:
        text += ", %d bit per channel" % info["bits_per_channel"]
        text += ", dithering on" if info.get("dither") else ", no dithering"
    if "port_clock" in info:
        text += ", port clock %.3f MHz" % (info["port_clock"] / 1000.0)
    return text


def read(pattern=None):
    for path in sorted(glob.glob(pattern or PATTERN)):
        try:
            with open(path, encoding="utf-8", errors="replace") as fh:
                info = parse(fh.read())
        except (IOError, OSError):
            continue
        if info:
            return info
    return None
