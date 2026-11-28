#!/usr/bin/env python3
"""Make web versions of the property photos.

Reads full-size JPEGs from source/photos and source/stills and writes
assets/img/photos/<name>-<width>.avif and .jpg at a few widths, plus
assets/img/photos/manifest.json listing what exists and each photo's shape.

Usage:
    python3 tools/build_photos.py [--only name1,name2] [--widths 800,1600,2400]

Source media is not kept in the repository.
"""
import argparse
import json
import os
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="")
    ap.add_argument("--widths", default="800,1600,2400")
    a = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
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


if __name__ == "__main__":
    main()
