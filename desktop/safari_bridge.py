"""Normal Safari Apple Events through the signed native app. No injected JavaScript."""
import datetime as dt,json,re,subprocess,time,html as html_tools,os,uuid
from pathlib import Path
from urllib.parse import quote,urlsplit,urljoin,parse_qs
from html.parser import HTMLParser
from core import canonical,parse_ui,ZONE
class Safari:
 def __init__(self,executable):self.executable=str(executable);self.window=None
 def call(self,action,*args):
  if os.environ.get('CRAX_PARENT_PID'):
   folder=Path(os.environ.get('CRAX_APP_STATE',str(Path.home()/'Library/Application Support/CraxScanner')))/'bridge';folder.mkdir(mode=0o700,parents=True,exist_ok=True)
   key=uuid.uuid4().hex;request=folder/(key+'.request');response=folder/(key+'.response');temp=folder/(key+'.tmp')
   temp.write_text(json.dumps({'action':action,'args':list(map(str,args)),'created':time.time()}));temp.chmod(0o600);temp.replace(request)
   try:
    deadline=time.monotonic()+90
    while time.monotonic()<deadline:
     if response.exists():
      result=json.loads(response.read_text())
      if not result.get('ok'):raise RuntimeError(result.get('error','Safari permission required'))
      return result['output']
     time.sleep(.15)
    raise RuntimeError('Safari did not respond; check the app’s Automation permission')
   finally:
    request.unlink(missing_ok=True);response.unlink(missing_ok=True)
  p=subprocess.run([self.executable,'--safari-'+action,*map(str,args)],capture_output=True,text=True,timeout=45)
  if p.returncode and not(action in ('navigate','close') and p.returncode==2 and not p.stderr.strip()):raise RuntimeError('Safari permission or page access needs attention: '+p.stderr.strip()[:150])
  return p.stdout
 def open(self,url):
  if self.window:self.call('navigate',self.window,url)
  else:self.window=int(self.call('create',url).strip())
  previous='';stable=0
  for _ in range(30):
   time.sleep(1)
   current=urlsplit(self.url());wanted=urlsplit(url)
   if current.hostname!=wanted.hostname or current.path!=wanted.path:continue
   actual=parse_qs(current.query);expected=parse_qs(wanted.query)
   if any(actual.get(k)!=expected.get(k) for k in ('offset','keywords','tabName','_nkw','_pgn','keyword','itemStatuses','q') if k in expected):continue
   text=self.text()
   if wanted.path=='/sh/research':
    page=re.search(r'Page\s+(\d+)',text,re.I)
    if page and int(page[1])!=int(expected.get('offset',['0'])[0])//50+1:continue
   if re.search(r'verify you are human|performing security verification|sorry, not authorized|access denied',text,re.I):raise RuntimeError('Safari access challenge; no bypass attempted')
   stable=stable+1 if len(text)>120 and text==previous else 0
   if stable>=2:return text
   previous=text
  raise RuntimeError('Safari page did not finish loading')
 def text(self):return self.call('text',self.window)
 def html(self):return self.call('source',self.window)
 def url(self):return self.call('url',self.window).strip()
 def close(self):
  if self.window:
   try:self.call('close',self.window)
   except Exception:pass
   self.window=None

def research_empty(text):
 return bool(re.search(r"your search (?:didn[’']t|did not) return any results|no (?:results|sales|data)(?: were)? found",text,re.I)) and 'Date last sold' not in text

def research_rows(text,page):
 marker=re.search(r'Date last sold\s*\n',text,re.I)
 if not marker:raise RuntimeError('Sold Research table not readable; prior sales retained')
 tail=text[marker.end():];dates=list(re.finditer(r'(?m)^\s*([A-Z][a-z]{2} \d{1,2}, \d{4})\s*$',tail));rows=[];start=0
 for ending in dates:
  section=tail[start:ending.start()];start=ending.end();lines=[s.strip() for s in section.splitlines() if s.strip()]
  money=[(i,re.search(r'\$[\d,]+\.\d{2}',line)) for i,line in enumerate(lines)];money=[(i,m.group(0)) for i,m in money if m]
  if len(money)<3:continue
  title=re.sub(r'(?:,\s*)?preview full size image\b','', ' '.join(s for s in lines[:money[0][0]] if s not in ('Actions','Edit','Listing')),flags=re.I).strip(' ,')
  if not title:raise RuntimeError('Research title missing')
  quantity=next((s for s in lines[money[1][0]+1:money[2][0]] if re.fullmatch(r'[1-9][0-9]*',s)),None)
  if quantity is None:raise RuntimeError('Research quantity missing')
  rows.append({'title':title,'price':money[0][1],'shipping':money[1][1],'quantity':quantity,'total':money[2][1],'lastSold':ending[1],'page':page,'row':len(rows)+1})
 return rows

