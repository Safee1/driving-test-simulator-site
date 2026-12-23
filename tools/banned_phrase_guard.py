#!/usr/bin/env python3
"""Fail if banned marketing phrases appear in site text. Usage: python tools/banned_phrase_guard.py"""
import re, sys, pathlib
ROOT = pathlib.Path(__file__).resolve().parent.parent
BANNED = [
    ("road-verified claim", re.compile(r"road[-\s]?verified", re.I)),
    ("'real test routes'", re.compile(r"real test routes", re.I)),
    ("'DVSA standard'", re.compile(r"DVSA standard", re.I)),
    ("'checked and dated'", re.compile(r"checked and dated", re.I)),
    ("route/loop count", re.compile(r"\b\d[\d,]*\s*\+?\s*(hand-picked\s+)?(routes|loops)\b", re.I)),
    ("pass-rate claim", re.compile(r"\b\d{1,3}\s*%\s*(pass|success)", re.I)),
    # PassTrack allowed only inside the Play package id
    ("PassTrack brand", re.compile(r"(?<!drivingtestsimulator\.)pass\s*track", re.I)),
]
SKIP = {".git", "node_modules"}
hits = 0
for p in ROOT.rglob("*"):
    if p.is_dir() or SKIP & set(p.parts) or p.suffix not in {".html", ".md", ".txt", ".xml", ".json"} or p.name == "README.md":
        continue
    for i, line in enumerate(p.read_text(encoding="utf8", errors="ignore").splitlines(), 1):
        for name, rx in BANNED:
            if rx.search(line):
                hits += 1
                print(f"{p.relative_to(ROOT)}:{i} [{name}] {line.strip()[:110]}")
print(f"FAIL: {hits}" if hits else "PASS")
sys.exit(1 if hits else 0)
