"""Helpers for the tests of the secret scan (tools/precommit_scan.py). Standard library only.

Copied from docs-agent's tests/packageutil.py (IceColdVeritas/doc-ai).
"""
import math
import os
import secrets
import subprocess
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

ROOT = os.path.dirname(HERE)
SCANNER = os.path.join(ROOT, "tools", "precommit_scan.py")

# A session log line with nothing secret in it. Committing it is still refused
# unless ALLOWED_JSONL in tools/precommit_scan.py names its path.
CLEAN_JSONL = '{"type": "session", "version": 4, "id": "clean-room", "cwd": "/work"}\n'

_ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789"


def repo_file(*parts):
    return os.path.join(ROOT, *parts)


def write(path, text):
    """Write a UTF-8 file with LF endings, creating parent folders, and return the path."""
    folder = os.path.dirname(path)
    if folder:
        os.makedirs(folder, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)
    return path


def run_scan(*paths, timeout=120):
    """Run tools/precommit_scan.py from the repository root with the given paths."""
    if not os.path.isfile(SCANNER):
        raise AssertionError("tools/precommit_scan.py is missing from the repository root")
    command = [sys.executable, SCANNER] + [str(p) for p in paths]
    return subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=timeout)


def combined(process):
    return (process.stdout or "") + (process.stderr or "")


def entropy(value):
    """Shannon entropy in bits per character."""
    if not value:
        return 0.0
    total = float(len(value))
    return -sum((count / total) * math.log2(count / total) for count in Counter(value).values())


def high_entropy_token(length, prefix="+"):
    """A fake value of exactly ``length`` characters with entropy above 4 bits per character.

    Characters are drawn without replacement, so 24 characters give about 4.5 bits
    per character: comfortably above the 3.5 the scrub's strict rescan needs, and
    the leading ``+`` keeps it out of the key/value detector, so only the strict
    rescan can see it.
    """
    body_length = length - len(prefix)
    if body_length > len(_ALPHABET):
        body_length = len(_ALPHABET)
    pool = list(_ALPHABET)
    body = []
    for _ in range(body_length):
        index = secrets.randbelow(len(pool))
        body.append(pool.pop(index))
    # A prefix is part of the value; keep the total length exact.
    body = body[:length - len(prefix)]
    return prefix + "".join(body)


def redactable_token(length=32):
    """A fake value the scrub's normal key/value pass detects, so nothing is residual."""
    return "".join(secrets.choice(_ALPHABET) for _ in range(length))
