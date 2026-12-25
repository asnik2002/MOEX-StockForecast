"""Verify distribution integrity; strict mode rejects unlisted files."""
import argparse
import hashlib
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent
MANIFEST = "MANIFEST_SHA256.json"

def unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate manifest key: " + key)
        result[key] = value
    return result

def file_digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()

def reserved_component(part):
    stem = part.split(".", 1)[0].rstrip(" ").upper()
    return (stem in {"CON", "PRN", "AUX", "NUL", "CONIN$", "CONOUT$"}
            or bool(re.fullmatch(r"(?:COM|LPT)[1-9¹²³]", stem))
            or any(ord(c) < 32 for c in part))

def verify(root, strict=False):
    root = root.resolve()
    manifest = root / MANIFEST
    if manifest.is_symlink():
        raise ValueError("Manifest symlink")
    entries = json.loads(manifest.read_text(encoding="utf-8"), object_pairs_hook=unique_pairs)
    if not isinstance(entries, dict) or not entries:
        raise ValueError("Invalid or empty manifest")
    errors = []
    seen = set()
    for name, digest in entries.items():
        parts = name.split("/")
        if (not name or any(p in ("", ".", "..") for p in parts)
                or any(c in name for c in '\\:*?"<>|')
                or any(p.endswith((" ", ".")) or reserved_component(p) for p in parts)
                or name.casefold() == MANIFEST.casefold()
                or name.casefold() in seen
                or not isinstance(digest, str)
                or not re.fullmatch(r"[0-9a-f]{64}", digest)):
            errors.append("Invalid manifest entry: " + name)
            continue
        seen.add(name.casefold())
        p = root
        for part in parts:
            p = p / part
            if p.is_symlink() or getattr(p, "is_junction", lambda: False)():
                errors.append("Linked path: " + name)
                break
        else:
            if not p.is_file() or not p.resolve().is_relative_to(root):
                errors.append("Missing or unsafe: " + name)
            elif file_digest(p) != digest:
                errors.append("Hash mismatch: " + name)
    if strict:
        for p in root.rglob("*"):
            name = p.relative_to(root).as_posix()
            if p.is_symlink() or getattr(p, "is_junction", lambda: False)():
                errors.append("Unexpected linked path: " + name)
            elif not p.is_dir() and name != MANIFEST and name not in entries:
                errors.append("Unexpected file: " + name)
    return errors, len(entries)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--strict", action="store_true", help="Verify clean distribution, not installed workspace")
    args = parser.parse_args()
    try:
        errors, count = verify(ROOT, args.strict)
    except (OSError, ValueError, RuntimeError) as exc:
        print("FAIL integrity:", exc)
        return 1
    if errors:
        print("FAIL integrity:", *errors, sep="\n")
        return 1
    print("PASS manifest:", count, "files. SHA integrity, not a digital signature.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
