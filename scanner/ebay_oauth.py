"""Server-only eBay OAuth client credentials; secrets never enter public feeds."""
import base64,json,time,threading
from urllib.request import Request,urlopen
from urllib.parse import urlencode,quote
from pathlib import Path
_LOCK=threading.Lock()
_TOKEN=None
_EXPIRES=0

def access_token(root):
 global _TOKEN,_EXPIRES
 with _LOCK:
  if _TOKEN and _EXPIRES>time.time()+120:return _TOKEN
  cfg=json.loads((Path(root)/'.ebay.json').read_text())
  client=cfg.get('client_id');secret=cfg.get('client_secret')
  if not client or not secret:raise RuntimeError('Production OAuth credentials not configured')
  auth=base64.b64encode((client+':'+secret).encode()).decode()
  body=urlencode({'grant_type':'client_credentials','scope':'https://api.ebay.com/oauth/api_scope'}).encode()
  req=Request('https://api.ebay.com/identity/v1/oauth2/token',data=body,headers={'Authorization':'Basic '+auth,'Content-Type':'application/x-www-form-urlencoded'})
  with urlopen(req,timeout=20) as response:v=json.load(response)
  _TOKEN=v['access_token'];_EXPIRES=time.time()+int(v['expires_in']);return _TOKEN

def public_key(root,kid):
 if not isinstance(kid,str) or not 1<=len(kid)<=200:raise ValueError('Invalid key identifier')
 req=Request('https://api.ebay.com/commerce/notification/v1/public_key/'+quote(kid,safe=''),headers={'Authorization':'Bearer '+access_token(root),'Accept':'application/json'})
 with urlopen(req,timeout=20) as response:return json.load(response)['key']
