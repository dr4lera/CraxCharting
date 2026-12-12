import {readFile,writeFile,mkdir,rm,cp} from 'node:fs/promises';
import {resolve,dirname} from 'node:path';
import {fileURLToPath} from 'node:url';
export async function buildSite(output=resolve('_site')) {
 const root=fileURLToPath(new URL('../',import.meta.url));
 await rm(output,{recursive:true,force:true});await mkdir(output,{recursive:true});
 const seen=new Set();
 async function moduleFile(name){
  if(seen.has(name))return;seen.add(name);
  const source=await readFile(resolve(root,name),'utf8');
  await mkdir(dirname(resolve(output,name)),{recursive:true});await writeFile(resolve(output,name),source);
  for(const m of source.matchAll(/\b(?:from\s*|import\s*)['"](\.\/[^'"]+)['"]/g))await moduleFile(m[1].slice(2));
 }
 await moduleFile('app.js');await moduleFile('config.js');
 for(const file of ['index.html','style.css','assets','data'])await cp(resolve(root,file),resolve(output,file),{recursive:true});
 return [...seen];
}
if(process.argv[1]&&resolve(process.argv[1])===fileURLToPath(import.meta.url))console.log('Built browser files:',(await buildSite()).join(', '));
