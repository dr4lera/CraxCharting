import unittest,tempfile,json,hashlib
from pathlib import Path
from ebay_webhook import challenge,receive,database
class WebhookTests(unittest.TestCase):
 def test_handshake_and_queue(self):
  with tempfile.TemporaryDirectory() as folder:
   p=Path(folder);c={'endpoint':'https://example.com/ebay/account-deletion','verification_token':'x'*48};(p/'.ebay.json').write_text(json.dumps(c))
   self.assertEqual(challenge(p,'/?challenge_code=123')['challengeResponse'],hashlib.sha256(('123'+c['verification_token']+c['endpoint']).encode()).hexdigest())
   body=json.dumps({'metadata':{'topic':'MARKETPLACE_ACCOUNT_DELETION'},'notification':{'notificationId':'fixture'}}).encode()
   receive(p,body,'fixture');receive(p,body,'fixture')
   with database(p) as db:self.assertEqual(db.execute('select count(*) from inbox').fetchone()[0],1)
   with self.assertRaises(ValueError):receive(p,body,'')
   with self.assertRaises(ValueError):challenge(p,'/')

class SignatureTests(unittest.TestCase):
 def test_signed_payload_and_tampering(self):
  import subprocess,base64,time
  import ebay_webhook as hook
  with tempfile.TemporaryDirectory() as folder:
   p=Path(folder)
   subprocess.run(['openssl','ecparam','-name','prime256v1','-genkey','-noout','-out',str(p/'private.pem')],check=True,capture_output=True)
   subprocess.run(['openssl','pkey','-in',str(p/'private.pem'),'-pubout','-out',str(p/'public.pem')],check=True,capture_output=True)
   message={'metadata':{'topic':'MARKETPLACE_ACCOUNT_DELETION'},'notification':{'notificationId':'fixture'}}
   body=json.dumps(message,separators=(',',':')).encode()
   signature=subprocess.run(['openssl','dgst','-sha1','-sign',str(p/'private.pem')],input=body,capture_output=True,check=True).stdout
   header=base64.b64encode(json.dumps({'kid':'fixture','signature':base64.b64encode(signature).decode()}).encode()).decode()
   hook._KEYS['fixture']=(time.time()+3600,(p/'public.pem').read_text())
   self.assertTrue(hook.verify(p,body,header))
   self.assertFalse(hook.verify(p,body.replace(b'fixture',b'changed'),header))
   del hook._KEYS['fixture']

if __name__=='__main__':unittest.main()
