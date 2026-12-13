"""Ordinary Chromium check with optional owner-provided proxy; no stealth or challenge bypass."""
import json,time,os
from pathlib import Path
from playwright.sync_api import sync_playwright
from bot import utc,parse_listing,proxy_url,safe_error
from urllib.parse import urlsplit,unquote
ROOT=Path(__file__).resolve().parent
os.environ['LD_LIBRARY_PATH']=str(ROOT/'browser-libs'/'usr'/'lib'/'x86_64-linux-gnu')+(':'+os.environ['LD_LIBRARY_PATH'] if os.environ.get('LD_LIBRARY_PATH') else '')
results=[]
try:
 with sync_playwright() as p:
  binaries=list((ROOT/'browser-runtime').glob('**/chrome-headless-shell'));options={'executable_path':str(binaries[0])} if binaries else {};proxy=proxy_url();parsed=urlsplit(proxy) if proxy else None
  if parsed:options['proxy']={'server':parsed.scheme+'://'+parsed.hostname+':'+str(parsed.port),'username':unquote(parsed.username or ''),'password':unquote(parsed.password or '')}
  browser=p.chromium.launch(headless=True,args=['--disable-dev-shm-usage'],**options)
  page=browser.new_page();navigation={'status':None}
  page.on('response',lambda response:navigation.update(status=response.status) if response.request.is_navigation_request() and response.frame==page.main_frame else None)
  for source,url in [('Mercari','https://www.mercari.com/us/shop/crax/'),('Poshmark','https://poshmark.com/listing/CRAX-Toys-Sit-n-Smile-Blind-Box-V2-Boxed-Figure-Inverted-Signed-6b1304e200a65a2e5ffa39c5')]:
   try:
    response=page.goto(url,wait_until='domcontentloaded',timeout=60000)
    if 'just a moment' in page.title().lower():
     try:page.wait_for_function("!document.title.toLowerCase().includes('just a moment')",timeout=30000)
     except Exception:pass
    body=page.locator('body').inner_text(timeout=15000);blocked=navigation['status'] in (401,403,429) or any(t in body.lower() for t in ['verify you are human','access denied','security verification','captcha'])
    result={'source':source,'httpStatus':navigation['status'],'title':page.title(),'status':'blocked' if blocked else 'readable','visibleTextLength':len(body),'checkedAt':utc()}
    if not blocked and source=='Poshmark':result['listing']=parse_listing({'name':source},url,page.content())
    results.append(result);print(json.dumps(result),flush=True)
   except Exception as e:results.append({'source':source,'status':'error','error':safe_error(e),'checkedAt':utc()});print(json.dumps(results[-1]),flush=True)
  browser.close()
except Exception as e:results.append({'status':'runtime_error','error':safe_error(e),'checkedAt':utc()});print(json.dumps(results[-1]),flush=True)
(ROOT/'state').mkdir(exist_ok=True);(ROOT/'state'/'browser-probe.json').write_text(json.dumps(results,indent=2))
