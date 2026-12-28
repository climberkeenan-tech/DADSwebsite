#!/usr/bin/env python3
"""The photos on the Top 10 pages: crop, save as WebP at 800 and 1600 pixels (2400 for the two page covers), and write content/guides/photos.json.

Every photo is free to use and is credited on the page:
  loc-…   Carol M. Highsmith Archive, Library of Congress ("No known restrictions on publication")
  nps     National Park Service photo gallery, public domain
  wm      Wikimedia Commons, with the licence named in the credit

Usage: python3 tools/guides/photos.py <folder with the full-size originals>      (names as in 'src' below, ending in .jpg)"""
import json, os, sys
from PIL import Image, ImageOps
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
OUT = ROOT + '/assets/img/guides/'; DATA = ROOT + '/content/guides/photos.json'
LOC = lambda i: dict(src=f'loc-{i}', credit='Carol M. Highsmith, Library of Congress', url=f'https://www.loc.gov/item/{i}/')
NPS = lambda src, i, who='National Park Service': dict(src=src, credit=who, url=f'https://npgallery.nps.gov/AssetDetail/{i}')
ARM = 'A. Armstrong, National Park Service'; AKER = 'Wiley Aker, National Park Service'
# name: source, crop (left, top, right, bottom as shares of the picture), focus (object-position), alt text, caption
P = {
 'soda-fountain': dict(LOC(2017880639), focus='60% 50%', alt='An old-fashioned soda fountain with red bar stools, a long metal counter and chalkboard menus on the wall.', caption='The soda fountain at Woolworth Walk, downtown Asheville'),
 'banquet-hall': dict(LOC(2011634938), crop=(0, .06, 1, .93), focus='50% 45%', alt='A long banquet table with red chairs under a wide ring chandelier, with an organ loft and tapestries behind it.', caption='The Banquet Hall at Biltmore House'),
 'rocking-chairs': dict(LOC(2017880274), focus='70% 62%', alt='A row of red rocking chairs on a white porch with a ceiling fan.', caption='The porch of the Red Rocker Inn, Black Mountain'),
 'looking-glass-rock': dict(NPS('looking-glass-rock-fall', 'd917609a-0f2f-40d7-a3e0-fe981c373404', ARM), wide=1, focus='50% 40%', alt='Looking Glass Rock, a broad dome of bare granite, rising above ridges covered in orange and red fall trees.', caption='Looking Glass Rock, seen from the Blue Ridge Parkway'),
 'basilica': dict(LOC(2017880313), crop=(0, 0, 1, .9), focus='50% 30%', alt='A red brick church with two domed towers against a blue sky.', caption='The Basilica of Saint Lawrence, downtown Asheville'),
 'summit-viewers': dict(LOC(2017880309), focus='55% 40%', alt='Two coin viewers standing on bare summit rock between spruce trees, with blue ridges in the distance.', caption='On top of Grandfather Mountain'),
 'downtown': dict(LOC(2017880640), focus='60% 45%', alt='The county courthouse and the domed City Hall of Asheville above the trees, with a crowd at an outdoor stage in the park.', caption='Pack Square Park, downtown Asheville'),
 'winter-garden': dict(LOC(2011631232), crop=(0, 0, 1, .92), focus='50% 45%', alt='An indoor garden under a glass ceiling with palms, wicker chairs, lanterns and a fountain with a statue.', caption='The Winter Garden at Biltmore House'),
 'grove-arcade': dict(LOC(2017880324), focus='50% 45%', alt='A long shopping arcade under a glass roof, with sun stripes on the floor, hanging plants and shop fronts on both sides.', caption='Inside the Grove Arcade, downtown Asheville'),
 'neon-sign': dict(LOC(2017880347), focus='55% 40%', alt='A tall neon sign of a mountaineer in a green hat glowing against a dark blue evening sky.', caption='The Mountaineer Inn sign on Tunnel Road, Asheville'),
 'biltmore': dict(LOC(2011633308), crop=(0, .1, 1, .95), focus='50% 45%', alt='Biltmore House, a huge French-style mansion with steep roofs and towers, across a wide green lawn at dusk.', caption='Biltmore House'),
 'loggia': dict(LOC(2011633366), focus='55% 50%', alt='A long stone terrace with arches, columns, potted plants and white wicker chairs, open to the mountains on one side.', caption='A terrace at Biltmore House'),
 'linn-cove-viaduct': dict(LOC(2017883509), focus='75% 60%', alt='A road on tall pillars curving around a mountainside covered in fall color, with long blue ridges behind.', caption='The Linn Cove Viaduct on the Blue Ridge Parkway'),
 'parkway-sunset': dict(NPS('sunset-cowee', 'fc79f696-f4f5-41f1-aef8-279b38a19672', ARM), wide=1, focus='50% 70%', alt='Sunset over row after row of blue mountain ridges, with dark clouds lit orange at the edges.', caption='Sunset from the Cowee Mountain Overlook, Blue Ridge Parkway'),
 'craggy-pinnacle': dict(NPS('craggy-pinnacle-top', 'e34b22e4-c224-45f1-9905-2a57459e768b'), focus='50% 60%', alt='Eight people at a stone wall on the summit, looking over brown fall ridges to a far blue horizon.', caption='The upper lookout on Craggy Pinnacle'),
 'linville-falls': dict(NPS('linville-falls-wide', '38915fd1-f7aa-45d9-892f-a80c8a75d410', AKER), focus='60% 50%', alt='A white waterfall pouring through a narrow gap between high rock walls.', caption='Linville Falls'),
 'graveyard-fields': dict(NPS('graveyard-fields-autumn', 'dc96b0bd-9278-4ebb-a4f5-9d6778c83cbf', ARM), focus='50% 60%', alt='A high mountain valley full of red and orange fall shrubs under heavy clouds.', caption='Graveyard Fields in October'),
 'looking-glass-dusk': dict(NPS('looking-glass-rock-dusk', '4ac149d1-07bc-40ea-9edf-d572bbb9072b', ARM), focus='60% 40%', alt='Looking Glass Rock, a pale cliff-sided dome, standing alone among dark green ridges in evening light.', caption='Looking Glass Rock from the Parkway in May'),
 'crabtree-falls': dict(NPS('crabtree-falls', '953448e8-bbf2-4850-834d-2ec7c03f027d', ARM), crop=(0, .1, 1, .97), focus='50% 45%', alt='A tall waterfall spreading in white threads over dark rock ledges between green trees.', caption='Crabtree Falls in June'),
 'grandfather-mountain': dict(LOC(2017880339), focus='50% 50%', alt='The rocky top of Grandfather Mountain above pink rhododendron and a gray rail fence.', caption='Grandfather Mountain, with rhododendron in bloom'),
 'linville-gorge': dict(NPS('linville-gorge-cliffs', '872c195c-96e1-4712-85e7-c9658f7374ad', AKER), focus='60% 40%', alt='Evergreen trees standing on rocky ledges above a steep forested gorge.', caption='Linville Gorge, seen from the falls'),
 'craggy-road': dict(NPS('craggy-road', '03a40b38-bc22-4170-bb64-ebc7b7496a9a'), focus='70% 60%', alt='The Blue Ridge Parkway running along a brown fall ridge, with the Craggy Gardens visitor center small beside it.', caption='The Parkway at Craggy Gardens in October'),
 'swinging-bridge': dict(LOC(2017880345), focus='50% 60%', alt='The metal deck of a suspension footbridge running straight ahead to a rocky peak.', caption='On the Mile High Swinging Bridge'),
 'grove-arcade-inside': dict(LOC(2017880326), focus='50% 45%', alt='The glass-roofed hall of the Grove Arcade with iron balconies, ferns and cafe chairs.', caption='Under the glass roof of the Grove Arcade'),
}
# which places show a photo of themselves
PLACES = {'hikes-easy/craggy-pinnacle': 'craggy-pinnacle', 'hikes-easy/linville-falls': 'linville-falls', 'hikes-easy/graveyard-fields': 'graveyard-fields', 'hikes-medium/looking-glass-rock': 'looking-glass-dusk', 'hikes-medium/crabtree-falls': 'crabtree-falls',
 'hikes-hard/grandfather-trail': 'grandfather-mountain', 'hikes-hard/babel-tower': 'linville-gorge', 'must-do/biltmore-house-titanic': 'biltmore', 'must-do/blue-ridge-parkway-craggy-gardens': 'craggy-road', 'must-do/mile-high-swinging-bridge': 'swinging-bridge',
 'shopping/woolworth-walk': 'soda-fountain', 'shopping/grove-arcade': 'grove-arcade-inside'}

