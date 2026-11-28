#!/usr/bin/env python3
"""Turn a candidate page into a single preview file for the Claude app.

Usage: python3 tools/make_preview.py <candidate_dir> <out_html> "<Title>" [--preview-media DIR]

The preview keeps the page's own markup, styles and script. Stylesheets, scripts
and fonts are inlined, shared media paths are rewritten from ../../assets/ to
assets/, and a JSON list of the media files to publish beside the page is
written next to the output as <out_html>.files.json (published path -> source).
"""
import base64
import json
import mimetypes
import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
cand, out, title = sys.argv[1], sys.argv[2], sys.argv[3]
preview_media = sys.argv[sys.argv.index("--preview-media") + 1] if "--preview-media" in sys.argv else None
html = open(os.path.join(cand, "index.html"), encoding="utf-8").read()


def data_uri(path):
    mime = mimetypes.guess_type(path)[0] or ("font/woff2" if path.endswith(".woff2") else "application/octet-stream")
    return f"data:{mime};base64," + base64.b64encode(open(path, "rb").read()).decode()


def inline_css(css_path):
    css = open(css_path, encoding="utf-8").read()
    base = os.path.dirname(css_path)

    def fix(m):
        url = m.group(2).strip()
        if url.startswith(("data:", "http:", "https:", "#")):
            return m.group(0)
        target = os.path.normpath(os.path.join(base, url.split("?")[0].split("#")[0]))
        if re.search(r"\.(woff2?|ttf|otf|svg)$", target) and os.path.exists(target) and os.path.getsize(target) < 400_000:
            return f"url({m.group(1)}{data_uri(target)}{m.group(1)})"
        rel = os.path.relpath(target, cand)          # path as seen from the page
        return f"url({m.group(1)}{rel}{m.group(1)})"
    return re.sub(r"url\((['\"]?)([^)'\"]+)\1\)", fix, css)


head = html[html.index("<head"):html.index("</head>")]
body_m = re.search(r"<body([^>]*)>(.*)</body>", html, re.S)
body_attrs, body = body_m.group(1), body_m.group(2)
html_attrs = re.search(r"<html([^>]*)>", html).group(1)

styles = []
for m in re.finditer(r"<link[^>]+rel=[\"']stylesheet[\"'][^>]*>|<style[^>]*>(.*?)</style>", head, re.S):
    tag = m.group(0)
    if tag.startswith("<link"):
        href = re.search(r"href=[\"']([^\"']+)[\"']", tag).group(1)
        if href.startswith("http"):
            continue
        styles.append(inline_css(os.path.join(cand, href.split("?")[0])))
    else:
        styles.append(m.group(1))

head_scripts, tail_scripts = [], []
for m in re.finditer(r"<script([^>]*)>(.*?)</script>", head, re.S):
    attrs, code = m.group(1), m.group(2)
    if "ld+json" in attrs:
        continue
    src = re.search(r"src=[\"']([^\"']+)[\"']", attrs)
    if src:
        # external head scripts are deferred in the real page: run them after the content here too
        tail_scripts.append(open(os.path.join(cand, src.group(1).split("?")[0]), encoding="utf-8").read())
    else:
        head_scripts.append(code)


def inline_body_script(m):
    attrs = m.group(1)
    src = re.search(r"src=[\"']([^\"']+)[\"']", attrs)
    if not src or src.group(1).startswith("http"):
        return m.group(0)
    code = open(os.path.join(cand, src.group(1).split("?")[0]), encoding="utf-8").read()
    return "<script>\n" + code + "\n</script>"


body = re.sub(r"<script([^>]*)>\s*</script>", inline_body_script, body)

