// Uses the pinned installer's managed transaction and receipt. The public CLI
// assumes a global `openwiki` command; this small adapter supplies a local one.
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {readFile, mkdir, writeFile} from 'node:fs/promises';
const here=path.dirname(fileURLToPath(import.meta.url));
const pkg=JSON.parse(await readFile(path.join(here,'tools/openwiki/node_modules/openwiki/package.json'),'utf8'));
if(pkg.version!=='0.7.2') throw Error('Review installer compatibility before changing the pinned version');
const {HostIntegrationInstaller}=await import('./tools/openwiki/node_modules/openwiki/dist/integrations/install/installer.js');
const {HOST_TARGETS}=await import('./tools/openwiki/node_modules/openwiki/dist/integrations/install/registry.js');
const [action='status',root=path.dirname(here)]=process.argv.slice(2);
if(!['install','status','uninstall'].includes(action)) throw Error('Use install, status or uninstall [project path]');
const installer=new HostIntegrationInstaller();
const options={scope:'project',root:path.resolve(root),mcpServerCommand:{command:process.execPath,args:[path.join(here,'openwiki-host.mjs')]}};
if(action==='install') {
  const workflows=path.join(options.root,'.github','workflows');
  await mkdir(workflows,{recursive:true});
  try { await writeFile(path.join(workflows,'openwiki-update.yml'),await readFile(path.join(here,'openwiki-disabled-workflow.yml')), {flag:'wx'}); }
  catch(error) { if(error.code!=='EEXIST') throw error; }
}
console.log(JSON.stringify(await installer[action](HOST_TARGETS.codex,options),null,2));
