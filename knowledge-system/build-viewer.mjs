// Offline fallback for the same approved Markdown. No agent or inference API.
import fs from 'node:fs/promises';
import path from 'node:path';
import crypto from 'node:crypto';
import {pathToFileURL, fileURLToPath} from 'node:url';
const here = path.dirname(fileURLToPath(import.meta.url));
const [registryPath, statePath, outputPath] = process.argv.slice(2);
if (!registryPath || !statePath || !outputPath || !process.env.MARKED_MODULE || !process.env.MERMAID_ASSET) {
  throw new Error('Usage: MARKED_MODULE and MERMAID_ASSET set; node build-viewer.mjs registry state output');
}
const {marked} = await import(pathToFileURL(process.env.MARKED_MODULE));
const registry = JSON.parse(await fs.readFile(registryPath, 'utf8'));
const escape = x => String(x).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
const sha = x => crypto.createHash('sha256').update(x).digest('hex');
const documents = [], statuses = [];
for (const source of registry.sources) {
  if (!source.clients.includes('owner') || !source.viewer) continue;
  let receipt;
  try {receipt = JSON.parse(await fs.readFile(path.join(statePath, `${source.id}.json`), 'utf8'));}
  catch {statuses.push({id:source.id, status:'not_scanned'}); continue;}
  statuses.push({id:source.id, title:source.title, status:receipt.status, scanned:receipt.last_successful_scan,
    revision:receipt.source_revision, indexing:receipt.indexing, wiki:receipt.wiki_regeneration});
  if(receipt.status !== 'staged') continue; // Never quietly serve stale snapshots.
  for (const [name, hash] of Object.entries(receipt.documents)) {
    const raw = await fs.readFile(path.join(receipt.generation, 'docs', name));
    if(sha(raw) !== hash) throw new Error('Snapshot integrity failed');
    const text = raw.toString('utf8').replace(/^\uFEFF/, '').replace(/^---\r?\n[\s\S]*?\r?\n---\r?\n/, '');
    documents.push({id:`${source.id}/${name}`, project:source.title, source:source.id, name, hash,
      title:name.startsWith('openwiki/') && name.endsWith('index.md') ? 'Wiki index · '+name.slice(9,-8).replace(/\/$/,'').replaceAll('/',' / ') : (text.match(/^#\s+(.+)$/m)?.[1] || name), text, scanned:receipt.last_successful_scan,
      revision:receipt.source_revision});
  }
}
const ids = new Set(documents.map(d=>d.id));
for(const doc of documents) {
  const renderer = new marked.Renderer();
  renderer.html = token => escape(token.text); // No executable source HTML.
  renderer.image = token => `<span class="omitted">[Image excluded from this text-only source scope: ${escape(token.text)}]</span>`;
  renderer.link = function(token) {
    const label = this.parser.parseInline(token.tokens);
    const href=token.href;
    if (/^https:\/\//i.test(href)) return `<a href="${escape(href)}" rel="noopener noreferrer" target="_blank">${label} ↗</a>`;
    if (/^[a-z]+:|^\/\//i.test(href)) return label;
    const [name, anchor] = href.split('#');
    const dest = name ? path.posix.normalize(path.posix.join(path.posix.dirname(doc.id), name)) : doc.id;
    return ids.has(dest) ? `<a href="#${encodeURIComponent(dest)}${anchor ? '|'+encodeURIComponent(anchor) : ''}">${label}</a>`
      : `<span title="Reference outside approved viewer scope: ${escape(href)}">${label} [source reference]</span>`;
  };
  const counts = new Map();
  renderer.heading = function(token) {
    const base=token.text.replace(/[`*_]/g,'').toLowerCase().replace(/[^\p{L}\p{N}\s_-]/gu,'').replace(/\s/g,'-');
    const n=counts.get(base)||0; counts.set(base,n+1);
    return `<h${token.depth} id="${escape(base+(n?'-'+n:''))}">${this.parser.parseInline(token.tokens)}</h${token.depth}>`;
  };
  renderer.code = token => token.lang === 'mermaid'
    ? `<figure><pre class="mermaid">${escape(token.text)}</pre><details><summary>Diagram source</summary><pre>${escape(token.text)}</pre></details></figure>`
    : `<pre><code>${escape(token.text)}</code></pre>`;
  doc.html=marked.parse(doc.text,{renderer});
}
await fs.mkdir(outputPath,{recursive:true});
async function publishAsset(source,destination){
  const raw=await fs.readFile(source);
  try{if(sha(await fs.readFile(destination))===sha(raw))return;}catch(error){if(error.code!=='ENOENT')throw error;}
  // Readers must never observe a truncated script while a documentation build runs.
  await fs.writeFile(destination+'.tmp',raw);await fs.rename(destination+'.tmp',destination);
}
await publishAsset(process.env.MERMAID_ASSET,path.join(outputPath,'mermaid.min.js'));
for(const file of ['viewer.html','viewer.js','viewer.css']) await publishAsset(path.join(here,file),path.join(outputPath,file==='viewer.html'?'index.html':file));
const pagesPath=path.join(outputPath,'pages.json');
await fs.writeFile(pagesPath+'.tmp',JSON.stringify({built:new Date().toISOString(), home:registry.home, statuses, documents}));
await fs.rename(pagesPath+'.tmp',pagesPath);
await fs.writeFile(path.join(outputPath,'build.json'),JSON.stringify({built:new Date().toISOString(),pages:documents.length,
  kind:'offline fallback; OpenWiki lifecycle status reported separately',mermaid_sha256:sha(await fs.readFile(process.env.MERMAID_ASSET)),
  renderer:'marked 17.0.5',network:'local assets only; external links require a deliberate click'},null,2));
console.log(JSON.stringify({pages:documents.length,output:path.resolve(outputPath)}));
