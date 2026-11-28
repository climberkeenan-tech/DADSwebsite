#!/usr/bin/env python3
"""Build the responsive images for scene 2 (the sunrise living room).

Usage:
    python3 tools/build_images.py --sunrise source/stills/living-sunrise.jpg

The source photo is "Main Living Area Sunrise (1).jpg" from the October 2023
shoot. Source media is not kept in the repository.
"""
import argparse
import os
from PIL import Image

Image.MAX_IMAGE_PIXELS = None


def save(frame, base):
    frame.save(base + ".jpg", quality=80, optimize=True, progressive=True)
    frame.save(base + ".webp", quality=78, method=6)
    frame.save(base + ".avif", quality=55, speed=3)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sunrise", required=True)
    ap.add_argument("--out", default="assets/img")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)

    im = Image.open(a.sunrise).convert("RGB")
    iw, ih = im.size

    # Wide screens: the whole 3:2 frame
    for w in (2400, 1600, 1000):
        save(im.resize((w, round(ih * w / iw)), Image.LANCZOS), os.path.join(a.out, f"living-sunrise-land-{w}"))

    # Upright phones: a tall crop around the window with the sun (about 69% across, 31% down)
    bw = ih * 0.62
    x0 = min(max(0.70 * iw - bw / 2, 0), iw - bw)
    crop = im.crop((round(x0), 0, round(x0 + bw), ih))
    for w in (1080, 720):
        save(crop.resize((w, round(crop.height * w / crop.width)), Image.LANCZOS), os.path.join(a.out, f"living-sunrise-port-{w}"))


if __name__ == "__main__":
    main()
