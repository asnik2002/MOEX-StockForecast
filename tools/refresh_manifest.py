"""Explicit maintainer operation; never run as part of verification."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = "MANIFEST_SHA256.json"

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    raw = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT)
    names = sorted(set(raw.decode("utf-8").split("\0")) - {"", MANIFEST})
    entries = {}
    for name in names:
        path = ROOT / name
        if not path.is_file() or not path.resolve().is_relative_to(ROOT):
            raise RuntimeError("Missing or unsafe tracked file: " + name)
        if any(p.is_symlink() or getattr(p, "is_junction", lambda: False)()
               for p in [path, *path.parents] if p != ROOT and p.is_relative_to(ROOT)):
            raise RuntimeError("Linked tracked file: " + name)
        with path.open("rb") as stream:
            entries[name] = hashlib.file_digest(stream, "sha256").hexdigest()
    payload = json.dumps(entries, ensure_ascii=False, indent=2) + "\n"
    if args.write:
        target = ROOT / MANIFEST
        temporary = ROOT / (MANIFEST + ".tmp")
        with temporary.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(payload)
        temporary.replace(target)
        print("Updated", len(entries), "tracked entries; not a release approval")
    else:
        sys.stdout.write(payload)

if __name__ == "__main__":
    main()
