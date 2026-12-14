"""eBay account-deletion handshake and durable private notification inbox.
No notification may delete data before its signature is authenticated.
"""
import hashlib,json,os,re,sqlite3,datetime as dt
from pathlib import Path
from urllib.parse import parse_qs,urlsplit

ROUTE='/ebay/account-deletion'
def config(root):
 return json.loads((Path(root)/'.ebay.json').read_text())
def database(state):
 db=sqlite3.connect(Path(state)/'ebay-notifications.sqlite3',timeout=10)
 db.execute('PRAGMA secure_delete=ON')
 db.execute("CREATE TABLE IF NOT EXISTS inbox (digest TEXT PRIMARY KEY, received_at TEXT NOT NULL, signature TEXT NOT NULL, payload BLOB NOT NULL, status TEXT NOT NULL DEFAULT 'pending_verification')")
 os.chmod(Path(state)/'ebay-notifications.sqlite3',0o600)
 return db
def challenge(root,path):
 q=parse_qs(urlsplit(path).query);code=q.get('challenge_code',[''])[0]
 if not code or len(code)>1024:raise ValueError('Invalid challenge')
 c=config(root)
 return {'challengeResponse':hashlib.sha256((code+c['verification_token']+c['endpoint']).encode()).hexdigest()}
def receive(state,body,signature):
 if not signature or len(signature)>8192:raise ValueError('Missing signature')
 value=json.loads(body)
 if value.get('metadata',{}).get('topic')!='MARKETPLACE_ACCOUNT_DELETION' or not isinstance(value.get('notification'),dict):raise ValueError('Invalid notification')
 digest=hashlib.sha256(body).hexdigest()
 with database(state) as db:
  if db.execute('SELECT count(*) FROM inbox').fetchone()[0]>=10000 and not db.execute('SELECT 1 FROM inbox WHERE digest=?',(digest,)).fetchone():raise RuntimeError('Inbox full')
  db.execute('INSERT OR IGNORE INTO inbox(digest,received_at,signature,payload) VALUES(?,?,?,?)',(digest,dt.datetime.now(dt.timezone.utc).isoformat(),signature,body))
 return digest

_KEYS={}
def verify(root,body,signature):
 import base64,subprocess,tempfile,time
 from ebay_oauth import public_key
 header=json.loads(base64.b64decode(signature,validate=True))
 kid=header['kid'];cached=_KEYS.get(kid)
 if not cached or cached[0]<time.time():
  cached=(time.time()+3600,public_key(root,kid));_KEYS[kid]=cached
 key=cached[1]
 if 'BEGIN PUBLIC KEY' not in key:key='-----BEGIN PUBLIC KEY-----\n'+key+'\n-----END PUBLIC KEY-----\n'
 message=json.dumps(json.loads(body),ensure_ascii=False,separators=(',',':')).encode()
 with tempfile.TemporaryDirectory() as folder:
  p=Path(folder);(p/'key.pem').write_text(key);(p/'signature').write_bytes(base64.b64decode(header['signature'],validate=True))
  result=subprocess.run(['openssl','dgst','-sha1','-verify',str(p/'key.pem'),'-signature',str(p/'signature')],input=message,capture_output=True,timeout=10)
  return result.returncode==0

def process_pending(root,state):
 """Current feeds contain no eBay account identifiers; discard verified PII.
 Do not add account-linked storage without extending this deletion handler.
 """
 c=config(root)
 if not c.get('client_id') or not c.get('client_secret'):return
 with database(state) as db:
  rows=db.execute("SELECT digest,payload,signature FROM inbox WHERE status='pending_verification' LIMIT 50").fetchall()
 for digest,body,signature in rows:
  try:valid=verify(root,body,signature)
  except (ValueError,KeyError,TypeError):valid=False
  except Exception:continue  # OAuth/network outage: retain and retry.
  with database(state) as db:
   # Retain only a non-identifying receipt hash, never account identifiers.
   db.execute('UPDATE inbox SET payload=?,signature=?,status=? WHERE digest=?',(b'','', 'processed_no_account_data' if valid else 'rejected_signature',digest))
   db.execute('PRAGMA secure_delete=ON')
  with database(state) as db:db.execute('VACUUM')

def processing_loop(root,state,stop):
 while not stop.is_set():
  try:process_pending(root,state)
  except Exception:pass
  stop.wait(60)
