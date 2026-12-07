"""Command line: python -m kolibration_patterngen {generate,check,verify} --set probe --out DIR"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from . import checks
from .encode import encode
from .images import P3_NAME, ImagePattern, check_png
from .patterns import SETS

IMAGES_ZIP = "Kolibration-images.zip"
IMAGES_README = """Kolibration image pack - test images for photos and slideshows (PNG, sRGB, full range).

I01 levels: steps 1-20 on black, 230-254 on white.
I02 / I03 resolution 3840x2160 / 1920x1080: 1-pixel gratings, border, overscan outlines.
I04 / I05 gamma 3840x2160 / 1920x1080: the square that blends into its lined surround gives the gamma.
I06 colour sRGB, I07 the same picture in Display P3 with an ICC profile: identical if colour profiles
are applied, I07 duller if they are ignored.

Upload them to a PhotoPrism album to test the whole chain with kodiprism.
Licence: CC0 1.0. Project: https://github.com/mspinolo/Kolibration
"""


def _ffmpeg_png(data, w, h):
    proc = subprocess.run(["ffmpeg", "-v", "error", "-f", "png_pipe", "-i", "-", "-f", "rawvideo",
                           "-pix_fmt", "rgb24", "-"], input=data, capture_output=True)
    if proc.returncode != 0 or len(proc.stdout) != w * h * 3:
        return None
    return np.frombuffer(proc.stdout, np.uint8).reshape(h, w, 3)


def reference_path(out: Path, pattern_id: str) -> Path:
    return out / "reference" / f"{pattern_id}.npz"


def cmd_generate(args: argparse.Namespace) -> int:
    out = Path(args.out)
    (out / "reference").mkdir(parents=True, exist_ok=True)
    manifest = []
    items = SETS[args.set]()
    if items and isinstance(items[0], ImagePattern):
        return _generate_images(args, out, items)
    for p in items:
        if args.only and p.pattern_id not in args.only:
            continue
        t0 = time.time()
        arrays = {"schedule": np.array(p.schedule, np.int16)}
        for i, st in enumerate(p.states):
            ty, tc = st.tolerance_maps()
            arrays.update({f"y{i}": st.y, f"cb{i}": st.cb, f"cr{i}": st.cr,
                           f"ty{i}": ty, f"tc{i}": tc})
        np.savez_compressed(reference_path(out, p.pattern_id), **arrays)
        encode(p, out / p.filename)
        manifest.append({
            "id": p.pattern_id,
            "title": p.title,
            "file": p.filename,
            "format": p.fmt.key,
            "width": p.fmt.width,
            "height": p.fmt.height,
            "bits": p.fmt.bits,
            "frames": len(p.schedule),
            "fps": f"{p.fmt.fps.numerator}/{p.fmt.fps.denominator}",
            "keyframe_interval": p.gop,
            "regions": [{"name": r.name, "kind": r.kind, "rect": [r.x0, r.y0, r.x1, r.y1],
                         "tolerance": r.tolerance, "luma": r.luma, "cb": r.cb, "cr": r.cr}
                        for r in p.states[0].regions],
            "notes": p.notes,
        })
        print(f"generated {p.filename} in {time.time() - t0:.1f} s", flush=True)
    path = out / "manifest.json"
    if args.only and path.exists():
        kept = [m for m in json.loads(path.read_text()) if m["id"] not in {e["id"] for e in manifest}]
        manifest = sorted(kept + manifest, key=lambda m: m["id"])
    path.write_text(json.dumps(manifest, indent=2))
    return 0


def _generate_images(args, out: Path, items) -> int:
    manifest = []
    with zipfile.ZipFile(out / IMAGES_ZIP, "w", zipfile.ZIP_DEFLATED) as zf:
        for ip in items:
            data = ip.png_bytes()
            (out / ip.filename).write_bytes(data)
            info = zipfile.ZipInfo("Kolibration-images/" + ip.filename, date_time=(2026, 1, 1, 0, 0, 0))
            zf.writestr(info, data)
            manifest.append({"id": ip.pattern_id, "title": ip.title, "file": ip.filename, "format": "png-display-p3" if ip.icc_name == P3_NAME else "png-srgb",
                             "width": ip.rgb.shape[1], "height": ip.rgb.shape[0], "bits": 8, "icc": ip.icc_name,
                             "notes": ip.notes})
            print(f"generated {ip.filename}", flush=True)
        for name, text in (("README.txt", IMAGES_README),
                           ("LICENSE-CC0-1.0.txt", (Path(__file__).resolve().parents[3] / "LICENSES" /
                                                    "CC0-1.0.txt").read_text())):
            zf.writestr(zipfile.ZipInfo("Kolibration-images/" + name, date_time=(2026, 1, 1, 0, 0, 0)), text)
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2))
    return 0


def _check_images(args, out: Path, items) -> int:
    report = {"set": args.set, "patterns": []}
    ok = True
    for ip in items:
        r = check_png(ip, (out / ip.filename).read_bytes(), _ffmpeg_png)
        entry = {"id": ip.pattern_id, "file": ip.filename, "check2": {"passed": r["check2"], **{
            k: r[k] for k in ("pillow_equals_reference", "ffmpeg_equals_reference")}},
                 "check3": {"passed": r["check3"], **{k: r[k] for k in (
                     "size", "bit_depth", "colour_type", "chunks", "icc_matches", "icc_description")}},
                 "passed": r["passed"]}
        ok &= r["passed"]
        report["patterns"].append(entry)
        print(f"{ip.pattern_id}: check2={'PASS' if r['check2'] else 'FAIL'} "
              f"check3={'PASS' if r['check3'] else 'FAIL'}", flush=True)
    with zipfile.ZipFile(out / IMAGES_ZIP) as zf:
        zip_ok = all(zf.read("Kolibration-images/" + ip.filename) == (out / ip.filename).read_bytes()
                     for ip in items) and zf.testzip() is None
    report["zip_matches_files"] = zip_ok
    report["passed"] = ok and zip_ok
    (out / "report.json").write_text(json.dumps(report, indent=2))
    return 0 if report["passed"] else 1


def cmd_check(args: argparse.Namespace) -> int:
    out = Path(args.out)
    items = SETS[args.set]()
    if items and isinstance(items[0], ImagePattern):
        return _check_images(args, out, items)
    patterns = {p.pattern_id: p for p in items}
    report = {"set": args.set, "patterns": []}
    ok = True
    for pid, p in patterns.items():
        if args.only and pid not in args.only:
            continue
        video = out / p.filename
        entry = {"id": pid, "file": p.filename}
        entry["check2"] = checks.check2_decode(p, video, reference_path(out, pid), out / "work")
        entry["check3"] = checks.check3_metadata(p, video, out / "work")
        entry["passed"] = entry["check2"]["passed"] and entry["check3"]["passed"]
        ok &= entry["passed"]
        report["patterns"].append(entry)
        print(f"{pid}: check2={'PASS' if entry['check2']['passed'] else 'FAIL'} "
              f"check3={'PASS' if entry['check3']['passed'] else 'FAIL'}", flush=True)
    report["passed"] = ok
    (out / "report.json").write_text(json.dumps(report, indent=2))
    return 0 if ok else 1


def _check1(root: Path) -> dict:
    proc = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
                           str(root / "tests")], cwd=root, capture_output=True, text=True)
    summary = [ln for ln in proc.stdout.strip().splitlines() if "passed" in ln or "failed" in ln]
    return {"passed": proc.returncode == 0, "summary": summary[-1] if summary else proc.stdout[-500:]}


def _write_report_md(out: Path, check1: dict, report: dict) -> None:
    manifest = {m["id"]: m for m in json.loads((out / "manifest.json").read_text())}
    lines = [
        f"# Kolibration pattern set `{report['set']}` — verification report",
        "",
        f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
        "",
        f"**Overall: {'PASS' if report['passed'] and check1['passed'] else 'FAIL'}**",
        "",
        f"- Check 1 (maths vs colour-science and published values, spec consistency, "
        f"self-tests of the checks): **{'PASS' if check1['passed'] else 'FAIL'}** — {check1['summary']}",
        "",
        "| Pattern | Format | Check 2 decoded values | Check 3 metadata | Max error (level / detail) |"
        " Decoders bit-identical |",
        "|---|---|---|---|---|---|",
    ]
    for e in report["patterns"]:
        m, c2, c3 = manifest[e["id"]], e["check2"], e["check3"]
        if "pillow_equals_reference" in c2:  # images: lossless, every pixel compared
            err = "0 / 0" if c2["passed"] else "≠"
            same = "yes (Pillow, FFmpeg)" if c2["passed"] else "NO"
        else:
            err = f"{c2['level_max_abs_error']} / {c2['geometry_max_abs_error']}"
            same = f"{'yes' if c2['decoders_identical'] else 'NO'} ({c2['secondary_decoder']})"
        lines.append(
            f"| {e['file']} | {m['width']}x{m['height']} {m['bits']}-bit {m['format']} | "
            f"{'PASS' if c2['passed'] else 'FAIL'} | {'PASS' if c3['passed'] else 'FAIL'} | {err} | {same} |")
    if report.get("zip_matches_files") is not None:
        lines += ["", f"- `{IMAGES_ZIP}` contains exactly the checked files: "
                      f"**{'yes' if report['zip_matches_files'] else 'NO'}**"]
    if report.get("zip_matches_files") is not None:  # image set
        lines += [
            "",
            "Check 2 decodes every PNG with Pillow and with FFmpeg and requires every pixel of both to",
            "equal the reference image. Check 3 reads the PNG structure: size, 8-bit RGB, chunk CRCs,",
            "exactly one iCCP chunk equal to the expected profile, no gAMA/cHRM/sRGB/text/time chunks.",
            "Full details: `report.json`.",
        ]
    else:
        tolerances = sorted({(m["id"], r["name"], r["tolerance"]) for m in manifest.values()
                             for r in m.get("regions", []) if r["tolerance"]})
        detail = ("explicit tolerance for fine detail, 0 in this set" if not tolerances else
                  "explicit tolerance for fine detail: " + ", ".join(f"{i} `{n}` ±{t}" for i, n, t in tolerances)
                  + ", 0 elsewhere")
        lines += [
            "",
            "Check 2 decodes every frame with FFmpeg and with an independent decoder (openh264 for",
            "H.264, libde265 C path for HEVC), requires both outputs to be bit-identical, for HEVC",
            "also requires every decoded picture to match the encoder's MD5 picture-hash SEI, and",
            "compares every measured pixel (luma and chroma) with the reference frames:",
            f"zero tolerance for flat level regions, {detail}.",
            "Check 3 verifies container/stream metadata (ffprobe, MediaInfo), hardware-friendly",
            "profile and level, keyframe count and, for HDR10, the ST 2086 and MaxCLL/MaxFALL SEI",
            "messages in front of every keyframe. Full details: `report.json`.",
        ]
    (out / "REPORT.md").write_text("\n".join(lines) + "\n")


def cmd_verify(args: argparse.Namespace) -> int:
    out = Path(args.out)
    root = Path(__file__).resolve().parent.parent
    check1 = _check1(root)
    print(f"check1={'PASS' if check1['passed'] else 'FAIL'} {check1['summary']}", flush=True)
    rc = cmd_check(args)
    report = json.loads((out / "report.json").read_text())
    report["check1"] = check1
    (out / "report.json").write_text(json.dumps(report, indent=2))
    _write_report_md(out, check1, report)
    sums = []
    files = [m["file"] for m in json.loads((out / "manifest.json").read_text())]
    if (out / IMAGES_ZIP).exists():
        files.append(IMAGES_ZIP)
    for name in files:
        sums.append(f"{hashlib.sha256((out / name).read_bytes()).hexdigest()}  {name}")
    (out / "SHA256SUMS").write_text("\n".join(sums) + "\n")
    return 0 if (rc == 0 and check1["passed"]) else 1


def main() -> int:
    ap = argparse.ArgumentParser(prog="kolibration_patterngen")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("generate", "check", "verify"):
        sp = sub.add_parser(name)
        sp.add_argument("--set", default="probe", choices=sorted(SETS))
        sp.add_argument("--out", required=True)
        sp.add_argument("--only", nargs="*")
    args = ap.parse_args()
    return {"generate": cmd_generate, "check": cmd_check, "verify": cmd_verify}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
