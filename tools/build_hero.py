#!/usr/bin/env python3
"""Build the homepage hero loop.

The loop opens and closes on real dusk photos of the house (slow push-in),
with five shots from the fly-through tour in between. Every shot crossfades
into the next, and the last one crossfades back into the first so the loop
has no visible seam.

Usage:
    python3 tools/build_hero.py --video source/Swananoa.mp4 \
        --front source/stills/front-twilight.jpg \
        --back source/stills/back-dusk.jpg \
        --work /tmp/hero-work

Source media is not kept in the repository. Outputs land in assets/video and
assets/img.
"""
import argparse
import os
import subprocess
from PIL import Image

Image.MAX_IMAGE_PIXELS = None

FPS = "24000/1001"
FRAME = 1001 / 24000
XF = 12  # crossfade length in frames (half a second)

# Slight warm-up of the winter footage. No sky or foliage replacement.
GRADE = ("eq=contrast=1.05:saturation=1.12:gamma=0.98,"
         "colorbalance=rm=0.035:bm=-0.045:rh=0.02:bh=-0.03:rs=0.01:bs=-0.02")

LAYOUTS = {
    "land": (1920, 1080),   # desktop and landscape screens
    "port": (864, 1080),    # portrait phones (4:5, shown above the title)
}

# start = seconds into the source video, frames = shot length,
# cx = horizontal centre of the portrait crop (0 to 1)
VIDEO_SHOTS = [
    dict(name="great-room", start=7.40, frames=64, cx=0.47),
    dict(name="theater", start=28.00, frames=65, cx=0.58),
    dict(name="arcade", start=51.45, frames=54, cx=0.60),
    dict(name="pool-room", start=83.00, frames=65, cx=0.45),
    dict(name="sauna", start=110.20, frames=62, cx=0.48),
]

# Stills: cx, cy = centre of the starting frame on the photo (fractions),
# base = starting frame size relative to the largest crop that fits (1 = largest),
# focus = point the push-in moves toward, zoom = how far it goes over the shot.
STILLS = {
    "front": dict(frames=63, zoom=1.07,
                  land=dict(focus=(0.62, 0.62), cx=0.50, cy=0.46),
                  port=dict(focus=(0.63, 0.62), cx=0.58, cy=0.50)),
    "back": dict(frames=66, zoom=1.08,
                 land=dict(focus=(0.34, 0.70), cx=0.50, cy=0.56),
                 port=dict(focus=(0.33, 0.70), cx=0.36, cy=0.50)),
}


def run(cmd, **kw):
    subprocess.run(cmd, check=True, **kw)


def x264_args(crf, preset="medium"):
    return ["-c:v", "libx264", "-preset", preset, "-crf", str(crf), "-pix_fmt", "yuv420p",
            "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-an"]


def still_rect(im, layout, spec, zoom, t):
    """Crop rectangle (floats) on the photo for progress t in 0..1."""
    W, H = LAYOUTS[layout]
    iw, ih = im.size
    aspect = W / H
    if iw / ih > aspect:              # photo is wider than the frame
        bh = ih
        bw = ih * aspect
    else:                             # photo is taller than the frame
        bw = iw
        bh = iw / aspect
    base = spec.get("base", 1.0)
    bw, bh = bw * base, bh * base
    x0 = spec.get("cx", 0.5) * iw - bw / 2
    y0 = spec.get("cy", 0.5) * ih - bh / 2
    x0 = min(max(x0, 0), iw - bw)
    y0 = min(max(y0, 0), ih - bh)
    z = 1 + (zoom - 1) * t
    fx, fy = spec["focus"][0] * iw, spec["focus"][1] * ih
    # keep the focus point fixed on screen while zooming
    nx0 = fx - (fx - x0) / z
    ny0 = fy - (fy - y0) / z
    return (nx0, ny0, nx0 + bw / z, ny0 + bh / z)


def still_frame(im, layout, spec, zoom, t, size=None):
    W, H = size or LAYOUTS[layout]
    return im.resize((W, H), Image.LANCZOS, box=still_rect(im, layout, spec, zoom, t))


def render_still(path, key, layout, out):
    spec = STILLS[key]
    im = Image.open(path).convert("RGB")
    W, H = LAYOUTS[layout]
    n = spec["frames"]
    p = subprocess.Popen(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
         "-s", f"{W}x{H}", "-r", FPS, "-i", "-",
         "-vf", "scale=out_color_matrix=bt709:out_range=tv"] + x264_args(10, "fast") + [out],
        stdin=subprocess.PIPE)
    for i in range(n):
        p.stdin.write(still_frame(im, layout, spec[layout], spec["zoom"], i / (n - 1)).tobytes())
    p.stdin.close()
    if p.wait():
        raise SystemExit("ffmpeg failed while rendering a still")


def render_video_shot(video, shot, layout, out):
    W, H = LAYOUTS[layout]
    vf = GRADE
    if layout == "port":
        x = round(1920 * shot["cx"] - W / 2)
        x = max(0, min(1920 - W, x))
        vf += f",crop={W}:{H}:{x}:0"
    run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{shot['start']:.3f}", "-i", video,
         "-frames:v", str(shot["frames"]), "-vf", vf, "-r", FPS] + x264_args(10, "fast") + [out])


