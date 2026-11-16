#!/usr/bin/env python3
"""
Photoblog builder (macOS: uses sips and mdls, no other dependencies).

Usage:
    python3 photos.py

1. Put original photos in photoblog/ (git-ignored; files starting with "_" are skipped).
2. Each new original is resized into images/photos/ (a square thumbnail plus 800px and
   1400px versions) with all metadata removed (EXIF, GPS, XMP; the colour profile is kept),
   and gets an entry in photos.json with its date and camera filled in.
3. Fill in "place", "alt" (a short description for screen readers) and "note" in
   photos.json, then run the script again. It rebuilds photos/index.html (the thumbnail
   grid) and photos/<id>.html (one page per photo with previous/next links), newest first.

The exact GPS location is never published; "place" is whatever you write.
"""

import html
import json
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

SOURCE_DIR = Path("photoblog")
IMAGE_DIR = Path("images/photos")
PAGE_DIR = Path("photos")
DATA = Path("photos.json")
WIDTHS = (800, 1400)
THUMB = 480
QUALITY = 80
EXTENSIONS = {".jpg", ".jpeg"}

INTRO = ("I take photos of scenes that make me feel something: a change in the light, a quiet "
         "corner of a city, a moment I want to remember. These are the ones I keep coming back to, "
         "so I gave them a place here.")


# ── Images ──

def strip_metadata(path):
    """Drop every JPEG APPn/COM segment except JFIF (APP0) and the ICC profile (APP2)."""
    data = path.read_bytes()
    if data[:2] != b"\xff\xd8":
        sys.exit(f"{path}: not a JPEG")
    out = bytearray(data[:2])
    i = 2
    while i < len(data):
        if data[i] != 0xFF:
            sys.exit(f"{path}: unexpected JPEG structure")
        marker = data[i + 1]
        if marker == 0xFF:  # fill byte
            i += 1
            continue
        if marker == 0xDA:  # start of scan: the rest is image data
            out += data[i:]
            break
        length = int.from_bytes(data[i + 2:i + 4], "big")
        segment = data[i:i + 2 + length]
        is_metadata = (0xE1 <= marker <= 0xEF and marker != 0xE2) or marker == 0xFE
        if not is_metadata:
            out += segment
        i += 2 + length
    path.write_bytes(bytes(out))


def exif_orientation(path):
    """EXIF Orientation tag (1 = upright, 3 = 180, 6 = 90 cw, 8 = 270 cw), or 1 if missing."""
    data = path.read_bytes()[:131072]
    start = data.find(b"Exif\x00\x00")
    if start < 0:
        return 1
    tiff = start + 6
    order = "little" if data[tiff:tiff + 2] == b"II" else "big"
    u16 = lambda o: int.from_bytes(data[o:o + 2], order)
    u32 = lambda o: int.from_bytes(data[o:o + 4], order)
    ifd = tiff + u32(tiff + 4)
    for k in range(u16(ifd)):
        entry = ifd + 2 + 12 * k
        if u16(entry) == 0x0112:
            return u16(entry + 8)
    return 1


def pixel_size(path):
    out = subprocess.run(["sips", "-g", "pixelWidth", "-g", "pixelHeight", str(path)],
                         capture_output=True, text=True, check=True).stdout
    return (int(re.search(r"pixelWidth: (\d+)", out).group(1)),
            int(re.search(r"pixelHeight: (\d+)", out).group(1)))


def sips(*args):
    subprocess.run(["sips", *map(str, args)], capture_output=True, check=True)


def image_paths(pid):
    return {"thumb": IMAGE_DIR / f"{pid}-thumb.jpg",
            **{w: IMAGE_DIR / f"{pid}-{w}.jpg" for w in WIDTHS}}


