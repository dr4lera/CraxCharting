"""Prepare small catalog cutouts for fast public locker sheet previews."""
import io
import json
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from PIL import Image, ImageOps


ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / 'scanner' / 'locker_thumbs'


def source_bytes(source):
    if source.startswith('assets/'):
        return (ROOT / source).read_bytes()
    url = urlsplit(source)
    if url.scheme != 'https' or url.hostname != 'cdn.shopify.com' or url.port not in (None, 443):
        raise ValueError('Unexpected catalog image host')
    with urlopen(Request(source, headers={'User-Agent': 'CraxCharting/1.0'}), timeout=15) as response:
        if int(response.headers.get('Content-Length', '0')) > 10_000_000:
            raise ValueError('Catalog image too large')
        data = response.read(10_000_001)
    if len(data) > 10_000_000:
        raise ValueError('Catalog image too large')
    return data


def main():
    TARGET.mkdir(exist_ok=True)
    catalog = json.loads((ROOT / 'data' / 'catalog.json').read_text(encoding='utf-8'))
    missing = []
    for toy in catalog['items']:
        source = toy.get('lockerImage') or toy.get('image')
        if not source or not isinstance(toy.get('id'), str):
            continue
        try:
            with Image.open(io.BytesIO(source_bytes(source))) as original:
                thumb = ImageOps.exif_transpose(original).convert('RGBA')
            thumb.thumbnail((260, 220), Image.Resampling.LANCZOS)
            thumb.save(TARGET / (toy['id'] + '.webp'), 'WEBP', quality=80, method=5)
        except (OSError, ValueError) as error:
            missing.append((toy['id'], str(error)))
    print(f'Prepared {len(list(TARGET.glob("*.webp")))} thumbnails; unavailable: {missing}')


if __name__ == '__main__':
    main()