# classes and attributes the page put on <html> and <body>
setup = []
for attrs, target in ((html_attrs, "document.documentElement"), (body_attrs, "document.body")):
    cls = re.search(r"class=[\"']([^\"']*)[\"']", attrs)
    if cls and cls.group(1).strip():
        setup.append(f"{target}.classList.add({', '.join(json.dumps(c) for c in cls.group(1).split())});")
    for name, val in re.findall(r"(data-[\w-]+)=[\"']([^\"']*)[\"']", attrs):
        setup.append(f"{target}.setAttribute({json.dumps(name)}, {json.dumps(val)});")

page = f"<title>{title}</title>\n<style>\n" + "\n".join(styles) + "\n</style>\n"
if setup:
    page += "<script>document.addEventListener('DOMContentLoaded',function(){" + "".join(s for s in setup if "document.body" in s) + "});" + "".join(s for s in setup if "documentElement" in s) + "</script>\n"
for code in head_scripts:
    page += "<script>\n" + code + "\n</script>\n"
page += body.strip() + "\n"
for code in tail_scripts:
    page += "<script>\n" + code + "\n</script>\n"

page = page.replace("../../assets/", "assets/")
# the preview has no single-colour theme switch: commit to the page's own look
if "color-scheme" not in page:
    page = page.replace("<style>\n", "<style>\n:root{color-scheme:light}\n", 1)

files = {}
REF = r"(?:assets|media|img|images)/[A-Za-z0-9._/@-]+\.(?:avif|webp|jpe?g|png|svg|mp4|webm|gif)"
refs = set(re.findall(REF, page))
# JPEG fallbacks inside <picture> blocks that also offer AVIF are never fetched by current browsers: leave them out of the preview
def strip_fallback(m):
    block = m.group(0)
    return re.sub(r"<img\b[^>]*>", "", block) if "image/avif" in block else block
needed = set(re.findall(REF, re.sub(r"<picture\b.*?</picture>", strip_fallback, page, flags=re.S)))
refs = {r for r in refs if not r.lower().endswith((".jpg", ".jpeg")) or r in needed}
# the film files are assembled in script from a base path
if "assets/video/" in page:
    refs |= {"assets/video/tour-1080.mp4", "assets/video/tour-720.mp4", "assets/video/tour-portrait.mp4", "assets/video/tour-tablet.mp4"}
for ref in sorted(refs):
    src = os.path.join(REPO, ref) if ref.startswith("assets/") else os.path.join(cand, ref)
    if preview_media and ref.startswith("assets/video/"):
        alt = os.path.join(preview_media, os.path.basename(ref))
        if os.path.exists(alt):
            src = alt
    if os.path.exists(src):
        files[ref] = os.path.relpath(src, REPO) if src.startswith(REPO) else src
    else:
        print("MISSING", ref)

open(out, "w", encoding="utf-8").write(page)
json.dump(files, open(out + ".files.json", "w"), indent=1)
# batches that respect the publish limits (64 MB and 255 files per publish)
def fsize(p): return os.path.getsize(os.path.join(REPO, p) if not p.startswith("/") else p)
batches, cur, cur_bytes = [], {}, 0
for k in sorted(files, key=lambda k: (not k.endswith(".mp4"), k)):
    b = fsize(files[k])
    if cur and (cur_bytes + b > 55e6 or len(cur) >= 200):
        batches.append(cur); cur, cur_bytes = {}, 0
    cur[k] = files[k]; cur_bytes += b
if cur: batches.append(cur)
json.dump(batches, open(out + ".batches.json", "w"))
print("batches:", [(len(b), round(sum(fsize(v) for v in b.values()) / 1e6, 1)) for b in batches])
total = sum(os.path.getsize(os.path.join(REPO, p) if not p.startswith("/") else p) for p in files.values())
big = [(k, round(os.path.getsize(os.path.join(REPO, p) if not p.startswith('/') else p) / 1e6, 1)) for k, p in files.items() if os.path.getsize(os.path.join(REPO, p) if not p.startswith('/') else p) > 14.5e6]
print(f"page {len(page) / 1024:.0f} KB, {len(files)} media files, {total / 1e6:.1f} MB total; over 14.5 MB: {big}")
