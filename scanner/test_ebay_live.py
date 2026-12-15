import unittest,tempfile,json
from pathlib import Path
from ebay_live import normalize,collect,overlay
class LiveTests(unittest.TestCase):
 def test_asking_price_only(self):
  row={'title':'CRAX Toys OG','legacyItemId':'123456789012','price':{'currency':'USD','value':'50'},'buyingOptions':['FIXED_PRICE']}
  out=normalize(row,{'crax-unidentified'},{})
  self.assertEqual(out['price'],50);self.assertTrue(out['buyNow']);self.assertNotIn('soldAt',out)
 def test_flask_rejected(self):
  row={'title':'Spooky Night Flask','legacyItemId':'123456789012','price':{'currency':'USD','value':'24'},'buyingOptions':['FIXED_PRICE']}
  self.assertIsNone(normalize(row,{'spooky-crax-face'},{}))
  row['title']='Spooky Night'
  self.assertIsNone(normalize(row,{'spooky-crax-face'},{}))
 def test_incomplete_keeps_prior(self):
  with tempfile.TemporaryDirectory() as folder:
   p=Path(folder);(p/'catalog.json').write_text('{"items":[{"id":"crax-unidentified"}]}');(p/'listing-overrides.json').write_text('{}');(p/'ebay-api-offers.json').write_text('{"prior":true}')
   with self.assertRaises(ValueError):collect(p,p,lambda params:{'total':2,'itemSummaries':[]})
   self.assertEqual(json.loads((p/'ebay-api-offers.json').read_text()),{'prior':True})
 def test_overlay_preserves_sales(self):
  with tempfile.TemporaryDirectory() as folder:
   p=Path(folder);(p/'ebay-api-offers.json').write_text('{"completePagination":true,"updatedAt":"2026-12-14T12:00:00Z","listings":[]}')
   feed={'ebay':{'sales':[{'id':'sold1'}]}};result=overlay(p,feed)
   self.assertEqual(result['ebay'],feed['ebay']);self.assertEqual(result['offers']['listings'],[])
if __name__=='__main__':unittest.main()
