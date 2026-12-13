// Normalize a read-only capture of visible eBay Product Research rows.
// This accepts research evidence only; private collection inputs are never read.
import fs from 'node:fs/promises';
import crypto from 'node:crypto';
import {fileURLToPath} from 'node:url';
import {validateFeed} from './validate.mjs';
const root=new URL('../',import.meta.url);
const normalize=s=>String(s).toLowerCase().replace(/[^a-z0-9]/g,'');
const itemURL=value=>{
 if(!value)return null;let u;try{u=new URL(value);}catch{throw Error('Invalid eBay listing identity');}
 if(u.protocol!=='https:'||!['ebay.com','www.ebay.com'].includes(u.hostname)||u.username||u.password||u.port)throw Error('Invalid eBay listing identity');
 const id=u.pathname.match(/^\/itm\/(?:[^/]+\/)?(\d{9,15})\/?$/)?.[1];if(!id)throw Error('Invalid eBay listing identity');return 'https://www.ebay.com/itm/'+id;
};
const savedItem=s=>s.url?.includes('/itm/')?itemURL(s.url):null;
const money=s=>{if(typeof s==='number')return s;const m=String(s).match(/\$([\d,]+\.\d{2})/);return m?Number(m[1].replaceAll(',','')):NaN;};
export function mergeCapture(feed,catalog,archive,capture,reviewedTitles={}){
 if(capture?.evidenceType!=='eBay Product Research'||capture.currency!=='USD'||!Array.isArray(capture.rows)||!capture.completePagination)throw Error('Expected a complete, visible USD Product Research capture');
 const source=new URL(capture.source);if(source.protocol!=='https:'||source.hostname!=='www.ebay.com'||source.pathname!=='/sh/research')throw Error('Invalid research evidence URL');
 const observedAt=new Date(capture.observedAt).toISOString().slice(0,10);
 const sales=structuredClone(feed.sales),known=new Set(catalog.map(x=>x.id)),titleIds=new Map();
 for(const r of [...archive.rows,...sales]){if(!known.has(r.toyId))continue;const k=normalize(r.title||'');const ids=titleIds.get(k)||new Set();ids.add(r.toyId);titleIds.set(k,ids);}
 const archiveRows=structuredClone(archive.rows),fingerprint=r=>[normalize(r.title),r.soldAt??new Date(r.lastSold).toISOString().slice(0,10),r.quantitySold??Number(r.quantity??1),r.exactPrice?r.price:r.aggregateAverage??money(r.price)].join('|');
 const archived=new Set(archiveRows.map(fingerprint));let added=0,upgraded=0,review=0,duplicatesSkipped=0,heldForReview=0;
 for(const raw of capture.rows){
  const title=String(raw.title||'').trim(),price=money(raw.price),quantity=Number(raw.quantity),soldAt=new Date(raw.lastSold).toISOString().slice(0,10);
  if(!title||!Number.isFinite(price)||price<=0||!Number.isInteger(quantity)||quantity<1||soldAt>observedAt)throw Error('Malformed research row; capture was not saved');
  const listingUrl=itemURL(raw.listingUrl||raw.url),sameDay=s=>s.soldAt.slice(0,10)===soldAt,sameTitle=s=>normalize(s.title||'')===normalize(title);
  const ids=titleIds.get(normalize(title));let toyId=reviewedTitles[normalize(title)]?.toyId??(ids?.size===1?[...ids][0]:'crax-unidentified');
  if(!known.has(toyId))throw Error('Missing research review-queue catalog entry');
  const row={title,price:raw.price,shipping:raw.shipping,quantity:String(quantity),total:raw.total,lastSold:raw.lastSold,toyId,source:source.href,...(listingUrl?{listingUrl}:{})};
  const record={title,toyId,soldAt,quantitySold:quantity,exactPrice:quantity===1,price:quantity===1?price:null,aggregateAverage:quantity>1?price:null};
  const identityMatches=listingUrl?sales.filter(s=>sameDay(s)&&savedItem(s)===listingUrl):sales.filter(s=>sameDay(s)&&sameTitle(s));
  const sameFingerprint=identityMatches.some(s=>fingerprint(s)===fingerprint(record));
  // A changed rolling-window quantity/average is another observation, not another transaction.
  // Without an item ID, title+last-sold day is conservative: uncertain collisions stay out.
  if(identityMatches.length){
   if(sameFingerprint){duplicatesSkipped++;continue;}
   const candidates=identityMatches.filter(s=>savedItem(s)&&s.quantitySold!==0&&(listingUrl||sameTitle(s)));
   const matches=candidates.filter(s=>!s.exactPrice||s.price===price);
   if(quantity===1&&matches.length===1&&!matches[0].exactPrice){
    Object.assign(matches[0],{price,exactPrice:true,priceStatus:'exact',researchUrl:source.href,evidenceType:'eBay Product Research',reviewNote:'Actual single-sale price observed in Product Research; variant and condition flags retained.'});upgraded++;
    if(!archived.has(fingerprint(row))){archiveRows.push(row);archived.add(fingerprint(row));}
   }else if(candidates.some(s=>s.exactPrice&&s.price===price)&&quantity===1){duplicatesSkipped++;}
   else{heldForReview++;}
   continue;
  }
  // A legacy Research row may lack the item link now supplied by a later capture.
  // Do not add an item-linked shadow of the same title/day/amount without reconciliation.
  if(listingUrl&&sales.some(s=>!savedItem(s)&&sameTitle(s)&&sameDay(s)&&fingerprint(s)===fingerprint(record))){duplicatesSkipped++;continue;}
  if(!archived.has(fingerprint(row))){archiveRows.push(row);archived.add(fingerprint(row));}
  const stableIdentity=listingUrl?[listingUrl,soldAt].join('|'):fingerprint(record);
  const id='ebay-research:'+crypto.createHash('sha256').update(stableIdentity).digest('hex').slice(0,20);
  const condition=/no box/i.test(title)?'loose':/sealed/i.test(title)&&!/opened/i.test(title)?'sealed':'unknown';
  const needsReview=toyId==='crax-unidentified'||toyId==='crax-mixed-bundle'||toyId==='dcon-la-chase'||/chance|possibility|presale|pre order/i.test(title);
  const s={...record,id,condition,currency:'USD',verified:true,shipping:Number.isFinite(money(raw.shipping))?money(raw.shipping):null,priceStatus:quantity===1?'exact':'aggregate',url:listingUrl||source.href,...(listingUrl?{researchUrl:source.href}:{}),autographed:/signed|autograph|\+ auto/i.test(title),observedAt,evidenceType:'eBay Product Research',reviewNote:quantity>1?'Research aggregate: average and count retained; individual transactions unavailable.':'Actual single-sale Research price. Condition requires review unless explicit.'};
  if(needsReview){s.matchStatus='needs_review';s.reviewNote+=' New or ambiguous title requires catalog matching before it can affect prices.';review++;}
  sales.push(s);added++;
 }
 const changed=added>0||upgraded>0;
 const result=changed?{...feed,updatedAt:observedAt,sales:sales.sort((a,b)=>a.soldAt.localeCompare(b.soldAt)||a.id.localeCompare(b.id)),lastResearchCapture:{observedAt,source:source.href,rows:capture.rows.length,completePagination:true},status:'Historical backfill plus recurring device-based eBay Research checks'}:structuredClone(feed);
 validateFeed(result,catalog);
 return {feed:result,archive:archiveRows.length!==archive.rows.length?{...archive,rows:archiveRows,lastCaptureAt:observedAt}:structuredClone(archive),summary:{added,upgraded,review,duplicatesSkipped,heldForReview,total:sales.length}};
}
if(process.argv[1]===fileURLToPath(import.meta.url)){
 const args=process.argv.slice(2),input=args.find(x=>x!=='--dry-run');if(!input)throw Error('Usage: node scripts/import-research-capture.mjs capture.json [--dry-run]');
 const read=async p=>JSON.parse(await fs.readFile(p,'utf8'));
 const [feed,cat,archive,capture,reviewedTitles]=await Promise.all([read(new URL('data/sales.json',root)),read(new URL('data/catalog.json',root)),read(new URL('data/research.json',root)),read(input),read(new URL('data/title-overrides.json',root))]);
 const result=mergeCapture(feed,cat.items,archive,capture,reviewedTitles);
 if(!args.includes('--dry-run')){for(const [name,data]of [['sales',result.feed],['research',result.archive]]){const dest=new URL('data/'+name+'.json',root),tmp=new URL('data/'+name+'.json.tmp',root);const serialized=JSON.stringify(data,null,2)+'\n';if(await fs.readFile(dest,'utf8')!==serialized){await fs.writeFile(tmp,serialized);await fs.rename(tmp,dest);}}}
 process.stdout.write(JSON.stringify({...result.summary,dryRun:args.includes('--dry-run')})+'\n');
}
