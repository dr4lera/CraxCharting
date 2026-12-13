import importlib.util,json,tempfile,unittest,os
from unittest.mock import patch
from pathlib import Path
spec=importlib.util.spec_from_file_location('collector',Path(__file__).with_name('bot.py'));bot=importlib.util.module_from_spec(spec);spec.loader.exec_module(bot)
SOURCE={'name':'Mercari','enabled':True,'hosts':['www.mercari.com'],'item_pattern':r'/us/item/m[0-9]+/?','search_urls':['https://www.mercari.com/us/shop/crax/'],'seed_items':[]}
def page(button='Item sold',title='World Cup Crax Toy',price=97.14):return '<script type="application/ld+json">'+json.dumps({'@type':'Product','name':title,'offers':{'price':price,'priceCurrency':'USD','availability':'https://schema.org/OutOfStock'}})+'</script><button>'+button+'</button><p>Posted 08/09/26</p>'
class Tests(unittest.TestCase):
 def test_sold_status_and_price(self):
  r=bot.parse_listing(SOURCE,'https://www.mercari.com/us/item/m123/',page());self.assertEqual(r['price'],97.14);self.assertEqual(r['status'],'sold');self.assertIsNone(r['actual_sold_at'])
 def test_title_sold_out_is_not_a_sale(self):
  r=bot.parse_listing(SOURCE,'url',page('Buy now','Vice City Crax Sold Out'));self.assertEqual(r['status'],'active');self.assertEqual(bot.parse_listing(SOURCE,'url',page('','Vice City Crax Sold Out'))['status'],'unknown')
 def test_reject_unrelated_and_unsafe_links(self):
  self.assertIsNone(bot.parse_listing(SOURCE,'url',page(title='Vintage Crax picnic basket')))
  for u in ['https://evil.com/us/item/m123/','http://www.mercari.com/us/item/m123/','https://www.mercari.com:444/us/item/m123/']:self.assertIsNone(bot.item_url(SOURCE,u))
 def test_proxy_secrets_are_redacted(self):
  with patch.dict(os.environ,{'CRAX_PROXY_URL':'http://privateuser:privatepass@proxy.example.com:1234'}):
   self.assertNotIn('privatepass',bot.safe_error(Exception('privatepass privateuser http://privateuser:privatepass@proxy.example.com:1234')))
 def test_anchor_discovery_preserves_visible_titles(self):
  p=bot.Page();p.feed('<a href="/listing/a"><span>Crax Toys figure</span></a>');self.assertEqual(p.anchors,[('/listing/a','Crax Toys figure')])
 def test_disappeared_active_listing_remains_watched_and_becomes_candidate(self):
  with tempfile.TemporaryDirectory() as d:
   c=bot.Collector({},d);url='https://www.mercari.com/us/item/m123/';c.observe(bot.parse_listing(SOURCE,url,page('Buy now')));c.permitted=lambda *_:None
   c.fetch=lambda source,target:'<a href="/us/item/m999/">Vintage picnic tin</a>' if target==SOURCE['search_urls'][0] else page('Item sold')
   c.scan(SOURCE);v=json.loads((Path(d)/'candidates.json').read_text());self.assertEqual(len(v['candidates']),1);self.assertEqual(v['candidates'][0]['url'],url)
 def test_valid_irrelevant_results_are_not_a_failed_scan_or_a_sale(self):
  with tempfile.TemporaryDirectory() as d:
   c=bot.Collector({},d);c.permitted=lambda *_:None;c.fetch=lambda *_:'<a href="/us/item/m999/">Vintage picnic tin</a>'
   c.scan(SOURCE);v=json.loads((Path(d)/'status.json').read_text());self.assertEqual(v['sources'][0]['status'],'no_matches');self.assertEqual(v['saleCandidates'],0)
 def test_restart_dedup_and_block_does_not_erase(self):
  with tempfile.TemporaryDirectory() as d:
   c=bot.Collector({'interval_seconds':21600},d);r=bot.parse_listing(SOURCE,'https://www.mercari.com/us/item/m123/',page());c.observe(r);c.observe(r);c=bot.Collector({'interval_seconds':21600},d);c.observe(r);c.permitted=lambda *_:None
   def blocked(*_):raise bot.Blocked('HTTP 403; no bypass attempted')
   c.fetch=blocked;c.scan(SOURCE);status=json.loads((Path(d)/'status.json').read_text());self.assertEqual(status['sources'][0]['status'],'blocked');self.assertEqual(status['saleCandidates'],1);db=bot.connection(c.db_path);self.assertEqual(db.execute('select count(*) from changes').fetchone()[0],1);db.close()
if __name__=='__main__':unittest.main()
