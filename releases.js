// Release dates are calendar dates in the shop's US Eastern audience timezone.
export function isUpcoming(toy,now=Date.now()){
 if(Number.isFinite(Date.parse(toy.releaseAt)))return Number(now)<Date.parse(toy.releaseAt);
 if(!/^\d{4}-\d{2}-\d{2}$/.test(toy.releaseDate||''))return false;
 const today=new Intl.DateTimeFormat('en-CA',{timeZone:'America/New_York',year:'numeric',month:'2-digit',day:'2-digit'}).format(now);
 return toy.releaseDate>today;
}
export function releaseNote(toy,now=Date.now()){
 if(!toy.releaseDate)return '';
 const day=new Date(toy.releaseDate+'T12:00:00Z').toLocaleDateString('en-US',{timeZone:'UTC',month:'long',day:'numeric',year:'numeric'});
 return `${isUpcoming(toy,now)?'Upcoming drop':'Release date'}: ${day}${Number.isFinite(Date.parse(toy.releaseAt))?' at '+new Date(toy.releaseAt).toLocaleTimeString('en-US',{timeZone:'America/New_York',hour:'numeric',minute:'2-digit'})+' Eastern':''}.${toy.chaseStatus==='unrevealed'?' Chase variant has not been revealed.':''}`;
}

export function releasedCatalog(catalog,now=Date.now()){return catalog.filter(c=>!isUpcoming(c,now));}
export function releasedHoldings(holdings,catalog,now=Date.now()){const byId=new Map(catalog.map(c=>[c.id,c]));return holdings.filter(h=>{const toy=byId.get(h.toyId);return !toy||!isUpcoming(byId.get(toy.aliasOf)||toy,now);});}
