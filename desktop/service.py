"""Standalone scheduled browser worker. No model API, Codex process or agent calls."""
import argparse,base64,datetime as dt,fcntl,hashlib,json,logging,os,re,signal,subprocess,sys,time,uuid,shutil,threading
from pathlib import Path
from urllib.parse import urlsplit,quote
from release_schedule import due_releases
from core import canonical,parse_ui,observe,due_slot,validate_times,candidate,now,title_key,ZONE
ROOT=Path(__file__).resolve().parent;RES=ROOT.parent if ROOT.name=='worker' else ROOT
STATE=Path(os.environ.get('CRAX_APP_STATE',str(Path.home()/'Library/Application Support/CraxScanner')))
STOP=False

def read(path,default):
 try:return json.loads(path.read_text())
 except (OSError,ValueError):return default

def write(path,value):
 path.parent.mkdir(parents=True,exist_ok=True);temp=path.with_suffix(path.suffix+'.'+uuid.uuid4().hex+'.tmp');temp.write_text(json.dumps(value,indent=2)+'\n');temp.chmod(0o600);temp.replace(path)
def settings():return {**read(ROOT/'defaults.json',{}),**read(STATE/'settings.json',{})}
def status(**changes):
 v=read(STATE/'status.json',{});v.update(changes,updatedAt=now(),aiCalls=0);write(STATE/'status.json',v)
def paced():
 for _ in range(max(10,int(settings().get('request_delay_seconds',15)))):
  if STOP:raise RuntimeError('Stopping')
  time.sleep(1)
def lock():
 STATE.mkdir(parents=True,exist_ok=True);f=open(STATE/'worker.lock','a')
 try:fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
 except BlockingIOError:raise SystemExit('Scanner is already running')
 return f

def init():
 STATE.mkdir(parents=True,exist_ok=True)
 if not (STATE/'settings.json').exists():write(STATE/'settings.json',read(ROOT/'defaults.json',{}))
 if not (STATE/'feed-workspace').exists():shutil.copytree(ROOT/'feed-template',STATE/'feed-workspace')
 ledger=read(STATE/'listings.json',{'version':1,'listings':{},'sources':{}})
 for row in read(ROOT/'baseline-marketplace.json',{'sales':[]})['sales']:
  try:id,url=canonical(row['marketplace'],row['url'])
  except ValueError:continue
  ledger['listings'].setdefault(id,{'id':id,'source':row['marketplace'],'url':url,'title':row['title'],'status':'sold','price':row['price'],'currency':'USD','first_found_at':row['firstFoundAt']+'T12:00:00-05:00','last_seen_at':None,'first_sold_seen_at':row['firstFoundAt']+'T12:00:00-05:00','actual_sold_at':None,'baseline':True})
 write(STATE/'listings.json',ledger)
 return ledger

def navigate(page,url):
 response=page.goto(url,wait_until='domcontentloaded',timeout=60000)
 if not response or response.status in (401,403,429):raise RuntimeError('Access blocked; no bypass attempted')
 if response.status>=400:raise RuntimeError('Page unavailable (HTTP '+str(response.status)+')')
 page.locator('body').wait_for(timeout=15000)
 if re.search(r'just a moment|access denied|captcha|sign in to your account',page.title(),re.I):raise RuntimeError('Browser needs attention; scan stopped')
 return response

def discover(page,source,url):
 from bot import crax_title
 navigate(page,url);path='/us/item/' if source=='Mercari' else '/products/'
 try:page.locator('a[href*="'+path+'"]').first.wait_for(timeout=30000)
 except Exception:
  body=page.locator('body').inner_text()
  if re.search(r'no (?:results|items|products) (?:found|match)',body,re.I):return set()
  raise RuntimeError('Listing grid did not load')
 found=set();stable=0
 for _ in range(12):
  pairs=page.locator('a[href*="'+path+'"]').evaluate_all('(nodes)=>nodes.map(a=>({url:a.href,text:a.innerText+" "+Array.from(a.querySelectorAll("img")).map(i=>i.alt).join(" ")}))')
  old=len(found)
  for pair in pairs:
   if not crax_title(pair['text']+' '+urlsplit(pair['url']).path.replace('-',' ')):continue
   try:_,u=canonical(source,pair['url']);found.add(u)
   except ValueError:pass
  more=page.get_by_role('button',name=re.compile(r'^(?:load|show|view) more',re.I))
  next_page=page.get_by_role('link',name=re.compile(r'^next(?: page)?$',re.I))
  if more.count() and more.first.is_visible():more.first.click();page.wait_for_timeout(1500);stable=0
  elif next_page.count() and next_page.first.is_visible():next_page.first.click();page.wait_for_load_state('domcontentloaded');stable=0
  else:
   stable=stable+1 if len(found)==old else 0
   if stable>=2:break
   page.evaluate('window.scrollTo(0,document.body.scrollHeight)');page.wait_for_timeout(1500)
 else:raise RuntimeError('Search pagination limit reached; preserve previous coverage')
 return found

