export function validateFeed(feed,catalog){
 if(!feed||!Array.isArray(feed.sales))throw Error('Expected {sales: [...]}');
 const known=new Set(catalog.map(c=>c.id)),ids=new Set();
 for(const s of feed.sales){
  if(typeof s.id!=='string'||!s.id.trim()||ids.has(s.id))throw Error('Missing or duplicate sale id');ids.add(s.id);
  if(!known.has(s.toyId))throw Error('Unknown toyId: '+s.toyId);
  if(!['sealed','complete','loose','unknown'].includes(s.condition))throw Error('Invalid condition');
  if(s.currency!=='USD'||s.verified!==true||typeof s.exactPrice!=='boolean')throw Error('Expected a confirmed sold record in USD with explicit price verification');
  if(s.exactPrice){if(!Number.isFinite(s.price)||s.price<=0)throw Error('Exact sale price must be positive');}
  else if(s.price!==null)throw Error('Unknown accepted prices must be null, never an asking price');
  if(s.priceStatus==='hidden_offer'&&s.exactPrice)throw Error('Hidden offers cannot have a verified exact price');
  if(!Number.isFinite(Date.parse(s.soldAt))||Date.parse(s.soldAt)>Date.now())throw Error('Invalid sold date');
  if(s.shipping!==null&&(!Number.isFinite(s.shipping)||s.shipping<0))throw Error('Shipping must be a nonnegative number or null');
  const url=new URL(s.url);if(url.protocol!=='https:'||!['ebay.com','www.ebay.com'].includes(url.hostname)||!(url.pathname.startsWith('/itm/')||(url.pathname==='/sh/research'&&s.evidenceType==='eBay Product Research')))throw Error('Expected an HTTPS eBay item URL');
 }
}
