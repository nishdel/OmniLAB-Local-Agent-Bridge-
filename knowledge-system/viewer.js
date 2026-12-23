'use strict';
let library;
const main=document.querySelector('main'), nav=document.querySelector('#results');
const fmt=x=>x?new Intl.DateTimeFormat('en-GB',{dateStyle:'medium',timeStyle:'short',timeZone:'Europe/Berlin'}).format(new Date(x))+' Europe/Berlin':'not recorded';
function el(tag,text,cls){const node=document.createElement(tag);if(text!==undefined)node.textContent=text;if(cls)node.className=cls;return node;}
function list(){
  const q=document.querySelector('#search').value.trim().toLowerCase(), project=document.querySelector('#project').value;
  const words=q.split(/\s+/).filter(Boolean);
  const rows=library.documents.filter(d=>(!project||d.source===project)&&words.every(w=>(d.title+' '+d.text).toLowerCase().includes(w)));
  nav.replaceChildren(el('p',`${rows.length} documents`, 'muted'));
  for(const doc of rows.slice(0,100)){
    const link=el('a',doc.title);link.href='#'+encodeURIComponent(doc.id);link.append(el('small',doc.project));
    if(q){const i=doc.text.toLowerCase().indexOf(words[0]);link.append(el('span',doc.text.slice(Math.max(0,i-40),i+140).replace(/[#`*]/g,''),'excerpt'));}
    nav.append(link);
  }
}
async function show(){
  const [id,anchor]=location.hash.slice(1).split('|').map(decodeURIComponent);
  const doc=library.documents.find(d=>d.id===(id||library.home))||library.documents[0];
  if(!doc){main.replaceChildren(el('h2','No complete source snapshots'),el('p','Check Sync status.'));return;}
  document.title=doc.title+' · Project library';
  main.replaceChildren(el('div',doc.project+' / '+doc.name,'eyebrow'));
  const article=el('article');article.innerHTML=doc.html;main.append(article);
  main.append(el('p',`Source ${doc.revision} · file SHA-256 ${doc.hash} · scanned ${fmt(doc.scanned)}. Scan time is not a test execution date.`, 'provenance'));
  if(window.mermaid){
    mermaid.initialize({startOnLoad:false,securityLevel:'strict',theme:'neutral',flowchart:{htmlLabels:false}});
    try{await mermaid.run({nodes:article.querySelectorAll('.mermaid')});}
    catch{main.prepend(el('p','A diagram could not render. Its source remains available.','error'));}
  }else if(article.querySelector('.mermaid')){
    main.prepend(el('p','The local diagram renderer did not load. Reload this page; diagram source remains available.','error'));
  }
  if(anchor)document.getElementById(anchor)?.scrollIntoView();else window.scrollTo(0,0);
}
function status(){
  main.replaceChildren(el('h2','Synchronization and coverage'),el('p','This offline view is derived from approved Markdown. OpenWiki generation, file staging and Open WebUI indexing have separate states.'));
  for(const s of library.statuses){
    const box=el('section');box.append(el('h3',s.title||s.id),el('p',`File staging: ${s.status}. Last successful scan: ${fmt(s.scanned)}.`),el('p',`Wiki regeneration: ${s.wiki||'not_run'}. Open WebUI indexing: ${s.indexing?.status||'not_configured'}. ${s.indexing?.reason||''}`));main.append(box);
  }
  main.append(el('p',`Viewer build: ${fmt(library.built)}. History and memories are never included in this viewer.`));
}
fetch('pages.json',{cache:'no-store'}).then(r=>{if(!r.ok)throw Error();return r.json();}).then(data=>{
  library=data;for(const s of library.statuses){const o=el('option',s.title||s.id);o.value=s.id;document.querySelector('#project').append(o);}
  document.querySelector('#search').addEventListener('input',list);document.querySelector('#project').addEventListener('change',list);document.querySelector('#status').addEventListener('click',status);window.addEventListener('hashchange',show);list();show();
}).catch(()=>main.replaceChildren(el('h2','Local snapshot unavailable'),el('p','Run the scoped scan and viewer build again. No cloud fallback is used.')));
