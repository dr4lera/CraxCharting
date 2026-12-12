export const CONDITIONS=['sealed','complete','loose'];
export function eligible(sales,id,condition,days=90,now=Date.now()) {
 return sales.filter(s=>s.toyId===id&&s.condition===condition&&s.currency==='USD'&&s.verified===true&&s.exactPrice===true&&Number.isFinite(s.price)&&s.price>0&&Date.parse(s.soldAt)<=now&&Date.parse(s.soldAt)>=now-days*86400000).sort((a,b)=>Date.parse(a.soldAt)-Date.parse(b.soldAt));
}
export function value(sales,id,condition,days=90,now=Date.now()) {
 const rows=eligible(sales,id,condition,days,now),p=rows.map(s=>s.price).sort((a,b)=>a-b),n=p.length;
 return {price:n?(p[Math.floor(n/2)]+p[Math.floor((n-1)/2)])/2:null,count:n,last:rows.at(-1)?.soldAt??null,rows};
}
export function portfolio(holdings,sales){let total=0,unpriced=0,units=0,cost=0,pricedCost=0;for(const h of holdings){const v=value(sales,h.toyId,h.condition);units+=h.quantity;cost+=h.cost*h.quantity;if(v.price===null)unpriced+=h.quantity;else{total+=v.price*h.quantity;pricedCost+=h.cost*h.quantity;}}return{total,unpriced,units,cost,pricedCost,gain:total-pricedCost};}
