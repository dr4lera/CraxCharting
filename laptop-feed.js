import {validateFeed} from './scripts/validate.mjs';
import {marketplaceSales} from './marketplace.js';
import {listingURL} from './community.js';
const norm=s=>String(s||'').toLowerCase().replace(/[^a-z0-9]/g,'');
const researchKey=r=>norm(r.title)+'|'+String(r.soldAt).slice(0,10);
export function mergeLaptopFeed(base,feed,catalog){
 if(feed?.version!==1)throw Error('Unsupported laptop feed');
 validateFeed(feed.ebay,catalog);const other=marketplaceSales(feed.marketplace,catalog);
 const joined=[...base],ids=new Set(joined.map(r=>r.id));
 const urls=new Set(joined.flatMap(r=>{try{return [listingURL(r.url,r.marketplace||'eBay')];}catch{return [];}}));
 const research=new Set(joined.filter(r=>!r.publicMarketplace).map(researchKey));
 for(const row of [...feed.ebay.sales,...other]){
  if(ids.has(row.id)){const index=joined.findIndex(r=>r.id===row.id),prior=joined[index];if(row.listingImage&&row.imageListingUrl){try{const u=new URL(row.listingImage);listingURL(row.imageListingUrl,'eBay');if(u.protocol==='https:'&&u.hostname==='i.ebayimg.com'&&!u.username&&!u.password&&u.pathname.startsWith('/images/'))joined[index]={...prior,listingImage:row.listingImage,imageListingUrl:row.imageListingUrl};}catch{}}if(row.evidenceType==='eBay Product Research'&&row.exactPrice===true&&prior.exactPrice===false&&row.toyId===prior.toyId&&row.condition===prior.condition)joined[index]={...prior,...row};continue;}
  let url;try{url=listingURL(row.url,row.marketplace||'eBay');}catch{if(row.evidenceType!=='eBay Product Research')continue;}
  if(url&&urls.has(url)||!url&&!row.publicMarketplace&&research.has(researchKey(row)))continue;
  joined.push(row);ids.add(row.id);if(url)urls.add(url);if(!row.publicMarketplace)research.add(researchKey(row));
 }
 for(const review of feed.researchReviews||[]){const index=joined.findIndex(r=>r.id===review.id);if(index<0||joined[index].evidenceType!=='eBay Product Research'||!catalog.some(c=>c.id===review.toyId&&!c.aliasOf)||!['unknown','sealed','complete','loose'].includes(review.condition)||!['approved','rejected'].includes(review.status))continue;const original=joined[index];joined[index]={...original,soldAt:original.soldAt,dateBasis:original.dateBasis,toyId:review.toyId,condition:review.condition,verified:review.status==='approved',matchStatus:review.status==='approved'?'reviewed':'rejected',reviewNote:'Catalog review: '+String(review.note||'').slice(0,1000)};}
 return joined;
}
export function laptopOffers(feed,catalog){
 const offers=feed.offers;if(!offers)return null;
 if(offers.completePagination!==true||!Array.isArray(offers.listings)||!Number.isFinite(Date.parse(offers.updatedAt))||Date.parse(offers.updatedAt)>Date.now())throw Error('Incomplete active offer export');
 const known=new Set(catalog.map(r=>r.id)),ids=new Set();
 for(const row of offers.listings){if(!known.has(row.toyId)||ids.has(row.id)||row.currency!=='USD'||!Number.isFinite(row.price)||row.price<=0||typeof row.buyNow!=='boolean'||row.shipping!==null&&(!Number.isFinite(row.shipping)||row.shipping<0))throw Error('Invalid active offer');listingURL(row.url,'eBay');ids.add(row.id);}
 return offers;
}
