"""Import UI-saved active eBay search HTML; asking prices never enter sales.json."""
from html.parser import HTMLParser
from pathlib import Path
import json,re,sys,datetime
from urllib.parse import urlparse,parse_qs
from catalog_match import match
class Parser(HTMLParser):
 def __init__(self):super().__init__();self.rows=[];self.row=None;self.depth=0;self.query="";self.page=1;self.current_page=False;self.next_page=None
 def handle_starttag(self,t,attrs):
  a=dict(attrs)
  if t=='link' and a.get('rel')=='canonical':self.query=parse_qs(urlparse(a.get('href','')).query).get('_nkw',[''])[0]
  if t=='a' and a.get('aria-current')=='page':self.current_page=True
  if a.get('aria-label')=='Go to next search page':self.next_page=a.get('aria-disabled')!='true' and t=='a'

  if t=='li' and a.get('data-listingid'):self.row={'id':a['data-listingid'],'parts':[],'images':[]};self.depth=1
  elif self.row and t=='li':self.depth+=1
  if self.row and t=='img':self.row['images'].append({k:v for k,v in a.items() if k in ['src','alt']})
 def handle_endtag(self,t):
  if t=='a':self.current_page=False
  if self.row and t=='li':
   self.depth-=1
   if not self.depth:self.rows.append(self.row);self.row=None
 def handle_data(self,d):
  if self.current_page and d.strip().isdigit():self.page=int(d.strip())
  if self.row and d.strip():self.row['parts'].append(d.strip())
if __name__=='__main__':
 args=sys.argv[1:];dry='--dry-run' in args;paths=[Path(x) for x in args if x!='--dry-run']
 if not paths:raise SystemExit('Usage: python3 scripts/import-active.py page1.html page2.html [--dry-run]')
 root=Path(__file__).resolve().parent.parent;known={c['id'] for c in json.loads((root/'data/catalog.json').read_text())['items']};rows={};captures={};overrides=json.loads((root/'data/listing-overrides.json').read_text()) if (root/'data/listing-overrides.json').exists() else {}
 for path in paths:
  p=Parser();p.feed(path.read_text());
  if not p.query:raise SystemExit('Capture has no search identity; existing listings were preserved')
  group=captures.setdefault(p.query,{})
  if p.page in group:raise SystemExit('Duplicate/stale source page; reload each page before saving')
  group[p.page]=p.next_page
  if len(p.rows)<3:raise SystemExit('Empty or blocked capture; existing listings were preserved')
  for r in p.rows:
   if not re.fullmatch(r'\d{12}',r['id']):continue
   imgs=[i for i in r['images'] if i.get('src','').startswith('https://i.ebayimg.com/') and i.get('alt')]
   if not imgs:continue
   title=imgs[0]['alt'];toy=match(title)
   if toy is None:continue
   if toy not in known:toy='crax-unidentified'
   prices=[float(v[1:].replace(',','')) for v in r['parts'] if re.fullmatch(r'\$[\d,]+\.\d{2}',v)]
   if not prices:continue
   shipping=0 if 'Free delivery' in r['parts'] else next((float(m.group(1).replace(',','')) for t in r['parts'] if (m:=re.match(r'\+\$([\d,.]+).*delivery',t))),None)
   auction=any(re.search(r'\b\d+ bids?\b',t) for t in r['parts'])
   override=overrides.get('ebay:'+r['id']);toy=override['toyId'] if override else toy
   review=toy in ['crax-unidentified','crax-mixed-bundle'] or bool(re.search(r'chance|presale|pre order|bundle|lot of',title,re.I))
   if override:review=override.get('needsReview',False)
   rows[r['id']]={'id':'ebay:'+r['id'],'toyId':toy,'title':title,'price':prices[0],'shipping':shipping,'currency':'USD','url':'https://www.ebay.com/itm/'+r['id'],'image':imgs[0]['src'],'buyNow':not auction and any(v in r['parts'] for v in ['Buy It Now','or Best Offer']),'autographed':bool(re.search(r'signed|autograph|\+ auto',title,re.I)),'matchStatus':'needs_review' if review else 'matched_by_title','conditionLabel':next((v for v in r['parts'] if v in ['Brand New','New (Other)','Pre-Owned']),'Unknown')}
 for query,pages in captures.items():
  last=max(pages)
  if set(pages)!=set(range(1,last+1)) or pages[last] is True or any(pages[i] is not True for i in range(1,last)) or (pages[last] is None and last!=1):raise SystemExit('Incomplete active pagination; existing listings were preserved')
 feed={'updatedAt':datetime.datetime.now(datetime.timezone.utc).isoformat(),'source':'https://www.ebay.com/sch/i.html?_nkw=crax&_ipg=240','capturePages':len(paths),'queries':sorted(captures),'completePagination':True,'listings':list(rows.values())}
 if not dry:
  temp=root/'data/listings.json.tmp';temp.write_text(json.dumps(feed,indent=2)+'\n');temp.replace(root/'data/listings.json')
 print(json.dumps({'activeRecords':len(rows),'matchedBuyNow':sum(x['buyNow'] and x['matchStatus']!='needs_review' for x in rows.values()),'dryRun':dry}))