def inspect(page,source,url):
 navigate(page,url)
 marker=re.compile(r'^(?:Item sold|This item is sold|Sold|Buy now|Add to bag|Add to cart)$',re.I)
 try:page.get_by_text(marker).first.wait_for(timeout=25000)
 except Exception:pass
 headings=page.locator('h1').all_text_contents();title=next((x.strip() for x in reversed(headings) if re.search('crax',x,re.I)),page.title().split(' | ')[0])
 body=page.locator('body').inner_text(timeout=15000)
 if re.search(r'verify you are human|sorry, not authorized|security verification',body,re.I):raise RuntimeError('Access challenge; no bypass attempted')
 return parse_ui(source,url,title,body)

def market_sources(context,ledger,only=None,limit=None):
 from bot import crax_title
 seeds=read(ROOT/'sources.json',{})['sources'];page=context.new_page()
 try:
  for name in ('Mercari','Depop'):
   if STOP:break
   if only and only!=name:continue
   source=next(s for s in seeds if s['name']==name);attempt=now();info=ledger['sources'].setdefault(name,{})
   info.update(last_attempt_at=attempt,status='running');status(phase='Scanning '+name,sources=ledger['sources'])
   try:
    urls=set(source.get('seed_items',[]));urls.update(r['url'] for r in ledger['listings'].values() if r['source']==name and not only)
    searches=['https://www.mercari.com/search/?itemStatuses=2-3&keyword='+q for q in ('crax','craxtoys')] if name=='Mercari' else ['https://www.depop.com/search/?q='+q for q in ('crax','craxtoys')]
    if not only:
     for search in searches:urls.update(discover(page,name,search));paced()
    maximum=limit or settings().get('max_items_per_source',100)
    ordered=sorted(urls,key=lambda u:next((r.get('last_attempt_at') or r.get('last_seen_at') or '' for r in ledger['listings'].values() if r['url']==u),''))
    count=0
    for url in ordered[:maximum]:
     if STOP:break
     id,canonical_url=canonical(name,url)
     ledger['listings'].setdefault(id,{'id':id,'source':name,'url':canonical_url,'status':'unknown','price':None})['last_attempt_at']=now()
     try:row=inspect(page,name,url)
     except RuntimeError as e:
      if 'HTTP 404' in str(e) or 'HTTP 410' in str(e):write(STATE/'listings.json',ledger);paced();continue
      raise
     if crax_title(row['title']):observe(ledger,row);count+=1;write(STATE/'listings.json',ledger)
     paced()
    info.update(status='ok' if len(ordered)<=maximum else 'partial',last_success_at=now(),observed=count,error='')
   except Exception as e:info.update(status='blocked',error=type(e).__name__+': '+str(e)[:200])
   write(STATE/'listings.json',ledger);status(sources=ledger['sources'])
 finally:page.close()

