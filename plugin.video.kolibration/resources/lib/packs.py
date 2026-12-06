# -*- coding: utf-8 -*-
"""Pattern packs: download from the Kolibration repository and SHA-256 verification.

A pack is a folder with the pattern videos and a SHA256SUMS file (`<hex>  <name>` per line).
Downloads are streamed to `<name>.part`, hashed while streaming and renamed only when the hash
matches; SHA256SUMS is written last, so a folder with SHA256SUMS is always complete.
"""
import hashlib
import os
import re

SUMS = "SHA256SUMS"
CHUNK = 256 * 1024
_SUM_LINE = re.compile(r"^([0-9a-fA-F]{64}) [ *]([A-Za-z0-9][A-Za-z0-9._-]{0,127})$")


class PackError(Exception):
    """`kind` names the problem (used to pick the message); `detail` is shown with it."""

    def __init__(self, kind, detail=""):
        Exception.__init__(self, "%s: %s" % (kind, detail))
        self.kind = kind
        self.detail = detail


def parse_sums(text):
    """SHA256SUMS text -> {name: lowercase hex}. Refuses anything that could escape the folder."""
    sums = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        m = _SUM_LINE.match(line)
        if not m or m.group(2) in (".", "..") or m.group(2) == SUMS:
            raise PackError("list", line[:80])
        name = m.group(2)
        if name in sums:
            raise PackError("list", "duplicate " + name)
        sums[name] = m.group(1).lower()
    if not sums:
        raise PackError("list", "empty")
    return sums


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(CHUNK), b""):
            h.update(block)
    return h.hexdigest()


def read_sums(folder):
    path = os.path.join(folder, SUMS)
    if not os.path.isfile(path):
        return None
    with open(path, encoding="utf-8") as fh:
        return parse_sums(fh.read())


def check_file(folder, name, sums=None):
    """Raise PackError unless `folder/name` exists and matches the folder's SHA256SUMS."""
    sums = read_sums(folder) if sums is None else sums
    if sums is None:
        raise PackError("unverified", folder)
    path = os.path.join(folder, name)
    if not os.path.isfile(path):
        raise PackError("missing", name)
    if name not in sums or sha256_file(path) != sums[name]:
        raise PackError("mismatch", name)
    return path


def status(folder, names):
    """(present_and_verified, total) for the given file names."""
    try:
        sums = read_sums(folder)
    except PackError:
        return 0, len(names)
    if sums is None:
        return 0, len(names)
    ok = 0
    for n in names:
        try:
            check_file(folder, n, sums)
            ok += 1
        except PackError:
            pass
    return ok, len(names)


def _fetch(opener, url, timeout):
    return opener(url, timeout=timeout)


def download(base_url, folder, names, opener, timeout=30, progress=None):
    """Download `names` (and SHA256SUMS) from `base_url` into `folder`, verifying every file.

    `opener(url, timeout=...)` returns a file-like response (urllib.request.urlopen in Kodi).
    `progress(index, total, name)` is called before each file; returning False cancels.
    Returns the number of files downloaded. Raises PackError.
    """
    if not base_url.endswith("/"):
        base_url += "/"
    if not base_url.startswith("https://") and not base_url.startswith("http://"):
        raise PackError("network", "unsupported address " + base_url)
    try:
        with _fetch(opener, base_url + SUMS, timeout) as resp:
            sums_text = resp.read(1024 * 1024).decode("utf-8")
    except PackError:
        raise
    except Exception as exc:  # urllib errors, timeouts, decoding
        raise PackError("network", str(exc))
    sums = parse_sums(sums_text)
    for n in names:
        if n not in sums:
            raise PackError("not_offered", n)
    if not os.path.isdir(folder):
        os.makedirs(folder)
    old_sums = os.path.join(folder, SUMS)
    if os.path.exists(old_sums):
        os.remove(old_sums)  # the folder is incomplete until every file is verified again
    for i, name in enumerate(names):
        if progress is not None and progress(i, len(names), name) is False:
            raise PackError("cancelled")
        dest = os.path.join(folder, name)
        if os.path.isfile(dest) and sha256_file(dest) == sums[name]:
            continue  # already there and intact
        part = dest + ".part"
        h = hashlib.sha256()
        try:
            with _fetch(opener, base_url + name, timeout) as resp, open(part, "wb") as out:
                for block in iter(lambda: resp.read(CHUNK), b""):
                    h.update(block)
                    out.write(block)
        except Exception as exc:
            _remove(part)
            raise PackError("network", str(exc))
        if h.hexdigest() != sums[name]:
            _remove(part)
            raise PackError("mismatch", name)
        os.replace(part, dest)
    with open(old_sums + ".part", "w", encoding="utf-8") as fh:
        fh.write("".join("%s  %s\n" % (sums[n], n) for n in names))
    os.replace(old_sums + ".part", old_sums)
    return len(names)


def _remove(path):
    try:
        os.remove(path)
    except OSError:
        pass
