// Exact-root adapter to OpenWiki 0.7.2's own workspace manager persistence.
// No filesystem discovery, provider call or hand-written registry schema.
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {readFile,writeFile,mkdir} from 'node:fs/promises';
const here=path.dirname(fileURLToPath(import.meta.url));
Object.assign(process.env,{OPENWIKI_CONFIG_DIR:path.join(here,'.local','openwiki-state'),OPENWIKI_TELEMETRY_DISABLED:'1',DO_NOT_TRACK:'1',LANGSMITH_TRACING:'false',LANGCHAIN_TRACING_V2:'false'});
const version=JSON.parse(await readFile(path.join(here,'tools/openwiki/node_modules/openwiki/package.json'),'utf8')).version;
if(version!=='0.7.2') throw Error('Review the workspace adapter before upgrading');
const {readWikiWorkspaceRegistry,workspaceDrafts,saveWikiWorkspaces}=await import('./tools/openwiki/node_modules/openwiki/dist/linking/wiki-workspaces.js');
const approved=JSON.parse(await readFile(path.join(here,'.local','registry.json'),'utf8'));
const roots=[];
for(const source of approved.sources) {
  if(!source.clients.includes('cloud-codex') || !source.cloud_clients.includes('cloud-codex')) continue;
  try {
    const last=JSON.parse(await readFile(path.join(source.root,'openwiki','.last-update.json'),'utf8'));
    if(last.status==='complete') roots.push(source.root);
  } catch(error) {if(error.code!=='ENOENT') throw error;}
}
const previous=await readWikiWorkspaceRegistry();
await mkdir(path.join(here,'.local','backups'),{recursive:true});
await writeFile(path.join(here,'.local','backups','wiki-workspaces-before-'+Date.now()+'.json'),JSON.stringify(previous,null,2));
const drafts=workspaceDrafts(previous);
const name='Approved local documentation';
const prior=drafts.find(d=>d.name===name);
if(prior) prior.roots=roots;else drafts.push({name,roots});
const result=await saveWikiWorkspaces(drafts);
console.log(JSON.stringify({workspace:name,wikis:roots.length,workspaces:result.workspaces.length}));
