#!/usr/bin/env python3
"""Repository checks: relative Markdown links resolve, presets parse, no private values."""
import configparser
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
errors = []

# 1. relative links in Markdown files point at existing files
for md in ROOT.rglob("*.md"):
    if ".git" in md.parts:
        continue
    for target in re.findall(r"\]\(([^)#\s]+)(?:#[^)]*)?\)", md.read_text(encoding="utf-8")):
        if re.match(r"^[a-z]+://", target) or target.startswith("mailto:"):
            continue
        if not (md.parent / target).exists():
            errors.append(f"{md.relative_to(ROOT)}: broken link -> {target}")

# 2. the router preset is a valid INI file with the expected shape
ini = configparser.ConfigParser(strict=True, interpolation=None)
ini.read(ROOT / "compose" / "config" / "models.ini", encoding="utf-8")
if "*" not in ini:
    errors.append("models.ini: missing [*] section")
startup = [s for s in ini.sections() if ini[s].get("load-on-startup") == "true"]
if len(startup) != 1:
    errors.append(f"models.ini: exactly one model must load on startup, found {startup}")
for s in ini.sections():
    if s != "*" and not (ini[s].get("hf-repo") or ini[s].get("model")):
        errors.append(f"models.ini: [{s}] has neither hf-repo nor model")

# 3. only documentation address ranges and example names
private = re.compile(r"\b(?:192\.168|10\.\d+|172\.(?:1[6-9]|2\d|3[01]))\.\d+\.\d+\b")
for f in ROOT.rglob("*"):
    if not f.is_file() or ".git" in f.parts or f.suffix in {".svg", ".pyc"} or f.name == "check_repo.py":
        continue
    for n, line in enumerate(f.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
        if private.search(line):
            errors.append(f"{f.relative_to(ROOT)}:{n}: private address, use 192.0.2.x")

for e in errors:
    print("ERROR:", e)
print("check_repo:", "FAILED" if errors else "ok")
sys.exit(1 if errors else 0)
