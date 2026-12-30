#!/usr/bin/env python3
"""Make web versions of the property photos.

Reads full-size JPEGs from source/photos and source/stills and writes
assets/img/photos/<name>-<width>.avif and .jpg at a few widths, plus
assets/img/photos/manifest.json listing what exists and each photo's shape.
Last it cuts share-home.jpg, the picture for shared links.

Usage:
    python3 tools/build_photos.py [--only name1,name2] [--widths 800,1600,2400]
    python3 tools/build_photos.py --jpeg-from-avif      # originals not here: make the missing JPEG copies from the AVIF ones
    python3 tools/build_photos.py --middle              # the 1200 px AVIF copy that sharp phones load, from the widest AVIF copy

Source media is not kept in the repository.
"""
import argparse
import json
import os
import re
from concurrent.futures import ProcessPoolExecutor

from PIL import Image

Image.MAX_IMAGE_PIXELS = None
SRC_DIRS = ["source/photos", "source/stills"]
OUT = "assets/img/photos"


def convert(job):
    path, name, widths = job
    im = Image.open(path).convert("RGB")
    iw, ih = im.size
    made = []
    for w in widths:
        if w > iw:
            continue
        h = round(ih * w / iw)
        base = os.path.join(OUT, f"{name}-{w}")
        if not (os.path.exists(base + ".avif") and os.path.exists(base + ".jpg")):
            fr = im.resize((w, h), Image.LANCZOS)
            fr.save(base + ".jpg", quality=80, optimize=True, progressive=True)
            fr.save(base + ".avif", quality=55, speed=6)
        made.append(w)
    return name, {"width": iw, "height": ih, "ratio": round(iw / ih, 4), "widths": made}


def jpeg_from_avif(job):
    """Make name-width.jpg from the widest AVIF copy of the same photo."""
    name, widths = job
    im = Image.open(os.path.join(OUT, f"{name}-{max(widths)}.avif")).convert("RGB")
    made = 0
    for w in widths:
        out = os.path.join(OUT, f"{name}-{w}.jpg")
        if os.path.exists(out):
            continue
        with Image.open(os.path.join(OUT, f"{name}-{w}.avif")) as same:
            size = same.size            # the exact height the original run gave this width
        fr = im if size == im.size else im.resize(size, Image.LANCZOS)
        fr.save(out, quality=84, optimize=True, progressive=True)
        made += 1
    return made


def share_picture():
    """share-home.jpg: what a chat or a social site shows for a link to the house. 1200 x 630, and under 300 KB, because
    WhatsApp is reported to drop bigger pictures. Cut from the dusk photo of the front, with the pink sky and the whole porch."""
    wide = [f for f in ("front-twilight-2400.avif", "front-twilight-2400.jpg", "front-twilight-1600.jpg") if os.path.exists(os.path.join(OUT, f))]
    if not wide:
        return
    im = Image.open(os.path.join(OUT, wide[0])).convert("RGB")
    w, h = im.size
    tall = round(w * 630 / 1200)
    top = round((h - tall) * 0.3)
    im = im.crop((0, top, w, top + tall)).resize((1200, 630), Image.LANCZOS)
    out = os.path.join(OUT, "share-home.jpg")
    for quality in range(86, 40, -2):
        im.save(out, quality=quality, optimize=True, progressive=True)
        if os.path.getsize(out) < 290_000:
            break
    print("share-home.jpg:", os.path.getsize(out) // 1024, "KB at quality", quality)


def middle(job):
    """A phone with a 3x screen shows a full-width photo with about 1,150 pixels: 800 is too few for it, 1600 is a third too heavy."""
    name, widths = job
    out = os.path.join(OUT, f"{name}-1200.avif")
    if os.path.exists(out) or not {800, 1600} <= set(widths):
        return 0
    im = Image.open(os.path.join(OUT, f"{name}-{max(widths)}.avif")).convert("RGB")
    im.resize((1200, round(im.height * 1200 / im.width)), Image.LANCZOS).save(out, quality=55, speed=6)
    return 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="")
    ap.add_argument("--widths", default="800,1600,2400")
    ap.add_argument("--jpeg-from-avif", action="store_true")
    ap.add_argument("--middle", action="store_true")
    a = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    if a.jpeg_from_avif or a.middle:
        found = {}
        for f in os.listdir(OUT):
            m = re.fullmatch(r"(.+)-(\d+)\.avif", f)
            if m:
                found.setdefault(m[1], []).append(int(m[2]))
        if a.middle:
            with ProcessPoolExecutor(max_workers=3) as ex:
                print(sum(ex.map(middle, sorted(found.items()))), "copies of 1200 px made from", len(found), "photos")
            return
        with ProcessPoolExecutor(max_workers=3) as ex:
            print(sum(ex.map(jpeg_from_avif, sorted(found.items()))), "JPEG copies made from", len(found), "photos")
        share_picture()
        return
    widths = [int(w) for w in a.widths.split(",")]
    only = set(filter(None, a.only.split(",")))
    jobs = []
    for d in SRC_DIRS:
        if not os.path.isdir(d):
            continue
        for f in sorted(os.listdir(d)):
            name, ext = os.path.splitext(f)
            if ext.lower() not in (".jpg", ".jpeg"):
                continue
            if only and name not in only:
                continue
            jobs.append((os.path.join(d, f), name, widths))
    manifest_path = os.path.join(OUT, "manifest.json")
    manifest = json.load(open(manifest_path)) if os.path.exists(manifest_path) else {}
    with ProcessPoolExecutor(max_workers=3) as ex:
        for name, info in ex.map(convert, jobs):
            manifest[name] = info
    json.dump(manifest, open(manifest_path, "w"), indent=1, sort_keys=True)
    print(f"{len(jobs)} photos processed, manifest has {len(manifest)} entries")
    share_picture()


if __name__ == "__main__":
    main()
