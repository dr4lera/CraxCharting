export const MARKETPLACES=['eBay','Mercari','Depop','Whatnot','Poshmark','Grailed','Other'];
const hosts={eBay:['ebay.com','ebay.co.uk','ebay.ca'],Mercari:['mercari.com'],Depop:['depop.com'],Whatnot:['whatnot.com'],Poshmark:['poshmark.com'],Grailed:['grailed.com']};
export function listingURL(value,marketplace){
 const u=new URL(value);const host=u.hostname.toLowerCase().replace(/^www\./,'');
 if(u.protocol!=='https:'||u.username||u.password||u.port||!host.includes('.')||!/[a-z]{2,}$/.test(host)||/(^|\.)(localhost|local|internal|test|invalid)$/.test(host))throw Error('Use a public HTTPS listing link.');
 if(!MARKETPLACES.includes(marketplace)||marketplace!=='Other'&&!hosts[marketplace].includes(host))throw Error('The listing link must match the selected app.');
 if(marketplace==='eBay'){const id=u.pathname.match(/\/itm\/(?:[^/]+\/)?(\d{9,15})\/?$/)?.[1];if(!id)throw Error('Use an eBay item listing link.');return 'https://www.ebay.com/itm/'+id;}
 u.search='';u.hash='';return u.href;
}
export function validateReport(r,catalog,now=new Date()){
 if(!catalog.some(c=>c.id===r.toy_id&&!c.aliasOf&&c.series!=='Research queue'))throw Error('Choose the exact figure or variant.');
 if(!['sealed','complete','loose','unknown'].includes(r.condition))throw Error('Choose a condition.');
 if(!Number.isFinite(r.price)||r.price<=0||r.price>1000000||Math.abs(Math.round(r.price*100)-r.price*100)>0.00001)throw Error('Enter the sold price in USD, with at most two decimal places.');
 if(!/^\d{4}-\d{2}-\d{2}$/.test(r.sold_at)||!Number.isFinite(Date.parse(r.sold_at))||new Date(r.sold_at).toISOString().slice(0,10)!==r.sold_at||r.sold_at<'2000-01-01'||r.sold_at>now.toISOString().slice(0,10))throw Error('Enter a valid past sold date.');
 if((r.notes||'').length>1000)throw Error('Keep notes under 1,000 characters.');
 const source_url=listingURL(r.source_url,r.marketplace);if(source_url.length>2000)throw Error('Listing link is too long.');
 return {...r,source_url};
}
export function sourceLabel(row){return row.publicMarketplace?row.marketplace+' · Public sale':row.community?row.marketplace+' · Reviewed sale':'eBay';}
export function mergeApprovedSales(base,reports,catalog){
 const seen=new Set(base.map(r=>{try{return listingURL(r.url,r.marketplace||'eBay');}catch{return r.url;}}));const joined=[...base];
 for(const r of reports){if(r.status!=='approved')continue;try{const v=validateReport({...r,price:Number(r.price)},catalog);if(seen.has(v.source_url)){const existing=joined.findIndex(row=>{try{return listingURL(row.url,row.marketplace||'eBay')===v.source_url;}catch{return false;}});if(existing<0||joined[existing].dateBasis!=='found')continue;joined.splice(existing,1);}seen.add(v.source_url);joined.push({id:'community:'+r.id,toyId:r.toy_id,condition:r.condition,price:v.price,soldAt:r.sold_at,currency:'USD',verified:true,exactPrice:true,priceStatus:'exact',matchStatus:'reviewed',quantitySold:1,url:v.source_url,marketplace:r.marketplace,community:true,autographed:!!r.signed,title:r.marketplace+' community-reported sale',reviewNote:'Reviewed sale · '+r.marketplace});}catch{/* Reject malformed public feed records without affecting the static feed. */}}
 return joined;
}
