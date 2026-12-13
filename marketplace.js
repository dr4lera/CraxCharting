import {listingURL} from './community.js';
export function marketplaceSales(feed,catalog,now=Date.now()){
 const seen=new Set();return (feed?.sales||[]).map(r=>{
  if(typeof r.id!=='string'||!r.id.trim()||seen.has(r.id))throw Error('Missing or duplicate marketplace sale ID');seen.add(r.id);
  if(!catalog.some(c=>c.id===r.toyId&&!c.aliasOf&&c.series!=='Research queue'))throw Error('Unknown marketplace figure');
  if(r.listingStatus!=='sold'||r.currency!=='USD'||!Number.isFinite(r.price)||r.price<=0||!['sealed','complete','loose','unknown'].includes(r.condition))throw Error('Expected a matched sold listing with a positive USD price');
  const day=r.soldAt||r.firstFoundAt,dateBasis=r.soldAt?'sold':'found';
  if(!/^\d{4}-\d{2}-\d{2}$/.test(day)||!Number.isFinite(Date.parse(day))||new Date(day).toISOString().slice(0,10)!==day||Date.parse(day)>now||r.dateBasis!==dateBasis)throw Error('Invalid marketplace date basis');
  if(r.shipping!==null&&(!Number.isFinite(r.shipping)||r.shipping<0))throw Error('Invalid shipping');
  return {...r,url:listingURL(r.url,r.marketplace),actualSoldAt:r.soldAt,soldAt:day,dateBasis,starterBackfill:r.starterBackfill===true,verified:true,exactPrice:true,priceStatus:'exact',matchStatus:'reviewed',quantitySold:1,publicMarketplace:true,reviewNote:r.evidenceNote+(dateBasis==='found'?' First found '+r.firstFoundAt+'; actual sale date unknown. Excluded from dated charts and 90-day medians.':'')};
 });
}
export const historyPriority=r=>r.starterBackfill&&r.dateBasis==='found'?1:0;
export const historyOrder=(a,b)=>historyPriority(a)-historyPriority(b)||Date.parse(b.soldAt)-Date.parse(a.soldAt);
