"""Synchronize Preview 38 HTML metadata to Preview 39 without weakening CSP."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
HTML = ROOT / "dist" / "MOEX_StockForecast_040_4_78.html"

def digest(body):
    return "sha256-" + base64.b64encode(hashlib.sha256(body.encode("utf-8")).digest()).decode("ascii")

def synchronize(html, version):
    match = re.search(r"040\.4\.82.*?Preview (\d+)", version)
    if not match or match.group(1) != "39":
        raise ValueError("Expected Preview 39 metadata")
    old = "040.4.82 Preview 38"
    new = "040.4.82 Preview 39"
    old_title = "MOEX StockForecast 040.4.82 · Preview 38 · Candidate · NON-RELEASE"
    new_title = old_title.replace("Preview 38", "Preview 39")
    scripts = list(re.finditer(r"<script\b[^>]*>([\s\S]*?)</script\s*>", html, re.I))
    affected = [m for m in scripts if old in m.group(1)]
    if not affected and new_title in html and any(new in m.group(1) for m in scripts):
        return html
    if len(affected) != 1 or html.count(old_title) != 1:
        raise ValueError("Unexpected HTML version layout")
    m = affected[0]
    body = m.group(1)
    if body.count(old) != 1:
        raise ValueError("Unexpected script version count")
    updated = body.replace(old, new)
    old_hash, new_hash = digest(body), digest(updated)
    if html.count("'" + old_hash + "'") != 1:
        raise ValueError("Expected exact original CSP hash")
    result = html[:m.start(1)] + updated + html[m.end(1):]
    return result.replace("'" + old_hash + "'", "'" + new_hash + "'", 1).replace(old_title, new_title, 1)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    version = json.loads((ROOT / "VERSION.json").read_text(encoding="utf-8"))
    if version.get("releaseGate") != "BLOCKED":
        raise ValueError("Expected blocked candidate")
    original = HTML.read_bytes().decode("utf-8")
    updated = synchronize(original, version["version"])
    print("HTML version:", "already synchronized" if updated == original else "update required")
    if args.write and updated != original:
        temporary = HTML.with_suffix(".html.tmp")
        with temporary.open("xb") as stream:
            stream.write(updated.encode("utf-8"))
        temporary.replace(HTML)
        print("Updated HTML and affected CSP hash; regenerate manifest separately")

if __name__ == "__main__":
    main()
