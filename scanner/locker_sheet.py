"""Render every published figure as one social preview image."""
import io
import math
import re
from collections import OrderedDict
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo

from PIL import Image, ImageDraw, ImageFont, ImageOps

BADGE_FINISH = {
    # Match finish() in collection-image.js. It uses the gray finish for platinum.
    'Newbie': ('#444444', '#777777', '#333333'),
    'Crax Owner': ('#444444', '#777777', '#333333'),
    'Crax Head': ('#74808d', '#eff7ff', '#9aabbc'),
    'Crax Collector': ('#8a642b', '#f4d58a', '#b08a45'),
    'Rare Crax': ('#444444', '#777777', '#333333'),
    'Crax God': ('#f4b7ff', '#9fe9ed', '#ffffff', '#c3b5ff', '#ffd8b8'),
}


def rank_badge(root, tier, size=100):
    """Apply the site's rank finish to a raster mask of crax-rank-face.svg."""
    mask_path = Path(root) / 'rank_face.png'
    with Image.open(mask_path) as source:
        mask = source.getchannel('A').resize((size, size), Image.Resampling.LANCZOS)
    stops = [tuple(bytes.fromhex(color[1:])) for color in BADGE_FINISH[tier]]
    gradient = Image.new('RGBA', (size, size))
    pixels = gradient.load()
    for y in range(size):
        for x in range(size):
            position = (x + y) / (2 * (size - 1)) * (len(stops) - 1)
            left = min(int(position), len(stops) - 2)
            blend = position - left
            pixels[x, y] = tuple(round(stops[left][channel] * (1 - blend) + stops[left + 1][channel] * blend) for channel in range(3)) + (255,)
    gradient.putalpha(mask)
    return gradient


def rows(snapshot, catalog):
    known = {toy['id']: toy for toy in catalog.get('items', []) if isinstance(toy, dict) and isinstance(toy.get('id'), str)}
    grouped = OrderedDict()
    profile = snapshot.get('profile') if isinstance(snapshot, dict) else None
    items = profile.get('items', []) if isinstance(profile, dict) else []
    for item in items if isinstance(items, list) else []:
        if not isinstance(item, dict):
            continue
        toy = known.get(item.get('toyId'))
        if toy and toy.get('aliasOf'):
            toy = known.get(toy['aliasOf'])
        if not toy or not re.fullmatch(r'[a-z0-9%-]+', toy['id']):
            continue
        try:
            quantity = int(item.get('quantity', 0))
        except (TypeError, ValueError):
            continue
        if quantity < 1 or quantity > 999:
            continue
        row = grouped.setdefault(toy['id'], {'toy': toy, 'quantity': 0, 'signed': 0, 'conditions': []})
        row['quantity'] += quantity
        if item.get('signed'):
            row['signed'] += quantity
        condition = str(item.get('condition') or 'unknown')[:24]
        if condition not in row['conditions']:
            row['conditions'].append(condition)
    return sorted(grouped.values(), key=lambda row: (row['toy'].get('productionRun') or float('inf'), str(row['toy'].get('name', '')).casefold()))


def rank(rows_, catalog):
    today = datetime.now(ZoneInfo('America/New_York')).date().isoformat()
    figures = [toy for toy in catalog.get('items', []) if toy.get('format') == 'figure' and not toy.get('aliasOf') and toy.get('series') != 'Research queue' and not (re.fullmatch(r'\d{4}-\d{2}-\d{2}', str(toy.get('releaseDate') or '')) and toy['releaseDate'] > today)]
    owned = {row['toy']['id'] for row in rows_}
    units = sum(row['quantity'] for row in rows_)
    rare_units = sum(row['quantity'] for row in rows_ if row['toy']['id'] == 'sns2-silver' or isinstance(row['toy'].get('productionRun'), int) and 0 < row['toy']['productionRun'] <= 150)
    required = [toy for toy in figures if toy['id'] == 'sns2-silver' or toy.get('productionRun') in (50, 150)]
    name = 'Newbie'
    if units >= 1: name = 'Crax Owner'
    if units >= 4 or rare_units >= 1: name = 'Crax Head'
    if units >= 8 or rare_units >= 2: name = 'Crax Collector'
    if required and all(toy['id'] in owned for toy in required): name = 'Rare Crax'
    if figures and all(toy['id'] in owned for toy in figures): name = 'Crax God'
    return name, len(owned), len(figures), units


def dimensions(count):
    columns = min(7, max(4, math.ceil(math.sqrt(max(1, count)))))
    line_count = max(1, math.ceil(count / columns))
    return 70 + columns * 230 + (columns - 1) * 14, 190 + line_count * 314 + 56, columns


@lru_cache(maxsize=32)
def font(size):
    return ImageFont.truetype(Path(__file__).parent / 'fonts' / 'DMSans.ttf', size)


@lru_cache(maxsize=32)
def display_font(size):
    return ImageFont.truetype(Path(__file__).parent / 'fonts' / 'LilitaOne-Regular.ttf', size)


