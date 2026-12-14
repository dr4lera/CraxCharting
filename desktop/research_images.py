"""Exact-title, unique-listing photo references from already saved eBay pages."""
import json,re
from html.parser import HTMLParser
from urllib.parse import urlsplit

def safe_image(url):
 try:u=urlsplit(url);return u.scheme=='https' and u.hostname=='i.ebayimg.com' and not u.username and not u.password and u.port in (None,443) and u.path.startswith('/images/')
 except (TypeError,ValueError):return False

def references(captures,sales):
 norm=lambda s:re.sub('[^a-z0-9]','',str(s).lower())
 wanted={norm(r.get('title','')) for r in sales if r.get('evidenceType')=='eBay Product Research'};found={}
 class Parser(HTMLParser):
  def __init__(self):super().__init__();self.item=None;self.depth=0
  def handle_starttag(self,tag,attrs):
   a=dict(attrs)
   if tag=='li' and re.fullmatch(r'\d{9,15}',a.get('data-listingid','')):self.item=a['data-listingid'];self.depth=1
   elif self.item and tag=='li':self.depth+=1
   if self.item and tag=='img' and norm(a.get('alt','')) in wanted and safe_image(a.get('src')):
    found.setdefault(norm(a['alt']),{}).setdefault(self.item,{'listingImage':a['src'],'imageListingUrl':'https://www.ebay.com/itm/'+self.item})
  def handle_endtag(self,tag):
   if self.item and tag=='li':
    self.depth-=1
    if not self.depth:self.item=None
 for path in sorted(captures.glob('active-*.html'),key=lambda p:p.stat().st_mtime,reverse=True):
  parser=Parser();parser.feed(path.read_text())
 result={}
 for row in sales:
  matches=found.get(norm(row.get('title','')),{});
  if len(matches)==1:result[row['id']]=next(iter(matches.values()))
 return result
