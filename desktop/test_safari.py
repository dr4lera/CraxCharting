import unittest,os,tempfile,threading,json,time
from pathlib import Path
from unittest.mock import patch
from safari_bridge import Safari,research_rows,source_urls
class Tests(unittest.TestCase):
 def test_research_text_uses_sold_columns_not_summary_or_shipping(self):
  text='Avg sold price\n$999.00\nDate last sold\n, preview full size image\nCrax Toys Killa\n$240.00\nFixed price\n$10.00\n0% Free shipping\n1\n$240.00\n–\nDec 12, 2026\nCrax Toys Plumber\n$180.00\nFixed price\n$0.00\n100% Free shipping\n3\n$540.00\n–\nDec 11, 2026\nPage 1'
  rows=research_rows(text,1);self.assertEqual(len(rows),2);self.assertEqual(rows[0]['title'],'Crax Toys Killa');self.assertEqual(rows[0]['price'],'$240.00');self.assertEqual(rows[1]['quantity'],'3');self.assertEqual(rows[1]['total'],'$540.00')
 def test_active_or_unreadable_research_page_cannot_become_sold(self):
  self.assertRaises(RuntimeError,research_rows,'Avg listing price\n$200.00\nActive\nPage 1',1)
 def test_only_real_platform_item_links_are_discovered(self):
  html='<a href="/us/item/m123/?ref=one">Crax</a><a href="https://evil.example/us/item/m124/">Crax</a><a href="/checkout/">Buy</a>'
  self.assertEqual(source_urls(html,'Mercari','https://www.mercari.com/search/?keyword=crax'),{'https://www.mercari.com/us/item/m123/'})
 def test_scheduled_worker_uses_persistent_app_not_permission_helpers(self):
  with tempfile.TemporaryDirectory() as tmp:
   folder=Path(tmp)/'bridge';folder.mkdir();seen=[]
   def native_app():
    deadline=time.monotonic()+4
    while len(seen)<2 and time.monotonic()<deadline:
     for request in folder.glob('*.request'):
      data=json.loads(request.read_text());seen.append(data['action']);request.unlink();request.with_suffix('.response').write_text(json.dumps({'ok':True,'output':'owned-window'}))
     time.sleep(.01)
   worker=threading.Thread(target=native_app);worker.start()
   with patch.dict(os.environ,{'CRAX_PARENT_PID':'123','CRAX_APP_STATE':tmp}),patch('safari_bridge.subprocess.run',side_effect=AssertionError('A scheduled scan must not spawn a new Safari helper')):
    browser=Safari('/unused/native/app');self.assertEqual(browser.call('text','1'),'owned-window');self.assertEqual(browser.call('url','1'),'owned-window')
   worker.join();self.assertEqual(seen,['text','url']);self.assertEqual(list(folder.iterdir()),[])
if __name__=='__main__':unittest.main()
