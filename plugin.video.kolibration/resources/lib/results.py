# -*- coding: utf-8 -*-
"""Phase 1 results: what the user saw for each pattern, the HDMI mode recorded while it played,
and the Kodi settings at that time. Stored as JSON (results.json) plus a readable copy
(results.txt) in the add-on's data folder, so the owner can pass the text on."""
import json
import os

JSON, TEXT = "results.json", "results.txt"
KEEP = 200  # newest entries kept


def load(folder):
    path = os.path.join(folder, JSON)
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except (IOError, OSError, ValueError):
        return []
    return [e for e in data if isinstance(e, dict) and "pattern" in e and "answers" in e] if isinstance(data, list) else []


def _write(path, text):
    with open(path + ".part", "w", encoding="utf-8") as fh:
        fh.write(text)
    os.replace(path + ".part", path)


def save(folder, entries, summary_text):
    if not os.path.isdir(folder):
        os.makedirs(folder)
    _write(os.path.join(folder, JSON), json.dumps(entries[-KEEP:], indent=1, ensure_ascii=False))
    _write(os.path.join(folder, TEXT), summary_text + "\n")


def clear(folder):
    for name in (JSON, TEXT):
        try:
            os.remove(os.path.join(folder, name))
        except OSError:
            pass


def entry(pattern_id, when, answers, hdmi, kodi_lines, tv, version):
    """answers: list of (question text, answer text)."""
    return {"pattern": pattern_id, "time": when, "answers": [{"question": q, "answer": a} for q, a in answers],
            "hdmi": hdmi, "kodi": list(kodi_lines), "tv": tv, "version": version}
