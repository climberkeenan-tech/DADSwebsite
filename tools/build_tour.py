#!/usr/bin/env python3
"""Encode the fly-through tour for the homepage hero.

The tour plays as filmed, uncut, starting as the camera comes through the
front door (the winter drone shot before it is left off; pass --head 2.4 to
keep it). It is warmed a little and dips to the site's night blue at both ends
so the loop is smooth.
Five files are written, each under the 25 MiB per-file limit of the host:

    assets/video/tour-1080-av1.mp4   large screens: Chrome, Edge, Firefox, recent Apple devices
    assets/video/tour-1080-hevc.mp4  large screens: Safari and other Apple devices
    assets/video/tour-720.mp4        small landscape screens, slow connections, and any
                                     browser that plays neither 1080p file (H.264)
    assets/video/tour-portrait.mp4   upright phones (9:16 crop that follows each room)
    assets/video/tour-tablet.mp4     upright tablets (3:4 crop that follows each room)

Each file an Apple device may be given is also cut into pieces a few seconds long (a .m3u8
playlist, one -init.mp4 and numbered .m4s files), without another encode. Safari plays those from
any server, while it only plays an .mp4 from a server that answers byte-range requests, which the
free static hosts of Cloudflare do not (their docs, read 2026-12-30).

js/site.js asks the browser which 1080p file it can play. A 1080p H.264 file would
play everywhere but is about 45 MB, so the page does not use one (--only 1080 still
makes it, as tour-1080.mp4, for a host without a size limit).

Usage:
    python3 tools/build_tour.py --video source/Swananoa.mp4 [--only portrait,tablet,720,av1,hevc,pieces]
    python3 tools/build_tour.py --only pieces        # cut the finished files again, the original is not needed

Source media is not kept in the repository.
"""
import argparse
import os
import re
import subprocess

HEAD = 6.8            # seconds trimmed from the start of the source (front door)
FADE = 0.6            # dip to night blue at both ends
NIGHT = "0x0B1626"

# Slight warm-up of the winter footage. No sky or foliage replacement.
GRADE = ("eq=contrast=1.05:saturation=1.12:gamma=0.98,"
         "colorbalance=rm=0.035:bm=-0.045:rh=0.02:bh=-0.03:rs=0.01:bs=-0.02")

# Upright crops (9:16 for phones, 3:4 for tablets): where the centre of the
# window sits (fraction of frame width) from each source time onward. The
# window glides between values.
PAN = [
    (0.0, 0.50),    # drone
    (6.7, 0.50),    # front door and hall
    (7.5, 0.47),    # great room
    (10.0, 0.45),   # out to the deck
    (12.0, 0.50),   # mountain view
    (15.0, 0.42),   # deck table
    (17.5, 0.55),   # main kitchen
    (21.5, 0.50),   # breakfast nook
    (27.3, 0.58),   # theater
    (31.3, 0.50),   # hall
    (37.0, 0.44),   # bedroom, tree mural
    (41.0, 0.50),   # stairs
    (44.0, 0.55),   # upstairs bedroom
    (47.5, 0.42),   # play tent
    (51.0, 0.60),   # arcade
    (53.7, 0.50),   # hall, dining room
    (61.3, 0.46),   # king suite
    (65.5, 0.50),   # baths, halls, bedroom
    (76.0, 0.54),
    (80.0, 0.50),
    (82.5, 0.45),   # game room, lounge
    (91.0, 0.50),   # lower kitchen, poker nook
    (97.6, 0.55),   # hot tub deck
    (102.0, 0.50),
    (109.5, 0.48),  # sauna
    (113.3, 0.46),  # bedrooms
    (117.5, 0.50),
]
RAMP = 0.5   # seconds to glide from one value to the next
# the files Apple devices may be given, so the ones that are also cut into pieces (Safari gets HEVC, never AV1)
PIECES = ["tour-portrait.mp4", "tour-tablet.mp4", "tour-720.mp4", "tour-1080-hevc.mp4"]


def pan_expr(crop_w, frame_w=1920, head=HEAD):
    """ffmpeg expression for the crop x offset as a function of output time t."""
    pts = []
    for i, (t, cx) in enumerate(PAN):
        x = max(0, min(frame_w - crop_w, round(frame_w * cx - crop_w / 2)))
        pts.append((t - head, x))
    expr = str(pts[-1][1])
    for i in range(len(pts) - 1, 0, -1):
        t1, x1 = pts[i]
        x0 = pts[i - 1][1]
        a, b = t1 - RAMP / 2, t1 + RAMP / 2
        ramp = f"{x0}+({x1 - x0})*(t-({a:.3f}))/{RAMP}"
        expr = f"if(lt(t,{a:.3f}),{x0},if(lt(t,{b:.3f}),{ramp},{expr}))"
    return expr


def duration(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                         capture_output=True, text=True, check=True).stdout
    return float(out.strip())


def encode(src, out, vf, crf, maxrate, preset, head=HEAD, limit=(), refs=None):
    # refs=4 keeps a 1080p stream inside H.264 level 4.0, which older hardware decoders need
    extra = ["-refs", str(refs)] if refs else []
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", str(head), "-i", src, *limit,
           "-vf", vf, "-an", "-c:v", "libx264", "-preset", preset, "-crf", str(crf), *extra,
           "-maxrate", maxrate, "-bufsize", str(int(maxrate[:-1]) * 2) + "k",
           "-profile:v", "high", "-pix_fmt", "yuv420p", "-g", "96", "-keyint_min", "24",
           "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
           "-movflags", "+faststart", out]
    subprocess.run(cmd, check=True)
    print(os.path.basename(out), f"{os.path.getsize(out) / 1e6:.1f} MB", flush=True)


