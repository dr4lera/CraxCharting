import sys
import io
import json
import tempfile
import unittest
from pathlib import Path
from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))
from locker_preview import LOCKER_PATH, PHOTO_PATH, SHEET_PATH, legacy_redirect, published_photo, render
from locker_sheet import dimensions, rank_badge, render_sheet, rows


class LockerPreviewTests(unittest.TestCase):
    def test_both_doom_variants_have_share_art_and_render(self):
        root = Path(__file__).parent
        catalog = json.loads((root.parent / 'data/catalog.json').read_text())
        ids = ['doom-crax-regular', 'doom-crax-chase']
        snapshot = {'profile': {'name': 'Doom locker', 'items': [{'toyId': x, 'quantity': 1} for x in ids]}}
        self.assertEqual(len(rows(snapshot, catalog)), 2)
        for toy_id in ids:
            with Image.open(root / 'locker_thumbs' / (toy_id + '.webp')) as image:
                self.assertGreater(image.width, 100)
                self.assertGreater(image.height, 100)
                self.assertIn('A', image.mode)
        with Image.open(io.BytesIO(render_sheet(snapshot, catalog, root))) as sheet:
            self.assertEqual(sheet.format, 'JPEG')


    def test_shared_locker_images_and_existing_destination(self):
        locker_id = '12345678-1234-1234-1234-123456789abc'
        profile = {'profile': {'name': 'Mia <collector>', 'items': [
            {'toyId': 'first', 'quantity': 1, 'cost': 999, 'photo': 'data:image/png;base64,private'},
            {'toyId': 'second', 'quantity': 1},
        ]}}
        catalog = {'items': [
            {'id': 'first', 'image': 'assets/first.jpg', 'lockerImage': 'assets/locker/first.webp'},
            {'id': 'second', 'image': 'assets/second.png'},
        ]}
        status, data = render(locker_id, profile, catalog)
        page = data.decode()
        self.assertEqual(status, 200)
        self.assertIn('https://share.craxcharting.com/locker/' + locker_id + '/sheet.jpg?v=', page)
        self.assertIn('Full shared locker image with 2 figure cards', page)
        self.assertEqual(page.count('property="og:image"'), 1)
        self.assertIn('https://craxcharting.com/?locker=' + locker_id, page)
        self.assertIn('Mia &lt;collector&gt;', page)
        self.assertNotIn('999', page)
        self.assertNotIn('base64,private', page)

    def test_unpublished_locker_has_no_collection_preview(self):
        locker_id = '12345678-1234-1234-1234-123456789abc'
        status, data = render(locker_id, None, {'items': []})
        self.assertEqual(status, 404)
        self.assertNotIn(b'property="og:image"', data)
        self.assertIn(b'Locker unavailable', data)

    def test_only_explicitly_published_photo_is_embedded(self):
        locker_id = '12345678-1234-1234-1234-123456789abc'
        photo = 'data:image/png;base64,iVBORw0KGgo='
        snapshot = {'profile': {'name': 'Mia', 'items': [{'toyId': 'first', 'photo': photo}]}}
        catalog = {'items': [{'id': 'first', 'image': 'assets/first.jpg'}]}
        status, page = render(locker_id, snapshot, catalog)
        self.assertEqual(status, 200)
        self.assertNotIn(b'base64,', page)
        self.assertEqual(published_photo(snapshot, 0), ('image/png', b'\x89PNG\r\n\x1a\n'))
        self.assertIsNone(published_photo(None, 0))
        self.assertIsNone(published_photo({'profile': {'items': [{'photo': 'data:image/png;base64,broken'}]}}, 0))
        self.assertIsNone(published_photo(snapshot, -1))

    def test_only_uuid_locker_paths_are_accepted(self):
        self.assertIsNotNone(LOCKER_PATH.fullmatch('/locker/12345678-1234-1234-1234-123456789abc'))
        self.assertIsNone(LOCKER_PATH.fullmatch('/locker/../../status.json'))
        self.assertIsNone(PHOTO_PATH.fullmatch('/locker/../../status.json/photo/0'))
        self.assertIsNotNone(SHEET_PATH.fullmatch('/locker/12345678-1234-1234-1234-123456789abc/sheet.jpg'))
        self.assertIsNone(SHEET_PATH.fullmatch('/locker/../../status.json/sheet.jpg'))

    def test_old_share_versions_open_current_preview(self):
        path = '/locker/12345678-1234-1234-1234-123456789abc'
        latest = 'https://share.craxcharting.com' + path + '?v=4'
        for query in ('', 'v=1', 'v=2'):
            self.assertEqual(legacy_redirect(path, query), latest)
        self.assertIsNone(legacy_redirect(path, 'v=3'))
        self.assertIsNone(legacy_redirect(path, 'v=4'))
        self.assertIsNone(legacy_redirect('/locker/../../status.json', 'v=1'))

    def test_full_sheet_contains_every_published_card(self):
        catalog = {'items': [{'id': f'figure-{i}' if i else 'figure-1000%', 'name': f'Figure {i}', 'format': 'figure'} for i in range(41)]}
        snapshot = {'profile': {'name': 'Mia', 'items': [{'toyId': f'figure-{i}' if i else 'figure-1000%', 'quantity': 1, 'condition': 'sealed', 'cost': 400} for i in range(41)]}}
        with tempfile.TemporaryDirectory() as folder:
            thumbs = Path(folder) / 'locker_thumbs'
            thumbs.mkdir()
            (Path(folder) / 'rank_face.png').write_bytes((Path(__file__).parent / 'rank_face.png').read_bytes())
            for toy in catalog['items']:
                Image.new('RGBA', (100, 100), (220, 0, 0)).save(thumbs / (toy['id'] + '.webp'))
            data = render_sheet(snapshot, catalog, folder)
            self.assertEqual(len(rows(snapshot, catalog)), 41)
            self.assertTrue(data.startswith(b'\xff\xd8\xff'))
            with Image.open(io.BytesIO(data)) as image:
                self.assertEqual(image.size, dimensions(41)[:2])
                self.assertGreater(image.getpixel((1370, 1860))[0], 150)

    def test_rank_badge_uses_real_face_mask_and_tier_finish(self):
        root = Path(__file__).parent
        rare = rank_badge(root, 'Rare Crax')
        gold = rank_badge(root, 'Crax Collector')
        self.assertEqual(rare.getpixel((50, 0))[3], 0)
        self.assertGreater(rare.getpixel((50, 8))[3], 0)
        self.assertNotEqual(rare.getpixel((50, 8)), gold.getpixel((50, 8)))


if __name__ == '__main__':
    unittest.main()