def ebay(context,ledger):
 info=ledger['sources'].setdefault('eBay',{});info.update(last_attempt_at=now(),status='running');status(phase='Scanning eBay Research',sources=ledger['sources']);page=context.new_page()
 try:
  navigate(page,'https://www.ebay.com/sh/research')
  if 'signin' in page.url.lower() or page.get_by_placeholder(re.compile('Enter keywords')).count()==0:raise RuntimeError('Sign into eBay using Open scanner browser')
  captures=[]
  for query in read(ROOT/'research-queries.json',{'queries':['crax','craxtoys']})['queries']:
   field=page.get_by_placeholder(re.compile('Enter keywords'));field.fill(query)
   popup=page.get_by_role('button',name=re.compile(r'^Last (?:\d+|year)',re.I))
   if popup.count() and '90' not in popup.first.inner_text():popup.first.click();page.get_by_text('Last 90 days',exact=True).click()
   page.get_by_role('button',name='Research',exact=True).click();table=page.get_by_role('table').first;table.wait_for(timeout=30000)
   if page.get_by_role('tab',name='Sold',exact=True).get_attribute('aria-selected')!='true':raise RuntimeError('eBay Sold tab not confirmed')
   rows=[];complete=False
   for index in range(1,31):
    table.get_by_role('row').nth(1).wait_for(timeout=30000)
    for row in table.get_by_role('row').all()[1:]:
     cells=row.get_by_role('cell').all_inner_texts()
     if len(cells)<8:continue
     getmoney=lambda s:(re.search(r'\$[\d,]+\.\d{2}',s).group(0) if re.search(r'\$[\d,]+\.\d{2}',s) else None)
     title=cells[0].strip()
     if re.search(r'vintage|\bvtg\b|cracker|picnic|golf|piccolo|namkeen|snack|potato|taxidermy',title,re.I):continue
     value={'title':title,'price':getmoney(cells[2]),'shipping':getmoney(cells[3]),'quantity':cells[4].strip(),'total':getmoney(cells[5]),'lastSold':cells[7].strip(),'page':index,'row':len(rows)+1}
     anchors=row.locator('a[href*="/itm/"]').all()
     if anchors:
      try:value['listingUrl']=canonical('eBay',anchors[0].get_attribute('href'))[1]
      except ValueError:pass
     rows.append(value)
    next_button=page.get_by_role('button',name='Go to next page',exact=True)
    if not next_button.count() or next_button.is_disabled():complete=True;break
    next_button.click();page.wait_for_timeout(1500)
   if not complete:raise RuntimeError('Incomplete Research pagination; no import')
   capture={'evidenceType':'eBay Product Research','currency':'USD','completePagination':True,'source':page.url,'observedAt':dt.datetime.now(ZONE).date().isoformat(),'rows':rows}
   path=STATE/'captures'/('ebay-'+query+'-'+dt.datetime.now().strftime('%Y%m%d-%H%M%S')+'.json');write(path,capture);captures.append(path);paced()
  workspace=STATE/'feed-workspace';node=RES/'node'
  for capture in captures:
   cmd=[str(node),'scripts/import-research-capture.mjs',str(capture),'--dry-run'];result=subprocess.run(cmd,cwd=workspace,capture_output=True,text=True,timeout=90)
   if result.returncode:raise RuntimeError('Research validation failed; capture retained')
   summary=json.loads(result.stdout)
   if summary['added'] or summary['upgraded']:
    applied=subprocess.run(cmd[:-1],cwd=workspace,capture_output=True,text=True,timeout=90)
    if applied.returncode:raise RuntimeError('Research import failed; previous history retained')
  info.update(status='ok',last_success_at=now(),error='',captures=len(captures))
 except Exception as e:info.update(status='needs_attention',error=str(e)[:240])
 finally:page.close();write(STATE/'listings.json',ledger);status(sources=ledger['sources'])

def active_offers(context,ledger):
 info=ledger['sources'].setdefault('eBay offers',{});info.update(last_attempt_at=now(),status='running');status(phase='Scanning eBay active offers',sources=ledger['sources']);page=context.new_page();paths=[]
 try:
  for query in ('crax','craxtoys'):
   target='https://www.ebay.com/sch/i.html?_nkw='+query+'&_ipg=240';complete=False
   for number in range(1,31):
    if STOP:raise RuntimeError('Stopping')
    navigate(page,target);page.locator('li[data-listingid]').first.wait_for(timeout=30000)
    path=STATE/'captures'/('offers-'+query+'-'+str(number)+'-'+dt.datetime.now().strftime('%Y%m%d-%H%M%S')+'.html');path.parent.mkdir(parents=True,exist_ok=True);path.write_text(page.content());path.chmod(0o600);paths.append(path)
    button=page.get_by_role('link',name='Go to next search page',exact=True)
    if not button.count() or button.get_attribute('aria-disabled')=='true':complete=True;break
    target=button.get_attribute('href')
    if not target or urlsplit(target).hostname not in ('www.ebay.com','ebay.com'):raise RuntimeError('Invalid next-page URL')
    paced()
   if not complete:raise RuntimeError('Incomplete active pagination; prior offers retained')
   paced()
  workspace=STATE/'feed-workspace';cmd=[sys.executable,'scripts/import-active.py',*[str(p) for p in paths]]
  check=subprocess.run(cmd+['--dry-run'],cwd=workspace,capture_output=True,text=True,timeout=90)
  if check.returncode:raise RuntimeError('Active offer validation failed; prior offers retained')
  result=subprocess.run(cmd,cwd=workspace,capture_output=True,text=True,timeout=90)
  if result.returncode:raise RuntimeError('Active offer import failed; prior offers retained')
  info.update(status='ok',last_success_at=now(),error='',**json.loads(result.stdout))
 except Exception as e:info.update(status='blocked',error=str(e)[:200])
 finally:page.close();write(STATE/'listings.json',ledger);status(sources=ledger['sources'])

