"""CRAX public-page monitor. Standard library only; never bypasses access blocks.
Discovered sales remain candidates for review, never automatic verified prices.
"""
import argparse, datetime as dt, hashlib, json, logging, os, re, signal, sqlite3, threading, time
from html.parser import HTMLParser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urljoin, urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler, ProxyHandler
from urllib.robotparser import RobotFileParser

ROOT=Path(__file__).resolve().parent
AGENT='CraxCharting/1.0 (public collectible listing monitor)'
STOP=threading.Event()
MAX_BYTES=4_000_000

def proxy_url():
 value=os.environ.get('CRAX_PROXY_URL','')
 if not value and (ROOT/'.proxy.json').is_file():value=json.loads((ROOT/'.proxy.json').read_text()).get('url','')
 if value:
  u=urlsplit(value)
  if u.scheme not in ('http','https') or not u.hostname or not u.port:raise ValueError('Invalid private proxy configuration')
 return value

def safe_error(error):
 message=str(error)
 value=proxy_url()
 if value:
  u=urlsplit(value)
  for secret in (value,u.password,u.username):
   if secret:message=message.replace(secret,'[redacted]')
 return message[:500]

def utc():return dt.datetime.now(dt.timezone.utc).isoformat()
def day():return dt.datetime.now(dt.timezone.utc).astimezone(__import__('zoneinfo').ZoneInfo('America/New_York')).date().isoformat()
def connection(path):
 db=sqlite3.connect(path,timeout=30);db.row_factory=sqlite3.Row
 db.executescript('''PRAGMA journal_mode=WAL;
 CREATE TABLE IF NOT EXISTS observations(id TEXT PRIMARY KEY,source TEXT NOT NULL,url TEXT NOT NULL,title TEXT NOT NULL,status TEXT NOT NULL,price REAL,currency TEXT,first_found_at TEXT NOT NULL,last_seen_at TEXT NOT NULL,first_sold_seen_at TEXT,actual_sold_at TEXT,toy_id TEXT,raw_hash TEXT NOT NULL);
 CREATE TABLE IF NOT EXISTS changes(id INTEGER PRIMARY KEY,listing_id TEXT NOT NULL,observed_at TEXT NOT NULL,status TEXT,price REAL,raw_hash TEXT);
 CREATE TABLE IF NOT EXISTS scans(source TEXT PRIMARY KEY,status TEXT NOT NULL,checked_at TEXT NOT NULL,last_success_at TEXT,next_scan_at TEXT,error TEXT,discovered INTEGER NOT NULL DEFAULT 0);
 ''');return db

class Page(HTMLParser):
 def __init__(self):super().__init__();self.links=[];self.anchors=[];self.anchor=None;self.anchor_text=[];self.text=[];self.meta={};self.jsonld=[];self.script=False;self.capture=False;self.chunks=[];self.skip=0
 def handle_starttag(self,tag,attrs):
  a=dict(attrs)
  if tag=='a' and a.get('href'):self.links.append(a['href']);self.anchor=a['href'];self.anchor_text=[]
  if tag=='meta':self.meta[a.get('property',a.get('name',''))]=a.get('content','')
  if tag in ('style','script'):self.skip+=1
  if tag=='script':self.script=True;self.capture=a.get('type','').split(';')[0]=='application/ld+json';self.chunks=[]
 def handle_data(self,data):
  if self.anchor and not self.skip:self.anchor_text.append(data)
  if self.script and self.capture:self.chunks.append(data)
  if not self.skip:self.text.append(data)
 def handle_endtag(self,tag):
  if tag=='a' and self.anchor:self.anchors.append((self.anchor,' '.join(self.anchor_text)));self.anchor=None;self.anchor_text=[]
  if tag=='script':
   if self.capture:
    try:self.jsonld.append(json.loads(''.join(self.chunks)))
    except (ValueError,TypeError):pass
   self.script=False;self.capture=False
  if tag in ('style','script'):self.skip=max(0,self.skip-1)

def nodes(value):
 if isinstance(value,dict):
  yield value
  for v in value.values():yield from nodes(v)
 elif isinstance(value,list):
  for v in value:yield from nodes(v)

def item_url(source,url):
 u=urlsplit(url)
 if u.scheme!='https' or u.hostname not in source['hosts'] or u.port not in (None,443) or u.username or u.password:return None
 path=u.path
 if re.fullmatch(source['item_pattern'],path):return 'https://'+u.hostname+path
 return None