def assemble(parts, lengths, out):
    """Crossfade parts in order, then back into the first part, and cut a seamless loop."""
    inputs, chain = [], []
    files = parts + [parts[0]]
    for f in files:
        inputs += ["-i", f]
    for i in range(len(files)):
        chain.append(f"[{i}:v]settb=AVTB,setpts=PTS-STARTPTS,fps={FPS},format=yuv420p[s{i}]")
    total = lengths[0]
    prev = "s0"
    for i in range(1, len(files)):
        off = (total - XF) * FRAME - 0.004
        chain.append(f"[{prev}][s{i}]xfade=transition=fade:duration={XF * FRAME:.6f}:offset={off:.6f}[x{i}]")
        prev = f"x{i}"
        total = total - XF + (lengths[i] if i < len(parts) else lengths[0])
    loop_frames = sum(lengths) - XF * len(parts)
    chain.append(f"[{prev}]trim=start_frame={XF}:end_frame={XF + loop_frames},setpts=PTS-STARTPTS[v]")
    run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y"] + inputs +
        ["-filter_complex", ";".join(chain), "-map", "[v]", "-r", FPS] + x264_args(8, "fast") + [out])
    return loop_frames


def encode(master, out, crf, scale=None, maxrate=None):
    vf = ["-vf", f"scale={scale}:flags=lanczos"] if scale else []
    rate = ["-maxrate", maxrate, "-bufsize", str(int(maxrate[:-1]) * 2) + "k"] if maxrate else []
    run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", master] + vf +
        ["-c:v", "libx264", "-preset", "veryslow", "-crf", str(crf), "-profile:v", "high",
         "-pix_fmt", "yuv420p", "-g", "120", "-bf", "3"] + rate +
        ["-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
         "-movflags", "+faststart", "-an", out])


def save_poster(im, layout, sizes, stem, outdir):
    """Poster equals the first frame of the loop, rendered from the full-size photo."""
    spec = STILLS["front"]
    t = XF / (spec["frames"] - 1)
    for w, h in sizes:
        fr = still_frame(im, layout, spec[layout], spec["zoom"], t, size=(w, h))
        base = os.path.join(outdir, f"{stem}-{w}")
        fr.save(base + ".jpg", quality=80, optimize=True, progressive=True)
        fr.save(base + ".webp", quality=78, method=6)
        fr.save(base + ".avif", quality=55, speed=3)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", required=True)
    ap.add_argument("--front", required=True)
    ap.add_argument("--back", required=True)
    ap.add_argument("--work", required=True)
    ap.add_argument("--out-video", default="assets/video")
    ap.add_argument("--out-img", default="assets/img")
    ap.add_argument("--crf-1080", type=int, default=25)
    ap.add_argument("--crf-720", type=int, default=26)
    ap.add_argument("--crf-port", type=int, default=27)
    a = ap.parse_args()
    for d in (a.work, a.out_video, a.out_img):
        os.makedirs(d, exist_ok=True)

    for layout in LAYOUTS:
        parts, lengths = [], []
        f = os.path.join(a.work, f"{layout}-0-front.mp4")
        render_still(a.front, "front", layout, f)
        parts.append(f); lengths.append(STILLS["front"]["frames"])
        for i, shot in enumerate(VIDEO_SHOTS, 1):
            f = os.path.join(a.work, f"{layout}-{i}-{shot['name']}.mp4")
            render_video_shot(a.video, shot, layout, f)
            parts.append(f); lengths.append(shot["frames"])
        f = os.path.join(a.work, f"{layout}-9-back.mp4")
        render_still(a.back, "back", layout, f)
        parts.append(f); lengths.append(STILLS["back"]["frames"])
        master = os.path.join(a.work, f"master-{layout}.mp4")
        n = assemble(parts, lengths, master)
        print(f"{layout}: loop is {n} frames, {n * FRAME:.2f} s")
        if layout == "land":
            encode(master, os.path.join(a.out_video, "hero-1080.mp4"), a.crf_1080, maxrate="6000k")
            encode(master, os.path.join(a.out_video, "hero-720.mp4"), a.crf_720, scale="1280:720", maxrate="2600k")
        else:
            encode(master, os.path.join(a.out_video, "hero-portrait.mp4"), a.crf_port, scale="720:900", maxrate="2000k")

    front = Image.open(a.front).convert("RGB")
    save_poster(front, "land", [(1920, 1080), (1280, 720)], "hero-poster-land", a.out_img)
    save_poster(front, "port", [(1080, 1350), (720, 900)], "hero-poster-port", a.out_img)
    # When each shot takes over (middle of its crossfade), for the reel in index.html
    lengths = [STILLS["front"]["frames"]] + [s["frames"] for s in VIDEO_SHOTS] + [STILLS["back"]["frames"]]
    t, cues = 0, []
    for i, n in enumerate(lengths):
        cues.append(0.0 if i == 0 else round((t - i * XF - XF + XF / 2) * FRAME, 2))
        t += n
    print("reel cues (s):", cues)
    for f in sorted(os.listdir(a.out_video)):
        if f.endswith(".mp4"):
            print(f, f"{os.path.getsize(os.path.join(a.out_video, f)) / 1e6:.2f} MB")


if __name__ == "__main__":
    main()
