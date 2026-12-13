"""Stream the official Chromium archive to disk on small-memory hosts."""
import os,shutil,tempfile,urllib.request,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parent
url='https://cdn.playwright.dev/builds/cft/160.0.8195.19/linux64/chrome-headless-shell-linux64.zip'
folder=ROOT/'browser-runtime';folder.mkdir(exist_ok=True)
with tempfile.TemporaryDirectory(prefix='crax-browser-') as temp:
 archive=Path(temp)/'chromium.zip';print('Streaming official Chromium archive to disk',flush=True)
 with urllib.request.urlopen(url,timeout=120) as source,archive.open('wb') as dest:shutil.copyfileobj(source,dest,length=65536)
 print('Download complete:',archive.stat().st_size,'bytes; extracting',flush=True)
 with zipfile.ZipFile(archive) as z:
  for info in z.infolist():
   target=(folder/info.filename).resolve()
   if not target.is_relative_to(folder.resolve()):raise RuntimeError('Invalid archive path')
   z.extract(info,folder)
   if target.is_file():target.chmod((info.external_attr>>16)&0o777 or 0o644)
 print('Browser extraction complete',flush=True)
