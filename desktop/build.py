"""Build app resources from the repository; Python/browser environment prepared separately."""
import json,plistlib,shutil,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;APP=ROOT.parent/'CraxScanner.app';CONTENTS=APP/'Contents';RES=CONTENTS/'Resources';WORKER=RES/'worker'
WORKER.mkdir(parents=True,exist_ok=True);(CONTENTS/'MacOS').mkdir(exist_ok=True)
for name in ('core.py','service.py','safari_bridge.py','defaults.json'):shutil.copy2(ROOT/'desktop'/name,WORKER/name)
for name in ('bot.py','sources.json'):shutil.copy2(ROOT/'scanner'/name,WORKER/name)
for src,dest in [('data/sales.json','baseline-sales.json'),('data/marketplace-sales.json','baseline-marketplace.json'),('data/research-queries.json','research-queries.json')]:shutil.copy2(ROOT/src,WORKER/dest)
TEMPLATE=WORKER/'feed-template';(TEMPLATE/'data').mkdir(parents=True,exist_ok=True);(TEMPLATE/'scripts').mkdir(exist_ok=True)
for name in ('sales','catalog','research','title-overrides','listing-overrides'):shutil.copy2(ROOT/'data'/(name+'.json'),TEMPLATE/'data'/(name+'.json'))
for name in ('import-research-capture.mjs','validate.mjs','import-active.py','catalog_match.py'):shutil.copy2(ROOT/'scripts'/name,TEMPLATE/'scripts'/name)
shutil.copy2('/Applications/ChatGPT.app/Contents/Resources/node',RES/'node');(RES/'node').chmod(0o755)
info={'CFBundleName':'CraxScanner','CFBundleDisplayName':'CraxScanner','CFBundleIdentifier':'net.rockstvr.CraxScanner','CFBundleVersion':'1','CFBundleShortVersionString':'1.0.0','CFBundleExecutable':'CraxScanner','CFBundlePackageType':'APPL','LSUIElement':True,'LSMinimumSystemVersion':'13.0','NSHighResolutionCapable':True,'NSAppleEventsUsageDescription':'CraxScanner reads public listing and sold-research pages in its own Safari window to update CraxCharting without AI usage.'}
(CONTENTS/'Info.plist').write_bytes(plistlib.dumps(info))
subprocess.run(['xcrun','swiftc','-module-cache-path',str(ROOT.parent.parent/'work/swift-cache'),'-o',str(CONTENTS/'MacOS/CraxScanner'),str(ROOT/'desktop/CraxScanner.swift'),'-framework','AppKit','-framework','Security'],check=True)
subprocess.run(['codesign','--force','--sign','-',str(CONTENTS/'MacOS/CraxScanner')],check=True)
print(APP)
