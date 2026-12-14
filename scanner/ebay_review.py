"""Reviewer-only catalog reconciliation for already recorded Research evidence."""
import json,sqlite3,os,datetime as dt
from pathlib import Path
from urllib.request import Request,urlopen
ROUTE='/ebay/review'
SUPABASE='https://ojyoanicqmkjxcyqbfkg.supabase.co'
PUBLIC_KEY='sb_publishable_XdLk3FJG2k-eylIJGAOg9Q_WNPQCU4k'
def authorize(bearer):
 if not bearer.startswith('Bearer ') or len(bearer)>10000:raise PermissionError('Sign in required')
 req=Request(SUPABASE+'/rest/v1/rpc/is_sale_reviewer',data=b'{}',headers={'Authorization':bearer,'apikey':PUBLIC_KEY,'Content-Type':'application/json'})
 try:
  with urlopen(req,timeout=15) as response:allowed=json.load(response)
 except Exception:raise PermissionError('Reviewer authorization failed')
 if allowed is not True:raise PermissionError('Reviewer access required')
def database(state):
 p=Path(state)/'ebay-reviews.sqlite3';db=sqlite3.connect(p,timeout=10);os.chmod(p,0o600)
 db.execute('CREATE TABLE IF NOT EXISTS reviews(id TEXT PRIMARY KEY,toy_id TEXT,condition TEXT,status TEXT,note TEXT,updated_at TEXT)');return db

def review(root,state,body,bearer):
 authorize(bearer);v=json.loads(body)
 if v.get('status') not in ('approved','rejected') or v.get('condition') not in ('unknown','sealed','complete','loose'):raise ValueError('Invalid review')
 catalog=json.loads((Path(root)/'catalog.json').read_text())['items'];known={r['id'] for r in catalog if not r.get('aliasOf') and r.get('series')!='Research queue'}
 if v['status']=='rejected' and not v.get('toyId'):v['toyId']='crax-unidentified'
 if v.get('toyId') not in known and not (v['status']=='rejected' and v['toyId']=='crax-unidentified'):raise ValueError('Choose an exact figure')
 feed=json.loads((Path(state)/'laptop-feed.json').read_text());baseline=json.loads((Path(root)/'baseline-sales.json').read_text())
 record=next((r for r in feed.get('ebay',{}).get('sales',[])+baseline['sales'] if r['id']==v.get('id')),None)
 if not record or record.get('evidenceType')!='eBay Product Research':raise ValueError('Research record not found')
 with database(state) as db:db.execute('INSERT INTO reviews VALUES(?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET toy_id=excluded.toy_id,condition=excluded.condition,status=excluded.status,note=excluded.note,updated_at=excluded.updated_at',(record['id'],v['toyId'],v['condition'],v['status'],str(v.get('note',''))[:1000],dt.datetime.now(dt.timezone.utc).isoformat()))
 return {'saved':True}
def overlay(state,feed):
 p=Path(state)/'ebay-reviews.sqlite3'
 if not p.exists():return feed
 with database(state) as db:rows=db.execute('SELECT id,toy_id,condition,status,note FROM reviews').fetchall()
 feed['researchReviews']=[{'id':r[0],'toyId':r[1],'condition':r[2],'status':r[3],'note':r[4]} for r in rows];return feed
