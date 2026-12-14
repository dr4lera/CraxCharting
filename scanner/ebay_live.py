"""Production Browse offers. Active asking prices never become sold records."""
import datetime as dt,json,logging,math,os,re,time,uuid
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.parse import urlencode
from ebay_oauth import access_token
from catalog_match import match
QUERIES=('crax','craxtoys','supercrax','fantasticrax','spideycrax','symbioticrax','spookycrax')
def amount(value):
 if not isinstance(value,dict) or value.get('currency')!='USD':return None
 try:n=float(value['value']);return n if math.isfinite(n) and n>=0 else None
 except (KeyError,ValueError,TypeError):return None

def normalize(row,known,overrides):
 title=row.get('title','');toy=match(title)
 if toy is None or re.search(r'\bvintage\b|\bvtg\b|\b196\d\b',title,re.I):return None
 legacy=str(row.get('legacyItemId',''))
 if not re.fullmatch(r'\d{9,15}',legacy):return None
 price=amount(row.get('price'))
 if price is None or price<=0:return None
 ident='ebay:'+legacy;override=overrides.get(ident,{})
 toy=override.get('toyId',toy)
 if toy not in known:toy='crax-unidentified'
 review=toy in ('crax-unidentified','crax-mixed-bundle') or bool(re.search(r'chance|presale|pre.?order|bundle|lot of',title,re.I))
 review=override.get('needsReview',review)
 options=row.get('shippingOptions',[]);shipping=next((v for o in options if (v:=amount(o.get('shippingCost'))) is not None),None)
 image=row.get('image',{}).get('imageUrl','')
 return {'id':ident,'toyId':toy,'title':title[:500],'price':price,'shipping':shipping,'currency':'USD','url':'https://www.ebay.com/itm/'+legacy,'image':image if image.startswith('https://i.ebayimg.com/') else '', 'buyNow':'FIXED_PRICE' in row.get('buyingOptions',[]),'autographed':bool(re.search(r'signed|autograph|\+ auto',title,re.I)),'matchStatus':'needs_review' if review else 'matched_by_title','conditionLabel':row.get('condition','Unknown')}

def collect(root,state,fetch=None):
 root=Path(root);state=Path(state)
 known={r['id'] for r in json.loads((root/'catalog.json').read_text())['items']}
 overrides=json.loads((root/'listing-overrides.json').read_text())
 def request(params):
  req=Request('https://api.ebay.com/buy/browse/v1/item_summary/search?'+urlencode(params),headers={'Authorization':'Bearer '+access_token(root),'X-EBAY-C-MARKETPLACE-ID':'EBAY_US','Accept':'application/json'})
  with urlopen(req,timeout=25) as response:return json.load(response)
 fetch=fetch or request;rows={};pages=0
 for query in QUERIES:
  offset=0
  while True:
   data=fetch({'q':query,'limit':200,'offset':offset,'filter':'buyingOptions:{FIXED_PRICE},priceCurrency:USD'})
   if not isinstance(data.get('total'),int):raise ValueError('Incomplete Browse result')
   if data['total']>10000:raise ValueError('Search exceeds pagination cap')
   items=data.get('itemSummaries',[])
   if not isinstance(items,list) or not items and offset<data['total']:raise ValueError('Missing result page')
   for row in items:
    normalized=normalize(row,known,overrides)
    if normalized:rows[normalized['id']]=normalized
   pages+=1;offset+=len(items)
   if offset>=data['total']:break
   if not data.get('next') or not items:raise ValueError('Incomplete pagination')
 result={'updatedAt':dt.datetime.now(dt.timezone.utc).isoformat(),'source':'https://www.ebay.com/sch/i.html?_nkw=crax','provider':'eBay Browse API','completePagination':True,'queries':list(QUERIES),'capturePages':pages,'listings':list(rows.values())}
 temp=state/('ebay-api-offers.'+uuid.uuid4().hex+'.tmp');temp.write_text(json.dumps(result));temp.chmod(0o600);temp.replace(state/'ebay-api-offers.json')
 return result

def loop(root,state,stop):
 while not stop.is_set():
  try:
   result=collect(root,state);logging.info('eBay Browse refreshed %s active offers',len(result['listings']))
  except Exception:logging.warning('eBay Browse refresh failed; retaining last successful offers')
  stop.wait(600)

def overlay(state,feed):
 try:
  api=json.loads((Path(state)/'ebay-api-offers.json').read_text())
  if api.get('completePagination') and api['updatedAt']>feed.get('offers',{}).get('updatedAt',''):feed['offers']=api
 except (OSError,ValueError,KeyError,TypeError):pass
 return feed
