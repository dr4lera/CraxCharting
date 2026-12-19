import {isUpcoming} from './releases.js';
import {estimate,eligible,portfolio} from './market.js';
import {collectionRank} from './rarity.js';
export const itemKey=h=>[h.boxId,h.toyId,h.condition,!!h.signed].join('|');
export const freshState=()=>({version:1,wishlist:[],details:{},snapshots:[],events:[],sales:[],sharing:{boxIds:[],showValue:false,showCosts:false,showPhotos:false},lastHoldings:null});
export function priceConfidence(sales,toy,condition='sealed',now=Date.now()){
 const v=estimate(sales,toy,condition),rows=eligible(sales,toy.aliasOf||toy.id,condition,90,now),last=rows.at(-1)?.soldAt||v.reference?.soldAt;
 return {...v,label:v.basis==='market'?(rows.length>=10?'Strong recent evidence':rows.length>=3?'Some recent evidence':'Limited recent evidence'):v.basis==='research-average'?'Research average · '+v.reference.quantitySold+' sold':v.basis==='msrp'?'MSRP fallback':v.basis==='unpriced'?'No price evidence':'Reference only',count:rows.length,last,ageDays:last?Math.max(0,Math.floor((now-Date.parse(last))/86400000)):null};
}
export function setProgress(holdings,catalog,series=''){
 const rank=collectionRank(holdings,catalog),missing=new Set(rank.missingAll.map(c=>c.id)),items=catalog.filter(c=>c.format==='figure'&&!c.aliasOf&&c.series!=='Research queue'&&!isUpcoming(c)&&(!series||c.series===series));
 return {items,missing:items.filter(c=>missing.has(c.id)),owned:items.filter(c=>!missing.has(c.id)).length,total:items.length};
}
export function lotValue(rows,sales,catalog,cash=0){
 if(!Number.isFinite(cash)||cash<0||cash>1000000)throw Error('Enter a valid cash amount.');
 let total=cash,unpriced=0,references=0;const items=rows.map(r=>{const c=catalog.find(c=>c.id===r.toyId);if(!c||!['sealed','complete','loose'].includes(r.condition)||!Number.isInteger(r.quantity)||r.quantity<1||r.quantity>999)throw Error('Choose a figure, condition and quantity from 1 to 999.');const v=estimate(sales,c,r.condition);if(v.price===null)unpriced+=r.quantity;else total+=v.price*r.quantity;if(v.basis!=='market')references+=r.quantity;return {...r,...v,name:c.name};});return {items,total,unpriced,references,cash};
}
export function wishlistHits(wishlist,listings,catalog,sales){return wishlist.flatMap(w=>listings.filter(l=>l.toyId===(catalog.find(c=>c.id===w.toyId)?.aliasOf||w.toyId)&&l.buyNow&&Number.isFinite(l.price)&&Number.isFinite(l.shipping)&&l.price+l.shipping<=w.target).map(l=>({...l,total:l.price+l.shipping,target:w.target}))).sort((a,b)=>a.total-b.total);}
export function saleResult(s){for(const k of ['price','fees','shipping','cost'])if(!Number.isFinite(s[k])||s[k]<0||s[k]>1000000)throw Error('Enter valid non-negative amounts.');if(!Number.isInteger(s.quantity)||s.quantity<1||s.quantity>999)throw Error('Enter a valid quantity.');return {...s,net:s.price-s.fees-s.shipping,profit:s.price-s.fees-s.shipping-s.cost*s.quantity};}
export function observeCollection(state,holdings,sales,catalog,now=new Date().toISOString()){
 const next=structuredClone(state),current=holdings.map(h=>({...h})),prior=next.lastHoldings;
 if(prior){const keys=new Set([...prior,...current].map(itemKey));for(const key of keys){const before=prior.find(h=>itemKey(h)===key),after=current.find(h=>itemKey(h)===key),delta=(after?.quantity||0)-(before?.quantity||0);if(delta)next.events.push({id:crypto.randomUUID(),at:now,toyId:(after||before).toyId,delta,kind:delta>0?'Added':'Removed',boxId:(after||before).boxId,cost:after?.cost??before?.cost??0});}}
 const p=portfolio(current,sales,catalog),last=next.snapshots.at(-1),signature=JSON.stringify(current.map(h=>[itemKey(h),h.quantity,h.cost]).sort());
 if(!last||last.signature!==signature||last.total!==p.total||last.at.slice(0,10)!==now.slice(0,10)){
  let flow=0;if(last){const before=last.holdings||[];for(const key of new Set([...before,...current].map(itemKey))){const a=before.find(h=>itemKey(h)===key),b=current.find(h=>itemKey(h)===key),h=b||a,v=estimate(sales,catalog.find(c=>c.id===h.toyId)||{id:h.toyId},h.condition);flow+=((b?.quantity||0)-(a?.quantity||0))*(v.price||0);}}
  next.snapshots.push({at:now,total:p.total,cost:p.cost,units:p.units,unpriced:p.unpriced,flow,marketChange:last?p.total-last.total-flow:0,signature,holdings:current});
 }
 next.lastHoldings=current;next.events=next.events.slice(-1000);next.snapshots=next.snapshots.slice(-730);return next;
}
export function publicProjection({name,holdings,details,sharing,boxes}){
 const chosen=new Set(sharing.boxIds||[]);return {name:String(name||'Collector').slice(0,60),showValue:!!sharing.showValue,showCosts:!!sharing.showCosts,items:holdings.filter(h=>chosen.has(h.boxId)).map(h=>{const d=details[itemKey(h)]||{};return {toyId:h.toyId,condition:h.condition,quantity:h.quantity,signed:!!h.signed,box:boxes.find(b=>b.id===h.boxId)?.name||'',...(sharing.showCosts?{cost:h.cost}:{}),openToTrade:!!d.openToTrade,...(sharing.showPhotos&&/^data:image\/(png|jpeg|webp);base64,[A-Za-z0-9+/=]+$/.test(d.photo||'')?{photo:d.photo}:{})};})};
}
