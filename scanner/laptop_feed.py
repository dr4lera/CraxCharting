"""Read the public-listing export uploaded by the owner's local scanner."""
import datetime as dt,json,re
from urllib.parse import urlsplit

def candidates(folder):
 try:
  path=folder/'laptop-feed.json'
  if path.stat().st_size>8_000_000:return []
  rows=json.loads(path.read_text()).get('candidates',[])
 except (OSError,ValueError,TypeError):return []
 valid=[];seen=set()
 for r in rows[:5000]:
  if not isinstance(r,dict) or r.get('source') not in ('Mercari','Depop','eBay') or r.get('status')!='sold':continue
  u=urlsplit(r.get('url',''));host={'Mercari':'mercari.com','Depop':'depop.com','eBay':'ebay.com'}[r['source']]
  pattern={'Mercari':r'/us/item/m[0-9]+/?','Depop':r'/products/[^/]+/?','eBay':r'/itm/[0-9]{9,15}/?'}[r['source']]
  if u.scheme!='https' or u.hostname not in (host,'www.'+host) or u.username or u.password or u.port not in (None,443) or not re.fullmatch(pattern,u.path):continue
  if not isinstance(r.get('title'),str) or not r['title'] or len(r['title'])>500:continue
  price=r.get('price')
  if price is not None and (isinstance(price,bool) or not isinstance(price,(int,float)) or not 0<price<=1000000):continue
  if r.get('currency') not in ('USD',None):continue
  row={k:r.get(k) for k in ('id','source','url','title','status','price','currency','first_found_at','last_seen_at','first_sold_seen_at','actual_sold_at')}
  try:
   for key in ('first_found_at','first_sold_seen_at','actual_sold_at'):
    value=row[key];row[key.replace('_at','_date')]=dt.datetime.fromisoformat(value).astimezone(__import__('zoneinfo').ZoneInfo('America/New_York')).date().isoformat() if value else None
  except (ValueError,TypeError):continue
  if not row['first_sold_seen_at'] or row['url'] in seen:continue
  seen.add(row['url']);valid.append(row)
 return valid
