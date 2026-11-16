#!/usr/bin/env python3
"""
Cache-busting for the shared stylesheet and script.

Usage:
    python3 assets.py

Rewrites every link to style.css and greeting.js in the site's HTML pages to
include a short fingerprint of the file's contents, e.g. style.css?v=3f9a1c2e.
Browsers keep the cached copy until the file actually changes, then fetch the new
one immediately. Run it after editing style.css or greeting.js; build.py and
photos.py run it automatically.
"""

import hashlib
import re
from pathlib import Path

ASSETS = ("style.css", "greeting.js")
SKIP_DIRS = {".git", ".claude", "photoblog", "node_modules"}


def fingerprint(path):
    return hashlib.sha1(Path(path).read_bytes()).hexdigest()[:8]


def html_files():
    for path in Path(".").rglob("*.html"):
        if not SKIP_DIRS.intersection(path.parts):
            yield path


def stamp():
    versions = {name: fingerprint(name) for name in ASSETS}
    pattern = re.compile(r'((?:href|src)="(?:\.\./|/)?(' + "|".join(map(re.escape, ASSETS)) + r'))(?:\?v=[0-9a-f]+)?"')
    changed = 0
    for path in html_files():
        text = path.read_text(encoding="utf-8")
        new = pattern.sub(lambda m: f'{m.group(1)}?v={versions[m.group(2)]}"', text)
        if new != text:
            path.write_text(new, encoding="utf-8")
            changed += 1
    return versions, changed


if __name__ == "__main__":
    versions, changed = stamp()
    print("  " + ", ".join(f"{name}?v={v}" for name, v in versions.items()) + f" ({changed} pages updated)")
