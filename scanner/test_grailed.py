import json,tempfile,unittest
from pathlib import Path
import bot,grailed

def config():
 return '<script id="__NEXT_DATA__" type="application/json">'+json.dumps({'props':{'initialProps':{'globalData':{'public_config':{'algolia':{'appId':'TESTAPP123','publicSearchKey':'public-search-only','indexes':{'listings':[{'name':'default','value':'Listing_public'},{'name':'sold default','value':'Listing_sold_public'}]}}}}}}})+'</script>'

def hit(**changes):return {'id':123,'title':'Crax Toys Killa figure Signed','sold':True,'sold_price':200,'price':350,'sold_at':'2026-01-01T02:00:00Z','deleted':False,**changes}

class Tests(unittest.TestCase):
 def test_exact_name_rejects_fuzzy_and_unrelated_results(self):
  for title in ['Y2K Craxy Baggy Hurley Cargo Shorts','CRAXY Vintage Brown Dickies','Crax hoodie','Vintage Crax picnic tin']:
   self.assertIsNone(grailed.record(hit(title=title)))
  self.assertEqual(grailed.record(hit())['price'],200)
 def test_sold_price_and_date_are_explicit_not_asking_or_posted(self):
  r=grailed.record(hit(sold_price=None,sold_at=None,created_at='2026-01-01'));self.assertIsNone(r['price']);self.assertIsNone(r['actual_sold_at'])
  r=grailed.record(hit(sold=False));self.assertEqual(r['status'],'active');self.assertEqual(r['price'],350);self.assertIsNone(r['actual_sold_at'])
  self.assertIsNone(grailed.record(hit(deleted=True)))
 def test_shipping_inclusive_price_is_separated_only_if_known(self):
  self.assertEqual(grailed.record(hit(sold_price_includes_shipping=True,sold_shipping_price=12))['price'],188)
  self.assertIsNone(grailed.record(hit(sold_price_includes_shipping=True))['price'])
 def test_pagination_reads_both_indexes_and_deduplicates(self):
  calls=[]
  class Client:
   def permitted(self,*args):pass
   def fetch(self,source,url,data=None,headers=None):
    if data is None:return config()
    requests=json.loads(data)['requests'];calls.extend(requests)
    return json.dumps({'results':[{'hits':[hit()] if r['page']==1 else [],'nbPages':2} for r in requests]})
  rows=grailed.collect(Client(),{'search_urls':['https://www.grailed.com/shop?query=crax'],'queries':['crax']});self.assertEqual(len(rows),1);self.assertEqual(len(calls),4);self.assertTrue(all(r['queryType']=='prefixNone' and r['typoTolerance'] is False for r in calls))
 def test_date_survives_observation_update_and_exports_local_day(self):
  with tempfile.TemporaryDirectory() as d:
   c=bot.Collector({},d);r=grailed.record(hit());c.observe(r);c.observe({**r,'actual_sold_at':None});c.export();v=json.loads((Path(d)/'candidates.json').read_text())['candidates'][0];self.assertEqual(v['actual_sold_date'],'2025-12-31');self.assertIsNotNone(v['actual_sold_at'])
 def test_empty_page_shell_cannot_report_success(self):
  with tempfile.TemporaryDirectory() as d:
   c=bot.Collector({},d);c.permitted=lambda *_:None;c.fetch=lambda *_:'<html><body>Loading</body></html>'
   c.scan({'name':'Grailed','enabled':True,'adapter':'grailed_public_search','search_urls':['https://www.grailed.com/shop?query=crax']});v=json.loads((Path(d)/'status.json').read_text());self.assertEqual(v['sources'][0]['status'],'blocked')
if __name__=='__main__':unittest.main()
