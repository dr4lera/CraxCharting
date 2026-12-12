import {readFile,writeFile} from 'node:fs/promises';
import {fileURLToPath} from 'node:url';
import {validateFeed} from './validate.mjs';
const root=new URL('../',import.meta.url),catalog=JSON.parse(await readFile(new URL('data/catalog.json',root),'utf8'));
const fileIndex=process.argv.indexOf('--file'),sourceFile=fileIndex>=0?process.argv[fileIndex+1]:null;
const incoming=[];let pages=0;
if(sourceFile){const page=JSON.parse(await readFile(sourceFile,'utf8'));validateFeed(page,catalog.items);incoming.push(...page.sales);pages=1;}
else {
 const feedUrl=process.env.SOLD_FEED_URL;
 if(!feedUrl)throw Error('Set SOLD_FEED_URL to a trusted sold-data feed or use --file for a reviewed export. No data changed.');
 const first=new URL(feedUrl);if(first.protocol!=='https:')throw Error('SOLD_FEED_URL must use HTTPS');
 const seen=new Set();let next=first;
 while(next){
  if(next.protocol!=='https:'||next.origin!==first.origin)throw Error('Pagination must remain on the configured HTTPS origin');
  if(seen.has(next.href)||pages>=1000)throw Error('Repeated or excessive pagination; import aborted without changing history');
  seen.add(next.href);const response=await fetch(next,{signal:AbortSignal.timeout(60000),redirect:'error'});if(!response.ok)throw Error('Sold feed request failed; import aborted');
  const page=await response.json();validateFeed(page,catalog.items);incoming.push(...page.sales);pages++;
  next=page.next?new URL(page.next,next):null;
 }
}
const previous=JSON.parse(await readFile(new URL('data/sales.json',root),'utf8'));
const combined=new Map(previous.sales.map(s=>[s.id,s]));for(const sale of incoming)combined.set(sale.id,sale);
const result={...previous,updatedAt:new Date().toISOString(),status:sourceFile?'Reviewed historical import; automatic feed not connected':'Sold-data feed connected; available pages imported',import:{pages,received:incoming.length},sales:[...combined.values()].sort((a,b)=>Date.parse(a.soldAt)-Date.parse(b.soldAt))};
validateFeed(result,catalog.items);await writeFile(fileURLToPath(new URL('data/sales.json',root)),JSON.stringify(result,null,2)+'\n');
console.log(`Imported ${incoming.length} records across ${pages} pages; retained ${result.sales.length} deduplicated sales.`);
