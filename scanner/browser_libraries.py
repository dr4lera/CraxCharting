"""Install only missing browser shared libraries from official Debian packages.
No root access or maintainer scripts; verified package hashes; app-local extraction.
"""
import gzip,hashlib,io,json,tarfile,tempfile,urllib.request
from pathlib import Path
ROOT=Path(__file__).resolve().parent
NEEDED={'libnspr4','libnss3','libatk1.0-0','libatk-bridge2.0-0','libxcomposite1','libxdamage1','libatspi2.0-0'}
base='https://deb.debian.org/debian/';index=base+'dists/bookworm/main/binary-amd64/Packages.gz';found={};entry={}
print('Reading official Debian package index',flush=True)
with urllib.request.urlopen(index,timeout=120) as source,gzip.GzipFile(fileobj=source) as f:
 for raw in f:
  line=raw.decode().rstrip('\n')
  if not line:
   if entry.get('Package') in NEEDED and entry.get('Architecture')=='amd64':found[entry['Package']]=entry.copy();print('Located',entry['Package'],flush=True)
   entry={}
   if set(found)==NEEDED:break
  elif ': ' in line and not line.startswith(' '):k,v=line.split(': ',1);entry[k]=v
if set(found)!=NEEDED:raise RuntimeError('Missing packages in official index: '+str(NEEDED-set(found)))
folder=ROOT/'browser-libs';folder.mkdir(exist_ok=True);manifest=[]
for name,entry in found.items():
 filename=entry['Filename']
 if not filename.startswith('pool/') or '..' in filename.split('/'):raise RuntimeError('Invalid repository path')
 print('Downloading',name,flush=True)
 with urllib.request.urlopen(base+filename,timeout=120) as r:data=r.read(10_000_000)
 if hashlib.sha256(data).hexdigest()!=entry['SHA256']:raise RuntimeError('Package checksum mismatch')
 if data[:8]!=b'!<arch>\n':raise RuntimeError('Invalid Debian archive')
 cursor=8;payload=None
 while cursor+60<=len(data):
  header=data[cursor:cursor+60];size=int(header[48:58]);member=header[:16].decode().strip().rstrip('/');cursor+=60
  if member.startswith('data.tar'):payload=data[cursor:cursor+size];break
  cursor+=size+(size%2)
 if payload is None:raise RuntimeError('Package data missing')
 with tarfile.open(fileobj=io.BytesIO(payload),mode='r:*') as tf:
  for item in tf:
   path=item.name.lstrip('./')
   if not path.startswith('usr/lib/') or not (item.isfile() or item.issym()):continue
   if not (folder/path).resolve().is_relative_to(folder.resolve()):raise RuntimeError('Invalid archive member')
   tf.extract(item,folder,filter='data')
 manifest.append({'package':name,'version':entry['Version'],'url':base+filename,'sha256':entry['SHA256']})
 print('Installed app-local libraries for',name,flush=True)
(folder/'manifest.json').write_text(json.dumps(manifest,indent=2));print('Runtime libraries ready',flush=True)
