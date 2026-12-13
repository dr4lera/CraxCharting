import importlib.util,json,tempfile,unittest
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
  self.assertIsNone(bot.parse_listing(SOURCE,'url',page(title='Vintage picnic basket')))
  for u in ['https://evil.com/us/item/m123/','http://www.mercari.com/us/item/m123/','https://www.mercari.com:444/us/item/m123/']:self.assertIsNone(bot.item_url(SOURCE,u))
 def test_restart_dedup_and_block_does_not_erase(self):
  with tempfile.TemporaryDirectory() as d:
   c=bot.Collector({'interval_seconds':21600},d);r=bot.parse_listing(SOURCE,'https://www.mercari.com/us/item/m123/',page());c.observe(r);c.observe(r);c=bot.Collector({'interval_seconds':21600},d);c.observe(r);c.permitted=lambda *_:None
   def blocked(*_):raise bot.Blocked('HTTP 403; no bypass attempted')
   c.fetch=blocked;c.scan(SOURCE);status=json.loads((Path(d)/'status.json').read_text());self.assertEqual(status['sources'][0]['status'],'blocked');self.assertEqual(status['saleCandidates'],1);db=bot.connection(c.db_path);self.assertEqual(db.execute('select count(*) from changes').fetchone()[0],1);db.close()
if __name__=='__main__':unittest.main()
