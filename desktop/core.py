"""Deterministic listing identity, UI parsing and scheduling. No AI clients."""
import datetime as dt,hashlib,json,re
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo
ZONE=ZoneInfo('America/New_York')
def now():return dt.datetime.now(dt.timezone.utc).isoformat()
def title_key(value):return re.sub('[^a-z0-9]','',value.lower())
def canonical(source,url):
 u=urlsplit(url);hosts={'Mercari':('mercari.com','www.mercari.com'),'Depop':('depop.com','www.depop.com'),'eBay':('ebay.com','www.ebay.com')}
 if u.scheme!='https' or u.hostname not in hosts.get(source,()) or u.port not in (None,443) or u.username or u.password:raise ValueError('Invalid marketplace URL')
 patterns={'Mercari':r'/us/item/(m[0-9]+)/?','Depop':r'/products/([^/]+)/?','eBay':r'/itm/(?:[^/]+/)?([0-9]{9,15})/?'}
 m=re.fullmatch(patterns[source],u.path)
 if not m:raise ValueError('Not an item URL')
 paths={'Mercari':'/us/item/','Depop':'/products/','eBay':'/itm/'};host={'Mercari':'www.mercari.com','Depop':'www.depop.com','eBay':'www.ebay.com'}
 return source.lower()+':'+m[1],'https://'+host[source]+paths[source]+m[1]+('/' if source!='eBay' else '')
def parse_ui(source,url,title,body):
 id,url=canonical(source,url);lines=[s.strip() for s in body.splitlines() if s.strip()]
 if source=='Depop':
  end=next((i for i,s in enumerate(lines) if s.lower() in ('recent reviews','you might also like')),len(lines));own='\n'.join(lines[:end])
  names=[s for s in lines[:end] if re.search(r'\bcrax(?:toys)?\b|symbioticrax|supercrax|fantasticrax|sit\s*(?:n|and|&)\s*smile',s,re.I)]
  if names:title=names[0]
 else:
  start=body.rfind(title)
  if start<0:
   matching=[i for i,line in enumerate(lines) if title_key(line)==title_key(title)]
   own='\n'.join(lines[matching[-1]:]) if matching else ''
  else:own=body[start:]
  end=re.search(r'\n(?:Details|Description|Similar items)\n',own,re.I)
  if end:own=own[:end.start()]
 sold=bool(re.search(r'(?im)^\s*(?:Item sold|This item is sold|Sold)\s*$',own));active=bool(re.search(r'(?im)^\s*(?:Buy now|Add to bag|Add to cart)\s*$',own))
 status='sold' if sold and not active else 'active' if active and not sold else 'unknown'
 prices=re.findall(r'(?<![\w+])\$([\d,]+\.\d{2})',own);price=float(prices[0].replace(',','')) if prices and status!='unknown' else None
 return {'id':id,'source':source,'url':url,'title':title[:500],'status':status,'price':price,'currency':'USD' if price is not None else None,'actual_sold_at':None,'raw_hash':hashlib.sha256(own.encode()).hexdigest()}
def observe(state,row,when=None):
 when=when or now();old=state['listings'].get(row['id'],{});result={**old,**row,'first_found_at':old.get('first_found_at',when),'last_attempt_at':when}
 if row['status']=='unknown':
  for field in ('status','price','currency','last_seen_at','raw_hash'):
   if field in old:result[field]=old[field]
 else:result['last_seen_at']=when
 if row['status']=='sold':result['first_sold_seen_at']=old.get('first_sold_seen_at') or when
 state['listings'][row['id']]=result;return result

def due_slot(when,times,last_slot=None):
 local=when.astimezone(ZONE);slots=[]
 for day in (local.date()-dt.timedelta(days=1),local.date()):
  for value in times:
   h,m=map(int,value.split(':'));slot=dt.datetime.combine(day,dt.time(h,m),ZONE)
   if slot<=local:slots.append(slot)
 latest=max(slots).isoformat()
 return latest if latest!=last_slot else None

def validate_times(times):
 if not times or len(times)>24 or any(not re.fullmatch(r'(?:[01][0-9]|2[0-3]):[0-5][0-9]',t) for t in times):raise ValueError('Use HH:MM times, separated by commas')
 return sorted(set(times))

def candidate(row):
 if row.get('status')!='sold':return None
 return {k:row.get(k) for k in ('id','source','url','title','status','price','currency','first_found_at','last_seen_at','first_sold_seen_at','actual_sold_at')}
