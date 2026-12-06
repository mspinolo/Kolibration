"""Command line: python -m kolibration_patterngen {generate,check,verify} --set probe --out DIR"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from . import checks
from .encode import encode
from .patterns import SETS


def reference_path(out: Path, pattern_id: str) -> Path:
    return out / "reference" / f"{pattern_id}.npz"


def cmd_generate(args: argparse.Namespace) -> int:
    out = Path(args.out)
    (out / "reference").mkdir(parents=True, exist_ok=True)
    manifest = []
    for p in SETS[args.set]():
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
                         "tolerance": r.tolerance, "luma": r.luma}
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


def cmd_check(args: argparse.Namespace) -> int:
    out = Path(args.out)
    patterns = {p.pattern_id: p for p in SETS[args.set]()}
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
        lines.append(
            f"| {e['file']} | {m['width']}x{m['height']} {m['bits']}-bit {m['format']} | "
            f"{'PASS' if c2['passed'] else 'FAIL'} | {'PASS' if c3['passed'] else 'FAIL'} | "
            f"{c2['level_max_abs_error']} / {c2['geometry_max_abs_error']} | "
            f"{'yes' if c2['decoders_identical'] else 'NO'} ({c2['secondary_decoder']}) |")
    lines += [
        "",
        "Check 2 decodes every frame with FFmpeg and with an independent decoder (openh264 for",
        "H.264, libde265 C path for HEVC), requires both outputs to be bit-identical, for HEVC",
        "also requires every decoded picture to match the encoder's MD5 picture-hash SEI, and",
        "compares every measured pixel with the reference frames:",
        "zero tolerance for flat level regions, explicit tolerance (0 in this set) for fine detail.",
        "Check 3 verifies container/stream metadata (ffprobe, MediaInfo), hardware-friendly",
        "profile and level, keyframe count and, for HDR10, the ST 2086 and MaxCLL/MaxFALL SEI",
        "messages in front of every keyframe. Full details: `report.json`.",
        "",
    ]
    (out / "REPORT.md").write_text("\n".join(lines))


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
    for m in json.loads((out / "manifest.json").read_text()):
        digest = hashlib.sha256((out / m["file"]).read_bytes()).hexdigest()
        sums.append(f"{digest}  {m['file']}")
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