def encode_small(src, out, vf, codec, bitrate, head=HEAD, limit=()):
    """1080p at a fixed average bitrate, for hosts with a per-file size cap."""
    if codec == "av1":
        venc = ["-c:v", "libsvtav1", "-preset", "5", "-b:v", bitrate, "-g", "96", "-svtav1-params", "tune=0"]
    else:
        venc = ["-c:v", "libx265", "-preset", "medium", "-b:v", bitrate, "-tag:v", "hvc1",
                "-x265-params", "log-level=error:keyint=96:min-keyint=24"]
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", str(head), "-i", src, *limit,
           "-vf", vf, "-an", *venc, "-pix_fmt", "yuv420p",
           "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
           "-movflags", "+faststart", out]
    subprocess.run(cmd, check=True)
    print(os.path.basename(out), f"{os.path.getsize(out) / 1e6:.1f} MB", flush=True)


def pieces(mp4):
    """Cut a finished file into short pieces (HLS) beside it, without re-encoding.

    Safari, and every browser on an iPhone or iPad, only plays an .mp4 from a server that hands it out in
    byte ranges. Many free hosts always send the whole file, so there the film would never start. The same
    film as a playlist of short files plays on Apple devices from any server.
    """
    folder, name = os.path.split(mp4)
    stem = os.path.splitext(name)[0]
    for old in os.listdir(folder):
        if re.fullmatch(re.escape(stem) + r"(-init\.mp4|-\d{3}\.m4s|\.m3u8)", old):
            os.remove(os.path.join(folder, old))
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", name, "-c", "copy", "-an",
                    *(["-tag:v", "hvc1"] if "hevc" in stem else []),
                    "-f", "hls", "-hls_time", "3", "-hls_playlist_type", "vod", "-hls_segment_type", "fmp4",
                    "-hls_flags", "independent_segments", "-hls_fmp4_init_filename", f"{stem}-init.mp4",
                    "-hls_segment_filename", f"{stem}-%03d.m4s", f"{stem}.m3u8"], check=True, cwd=folder)
    made = [f for f in os.listdir(folder) if re.fullmatch(re.escape(stem) + r"-\d{3}\.m4s", f)]
    print(f"{stem}.m3u8", len(made), "pieces", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", default="", help="the original film (not needed for --only pieces)")
    ap.add_argument("--out", default="assets/video")
    ap.add_argument("--only", default="portrait,tablet,720,av1,hevc,pieces")
    ap.add_argument("--small-rate", default="1650k", help="average bitrate of the two 1080p files (lower it for size-limited previews)")
    ap.add_argument("--preset", default="slow")
    ap.add_argument("--head", type=float, default=HEAD)
    ap.add_argument("--seconds", type=float, default=0, help="only encode this many seconds (for size-limited previews)")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    want = set(a.only.split(","))
    if want == {"pieces"}:
        for name in PIECES:
            pieces(os.path.join(a.out, name))
        return
    if not a.video:
        ap.error("--video is needed to encode the film")
    total = duration(a.video) - a.head
    limit = []
    if a.seconds and a.seconds < total:
        total = a.seconds
        limit = ["-t", f"{total:.3f}"]
    fades = (f"fade=t=in:st=0:d={FADE}:color={NIGHT},"
             f"fade=t=out:st={total - FADE - 0.05:.3f}:d={FADE}:color={NIGHT}")
    if "portrait" in want:
        vf = f"{GRADE},crop=608:1080:'{pan_expr(608, head=a.head)}':0,{fades}"
        encode(a.video, os.path.join(a.out, "tour-portrait.mp4"), vf, 27, "1500k", a.preset, a.head, limit)
    if "tablet" in want:
        # the cap keeps the whole file under the 25 MiB limit some static hosts set
        vf = f"{GRADE},crop=810:1080:'{pan_expr(810, head=a.head)}':0,{fades}"
        encode(a.video, os.path.join(a.out, "tour-tablet.mp4"), vf, 27, "1750k", a.preset, a.head, limit)
    if "720" in want:
        vf = f"{GRADE},scale=1280:720:flags=lanczos,{fades}"
        encode(a.video, os.path.join(a.out, "tour-720.mp4"), vf, 27, "1800k", a.preset, a.head, limit)
    if "1080" in want:
        vf = f"{GRADE},{fades}"
        encode(a.video, os.path.join(a.out, "tour-1080.mp4"), vf, 26, "3600k", a.preset, a.head, limit, refs=4)
    if "av1" in want:
        encode_small(a.video, os.path.join(a.out, "tour-1080-av1.mp4"), f"{GRADE},{fades}", "av1", a.small_rate, a.head, limit)
    if "hevc" in want:
        encode_small(a.video, os.path.join(a.out, "tour-1080-hevc.mp4"), f"{GRADE},{fades}", "hevc", a.small_rate, a.head, limit)
    if "pieces" in want:
        for name in PIECES:
            pieces(os.path.join(a.out, name))


if __name__ == "__main__":
    main()