def source_urls(html,source,base):
 class Links(HTMLParser):
  def __init__(self):super().__init__();self.urls=set()
  def handle_starttag(self,t,attrs):
   a=dict(attrs)
   if t=='a' and a.get('href'):
    try:self.urls.add(canonical(source,urljoin(base,a['href']))[1])
    except ValueError:pass
 p=Links();p.feed(html);return p.urls

def run(service,only=None,limit=None):
 from bot import Page,crax_title
 from importlib.util import spec_from_file_location,module_from_spec
 import sys
 browser=Safari(service.RES.parent/'MacOS/CraxScanner');ledger=service.init();service.status(phase='Starting Safari',running=True,lastAttemptAt=service.now())
 try:
  for name in ('Mercari','Depop'):
   if only and only!=name:continue
   if service.STOP:break
   info=ledger['sources'].setdefault(name,{});info.update(last_attempt_at=service.now(),status='running');service.status(phase='Scanning '+name+' in Safari',sources=ledger['sources'])
   try:
    source=next(s for s in service.read(service.ROOT/'sources.json',{})['sources'] if s['name']==name)
    urls=set(source.get('seed_items',[]));urls.update(r['url'] for r in ledger['listings'].values() if r['source']==name and not only);coverage=True
    if not only:
     for query in ('crax','craxtoys'):
      target='https://www.mercari.com/search/?itemStatuses=2-3&keyword='+query if name=='Mercari' else 'https://www.depop.com/search/?q='+query
      try:
       body=browser.open(target);found=source_urls(browser.html(),name,browser.url());coverage=coverage and bool(found or re.search(r'no (?:results|items) found',body,re.I));urls.update(found)
      except RuntimeError:coverage=False
      service.paced()
    maximum=limit or service.settings().get('max_items_per_source',100);count=0
    for url in sorted(urls,key=lambda u:next((r.get('last_attempt_at') or '' for r in ledger['listings'].values() if r['url']==u),''))[:maximum]:
     if service.STOP:break
     id,canonical_url=canonical(name,url);ledger['listings'].setdefault(id,{'id':id,'source':name,'url':canonical_url,'status':'unknown','price':None})['last_attempt_at']=service.now()
     try:body=browser.open(url);html=browser.html()
     except RuntimeError:coverage=False;service.paced();continue
     p=Page();p.feed(html)
     headings=re.findall(r'<h1\b[^>]*>(.*?)</h1>',html,re.I|re.S)
     title=next((html_tools.unescape(re.sub('<[^>]+>','',v)) for v in reversed(headings) if re.search('crax',v,re.I)),p.meta.get('og:title',''))
     row=parse_ui(name,url,title,body)
     if crax_title(row['title']):service.observe(ledger,row);count+=1
     service.write(service.STATE/'listings.json',ledger);service.paced()
    info.update(status='ok' if coverage and len(urls)<=maximum else 'partial',last_success_at=service.now(),observed=count,error='' if coverage else 'Known-item watch only; search discovery incomplete')
   except Exception as e:info.update(status='needs_attention',error=str(e)[:220])
   service.write(service.STATE/'listings.json',ledger);service.status(sources=ledger['sources'])
  if (not only or only in ('eBayResearch','eBayRelease')) and not service.STOP:
   info=ledger['sources'].setdefault('eBay',{});info.update(last_attempt_at=service.now(),status='running');service.status(phase='Scanning eBay Research in Safari',sources=ledger['sources'])
   try:
    captures=[];failures=[];completed=0;today=dt.datetime.now(ZONE);day_range=1095 if service.read(service.STATE/'backfill.json',{}).get('month',service.read(service.ROOT/'baseline-sales.json',{}).get('updatedAt','')[:7])!=today.strftime('%Y-%m') else 90
    start=int(dt.datetime.combine(today.date()-dt.timedelta(days=day_range),dt.time(),ZONE).timestamp()*1000);end=int(today.timestamp()*1000)
    for query in service.read(service.ROOT/'research-queries.json',{})['queries']:
     try:
      rows=[];complete=False
      for page in range(1,31):
       if service.STOP:raise RuntimeError('Stopping')
       url='https://www.ebay.com/sh/research?marketplace=EBAY-US&keywords='+quote(query)+'&dayRange='+str(day_range)+'&startDate='+str(start)+'&endDate='+str(end)+'&offset='+str((page-1)*50)+'&limit=50&sorting=-datelastsold&tabName=SOLD&tz=America%2FNew_York'
       body=browser.open(url).replace('\t','\n')
       if research_empty(body):complete=True;break
       batch=research_rows(body,page);rows.extend(r for r in batch if not re.search(r'vintage|\bvtg\b|grocery|picnic|golf|piccolo|namkeen|cracker|corn.*potato|taxidermy',r['title'],re.I))
       if len(batch)<50:complete=True;break
       service.paced()
      if not complete:raise RuntimeError('Incomplete Research pagination; old sales retained')
      if rows:
       path=service.STATE/'captures'/('research-'+query+'-'+today.strftime('%Y%m%d-%H%M%S')+'.json');service.write(path,{'evidenceType':'eBay Product Research','currency':'USD','completePagination':True,'source':url,'observedAt':today.date().isoformat(),'rows':rows});captures.append(path)
      service.paced()
      completed+=1
     except Exception as e:failures.append(query+": "+str(e)[:160])
    workspace=service.STATE/'feed-workspace'
    added=upgraded=duplicates=0
    for path in captures:
     cmd=[str(service.RES/'node'),'scripts/import-research-capture.mjs',str(path)];result=subprocess.run(cmd+['--dry-run'],cwd=workspace,capture_output=True,text=True,timeout=90)
     if result.returncode:raise RuntimeError('Research validation failed; prior sales retained')
     summary=json.loads(result.stdout);added+=summary['added'];upgraded+=summary['upgraded'];duplicates+=summary.get('duplicatesSkipped',0)
     if summary['added'] or summary['upgraded']:
      if subprocess.run(cmd,cwd=workspace,capture_output=True,timeout=90).returncode:raise RuntimeError('Research import failed')
    if day_range==1095 and not failures:service.write(service.STATE/'backfill.json',{'month':today.strftime('%Y-%m')})
    info.update(status=('partial' if completed else 'needs_attention') if failures else 'ok',captures=len(captures),completedQueries=completed,added=added,upgraded=upgraded,duplicatesSkipped=duplicates,error='; '.join(failures)[:220])
    if completed:info['last_success_at']=service.now()
   except Exception as e:info.update(status='needs_attention',error=str(e)[:220])
   service.write(service.STATE/'listings.json',ledger);service.status(sources=ledger['sources'])
  if (not only or only in ('eBayOffers','eBayRelease')) and not service.STOP:
   info=ledger['sources'].setdefault('eBay offers',{});info.update(last_attempt_at=service.now(),status='running');service.status(phase='Scanning eBay active offers in Safari',sources=ledger['sources'])
   try:
    workspace=service.STATE/'feed-workspace';sys.path.insert(0,str(workspace/'scripts'));spec=spec_from_file_location('active_importer',workspace/'scripts/import-active.py');module=module_from_spec(spec);spec.loader.exec_module(module);paths=[]
    for query in ('crax','craxtoys'):
     url='https://www.ebay.com/sch/i.html?_nkw='+query+'&_ipg=240';complete=False
     for number in range(1,31):
      if service.STOP:raise RuntimeError('Stopping')
      browser.open(url);html=browser.html();p=module.Parser();p.feed(html)
      if not p.rows:raise RuntimeError('Active search rows not readable; prior offers retained')
      path=service.STATE/'captures'/('active-'+query+'-'+str(number)+'-'+dt.datetime.now().strftime('%Y%m%d-%H%M%S')+'.html');path.parent.mkdir(parents=True,exist_ok=True);path.write_text(html);path.chmod(0o600);paths.append(path)
      if p.next_page is not True:complete=True;break
      url='https://www.ebay.com/sch/i.html?_nkw='+query+'&_ipg=240&_pgn='+str(number+1);service.paced()
     if not complete:raise RuntimeError('Incomplete active pagination')
     service.paced()
    cmd=[sys.executable,'scripts/import-active.py',*[str(p) for p in paths]]
    if subprocess.run(cmd+['--dry-run'],cwd=workspace,capture_output=True,timeout=90).returncode:raise RuntimeError('Active offer validation failed; prior offers retained')
    result=subprocess.run(cmd,cwd=workspace,capture_output=True,text=True,timeout=90)
    if result.returncode:raise RuntimeError('Active offer import failed')
    info.update(status='ok',last_success_at=service.now(),error='',**json.loads(result.stdout))
   except Exception as e:info.update(status='needs_attention',error=str(e)[:220])
   service.write(service.STATE/'listings.json',ledger);service.status(sources=ledger['sources'])
  feed=service.make_feed(ledger)
  try:sync=service.upload(feed)
  except Exception:sync='Upload failed; local results retained'
  service.status(phase='Idle',running=False,lastCompletedAt=service.now(),sources=ledger['sources'],sync=sync,candidates=len(feed['candidates']))
 except Exception as e:service.status(phase='Needs attention',running=False,error=str(e)[:220])
 finally:browser.close()
