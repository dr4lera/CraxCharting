import {buildSEO} from './seo.mjs';
import {readFile,writeFile,mkdir,rm,cp} from 'node:fs/promises';
import {resolve,dirname} from 'node:path';
import {createHash} from 'node:crypto';
import {fileURLToPath} from 'node:url';
export async function buildSite(output=resolve('_site'),{refreshSEO=false}={}) {
 const root=fileURLToPath(new URL('../',import.meta.url));
 const hash=createHash('sha256');for(const file of ['index.html','style.css','app.js','badges.js','releases.js','collection-image.js','collection-image-ui.js','collector.js','collector-ui.js','config.js','collection.js','listings.js','market.js','community.js','rarity.js','marketplace.js','data/marketplace-sales.json','assets/crax-rank-face.svg','data/catalog.json','data/sales.json','data/listings.json'])hash.update(await readFile(resolve(root,file)));const version=hash.digest('hex').slice(0,12);
 await rm(output,{recursive:true,force:true});await mkdir(output,{recursive:true});
 const seen=new Set();
 async function moduleFile(name){
  if(seen.has(name))return;seen.add(name);
  const source=await readFile(resolve(root,name),'utf8');
  await mkdir(dirname(resolve(output,name)),{recursive:true});await writeFile(resolve(output,name),source.replace(/(\bfrom\s*|\bimport\s*)(['"])(\.\/[^'"]+\.js)\2/g,(_,prefix,quote,path)=>prefix+quote+path+'?v='+version+quote).replace(/fetch\((['"])(data\/[^'"]+\.json)\1\)/g,(_,quote,path)=>'fetch('+quote+path+'?v='+version+quote+')'));
  for(const m of source.matchAll(/\b(?:from\s*|import\s*)['"](\.\/[^'"]+)['"]/g))await moduleFile(m[1].slice(2));
 }
 await moduleFile('app.js');await moduleFile('config.js');
 for(const file of ['index.html','style.css','assets','data'])await cp(resolve(root,file),resolve(output,file),{recursive:true});
 const html=await readFile(resolve(output,'index.html'),'utf8');await writeFile(resolve(output,'index.html'),html.replace(/(src|href)="(app.js|config.js|style.css)"/g,(_,attr,file)=>attr+'="'+file+'?v='+version+'"'));
 let seoOptions={};if(refreshSEO){try{const response=await fetch('https://fwdww91qqb.apps.bot-hosting.cloud/laptop-feed.json',{signal:AbortSignal.timeout(10000)});if(!response.ok)throw Error('Live feed unavailable');seoOptions.liveFeed=await response.json();}catch{seoOptions.omitSales=true;}}
 await buildSEO(root,output,seoOptions);
 return [...seen];
}
if(process.argv[1]&&resolve(process.argv[1])===fileURLToPath(import.meta.url))console.log('Built browser files:',(await buildSite(resolve('_site'),{refreshSEO:true})).join(', '));