def crax_title(title):
 return bool(re.search(r'\b(?:crax(?:toys)?|symbioti(?:crax)?|supercrax|fantasticrax)\b|\bsit\s*(?:n|and|&)\s*smile\b',title,re.I)) and not re.search(r'vintage|antique|cracker|picnic|candle|shirt|hoodie|shorts|pants|gucci|pendant|diamond|taxidermy|snack|biscuit',title,re.I)

def parse_listing(source,url,html):
 p=Page();p.feed(html);all_nodes=[n for value in p.jsonld for n in nodes(value)]
 product=next((n for n in all_nodes if n.get('@type')=='Product' or isinstance(n.get('@type'),list) and 'Product' in n['@type']),{})
 title=product.get('name') or p.meta.get('og:title','');title=str(title).strip()
 if not crax_title(title):return None
 if re.search(r'vintage|antique|cracker|picnic|candle|shirt|gucci|pendant|diamond|taxidermy|snack|biscuit',title,re.I):return None
 visible=' '.join(p.text);offers=product.get('offers',{});offers=offers[0] if isinstance(offers,list) and offers else offers
 if not isinstance(offers,dict):offers={}
 # Explicit transaction-status UI only. "Sold out" in a seller title is not evidence.
 sold=bool(re.search(r'>\s*(?:Item sold|This item is sold|SOLD)\s*<',html,re.I))
 active=bool(re.search(r'>\s*(?:Add to cart|Buy now)\s*<',html,re.I))
 status='sold' if sold and not active else 'active' if active else 'unknown'
 raw_price=offers.get('price',p.meta.get('product:price:amount',p.meta.get('og:price:amount')))
 try:price=float(str(raw_price).replace(',',''));price=price if 0<price<=1000000 else None
 except (ValueError,TypeError):price=None
 currency=offers.get('priceCurrency',p.meta.get('product:price:currency',p.meta.get('og:price:currency')))
 # No creation/modification timestamp is promoted to a sale date.
 return {'source':source['name'],'url':url,'title':title[:500],'status':status,'price':price,'currency':currency if currency in ('USD','GBP','EUR') else None,'actual_sold_at':None,'raw_hash':hashlib.sha256(html.encode()).hexdigest()}

class Blocked(Exception):pass
class SafeRedirect(HTTPRedirectHandler):
 def __init__(self,hosts):self.hosts=hosts
 def redirect_request(self,req,fp,code,msg,headers,newurl):
  u=urlsplit(newurl)
  if u.scheme!='https' or u.hostname not in self.hosts or u.port not in (None,443) or u.username or u.password:raise Blocked('Redirect outside source allowlist')
  return super().redirect_request(req,fp,code,msg,headers,newurl)

