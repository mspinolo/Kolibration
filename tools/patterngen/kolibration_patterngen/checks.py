"""Check 2 (decoded bitstream) and Check 3 (metadata and conformance).

Check 1 (maths) lives in tests/test_check1_math.py and runs with pytest.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

import numpy as np

from .patterns import Pattern

ROOT = Path(__file__).resolve().parent.parent
OPENH264_DEC = ROOT / "build" / "openh264_dec"
DEC265 = "libde265-dec265"


# --------------------------------------------------------------------------
# Check 2: decode with two independent decoders, compare with the reference
# --------------------------------------------------------------------------


def _extract_annexb(video: Path, codec: str, work: Path) -> Path:
    work.mkdir(parents=True, exist_ok=True)
    ext = {"h264": "h264", "hevc": "hevc"}[codec]
    out = work / f"{video.stem}.{ext}"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(video), "-map", "0:v:0", "-c:v", "copy",
                    "-bsf:v", f"{codec}_mp4toannexb", "-f", ext, str(out)], check=True)
    return out


def _primary_decoder(video: Path, pix_fmt: str) -> subprocess.Popen:
    return subprocess.Popen(
        ["ffmpeg", "-v", "error", "-i", str(video), "-map", "0:v:0", "-fps_mode", "passthrough",
         "-f", "rawvideo", "-pix_fmt", pix_fmt, "-"],
        stdout=subprocess.PIPE)


def _secondary_decoder(annexb: Path, codec: str) -> subprocess.Popen:
    if codec == "h264":
        cmd = [str(OPENH264_DEC), str(annexb)]
    else:
        # -0: plain C code path (no SIMD). Picture hashes are verified by us, not by dec265.
        cmd = [DEC265, "-q", "-0", "-t", "0", "-o", "/dev/stdout", str(annexb)]
    return subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)


def _read_exact(stream, n: int) -> bytes:
    chunks, got = [], 0
    while got < n:
        b = stream.read(n - got)
        if not b:
            break
        chunks.append(b)
        got += len(b)
    return b"".join(chunks)


def _hevc_picture_md5s(annexb: Path) -> list[list[bytes]]:
    """MD5 digests from the decoded-picture-hash SEI (payload 132, hash_type 0), in decode order."""
    hashes = []
    for nal in _nal_units(annexb.read_bytes()):
        if nal and ((nal[0] >> 1) & 0x3F) == 40:  # suffix SEI
            for ptype, payload in _sei_messages(_rbsp(nal, 2)):
                if ptype == 132:
                    if payload[0] != 0:
                        raise ValueError("only MD5 picture hashes are supported")
                    hashes.append([payload[1 + 16 * c:17 + 16 * c] for c in range(3)])
    return hashes


def check2_decode(p: Pattern, video: Path, reference: Path, work: Path) -> dict:
    f = p.fmt
    ref = np.load(reference)
    schedule = ref["schedule"].tolist()
    n_states = len(p.states)
    dtype = np.uint8 if f.bits == 8 else np.dtype("<u2")
    bps = 1 if f.bits == 8 else 2
    ysz, csz = f.width * f.height, (f.width // 2) * (f.height // 2)
    frame_bytes = (ysz + 2 * csz) * bps

    states = []
    for i in range(n_states):
        states.append({k: ref[f"{k}{i}"] for k in ("y", "cb", "cr", "ty", "tc")})
    # Region names are stable across states; positions may differ (moving patterns), so each frame is
    # measured with the regions of its own state.
    region_names = sorted({r.name for st in p.states for r in st.regions})

    annexb = _extract_annexb(video, f.codec, work)
    # HEVC: the encoder writes an MD5 of every reconstructed picture; with no
    # B-frames, decode order equals output order.
    md5s = _hevc_picture_md5s(annexb) if f.codec == "hevc" else None
    prim = _primary_decoder(video, f.pix_fmt)
    sec = _secondary_decoder(annexb, f.codec)

    result = {
        "frames_expected": len(schedule),
        "frames_primary": 0,
        "frames_secondary": 0,
        "decoders_identical": True,
        "first_mismatch_frame": None,
        "level_max_abs_error": 0,
        "geometry_max_abs_error": 0,
        "violations": 0,
        "per_region_max_abs_error": {name: 0 for name in region_names},
        "picture_hashes_in_stream": len(md5s) if md5s is not None else None,
        "picture_hash_mismatches": 0 if md5s is not None else None,
    }
    sha_p, sha_s = hashlib.sha256(), hashlib.sha256()
    frame_idx = 0
    while True:
        a = _read_exact(prim.stdout, frame_bytes)
        b = _read_exact(sec.stdout, frame_bytes)
        if a:
            result["frames_primary"] += 1
            sha_p.update(a)
        if b:
            result["frames_secondary"] += 1
            sha_s.update(b)
        if not a and not b:
            break
        if a != b and result["decoders_identical"]:
            result["decoders_identical"] = False
            result["first_mismatch_frame"] = frame_idx
        if len(a) != frame_bytes or frame_idx >= len(schedule):
            frame_idx += 1
            continue
        if md5s is not None:
            planes_bytes = (a[:ysz * bps], a[ysz * bps:(ysz + csz) * bps], a[(ysz + csz) * bps:])
            want = md5s[frame_idx] if frame_idx < len(md5s) else None
            got = [hashlib.md5(pb).digest() for pb in planes_bytes]
            if want != got:
                result["picture_hash_mismatches"] += 1
        st = states[schedule[frame_idx]]
        arr = np.frombuffer(a, dtype=dtype)
        planes = {
            "y": arr[:ysz].reshape(f.height, f.width),
            "cb": arr[ysz:ysz + csz].reshape(f.height // 2, f.width // 2),
            "cr": arr[ysz + csz:].reshape(f.height // 2, f.width // 2),
        }
        for key, tkey in (("y", "ty"), ("cb", "tc"), ("cr", "tc")):
            tol = st[tkey]
            err = np.abs(planes[key].astype(np.int32) - st[key].astype(np.int32))
            measured = tol >= 0
            result["violations"] += int(np.count_nonzero(measured & (err > tol)))
        yerr = np.abs(planes["y"].astype(np.int32) - st["y"].astype(np.int32))
        for r in p.states[schedule[frame_idx]].regions:
            x0, y0, x1, y1 = r.interior()
            e = int(yerr[y0:y1, x0:x1].max())
            name = r.name
            result["per_region_max_abs_error"][name] = max(result["per_region_max_abs_error"][name], e)
            k = "level_max_abs_error" if r.kind == "level" else "geometry_max_abs_error"
            result[k] = max(result[k], e)
        frame_idx += 1

    prim.wait()
    prim.stdout.close()  # read to the end above; closing avoids a leaked file handle
    _, sec_err = sec.communicate()
    result["primary_decoder"] = "ffmpeg " + subprocess.run(
        ["ffmpeg", "-version"], capture_output=True, text=True).stdout.split("\n")[0].split()[2]
    result["secondary_decoder"] = "openh264 (Cisco)" if f.codec == "h264" else "libde265 (C path)"
    result["secondary_exit_code"] = sec.returncode
    result["secondary_stderr"] = sec_err.decode(errors="replace").strip()[-500:]
    result["sha256_primary"] = sha_p.hexdigest()
    result["sha256_secondary"] = sha_s.hexdigest()
    result["passed"] = (
        result["frames_primary"] == result["frames_expected"]
        and result["frames_secondary"] == result["frames_expected"]
        and result["decoders_identical"]
        and result["sha256_primary"] == result["sha256_secondary"]
        and result["violations"] == 0
        and result["level_max_abs_error"] == 0
        and sec.returncode == 0
        and (md5s is None or (len(md5s) == result["frames_expected"]
                              and result["picture_hash_mismatches"] == 0))
    )
    return result


# --------------------------------------------------------------------------
# Check 3: container/stream metadata and in-band HEVC SEI
# --------------------------------------------------------------------------


def _ffprobe(video: Path) -> dict:
    out = subprocess.run(["ffprobe", "-v", "error", "-print_format", "json", "-show_streams",
                          "-show_format", "-count_packets", str(video)],
                         capture_output=True, text=True, check=True).stdout
    return json.loads(out)


def _mediainfo(video: Path) -> dict:
    out = subprocess.run(["mediainfo", "--Output=JSON", str(video)],
                         capture_output=True, text=True, check=True).stdout
    tracks = json.loads(out)["media"]["track"]
    return next(t for t in tracks if t["@type"] == "Video")


def _nal_units(data: bytes):
    """Yield NAL unit payloads (without start code) from an Annex-B stream."""
    i, n = 0, len(data)
    starts = []
    while True:
        j = data.find(b"\x00\x00\x01", i)
        if j < 0:
            break
        starts.append(j + 3)
        i = j + 3
    for k, s in enumerate(starts):
        e = starts[k + 1] - 3 if k + 1 < len(starts) else n
        nal = data[s:e]
        while nal.endswith(b"\x00"):
            nal = nal[:-1]
        yield nal


def _rbsp(nal: bytes, header_len: int) -> bytes:
    out = bytearray()
    zeros = 0
    for b in nal[header_len:]:
        if zeros >= 2 and b == 3:
            zeros = 0
            continue
        out.append(b)
        zeros = zeros + 1 if b == 0 else 0
    return bytes(out)


def _sei_messages(rbsp: bytes):
    i = 0
    while i < len(rbsp) and rbsp[i:] != b"\x80":
        ptype = 0
        while rbsp[i] == 0xFF:
            ptype += 255
            i += 1
        ptype += rbsp[i]
        i += 1
        psize = 0
        while rbsp[i] == 0xFF:
            psize += 255
            i += 1
        psize += rbsp[i]
        i += 1
        yield ptype, rbsp[i:i + psize]
        i += psize


def _parse_hevc_hdr_sei(annexb: Path) -> dict:
    data = annexb.read_bytes()
    irap = 0
    irap_with_both = 0
    pending: dict[int, bytes] = {}
    mdcv_values, cll_values = set(), set()
    for nal in _nal_units(data):
        if not nal:
            continue
        t = (nal[0] >> 1) & 0x3F
        if t == 39:  # prefix SEI
            for ptype, payload in _sei_messages(_rbsp(nal, 2)):
                if ptype in (137, 144):
                    pending[ptype] = payload
        elif t < 32:  # VCL
            if 16 <= t <= 21:
                irap += 1
                if 137 in pending and 144 in pending:
                    irap_with_both += 1
                    m = pending[137]
                    vals = [int.from_bytes(m[k:k + 2], "big") for k in range(0, 16, 2)]
                    vals += [int.from_bytes(m[16:20], "big"), int.from_bytes(m[20:24], "big")]
                    mdcv_values.add(tuple(vals))
                    c = pending[144]
                    cll_values.add((int.from_bytes(c[0:2], "big"), int.from_bytes(c[2:4], "big")))
            pending = {}
    return {"irap_pictures": irap, "irap_with_mdcv_and_cll": irap_with_both,
            "mdcv_values": sorted(mdcv_values), "cll_values": sorted(cll_values)}


def _count_h264(annexb: Path) -> dict:
    idr, hdr_sei = 0, 0
    for nal in _nal_units(annexb.read_bytes()):
        if not nal:
            continue
        t = nal[0] & 0x1F
        if t == 5:
            idr += 1
        elif t == 6:
            for ptype, _ in _sei_messages(_rbsp(nal, 1)):
                if ptype in (137, 144):
                    hdr_sei += 1
    return {"idr_pictures": idr, "hdr_sei_messages": hdr_sei}


def check3_metadata(p: Pattern, video: Path, work: Path) -> dict:
    f = p.fmt
    probe = _ffprobe(video)
    s = probe["streams"][0]
    mi = _mediainfo(video)
    expected = {
        "codec_name": f.codec,
        "profile": "High" if f.codec == "h264" else "Main 10",
        "width": f.width,
        "height": f.height,
        "pix_fmt": f.pix_fmt,
        "r_frame_rate": f"{f.fps.numerator}/{f.fps.denominator}",
        "nb_read_packets": str(len(p.schedule)),
        "color_range": "tv",
        "color_space": f.matrix,
        "color_transfer": f.transfer,
        "color_primaries": f.primaries,
    }
    found = {k: s.get(k) for k in expected}
    mismatches = {k: {"expected": v, "found": found[k]} for k, v in expected.items() if found[k] != v}
    result = {"ffprobe": found, "mismatches": mismatches,
              "level": s.get("level"), "has_b_frames": s.get("has_b_frames"),
              "mediainfo": {k: mi.get(k) for k in (
                  "Format_Profile", "Format_Level", "BitDepth", "ChromaSubsampling", "colour_range",
                  "colour_primaries", "transfer_characteristics", "matrix_coefficients", "HDR_Format",
                  "MasteringDisplay_ColorPrimaries", "MasteringDisplay_Luminance",
                  "MaxCLL", "MaxFALL", "FrameRate", "FrameCount", "BitRate")}}
    annexb = _extract_annexb(video, f.codec, work)
    gop_count = -(-len(p.schedule) // p.gop)
    if f.codec == "hevc":
        sei = _parse_hevc_hdr_sei(annexb)
        result["sei"] = sei
        md = f.hdr10
        want_mdcv = (md.green + md.blue + md.red + md.white_point
                     + (md.max_luminance, md.min_luminance)) if md else None
        sei_ok = (
            md is not None
            and sei["irap_pictures"] == gop_count
            and sei["irap_with_mdcv_and_cll"] == sei["irap_pictures"]
            and sei["mdcv_values"] == [tuple(want_mdcv)]
            and sei["cll_values"] == [(md.max_cll, md.max_fall)]
        )
        result["sei_ok"] = sei_ok
    else:
        h = _count_h264(annexb)
        result["h264"] = h
        sei_ok = h["idr_pictures"] == gop_count and h["hdr_sei_messages"] == 0
        result["sei_ok"] = sei_ok
    # Decodable by the target hardware: H.264 level <= 5.1, HEVC level <= 5.1 (level_idc 153).
    max_level = 51 if f.codec == "h264" else 153
    result["level_ok"] = s.get("level") is not None and int(s["level"]) <= max_level
    result["passed"] = (not mismatches and sei_ok and result["level_ok"]
                        and s.get("has_b_frames") == 0)
    return result
