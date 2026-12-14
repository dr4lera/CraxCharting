import unittest,os,tempfile,threading,json,time
from pathlib import Path
from unittest.mock import patch
from safari_bridge import Safari,research_rows,research_empty,source_urls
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
 def test_explicit_ebay_empty_result_is_not_a_login_failure(self):
  self.assertTrue(research_empty("Your search didn't return any results. Please enter a new search term and try again."))
  self.assertTrue(research_empty("Your search didn’t return any results."))
  self.assertFalse(research_empty('Sign in to eBay'))
  self.assertFalse(research_empty("Date last sold\nYour search didn't return any results"))

class RecoveryTests(unittest.TestCase):
 def test_one_failed_query_does_not_discard_complete_queries(self):
  import sys,types,datetime
  sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'scanner'))
  import safari_bridge
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);ledger={'sources':{},'listings':{}};updates=[]
   def read(path,default):
    if path.name=='research-queries.json':return {'queries':['bad-query','crax']}
    if path.name=='baseline-sales.json':return {'updatedAt':datetime.date.today().isoformat()}
    return default
   def write(path,value):path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(value))
   service=types.SimpleNamespace(RES=root,ROOT=root,STATE=root,STOP=False,init=lambda:ledger,now=lambda:'2026-12-14T12:00:00Z',status=lambda **kw:updates.append(kw),read=read,write=write,paced=lambda:None,make_feed=lambda _: {'candidates':[]},upload=lambda _: 'test upload')
   def opened(url):
    if 'bad-query' in url:raise RuntimeError('Temporary unreadable page')
    return 'Date last sold\nCrax Toys Killa\n$240.00\nFixed price\n$10.00\n0% Free shipping\n1\n$240.00\nDec 12, 2026\nPage 1'
   with patch.object(safari_bridge,'Safari') as factory,patch.object(safari_bridge.subprocess,'run',return_value=types.SimpleNamespace(returncode=0,stdout='{"added":0,"upgraded":0,"duplicatesSkipped":1}')):
    factory.return_value.open.side_effect=opened
    safari_bridge.run(service,only='eBayResearch')
   result=ledger['sources']['eBay'];self.assertEqual(result['status'],'partial');self.assertEqual(result['completedQueries'],1);self.assertEqual(result['captures'],1);self.assertEqual(result['duplicatesSkipped'],1);self.assertIn('bad-query',result['error'])

if __name__=='__main__':unittest.main()