def make_feed(ledger):
 existing=read(STATE/'laptop-feed.json',{'version':1,'ebay':{'sales':[]},'marketplace':{'sales':[]},'candidates':[]});candidates={r['id']:r for r in existing.get('candidates',[])}
 baseline=read(ROOT/'baseline-sales.json',{'sales':[]});workspace=read(STATE/'feed-workspace/data/sales.json',baseline);ids={r['id']:r for r in baseline['sales']}
 existing['ebay']={'sales':[r for r in workspace['sales'] if r['id'] not in ids or r!=ids[r['id']]]}
 for row in ledger['listings'].values():
  c=candidate(row)
  if c and not row.get('baseline'):candidates[c['id']]=c
 offers=read(STATE/'feed-workspace/data/listings.json',None)
 if offers and offers.get('completePagination') is True:existing['offers']=offers
 from research_images import references
 photos=references(STATE/'captures',existing['ebay']['sales'])
 for row in existing['ebay']['sales']:
  if row['id'] in photos:row.update(photos[row['id']])
 existing.update(updatedAt=now(),candidates=list(candidates.values()));write(STATE/'laptop-feed.json',existing);return existing

def upload(feed):
 cfg=read(STATE/'sync.json',{})
 if not cfg:return 'Upload not configured'
 import paramiko
 result=subprocess.run([str(RES.parent/'MacOS/CraxScanner'),'--keychain-read'],capture_output=True,text=True,timeout=15)
 if result.returncode or not result.stdout.strip():raise RuntimeError('Sync password is unavailable in Keychain')
 transport=paramiko.Transport((cfg['host'],cfg['port']));transport.start_client(timeout=25)
 fingerprint=base64.b64encode(hashlib.sha256(transport.get_remote_server_key().asbytes()).digest()).decode().rstrip('=')
 if fingerprint!=cfg['fingerprint']:transport.close();raise RuntimeError('Server fingerprint changed; sync stopped')
 transport.auth_password(cfg['username'],result.stdout.strip());result=None;sftp=paramiko.SFTPClient.from_transport(transport)
 try:
  target='state/laptop-feed.json';temp=target+'.upload'
  try:
   with sftp.open(target) as f:prior=json.load(f)
  except IOError:prior={}
  for section in ('ebay','marketplace'):
   records={r['id']:r for r in prior.get(section,{}).get('sales',[])};records.update({r['id']:r for r in feed[section]['sales']});feed[section]['sales']=list(records.values())
  if 'offers' not in feed and 'offers' in prior:feed['offers']=prior['offers']
  candidates={r['id']:r for r in prior.get('candidates',[])};candidates.update({r['id']:r for r in feed['candidates']});feed['candidates']=list(candidates.values())
  with sftp.open(temp,'w') as f:f.write(json.dumps(feed))
  sftp.chmod(temp,0o600)
  try:sftp.posix_rename(temp,target)
  except IOError:
   names=sftp.listdir('state')
   if 'laptop-feed.json.previous' in names:sftp.remove(target+'.previous')
   if 'laptop-feed.json' in names:sftp.rename(target,target+'.previous')
   sftp.rename(temp,target)
  write(STATE/'laptop-feed.json',feed)
 finally:sftp.close();transport.close()
 return 'Uploaded public listing observations'

