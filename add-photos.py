"""Add photos to the website gallery.

How to use:
  1. Put new photos in the folders inside "photos-to-add":
       completed-homes, under-construction, structural-and-site,
       survey-levelling, interiors-and-finishing, commercial, design-3d-2d
  2. Optional: rename each photo to the caption you want,
     for example "Two-storey house, Pulwama.jpg".
  3. Double-click "Add photos.bat" (or run: python add-photos.py).

The script makes web-sized copies in "gallery", removes hidden photo data
(such as GPS location), adds the new photos to the front of the gallery,
and moves the originals to "photos-to-add/done".

To remove or re-caption a photo: edit gallery/photos.json, then run the
script again. It rebuilds the gallery from that list.
"""
import html
import json
import os
import re
import shutil
import sys
import time

from PIL import Image, ImageChops, ImageOps

HERE = os.path.dirname(os.path.abspath(__file__))
GALLERY = os.path.join(HERE, 'gallery')
INBOX = os.path.join(HERE, 'photos-to-add')
MANIFEST = os.path.join(GALLERY, 'photos.json')
PAGE = os.path.join(HERE, 'index.html')

# folder name -> (category key, button label, caption used when the file name is not a caption)
CATS = {
    'completed-homes': ('completed', 'Completed projects', 'Completed project'),
    'under-construction': ('construction', 'Under construction', 'Under construction'),
    'structural-and-site': ('structural', 'Structural & site', 'Structural work'),
    'survey-levelling': ('survey', 'Survey & levelling', 'Site survey'),
    'interiors-and-finishing': ('interiors', 'Interiors & finishing', 'Interior finishing'),
    'commercial': ('commercial', 'Commercial & institutional', 'Commercial project'),
    'design-3d-2d': ('design', '3D & 2D design', 'Design'),
}
EXTS = ('.jpg', '.jpeg', '.png', '.webp', '.jfif', '.bmp', '.tif', '.tiff')


def trim_black_bars(im):
    """Cut away black letterbox bars that phone screenshots often have."""
    diff = ImageChops.difference(im, Image.new('RGB', im.size, (0, 0, 0))).convert('L')
    box = diff.point(lambda v: 255 if v > 24 else 0).getbbox()
    if box and (box[2] - box[0]) * (box[3] - box[1]) < 0.97 * im.width * im.height:
        return im.crop(box)
    return im


def make_web_copies(src, slug):
    """Write gallery/<slug>.jpg (large) and gallery/<slug>-t.jpg (thumbnail). Returns thumbnail size."""
    im = ImageOps.exif_transpose(Image.open(src)).convert('RGB')
    im = trim_black_bars(im)
    big = im.copy()
    big.thumbnail((1800, 1800), Image.LANCZOS)
    big.save(os.path.join(GALLERY, slug + '.jpg'), 'JPEG', quality=82, optimize=True, progressive=True)
    th = im.copy()
    th.thumbnail((1000, 480), Image.LANCZOS)
    th.save(os.path.join(GALLERY, slug + '-t.jpg'), 'JPEG', quality=78, optimize=True, progressive=True)
    return th.width, th.height


def caption_from_name(name, fallback):
    stem = os.path.splitext(name)[0]
    stem = re.sub(r'[_]+', ' ', stem).strip()
    camera_name = re.match(r'(?i)^(img|dsc|pxl|screenshot|whatsapp|image|photo|capture)\b|^[0-9a-f-]{16,}$|^\d+$', stem)
    return fallback if camera_name or not stem else stem[:1].upper() + stem[1:]


def load():
    if os.path.exists(MANIFEST):
        with open(MANIFEST, encoding='utf-8') as f:
            return json.load(f)
    return []


def save(photos):
    with open(MANIFEST, 'w', encoding='utf-8') as f:
        json.dump(photos, f, indent=1, ensure_ascii=False)


def add_new(photos):
    added = []
    stamp = time.strftime('%Y%m%d-%H%M%S')
    for folder, (cat, _label, fallback) in CATS.items():
        d = os.path.join(INBOX, folder)
        if not os.path.isdir(d):
            continue
        for i, name in enumerate(sorted(os.listdir(d))):
            src = os.path.join(d, name)
            if not os.path.isfile(src) or not name.lower().endswith(EXTS):
                continue
            slug = '%s-%s-%02d' % (cat, stamp, i + 1)
            try:
                w, h = make_web_copies(src, slug)
            except Exception as e:
                print('  Skipped %s (%s)' % (name, e))
                continue
            added.append({'file': slug, 'cat': cat, 'caption': caption_from_name(name, fallback), 'w': w, 'h': h})
            done = os.path.join(INBOX, 'done', folder)
            os.makedirs(done, exist_ok=True)
            shutil.move(src, os.path.join(done, name))
            print('  Added', name)
    return added + photos


def render(photos):
    counts = {}
    for p in photos:
        counts[p['cat']] = counts.get(p['cat'], 0) + 1
    btns = ['<button type="button" class="gf" data-f="all" aria-pressed="true">All <span>%d</span></button>' % len(photos)]
    for cat, label, _ in CATS.values():
        if counts.get(cat):
            btns.append('<button type="button" class="gf" data-f="%s" aria-pressed="false">%s <span>%d</span></button>' % (cat, label, counts[cat]))
    items = []
    for p in photos:
        cap = html.escape(p['caption'], quote=True)
        items.append(
            '<a class="gi" href="gallery/%s.jpg" data-cat="%s" style="--r:%.3f">'
            '<img src="gallery/%s-t.jpg" alt="%s" width="%d" height="%d" loading="lazy" decoding="async">'
            '<span>%s</span></a>' % (p['file'], p['cat'], p['w'] / p['h'], p['file'], cap, p['w'], p['h'], cap))
    return ('<!-- GALLERY:START (made by add-photos.py; edit gallery/photos.json, not this block) -->\n'
            '    <div class="gfil scroll" role="group" aria-label="Filter photos">' + ''.join(btns) + '</div>\n'
            '    <div class="ggrid" id="ggrid">\n      ' + '\n      '.join(items) + '\n    </div>\n'
            '    <!-- GALLERY:END -->')


def write_page(photos):
    with open(PAGE, encoding='utf-8') as f:
        page = f.read()
    new, n = re.subn(r'<!-- GALLERY:START.*?<!-- GALLERY:END -->', lambda m: render(photos), page, flags=re.S)
    if n != 1:
        sys.exit('Could not find the gallery block in index.html.')
    with open(PAGE, 'w', encoding='utf-8') as f:
        f.write(new)


def main():
    os.makedirs(GALLERY, exist_ok=True)
    for folder in CATS:
        os.makedirs(os.path.join(INBOX, folder), exist_ok=True)
    before = load()
    photos = add_new(before)
    save(photos)
    write_page(photos)
    print('Gallery now has %d photos (%d new).' % (len(photos), len(photos) - len(before)))


if __name__ == '__main__':
    main()