def main(folder):
    data = {}
    for name, p in P.items():
        im = ImageOps.exif_transpose(Image.open(f'{folder}/{p["src"]}.jpg')).convert('RGB'); w, h = im.size; c = p.get('crop', (0, 0, 1, 1))
        im = im.crop((round(c[0] * w), round(c[1] * h), round(c[2] * w), round(c[3] * h))); w, h = im.size; sizes = []
        for want in (800, 1600) + ((2400,) if p.get('wide') else ()):
            if want > w * 1.02: want = w
            if want in sizes: continue
            im.resize((want, round(h * want / w)), Image.LANCZOS).save(f'{OUT}photo-{name}-{want}.webp', quality=76 if want < 2000 else 70, method=6); sizes.append(want)
        r, g, b = im.resize((1, 1), Image.BOX).getpixel((0, 0))
        data[name] = dict(sizes=sizes, w=sizes[-1], h=round(h * sizes[-1] / w), color=f'#{r:02x}{g:02x}{b:02x}', focus=p['focus'], alt=p['alt'], caption=p['caption'], credit=p['credit'], url=p['url'])
        print(name, sizes, [os.path.getsize(f'{OUT}photo-{name}-{s}.webp') // 1024 for s in sizes], 'KB', flush=True)
    json.dump(dict(_about='Written by tools/guides/photos.py. Every photo is free to use and is credited on the page that shows it.', photos=data, places=PLACES), open(DATA, 'w'), indent=1, ensure_ascii=False)
main(sys.argv[1])