def run_once(only=None,limit=None):
 if settings().get('browser','Safari')=='Safari':
  import safari_bridge
  safari_bridge.run(sys.modules[__name__],only,limit);return
 from playwright.sync_api import sync_playwright
 ledger=init();status(phase='Starting browser',running=True,lastAttemptAt=now())
 try:
  with sync_playwright() as p:
   context=p.chromium.launch_persistent_context(str(STATE/'browser-profile'),headless=False)
   try:
    market_sources(context,ledger,only,limit)
    if not STOP and not only and settings().get('enable_ebay',True):ebay(context,ledger)
    if not STOP and (not only or only=='eBayOffers'):active_offers(context,ledger)
   finally:context.close()
  feed=make_feed(ledger)
  try:sync=upload(feed)
  except Exception:sync='Upload failed; local results retained for retry'
  status(phase='Idle',running=False,lastCompletedAt=now(),sources=ledger['sources'],sync=sync,candidates=len(feed['candidates']))
 except Exception as e:status(phase='Needs attention',running=False,error=type(e).__name__+': '+str(e)[:200])

def browser_login():
 if settings().get('browser','Safari')=='Safari':
  from safari_bridge import Safari
  browser=Safari(RES.parent/'MacOS/CraxScanner');browser.open('https://www.ebay.com/sh/research');status(phase='Safari connected; close the scanner window when finished');return
 from playwright.sync_api import sync_playwright
 status(phase='Scanner browser open — sign into eBay, then close its window',running=False)
 with sync_playwright() as p:
  context=p.chromium.launch_persistent_context(str(STATE/'browser-profile'),headless=False)
  page=context.pages[0] if context.pages else context.new_page();page.goto('https://www.ebay.com/sh/research',wait_until='domcontentloaded')
  while not STOP:
   try:
    if not context.pages:break
    page.wait_for_timeout(1000)
   except Exception:break
  try:context.close()
  except Exception:pass
 status(phase='Idle')

def main():
 global STATE,STOP
 parser=argparse.ArgumentParser();parser.add_argument('--state');parser.add_argument('--once',action='store_true');parser.add_argument('--probe',choices=['Mercari','Depop','eBayOffers']);parser.add_argument('--max-items',type=int);args=parser.parse_args()
 if args.state:STATE=Path(args.state)
 holder=lock();write(STATE/'worker.pid.json',{'pid':os.getpid()});init();status(phase='Idle',running=False)
 for sig in (signal.SIGTERM,signal.SIGINT):signal.signal(sig,lambda *_:globals().update(STOP=True))
 parent=int(os.environ.get('CRAX_PARENT_PID','0'))
 if parent:
  def watch_parent():
   global STOP
   while not STOP:
    if os.getppid()!=parent:STOP=True;return
    time.sleep(1)
  threading.Thread(target=watch_parent,daemon=True).start()
 if args.once or args.probe:run_once(args.probe,args.max_items);return
 while not STOP:
  config=settings()
  if (STATE/'open-browser.flag').exists():
   (STATE/'open-browser.flag').unlink();browser_login()
  ebay_only=(STATE/'scan-ebay.flag').exists()
  if ebay_only:(STATE/'scan-ebay.flag').unlink()
  manual=ebay_only or (STATE/'scan-now.flag').exists()
  if manual:(STATE/'scan-now.flag').unlink(missing_ok=True)
  try:slot=due_slot(dt.datetime.now(dt.timezone.utc),validate_times(config['times']),read(STATE/'schedule.json',{}).get('lastSlot'))
  except Exception:slot=None;status(phase='Invalid schedule; check app settings')
  try:
   prior=read(STATE/'listings.json',{}).get('sources',{}).get('eBay',{}).get('last_attempt_at')
   research_due=config.get('enabled',True) and config.get('enable_ebay',True) and (not prior or (dt.datetime.now(dt.timezone.utc)-dt.datetime.fromisoformat(prior)).total_seconds()>=3600)
  except (ValueError,TypeError):research_due=False
  release_state=read(STATE/'release-checks.json',{})
  release_due=due_releases(read(ROOT/'feed-template/data/catalog.json',{}),release_state,dt.datetime.now(dt.timezone.utc)) if config.get('enabled',True) and config.get('enable_ebay',True) else []
  if manual or (config.get('enabled',True) and slot) or research_due or release_due:
   if slot:write(STATE/'schedule.json',{'lastSlot':slot})
   run_once('eBayRelease' if release_due else 'eBayResearch' if ebay_only or research_due and not manual and not slot else None)
   if release_due:
    for key in release_due:release_state[key]=now()
    write(STATE/'release-checks.json',release_state)
  for _ in range(30):
   if STOP:break
   time.sleep(1)
if __name__=='__main__':main()
