import json,tempfile,unittest
from pathlib import Path
from laptop_feed import candidates
class Tests(unittest.TestCase):
 def test_public_candidate_whitelist_and_dedup(self):
  row={'id':'mercari:m123','source':'Mercari','url':'https://www.mercari.com/us/item/m123/','title':'Crax Toy','status':'sold','price':200,'currency':'USD','first_found_at':'2026-12-12T12:00:00+00:00','first_sold_seen_at':'2026-12-12T12:00:00+00:00','private':'must not escape'}
  with tempfile.TemporaryDirectory() as path:
   root=Path(path);(root/'laptop-feed.json').write_text(json.dumps({'candidates':[row,row,{**row,'url':'https://evil.example/us/item/m123/'},{**row,'status':'active'}]}));result=candidates(root);self.assertEqual(len(result),1);self.assertNotIn('private',result[0]);self.assertEqual(result[0]['first_found_date'],'2026-12-12')
 def test_missing_feed_is_empty(self):
  with tempfile.TemporaryDirectory() as path:self.assertEqual(candidates(Path(path)),[])
if __name__=='__main__':unittest.main()
