import unittest,tempfile,json,datetime as dt,hashlib,base64,sqlite3
from pathlib import Path
from ebay_platform import receive
class PlatformTest(unittest.TestCase):
 def test_signature_dedupe_and_rejection(self):
  with tempfile.TemporaryDirectory() as folder:
   p=Path(folder);cfg={'dev_id':'dev','client_id':'app','client_secret':'secret'};(p/'.ebay.json').write_text(json.dumps(cfg))
   stamp=dt.datetime.now(dt.timezone.utc).isoformat();sig=base64.b64encode(hashlib.md5((stamp+'devappsecret').encode()).digest()).decode()
   body=('<Envelope><Header><NotificationSignature>'+sig+'</NotificationSignature></Header><Body><Timestamp>'+stamp+'</Timestamp><NotificationEventName>ItemSold</NotificationEventName><ItemID>123456789</ItemID></Body></Envelope>').encode()
   receive(p,p,body);receive(p,p,body)
   with sqlite3.connect(p/'ebay-platform.sqlite3') as db:self.assertEqual(db.execute('select count(*) from events').fetchone()[0],1)
   with self.assertRaises(ValueError):receive(p,p,body.replace(sig.encode(),b'invalid'))
   with self.assertRaises(ValueError):receive(p,p,b'<!DOCTYPE a><Envelope/>')
if __name__=='__main__':unittest.main()
