import unittest,tempfile,json
from pathlib import Path
from unittest.mock import patch
import ebay_review as r
class Reviews(unittest.TestCase):
 def test_only_reviewer_can_match_without_changing_price(self):
  with tempfile.TemporaryDirectory() as folder:
   p=Path(folder);(p/'catalog.json').write_text('{"items":[{"id":"sunrise","series":"DCON"}]}');(p/'baseline-sales.json').write_text('{"sales":[]}');(p/'laptop-feed.json').write_text('{"ebay":{"sales":[{"id":"sale1","evidenceType":"eBay Product Research","price":399}]}}')
   body=json.dumps({'id':'sale1','toyId':'sunrise','condition':'unknown','status':'approved','price':1}).encode()
   with patch.object(r,'authorize',side_effect=PermissionError):
    with self.assertRaises(PermissionError):r.review(p,p,body,'Bearer not-admin')
   self.assertFalse((p/'ebay-reviews.sqlite3').exists())
   with patch.object(r,'authorize'):r.review(p,p,body,'Bearer admin')
   out=r.overlay(p,{})['researchReviews'][0];self.assertEqual(out['toyId'],'sunrise');self.assertNotIn('price',out)
 def test_reject_needs_no_figure(self):
  with tempfile.TemporaryDirectory() as folder:
   p=Path(folder);(p/'catalog.json').write_text('{"items":[]}');(p/'baseline-sales.json').write_text('{"sales":[]}');(p/'laptop-feed.json').write_text('{"ebay":{"sales":[{"id":"unknown","evidenceType":"eBay Product Research"}]}}')
   with patch.object(r,'authorize'):r.review(p,p,json.dumps({'id':'unknown','status':'rejected','toyId':'','condition':'unknown'}).encode(),'Bearer admin')
   decision=r.overlay(p,{})['researchReviews'][0];self.assertEqual(decision['status'],'rejected');self.assertEqual(decision['toyId'],'crax-unidentified')
if __name__=='__main__':unittest.main()
