"""Legacy eBay SOAP Platform Notifications. Never changes prices from a push."""
import base64,datetime as dt,hashlib,hmac,json,os,sqlite3
import xml.etree.ElementTree as ET
from pathlib import Path
ROUTE='/ebay/platform-notifications'
def receive(root,state,body):
 if b'<!DOCTYPE' in body.upper() or b'<!ENTITY' in body.upper():raise ValueError('XML declarations forbidden')
 try:tree=ET.fromstring(body)
 except ET.ParseError:raise ValueError('Invalid XML')
 def find(name):return next((n.text or '' for n in tree.iter() if n.tag.rsplit('}',1)[-1]==name),'')
 stamp=find('Timestamp');signature=find('NotificationSignature')
 if not stamp or not signature:raise ValueError('Missing SOAP signature')
 try:observed=dt.datetime.fromisoformat(stamp.replace('Z','+00:00'))
 except ValueError:raise ValueError('Invalid timestamp')
 if observed.tzinfo is None or abs((dt.datetime.now(dt.timezone.utc)-observed).total_seconds())>600:raise ValueError('Expired notification')
 cfg=json.loads((Path(root)/'.ebay.json').read_text())
 if not all(cfg.get(k) for k in ('dev_id','client_id','client_secret')):raise RuntimeError('Production keys not configured')
 expected=base64.b64encode(hashlib.md5((stamp+cfg['dev_id']+cfg['client_id']+cfg['client_secret']).encode()).digest()).decode()
 if not hmac.compare_digest(signature,expected):raise ValueError('Invalid signature')
 # Retain no buyer/seller names, addresses, emails, or account identifiers.
 path=Path(state)/'ebay-platform.sqlite3'
 with sqlite3.connect(path,timeout=10) as db:
  os.chmod(path,0o600)
  db.execute('CREATE TABLE IF NOT EXISTS events(digest TEXT PRIMARY KEY,event TEXT,item_id TEXT,event_at TEXT,received_at TEXT)')
  db.execute('INSERT OR IGNORE INTO events VALUES(?,?,?,?,?)',(hashlib.sha256(body).hexdigest(),find('NotificationEventName')[:100],find('ItemID')[:30],stamp,dt.datetime.now(dt.timezone.utc).isoformat()))
