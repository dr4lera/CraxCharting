"""Social preview for a published locker; browser visits open the existing site."""
import base64
import binascii
import hashlib
import html
import json
import re
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from urllib.request import Request, urlopen

from ebay_review import PUBLIC_KEY, SUPABASE


LOCKER_PATH = re.compile(r'^/locker/([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})/?$', re.I)
PHOTO_PATH = re.compile(r'^/locker/([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})/photo/([0-9]{1,3})$', re.I)
SHEET_PATH = re.compile(r'^/locker/([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})/sheet\.jpg$', re.I)
PHOTO_DATA = re.compile(r'^data:image/(png|jpeg|webp);base64,([A-Za-z0-9+/=]+)$')
SITE = 'https://craxcharting.com/'
SHARE = 'https://share.craxcharting.com/'


def legacy_redirect(path, query):
    match = LOCKER_PATH.fullmatch(path)
    version = parse_qs(query).get('v', [None])[0]
    if match and version in (None, '1', '2'):
        return SHARE + 'locker/' + match.group(1).lower() + '?v=4'
    return None


def public_locker(locker_id):
    request = Request(SUPABASE + '/rest/v1/rpc/get_public_locker',
                      data=json.dumps({'p_id': locker_id}).encode(),
                      headers={'apikey': PUBLIC_KEY, 'Content-Type': 'application/json'})
    with urlopen(request, timeout=10) as response:
        return json.load(response)


def image_url(source):
    if not isinstance(source, str):
        return None
    if source.startswith('assets/') and re.fullmatch(r'assets/[a-zA-Z0-9/_-]+\.(?:png|jpe?g|webp)', source):
        return SITE + source
    try:
        parsed = urlsplit(source)
        if parsed.scheme == 'https' and parsed.hostname == 'cdn.shopify.com' and not parsed.username and not parsed.password and parsed.port in (None, 443):
            return source
    except ValueError:
        pass
    return None


def published_photo(snapshot, index):
    profile = snapshot.get('profile') if isinstance(snapshot, dict) else None
    items = profile.get('items') if isinstance(profile, dict) else None
    if not isinstance(items, list) or index < 0 or index >= len(items) or not isinstance(items[index], dict):
        return None
    match = PHOTO_DATA.fullmatch(str(items[index].get('photo') or ''))
    if not match or len(match.group(2)) > 700000:
        return None
    try:
        data = base64.b64decode(match.group(2), validate=True)
    except (ValueError, binascii.Error):
        return None
    kind = match.group(1)
    signatures = {'png': b'\x89PNG\r\n\x1a\n', 'jpeg': b'\xff\xd8\xff', 'webp': b'RIFF'}
    if not data.startswith(signatures[kind]) or len(data) > 500000 or kind == 'webp' and data[8:12] != b'WEBP':
        return None
    return 'image/' + kind, data


def render(locker_id, snapshot, catalog):
    from locker_sheet import dimensions, rows
    destination = SITE + '?locker=' + locker_id
    profile = snapshot.get('profile') if isinstance(snapshot, dict) else None
    profile = profile if isinstance(profile, dict) else None
    name = str(profile.get('name') or 'Collector')[:60] if profile else 'Collector'
    items = profile.get('items') if profile else []
    items = items if isinstance(items, list) else []
    card_count = len(rows(snapshot, catalog))
    width, height, _ = dimensions(card_count)
    revision = hashlib.sha256(('rank-face-v4:' + str(snapshot.get('updatedAt', '') if isinstance(snapshot, dict) else '')).encode()).hexdigest()[:12]
    sheet_url = SHARE + 'locker/' + locker_id + '/sheet.jpg?v=' + revision
    count = len(items)
    title = f"{name}'s CRAX locker | CraxCharting" if profile else 'Locker unavailable | CraxCharting'
    description = f'{count} shared figures in {name}\'s CraxCharting locker.' if profile else 'This shared locker is unavailable.'
    share_url = SHARE + 'locker/' + locker_id + '?v=4'
    meta = (f'<meta property="og:image" content="{sheet_url}">'
            f'<meta property="og:image:type" content="image/jpeg">'
            f'<meta property="og:image:width" content="{width}">'
            f'<meta property="og:image:height" content="{height}">'
            f'<meta property="og:image:alt" content="Full shared locker image with {card_count} figure cards">') if profile and card_count else ''
    fallback = html.escape(destination, quote=True)
    script_url = json.dumps(destination).replace('<', '\\u003c')
    body = (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<meta name="robots" content="noindex,nofollow"><title>{html.escape(title)}</title>'
            f'<meta name="description" content="{html.escape(description, quote=True)}">'
            f'<meta property="og:type" content="website"><meta property="og:site_name" content="CraxCharting">'
            f'<meta property="og:title" content="{html.escape(title, quote=True)}">'
            f'<meta property="og:description" content="{html.escape(description, quote=True)}">'
            f'<meta property="og:url" content="{html.escape(share_url, quote=True)}">{meta}'
            f'<meta name="twitter:card" content="summary_large_image">'
            f'<meta name="twitter:title" content="{html.escape(title, quote=True)}">'
            f'<meta name="twitter:description" content="{html.escape(description, quote=True)}">'
            f'<meta name="twitter:image" content="{html.escape(sheet_url if profile and card_count else SITE + "assets/og-crax-first.jpg", quote=True)}">'
            f'<script>window.location.replace({script_url})</script></head><body>'
            f'<p>Opening the shared locker… <a href="{fallback}">Open locker</a></p></body></html>')
    return (200 if profile else 404), body.encode()


def preview(locker_id, root):
    catalog = json.loads((Path(root) / 'catalog.json').read_text())
    return render(locker_id, public_locker(locker_id), catalog)
