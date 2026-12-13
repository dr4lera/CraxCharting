"""Read Grailed's intentionally public search-only configuration and listing results.
No account/session credentials, admin keys, write operations, or browser challenges.
"""
import datetime as dt,hashlib,json,re
from bot import Blocked,Page,crax_title

class Configuration(Page):
 def __init__(self):super().__init__();self.next_data=False;self.data=[]
 def handle_starttag(self,tag,attrs):
  super().handle_starttag(tag,attrs)
  if tag=='script' and dict(attrs).get('id')=='__NEXT_DATA__':self.next_data=True
 def handle_data(self,data):
  super().handle_data(data)
  if self.next_data:self.data.append(data)
 def handle_endtag(self,tag):
  super().handle_endtag(tag)
  if tag=='script':self.next_data=False

def configuration(html):
 p=Configuration();p.feed(html)
 try:config=json.loads(''.join(p.data))['props']['initialProps']['globalData']['public_config']['algolia']
 except (ValueError,KeyError,TypeError):raise Blocked('Grailed public search configuration missing') from None
 if not re.fullmatch(r'[A-Za-z0-9]{6,20}',config.get('appId','')) or not isinstance(config.get('publicSearchKey'),str) or not config['publicSearchKey']:raise Blocked('Invalid Grailed public search configuration')
 indexes={r['name']:r['value'] for r in config.get('indexes',{}).get('listings',[]) if isinstance(r,dict) and 'name' in r and 'value' in r}
 if not all(re.fullmatch(r'[A-Za-z0-9_]+',indexes.get(k,'')) for k in ('default','sold default')):raise Blocked('Grailed public listing indexes missing')
 return config['appId'],config['publicSearchKey'],[indexes['default'],indexes['sold default']]

def record(hit):
 title=hit.get('title','');id=str(hit.get('id',''))
 if not isinstance(title,str) or not crax_title(title) or not re.fullmatch(r'[0-9]+',id) or hit.get('deleted') is True:return None
 sold=hit.get('sold');status='sold' if sold is True else 'active' if sold is False else 'unknown'
 # A sold item's current asking price is never substituted for its sold_price.
 price=hit.get('sold_price') if sold is True else hit.get('price') if sold is False else None
 if isinstance(price,bool) or not isinstance(price,(int,float)) or not 0<price<=1000000:price=None
 if sold is True and hit.get('sold_price_includes_shipping') is True:
  shipping=hit.get('sold_shipping_price')
  price=round(price-shipping,2) if price is not None and isinstance(shipping,(int,float)) and not isinstance(shipping,bool) and 0<=shipping<price else None
 actual=None
 if sold is True and isinstance(hit.get('sold_at'),str):
  try:
   parsed=dt.datetime.fromisoformat(hit['sold_at'].replace('Z','+00:00'))
   if parsed.tzinfo and dt.datetime(2000,1,1,tzinfo=dt.timezone.utc)<=parsed<=dt.datetime.now(dt.timezone.utc):actual=parsed.astimezone(dt.timezone.utc).isoformat()
  except ValueError:pass
 evidence={k:hit.get(k) for k in ('id','title','sold','sold_price','sold_shipping_price','sold_price_includes_shipping','sold_at','price','deleted')}
 return {'source':'Grailed','url':'https://www.grailed.com/listings/'+id,'title':title[:500],'status':status,'price':price,'currency':'USD','actual_sold_at':actual,'raw_hash':hashlib.sha256(json.dumps(evidence,sort_keys=True).encode()).hexdigest()}

def collect(collector,source):
 page=source['search_urls'][0];collector.permitted(source,page);html=collector.fetch(source,page)
 app,key,indexes=configuration(html);host=app.lower()+'.algolia.net'
 # Restrict this request to the public search host so redirects cannot forward its key elsewhere.
 api={'hosts':[host],'use_proxy':source.get('use_proxy',False)};url='https://'+host+'/1/indexes/*/queries'
 queries=source.get('queries',['crax']);requests=[{'indexName':index,'query':query,'queryType':'prefixNone','typoTolerance':False,'removeWordsIfNoResults':'none','hitsPerPage':100,'page':0} for index in indexes for query in queries]
 if len(requests)>12:raise Blocked('Too many public search queries configured')
 records={};pending=requests
 while pending:
  payload=json.dumps({'requests':pending}).encode();data=json.loads(collector.fetch(api,url,data=payload,headers={'Content-Type':'application/json','X-Algolia-Application-Id':app,'X-Algolia-API-Key':key}))
  results=data.get('results')
  if not isinstance(results,list) or len(results)!=len(pending):raise Blocked('Incomplete Grailed public search response')
  following=[]
  for request,result in zip(pending,results):
   if not isinstance(result,dict) or not isinstance(result.get('hits'),list) or not isinstance(result.get('nbPages'),int):raise Blocked('Invalid Grailed public search response')
   if result.get('error') or result['nbPages']>10:raise Blocked('Grailed search incomplete; result coverage limit or source error')
   for hit in result['hits']:
    if not isinstance(hit,dict):continue
    row=record(hit)
    if row and (row['url'] not in records or row['status']=='sold'):records[row['url']]=row
   if request['page']+1<result['nbPages']:following.append({**request,'page':request['page']+1})
  pending=following
 return list(records.values())
