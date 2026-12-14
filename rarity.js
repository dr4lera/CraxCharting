export const TIERS=[
 {id:'newbie',name:'Newbie',finish:'stone',rule:'Start your collection.'},
 {id:'owner',name:'Crax Owner',finish:'bronze',rule:'Own 1 figure.'},
 {id:'head',name:'Crax Head',finish:'silver',rule:'Own 4 figures or 1 rare figure.'},
 {id:'collector',name:'Crax Collector',finish:'gold',rule:'Own 8 figures or 2 rare figures.'},
 {id:'rare',name:'Rare Crax',finish:'platinum',rule:'Own every indexed /50 and /150 figure, plus Sit n Smile Silver.'},
 {id:'god',name:'Crax God',finish:'crystal',rule:'Own every indexed figure and variant.'}
];
export function collectionRank(holdings,catalog){
 const figures=catalog.filter(c=>c.format==='figure'&&!c.aliasOf&&c.series!=='Research queue'),byId=new Map(catalog.map(c=>[c.id,c])),owned=new Map();
 function add(id,quantity,condition){const toy=byId.get(id);if(!toy)return;if(toy.aliasOf){add(toy.aliasOf,quantity,condition);return;}if(figures.some(c=>c.id===id))owned.set(id,(owned.get(id)||0)+quantity);else if(toy.format==='bundle'&&toy.galleryIds&&['complete','loose'].includes(condition))for(const member of new Set(toy.galleryIds))add(member,quantity,condition);}
 for(const h of holdings)if(Number.isInteger(h.quantity)&&h.quantity>0)add(h.toyId,h.quantity,h.condition);
 const rare=c=>c.id==='sns2-silver'||Number.isInteger(c.productionRun)&&c.productionRun>0&&c.productionRun<=150;
 const required=figures.filter(c=>c.id==='sns2-silver'||c.productionRun===50||c.productionRun===150),missingRare=required.filter(c=>!owned.has(c.id)),missingAll=figures.filter(c=>!owned.has(c.id));
 const units=[...owned.values()].reduce((a,b)=>a+b,0),rareUnits=figures.filter(rare).reduce((n,c)=>n+(owned.get(c.id)||0),0);
 let index=units?1:0;if(units>=4||rareUnits>=1)index=2;if(units>=8||rareUnits>=2)index=3;if(required.length&&!missingRare.length)index=4;if(figures.length&&!missingAll.length)index=5;
 return {...TIERS[index],index,units,rareUnits,unique:owned.size,total:figures.length,rareOwned:required.length-missingRare.length,rareTotal:required.length,missingRare,missingAll,next:TIERS[index+1]||null};
}