def process(src, pid):
    """Write any missing web versions of one original."""
    paths = image_paths(pid)
    if all(p.exists() for p in paths.values()):
        return
    # Stripping metadata also drops the Orientation tag, so rotate the pixels themselves first.
    rotation = {3: 180, 6: 90, 8: 270}.get(exif_orientation(src), 0)
    upright = IMAGE_DIR / f".{pid}-upright.jpg"
    sips("-s", "format", "jpeg", "-s", "formatOptions", 95, "-r", rotation, src, "--out", upright)
    for width in WIDTHS:
        out = paths[width]
        if not out.exists():
            sips("-s", "format", "jpeg", "-s", "formatOptions", QUALITY,
                 "--resampleWidth", width, upright, "--out", out)
            strip_metadata(out)
    if not paths["thumb"].exists():
        w, h = pixel_size(upright)
        side = min(w, h)
        sips("-c", side, side, upright, "--out", upright)  # centred square crop
        sips("-s", "format", "jpeg", "-s", "formatOptions", QUALITY,
             "-z", THUMB, THUMB, upright, "--out", paths["thumb"])
        strip_metadata(paths["thumb"])
    upright.unlink()


# ── Metadata from the original ──

def metadata(path):
    names = ["AcquisitionModel", "LensModel", "FocalLength", "FocalLength35mm",
             "FNumber", "ExposureTimeSeconds", "ISOSpeed", "ContentCreationDate"]
    args = ["mdls"] + [a for n in names for a in ("-name", "kMDItem" + n)] + [str(path)]
    text = subprocess.run(args, capture_output=True, text=True, check=True).stdout
    meta = {}
    for name in names:
        m = re.search(rf"kMDItem{name}\s*=\s*(.+)", text)
        value = m.group(1).strip() if m else "(null)"
        meta[name] = None if value == "(null)" else value.strip('"')
    return meta


def camera_line(meta):
    parts = []
    if meta["AcquisitionModel"]:
        parts.append(meta["AcquisitionModel"])
    lens = meta["LensModel"]
    if lens and not lens.lower().startswith(("iphone", "back", "front")):
        parts.append(lens.replace("Canon ", ""))
    focal = meta["FocalLength35mm"] or meta["FocalLength"]
    if focal:
        parts.append(f"{float(focal):g} mm")
    if meta["FNumber"]:
        parts.append(f"ƒ/{round(float(meta['FNumber']), 1):g}")
    if meta["ExposureTimeSeconds"]:
        t = float(meta["ExposureTimeSeconds"])
        parts.append(f"{t:g} s" if t >= 1 else f"1/{round(1 / t)} s")
    if meta["ISOSpeed"]:
        parts.append(f"ISO {meta['ISOSpeed']}")
    return " · ".join(parts)


def new_entry(src, pid):
    meta = metadata(src)
    taken = meta["ContentCreationDate"]
    width, height = pixel_size(image_paths(pid)[WIDTHS[-1]])
    return {
        "id": pid,
        "taken": taken[:10] if taken else "",
        "place": "",
        "alt": "",
        "note": "",
        "camera": camera_line(meta),
        "width": width,
        "height": height,
    }


# ── Pages ──

def page(title, body, active_class):
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{html.escape(title)}</title>
  <link rel="stylesheet" href="../style.css">
  <script src="../greeting.js" defer></script>
</head>
<body>

<header>
  <div class="header-inner">
    <a class="site-title" href="../index.html">Kadir Yavuz Kurt</a>
    <nav>
      <a href="../index.html">Home</a>
      <a href="../blog.html">Blog</a>
      <a href="./" {active_class}>Photos</a>
      <a href="../cv.html">CV</a>
    </nav>
  </div>
</header>

<div class="page">
  <main class="content">
{body}
  </main>
</div>

<footer>
  &copy; 2026 Kadir Yavuz Kurt &mdash;
  <a href="https://github.com/kyavuzkurt" target="_blank" rel="noopener">GitHub</a>
</footer>