class Collector:
 def __init__(self,config,state):
  self.config=config;self.state=Path(state);self.state.mkdir(parents=True,exist_ok=True);self.db_path=self.state/'scanner.sqlite3';connection(self.db_path).close();self.robots={};self.previous_request={}
 def fetch(self,source,url,data=None,headers=None):
  u=urlsplit(url)
  if u.scheme!='https' or u.hostname not in source['hosts'] or u.username or u.password or u.port not in (None,443):raise Blocked('URL outside source allowlist')
  gap=max(10,float(self.config.get('request_delay_seconds',15)));wait=gap-(time.monotonic()-self.previous_request.get(u.hostname,0))
  if wait>0 and STOP.wait(wait):raise Blocked('Stopping')
  self.previous_request[u.hostname]=time.monotonic()
  try:
   proxy=proxy_url() if source.get('use_proxy',True) else '';handlers=[SafeRedirect(source['hosts'])]+([ProxyHandler({'http':proxy,'https':proxy})] if proxy else [])
   with build_opener(*handlers).open(Request(url,data=data,headers={'User-Agent':AGENT,'Accept':'text/html,application/json;q=0.8,text/plain;q=0.5',**(headers or {})}),timeout=25) as response:
    final=urlsplit(response.url)
    if final.hostname not in source['hosts'] or final.scheme!='https':raise Blocked('Redirect outside source allowlist')
    raw=response.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES:raise Blocked('Response exceeds size limit')
    text=raw.decode('utf-8',errors='replace')
    if any(x in text.lower() for x in ['cf-chl-','verify you are human','access denied','captcha-container']):raise Blocked('Access challenge; no bypass attempted')
    return text
  except HTTPError as e:
   if e.code in (401,403,429):raise Blocked('HTTP '+str(e.code)+'; no bypass attempted') from None
   raise
 def permitted(self,source,url):
  host=urlsplit(url).hostname;cached=self.robots.get(host)
  if not cached or time.monotonic()-cached[0]>86400:
   parser=RobotFileParser();parser.parse(self.fetch(source,'https://'+host+'/robots.txt').splitlines());self.robots[host]=(time.monotonic(),parser)
  if not self.robots[host][1].can_fetch(AGENT,url):raise Blocked('robots.txt disallows this path')
 def observe(self,record):
  now=utc();id=hashlib.sha256(record['url'].encode()).hexdigest();db=connection(self.db_path)
  with db:
   old=db.execute('select * from observations where id=?',(id,)).fetchone();first=old['first_found_at'] if old else now;sold_seen=old['first_sold_seen_at'] if old else None
   if record['status']=='sold' and not sold_seen:sold_seen=now
   db.execute('insert into observations values(?,?,?,?,?,?,?,?,?,?,?,?,?) on conflict(id) do update set title=excluded.title,status=excluded.status,price=excluded.price,currency=excluded.currency,last_seen_at=excluded.last_seen_at,first_sold_seen_at=excluded.first_sold_seen_at,raw_hash=excluded.raw_hash,actual_sold_at=COALESCE(excluded.actual_sold_at,observations.actual_sold_at)',(id,record['source'],record['url'],record['title'],record['status'],record['price'],record['currency'],first,now,sold_seen,record.get('actual_sold_at'),None,record['raw_hash']))
   if not old or (old['status'],old['price'])!=(record['status'],record['price']):db.execute('insert into changes(listing_id,observed_at,status,price,raw_hash) values(?,?,?,?,?)',(id,now,record['status'],record['price'],record['raw_hash']))
  db.close()
 def scan(self,source):
  db=connection(self.db_path);prior=db.execute('select * from scans where source=?',(source['name'],)).fetchone();db.close();count=0;status='ok';error='';success=prior['last_success_at'] if prior else None
  try:
   if not source.get('enabled',False):status='disabled';error=source.get('reason','Source not enabled')
   else:
    if source.get('adapter')=='grailed_public_search':
     from grailed import collect
     records=collect(self,source)
     for record in records:self.observe(record);count+=1
     if not records:status='no_matches'
    else:
     db=connection(self.db_path);watched={r['url']:r['last_seen_at'] for r in db.execute('select url,last_seen_at from observations where source=?',(source['name'],))};db.close()
     urls={v for url in [*source.get('seed_items',[]),*watched] if (v:=item_url(source,url))};result_ui=False
     for search in source.get('search_urls',[]):
      self.permitted(source,search);p=Page();p.feed(self.fetch(source,search))
      result_ui=result_ui or any(item_url(source,urljoin(search,href)) for href,_ in p.anchors) or bool(re.search(r'no (?:listings|results|items) (?:found|match)',' '.join(p.text),re.I))
      urls.update(v for href,title in p.anchors if crax_title(title) and (v:=item_url(source,urljoin(search,href))))
     if not urls:
      if not result_ui:raise Blocked('No item links found; page may require JavaScript. No empty-success reported.')
      status='no_matches'
     # Keep checking previously found items after they disappear from active search.
     # Oldest observations rotate first; a page limit cannot permanently starve later URLs.
     for url in sorted(urls,key=lambda v:(watched.get(v,''),v))[:int(self.config.get('max_items_per_scan',80))]:
      if STOP.is_set():break
      self.permitted(source,url);record=parse_listing(source,url,self.fetch(source,url))
      if record:self.observe(record);count+=1;logging.info('%s observed %s %s',source['name'],record['status'],record['title'])
    success=utc()
  except Blocked as e:status='blocked';error=str(e)
  except Exception as e:status='error';error=type(e).__name__+': '+safe_error(e)
  next_at=(dt.datetime.now(dt.timezone.utc)+dt.timedelta(seconds=max(3600,int(self.config.get('interval_seconds',21600))))).isoformat();db=connection(self.db_path)
  with db:db.execute('insert into scans values(?,?,?,?,?,?,?) on conflict(source) do update set status=excluded.status,checked_at=excluded.checked_at,last_success_at=excluded.last_success_at,next_scan_at=excluded.next_scan_at,error=excluded.error,discovered=excluded.discovered',(source['name'],status,utc(),success,next_at,error,count))
  db.close();self.export();logging.info('%s scan=%s observed=%s %s',source['name'],status,count,error)
 def export(self):
  db=connection(self.db_path);scans=[dict(r) for r in db.execute('select * from scans order by source')];candidates=[dict(r) for r in db.execute("select id,source,url,title,status,price,currency,first_found_at,last_seen_at,first_sold_seen_at,actual_sold_at from observations where status='sold' order by first_sold_seen_at desc")];observed=db.execute('select count(*) from observations').fetchone()[0];db.close()
  for row in candidates:
   for key in ('first_found_at','first_sold_seen_at','actual_sold_at'):
    row[key.replace('_at','_date')]=dt.datetime.fromisoformat(row[key]).astimezone(__import__('zoneinfo').ZoneInfo('America/New_York')).date().isoformat() if row[key] else None
  for name,value in [('status.json',{'updatedAt':utc(),'sources':scans,'observedListings':observed,'saleCandidates':len(candidates),'version':'1.2.0','publishing':'Review required; candidates do not change market prices'}),('candidates.json',{'updatedAt':utc(),'candidates':candidates})]:
   tmp=self.state/(name+'.tmp');tmp.write_text(json.dumps(value,indent=2));tmp.replace(self.state/name)
 def loop(self):
  while not STOP.is_set():
   for source in self.config['sources']:
    if STOP.is_set():break
    db=connection(self.db_path);prior=db.execute('select next_scan_at,status from scans where source=?',(source['name'],)).fetchone();db.close()
    if prior and not (prior['status']=='disabled' and source.get('enabled')) and prior['next_scan_at'] and dt.datetime.fromisoformat(prior['next_scan_at'])>dt.datetime.now(dt.timezone.utc):continue
    self.scan(source)
   STOP.wait(60)

