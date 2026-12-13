"""One ordinary Chromium check. No proxies, stealth, cookies or challenge bypass."""
import json,time
from pathlib import Path
from playwright.sync_api import sync_playwright
from bot import utc,parse_listing
ROOT=Path(__file__).resolve().parent
results=[]
try:
 with sync_playwright() as p:
  binaries=list((ROOT/'browser-runtime').glob('**/chrome-headless-shell'));options={'executable_path':str(binaries[0])} if binaries else {};browser=p.chromium.launch(headless=True,args=['--disable-dev-shm-usage'],**options)
  page=browser.new_page()
  for source,url in [('Mercari','https://www.mercari.com/us/shop/crax/'),('Poshmark','https://poshmark.com/listing/CRAX-Toys-Sit-n-Smile-Blind-Box-V2-Boxed-Figure-Inverted-Signed-6b1304e200a65a2e5ffa39c5')]:
   try:
    response=page.goto(url,wait_until='domcontentloaded',timeout=60000);body=page.locator('body').inner_text(timeout=15000);blocked=response.status in (401,403,429) or any(t in body.lower() for t in ['verify you are human','access denied','security verification','captcha'])
    result={'source':source,'httpStatus':response.status,'title':page.title(),'status':'blocked' if blocked else 'readable','visibleTextLength':len(body),'checkedAt':utc()}
    if not blocked and source=='Poshmark':result['listing']=parse_listing({'name':source},url,page.content())
    results.append(result);print(json.dumps(result),flush=True)
   except Exception as e:results.append({'source':source,'status':'error','error':str(e)[:1200],'checkedAt':utc()});print(json.dumps(results[-1]),flush=True)
  browser.close()
except Exception as e:results.append({'status':'runtime_error','error':str(e)[:2500],'checkedAt':utc()});print(json.dumps(results[-1]),flush=True)
(ROOT/'state').mkdir(exist_ok=True);(ROOT/'state'/'browser-probe.json').write_text(json.dumps(results,indent=2))