</body>
</html>
"""


def month(taken):
    return datetime.strptime(taken, "%Y-%m-%d").strftime("%B %Y") if taken else ""


def grid_page(photos):
    items = "\n".join(
        f'      <li><a href="{p["id"]}.html"><img src="../images/photos/{p["id"]}-thumb.jpg" '
        f'alt="{html.escape(p["alt"])}" width="{THUMB}" height="{THUMB}" loading="lazy" decoding="async"></a></li>'
        for p in photos)
    body = f"""    <h1>Photos</h1>
    <p>
      {INTRO}
    </p>

    <ul class="photo-grid">
{items}
    </ul>"""
    return page("Photos — Kadir Yavuz Kurt", body, 'class="active" aria-current="page"')


def photo_page(p, prev, nxt, index, total):
    e = html.escape
    large, small = f"../images/photos/{p['id']}-{WIDTHS[-1]}.jpg", f"../images/photos/{p['id']}-{WIDTHS[0]}.jpg"
    prev_link = (f'<a href="{prev["id"]}.html" rel="prev">&larr; Previous</a>' if prev
                 else '<span aria-hidden="true"></span>')
    next_link = (f'<a href="{nxt["id"]}.html" rel="next">Next &rarr;</a>' if nxt
                 else '<span aria-hidden="true"></span>')
    note = f'\n    <p class="photo-note">{e(p["note"])}</p>' if p["note"] else ""
    body = f"""    <a class="photo-image" style="--ar: {p['width']} / {p['height']}" href="{large}">
      <img src="{large}" srcset="{small} {WIDTHS[0]}w, {large} {WIDTHS[1]}w"
           sizes="(max-width: 728px) calc(100vw - 2.5rem), 680px" width="{p['width']}" height="{p['height']}"
           alt="{e(p['alt'])}" decoding="async">
    </a>
    <h1 class="photo-meta"><span class="photo-place">{e(p['place'])}</span> <span class="photo-date">{month(p['taken'])}</span></h1>
    <p class="photo-camera">{e(p['camera'])}</p>{note}

    <nav class="photo-pager" aria-label="Photo navigation">
      {prev_link}
      <a href="./">All photos <span class="photo-count">{index} / {total}</span></a>
      {next_link}
    </nav>"""
    title = f"{p['place'] or 'Photo'} — Photos — Kadir Yavuz Kurt"
    return page(title, body, 'class="active"')


def build(photos):
    PAGE_DIR.mkdir(exist_ok=True)
    # Newest first; photos without a date go last.
    photos = sorted(photos, key=lambda p: (p["taken"] or "0000", p["id"]), reverse=True)
    (PAGE_DIR / "index.html").write_text(grid_page(photos), encoding="utf-8")
    keep = {"index.html"}
    for i, p in enumerate(photos):
        prev = photos[i - 1] if i > 0 else None
        nxt = photos[i + 1] if i + 1 < len(photos) else None
        name = f"{p['id']}.html"
        (PAGE_DIR / name).write_text(photo_page(p, prev, nxt, i + 1, len(photos)), encoding="utf-8")
        keep.add(name)
    for stale in PAGE_DIR.glob("*.html"):
        if stale.name not in keep:
            stale.unlink()
    return photos


def main():
    IMAGE_DIR.mkdir(parents=True, exist_ok=True)
    photos = json.loads(DATA.read_text(encoding="utf-8")) if DATA.exists() else []
    known = {p["id"] for p in photos}
    if SOURCE_DIR.exists():
        for src in sorted(SOURCE_DIR.iterdir()):
            if src.suffix.lower() not in EXTENSIONS or src.name.startswith("_"):
                continue
            pid = src.stem.lower()
            process(src, pid)
            if pid not in known:
                photos.append(new_entry(src, pid))
                known.add(pid)
                print(f"  added {src.name}: fill in place, alt and note in {DATA}", file=sys.stderr)
    photos = build(photos)
    DATA.write_text(json.dumps(photos, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    import assets  # cache-busting versions on style.css / greeting.js links
    assets.stamp()
    missing = [p["id"] for p in photos if not p["place"] or not p["alt"]]
    print(f"  built {PAGE_DIR}/index.html and {len(photos)} photo pages", file=sys.stderr)
    if missing:
        print(f"  still missing place/alt: {', '.join(missing)}", file=sys.stderr)


if __name__ == "__main__":
    main()