def serve(collector,port):
 class Handler(BaseHTTPRequestHandler):
  def cors(self):
   origin=self.headers.get('Origin','')
   if origin in ('https://craxcharting.com','https://www.craxcharting.com','https://dr4lera.github.io'):
    self.send_header('Access-Control-Allow-Origin',origin)
    self.send_header('Vary','Origin')
  def respond(self,code,value):
   data=json.dumps(value).encode();self.send_response(code);self.send_header('Content-Type','application/json');self.send_header('Cache-Control','no-store');self.cors();self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
  def do_OPTIONS(self):
   if urlsplit(self.path).path!='/ebay/review':self.send_error(404);return
   self.send_response(204);self.cors();self.send_header('Access-Control-Allow-Methods','POST, OPTIONS');self.send_header('Access-Control-Allow-Headers','Authorization, Content-Type');self.end_headers()
  def do_POST(self):
   from ebay_webhook import ROUTE,receive
   from ebay_platform import ROUTE as PLATFORM,receive as receive_platform
   from ebay_review import ROUTE as REVIEW,review
   route=urlsplit(self.path).path
   if route==REVIEW:
    try:
     size=int(self.headers.get('Content-Length','0'))
     if not 0<size<=8192:raise ValueError('Invalid body')
     self.respond(200,review(ROOT,collector.state,self.rfile.read(size),self.headers.get('Authorization','')))
    except PermissionError:self.respond(403,{'error':'Reviewer access required'})
    except (ValueError,TypeError):self.respond(400,{'error':'Invalid review'})
    except Exception:self.respond(503,{'error':'Review storage unavailable'})
    return
   if route not in (ROUTE,PLATFORM):self.send_error(404);return
   try:
    size=int(self.headers.get('Content-Length','0'))
    if not 0<size<=65536:self.respond(413,{'error':'Invalid body size'});return
    self.connection.settimeout(10);body=self.rfile.read(size)
    if len(body)!=size:raise ValueError('Incomplete body')
    if route==PLATFORM:receive_platform(ROOT,collector.state,body)
    else:receive(collector.state,body,self.headers.get('X-EBAY-SIGNATURE',''))
   except (ValueError,TypeError,KeyError):self.respond(400,{'error':'Invalid notification'});return
   except Exception:self.respond(503,{'error':'Notification storage unavailable'});return
   self.respond(202,{'accepted':True})
  def do_GET(self):
   from ebay_webhook import ROUTE,challenge
   from ebay_platform import ROUTE as PLATFORM
   from locker_preview import LOCKER_PATH,PHOTO_PATH,SHEET_PATH,legacy_redirect,preview,public_locker,published_photo
   sheet=SHEET_PATH.fullmatch(urlsplit(self.path).path)
   if sheet:
    try:
     from locker_sheet import render_sheet
     snapshot=public_locker(sheet.group(1).lower())
     if not snapshot or not isinstance(snapshot.get('profile'),dict):self.send_error(404);return
     catalog=json.loads((ROOT/'catalog.json').read_text())
     data=render_sheet(snapshot,catalog,ROOT)
    except Exception:self.send_error(503);return
    if not data:self.send_error(404);return
    self.send_response(200);self.send_header('Content-Type','image/jpeg');self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('Content-Length',str(len(data)));self.end_headers()
    try:self.wfile.write(data)
    except (BrokenPipeError,ConnectionResetError):pass  # The client closed the image request.
    return
   photo=PHOTO_PATH.fullmatch(urlsplit(self.path).path)
   if photo:
    try:result=published_photo(public_locker(photo.group(1).lower()),int(photo.group(2)))
    except Exception:result=None
    if not result:self.send_error(404);return
    kind,data=result;self.send_response(200);self.send_header('Content-Type',kind);self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data);return
   match=LOCKER_PATH.fullmatch(urlsplit(self.path).path)
   if match:
    target=legacy_redirect(urlsplit(self.path).path,urlsplit(self.path).query)
    if target:
     self.send_response(302);self.send_header('Location',target);self.send_header('Cache-Control','no-store');self.send_header('Content-Length','0');self.end_headers();return
    try:code,data=preview(match.group(1).lower(),ROOT)
    except Exception:code,data=503,b'Shared locker preview unavailable'
    self.send_response(code);self.send_header('Content-Type','text/html; charset=utf-8');self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data);return
   if urlsplit(self.path).path==PLATFORM:
    self.respond(200,{'service':'eBay Platform Notifications','status':'online'});return
   if urlsplit(self.path).path==ROUTE:
    try:self.respond(200,challenge(ROOT,self.path))
    except ValueError:self.respond(400,{'error':'Invalid challenge'})
    except Exception:self.respond(503,{'error':'Endpoint not configured'})
    return
   name={'/':'status.json','/health':'status.json','/status.json':'status.json','/candidates.json':'candidates.json','/laptop-feed.json':'laptop-feed.json'}.get(urlsplit(self.path).path)
   if not name:self.send_error(404);return
   if name=='candidates.json':
    from laptop_feed import candidates
    feed=json.loads((collector.state/name).read_text());rows={r['url']:r for r in feed['candidates']};rows.update({r['url']:r for r in candidates(collector.state)});feed['candidates']=list(rows.values());data=json.dumps(feed).encode()
   elif name=='laptop-feed.json':
    path=collector.state/name
    data=path.read_bytes() if path.is_file() and path.stat().st_size<=8_000_000 else b'{"version":1,"ebay":{"sales":[]},"marketplace":{"sales":[]}}'
    from ebay_live import overlay
    from ebay_review import overlay as review_overlay
    data=json.dumps(review_overlay(collector.state,overlay(collector.state,json.loads(data)))).encode()
   else:data=(collector.state/name).read_bytes()
   self.send_response(200);self.send_header('Content-Type','application/json');self.send_header('Cache-Control','no-store');self.cors();self.send_header('X-Content-Type-Options','nosniff');self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
  def log_message(self,*args):pass
 from ebay_live import loop as ebay_live_loop
 threading.Thread(target=ebay_live_loop,args=(ROOT,collector.state,STOP),daemon=True).start()
 from ebay_webhook import processing_loop
 threading.Thread(target=processing_loop,args=(ROOT,collector.state,STOP),daemon=True).start()
 server=ThreadingHTTPServer(('0.0.0.0',port),Handler)
 def shutdown_when_stopped():STOP.wait();server.shutdown()
 threading.Thread(target=shutdown_when_stopped,daemon=True).start();server.serve_forever();server.server_close()

def main():
 logging.basicConfig(level=logging.INFO,format='%(asctime)s %(levelname)s %(message)s');parser=argparse.ArgumentParser();parser.add_argument('--once',action='store_true');args=parser.parse_args();config=json.loads((ROOT/'sources.json').read_text());collector=Collector(config,os.environ.get('CRAX_STATE_DIR',str(ROOT/'state')));collector.export()
 for sig in (signal.SIGINT,signal.SIGTERM):signal.signal(sig,lambda *_:STOP.set())
 if args.once:
  for source in config['sources']:collector.scan(source)
  return
 threading.Thread(target=collector.loop,daemon=True).start();port=int(os.environ.get('PORT',os.environ.get('SERVER_PORT','25448')));logging.info('CRAX scanner ready on port %s; interval %ss; persistent SQLite history',port,config['interval_seconds']);serve(collector,port)
if __name__=='__main__':main()