def clipped(draw, value, xy, width, size, fill, lines=2, display=False):
    text_font = display_font(size) if display else font(size)
    words = str(value).split()
    result = []
    line = ''
    for word in words:
        candidate = word if not line else line + ' ' + word
        if line and draw.textlength(candidate, font=text_font) > width:
            result.append(line)
            line = word
        else:
            line = candidate
    if line:
        result.append(line)
    for index, line in enumerate(result[:lines]):
        if index == lines - 1 and len(result) > lines:
            while line and draw.textlength(line + '…', font=text_font) > width:
                line = line[:-1]
            line += '…'
        draw.text((xy[0], xy[1] + index * (size + 4)), line, font=text_font, fill=fill)


def render_sheet(snapshot, catalog, root):
    selected = rows(snapshot, catalog)
    if not selected:
        return None
    width, height, columns = dimensions(len(selected))
    canvas = Image.new('RGBA', (width, height), '#000000')
    draw = ImageDraw.Draw(canvas)
    name = str(snapshot['profile'].get('name') or 'Collector')[:60]
    tier, unique, total, units = rank(selected, catalog)
    percent = round(100 * unique / total) if total else 0
    draw.rounded_rectangle((35, 36, width - 35, 168), radius=22, fill='#151515', outline='#777777', width=3)
    canvas.alpha_composite(rank_badge(root, tier), (59, 57))
    clipped(draw, name, (184, 54), width - 470, 40, '#ffffff', 1, display=True)
    draw.text((185, 102), tier, font=font(24), fill='#cccccc')
    draw.text((185, 135), f'{units} figures in shared boxes', font=font(18), fill='#999999')
    right = width - 62
    draw.text((right, 55), f'{percent}%', font=display_font(42), fill='#ffffff', anchor='ra')
    draw.text((right, 108), f'{unique} / {total} figures', font=font(20), fill='#bbbbbb', anchor='ra')
    draw.rounded_rectangle((width - 276, 146, width - 62, 153), radius=3, fill='#444444')
    if percent:
        draw.rounded_rectangle((width - 276, 146, width - 276 + round(214 * min(percent, 100) / 100), 153), radius=3, fill='#bbbbbb')
    colors = {'foil': '#e6b9ee', 'chase': '#afc6d8', 'standard': '#555555'}
    thumb_root = Path(root) / 'locker_thumbs'
    for index, row in enumerate(selected):
        toy = row['toy']
        x = 35 + index % columns * 244
        y = 190 + index // columns * 314
        name_text = str(toy.get('name') or toy['id'])
        variant = str(toy.get('variant') or '')
        tier_color = 'standard' if toy['id'] in ('world-cup-crax-gold', 'sns2-inverted') else 'foil' if toy['id'] in ('og-crax-first', 'spidey-crax') or re.search(r'silver|gold|hyper', variant + ' ' + name_text, re.I) else 'chase' if re.search(r'chase|secret|inverted', variant + ' ' + name_text, re.I) else 'standard'
        draw.rounded_rectangle((x, y, x + 230, y + 300), radius=17, fill='#121212', outline=colors[tier_color], width=3)
        draw.rounded_rectangle((x + 3, y + 3, x + 227, y + 213), radius=15, fill='#222222')
        thumb = thumb_root / (toy['id'] + '.webp')
        if thumb.is_file():
            try:
                with Image.open(thumb) as image:
                    art = ImageOps.contain(image.convert('RGBA'), (210, 190), Image.Resampling.LANCZOS)
                canvas.alpha_composite(art, (x + (230 - art.width) // 2, y + 16 + (190 - art.height) // 2))
            except OSError:
                clipped(draw, 'Photo unavailable', (x + 18, y + 95), 195, 19, '#aaaaaa', 1)
        else:
            clipped(draw, 'Photo unavailable', (x + 18, y + 95), 195, 19, '#aaaaaa', 1)
        quantity_label = f"×{row['quantity']}"
        quantity_width = max(40, round(draw.textlength(quantity_label, font=display_font(18))) + 12)
        draw.rounded_rectangle((x + 217 - quantity_width, y + 12, x + 217, y + 39), radius=5, fill='#303030')
        draw.text((x + 217 - quantity_width / 2, y + 25), quantity_label, font=display_font(18), fill='#ffffff', anchor='mm')
        if row['signed']:
            signed_label = f"Signed ×{row['signed']}"
            signed_width = round(draw.textlength(signed_label, font=display_font(15))) + 18
            draw.rounded_rectangle((x + 10, y + 12, x + 10 + signed_width, y + 39), radius=5, fill='#ffffff')
            draw.text((x + 19, y + 25), signed_label, font=display_font(15), fill='#000000', anchor='lm')
        clipped(draw, name_text, (x + 13, y + 220), 204, 19, '#ffffff', display=True)
        clipped(draw, ' / '.join(row['conditions']), (x + 13, y + 277), 204, 15, '#aaaaaa', 1)
    draw.text((35, height - 43), 'CRAXCHARTING', font=display_font(23), fill='#ffffff')
    draw.text((width - 35, height - 41), f'{len(selected)} collection cards', font=font(17), fill='#aaaaaa', anchor='ra')
    output = io.BytesIO()
    canvas.convert('RGB').save(output, 'JPEG', quality=82, optimize=True, subsampling=0)
    return output.getvalue()
