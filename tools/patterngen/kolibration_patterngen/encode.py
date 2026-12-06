"""Encoding with ffmpeg (libx264 for SDR, libx265 for HDR10).

Settings favour exactness of flat areas over file size: very low constant QP,
no adaptive quantisation or psycho-visual tuning, no SAO, regular IDR frames.
Profiles stay hardware-decodable (H.264 High, HEVC Main10): lossless modes are
avoided because they require profiles that player hardware rarely supports.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

from .patterns import Pattern


def ffmpeg_command(p: Pattern, out: Path) -> list[str]:
    f = p.fmt
    gop = p.gop
    fps = f"{f.fps.numerator}/{f.fps.denominator}"
    cmd = [
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
        "-f", "rawvideo", "-pix_fmt", f.pix_fmt, "-s", f"{f.width}x{f.height}",
        "-framerate", fps,
        "-color_range", "tv", "-colorspace", f.matrix,
        "-color_primaries", f.primaries, "-color_trc", f.transfer,
        "-i", "-",
    ]
    if f.codec == "h264":
        cmd += [
            "-c:v", "libx264", "-preset", "slow", "-profile:v", "high", "-level:v", "5.1",
            "-qp", "1", "-bf", "0", "-g", str(gop), "-keyint_min", str(gop), "-sc_threshold", "0",
            "-x264-params",
            "aq-mode=0:psy-rd=0.0,0.0:no-dct-decimate=1:trellis=0:deadzone-inter=0:deadzone-intra=0:"
            f"colorprim={f.primaries}:transfer={f.transfer}:colormatrix={f.matrix}:range=tv",
        ]
    elif f.codec == "hevc":
        md = f.hdr10
        params = [
            "qp=0", "bframes=0", "hash=1", f"keyint={gop}", f"min-keyint={gop}", "scenecut=0", "open-gop=0",
            "aq-mode=0", "psy-rd=0", "psy-rdoq=0", "sao=0", "rdoq-level=0",
            "colorprim=bt2020", "transfer=smpte2084", "colormatrix=bt2020nc", "range=limited",
            "chromaloc=2", "repeat-headers=1", "log-level=error",
        ]
        if md is not None:
            params += ["hdr10=1", "hdr10-opt=0", f"master-display={md.x265_master_display()}",
                       f"max-cll={md.max_cll},{md.max_fall}"]
        cmd += [
            "-c:v", "libx265", "-preset", "slow", "-profile:v", "main10", "-tag:v", "hvc1",
            "-x265-params", ":".join(params),
        ]
    else:
        raise ValueError(f.codec)
    cmd += [
        "-pix_fmt", f.pix_fmt, "-color_range", "tv", "-colorspace", f.matrix,
        "-color_primaries", f.primaries, "-color_trc", f.transfer,
        "-movflags", "+faststart", "-an", str(out),
    ]
    return cmd


def encode(p: Pattern, out: Path) -> None:
    raws = [st.raw_bytes() for st in p.states]
    proc = subprocess.Popen(ffmpeg_command(p, out), stdin=subprocess.PIPE)
    assert proc.stdin is not None
    for idx in p.schedule:
        proc.stdin.write(raws[idx])
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError(f"ffmpeg failed for {p.pattern_id}")
