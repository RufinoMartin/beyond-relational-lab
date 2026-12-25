// Data view: a projection of the checked rows, not a second eligibility engine.
const dataCases=['T03','T05','T04'];
let guidedVisit=null;
let dataState=['T03','meaning'], pinned='document', lastReader=null;
function rememberReader(){lastReader={id,lens,page,resume};if(page!=='explore')guidedVisit=lastReader}
function changeData(key,layer){
 if(dialog.open)dialog.close();
 const hash=`#data/${key}/${layer}`;
 if(location.hash===hash)render();else location.hash=hash;
}
function changeMode(mode){
 if(mode==='scale'){if(dialog.open)dialog.close();location.hash='#scale';window.scrollTo(0,0);return}
 if(mode==='data'){
  if(!['data','scale'].includes(page)&&dataCases.includes(id))dataState[0]=id;
  changeData(...dataState);window.scrollTo(0,0);return;
 }
 if(['data','scale'].includes(page)){
  if(mode==='guided'){
   if(!guidedVisit)return go('T01','network','');
   return go(guidedVisit.id,guidedVisit.lens,guidedVisit.page);
  }
  if(lastReader?.id===id){
   const r=lastReader,anchor=r.page==='explore'?r.resume:r.page;
   if(anchor){if(dialog.open)dialog.close();location.hash=`#${id}/${r.lens}/explore/${anchor}`;window.scrollTo(0,0);return}
  }
  return go(id,lastReader?.id===id?lastReader.lens:'network','explore');
 }
 if(mode==='guided'&&page==='explore')return resume||guidedVisit?go(id,lens,resume):go('T01','network','');
 if(mode==='explore'&&page!=='explore')return go(id,lens,'explore');
 if(dialog.open)dialog.close();
}
function modeIndex(){
 return `<div class="modeIndex">${[['data','Data view','Compare the database rows with the business model.'],['explore','Explore','Inspect a recorded case and change the evidence.'],['guided','Guided','Follow the order through six decisions and investigations.'],['scale','At scale','Run the same decision across 50 disruptions.']].map(([mode,label,text])=>`<button class="choice" data-mode="${mode}"><span><b>${label}</b><small>${text}</small></span>${svg('go')}</button>`).join('')}</div>`;
}
const dataModels=['site','approval','document'];
function example(){
 const a=facts('Q-077'),r=facts('M');
 const check=k=>s.routes.M.tests.find(t=>t.rule_id===k);
 const proof=check('R-PROOF'), validity=check('R-DATES');
 const documentId=proof.operands.selected_document_ids[0];
 return {a,r,proof,validity,d:documentId?facts(documentId):null};
}
// Orthographic blueprint symbols share the plinth and projection of the supply map.
function blueprint(type,missing){
 if(type==='site')return object('my');
 let mesh='';
 for(let j=1;j<14;j++){
  let dx=j*7,dy=j*3.35;
  mesh+=`<path d="M${-98+dx} ${12-dy}l98 47 M${98-dx} ${12-dy}l-98 47"/>`;
 }
 const deck=`<path d="M-98 12v8L0 67l98-47v-8L0 58Z" fill="#163042" stroke="#698b9a"/><path d="M-98 12 0-35 98 12 0 59Z" fill="#102532" stroke="#86aaba"/><g stroke="#335264" stroke-width=".65">${mesh}</g><path d="M-98 14l28 13M98 14 70 27" stroke="var(--signal)" stroke-width="2"/><path d="M0 59v8" stroke="#95b8c8"/>`;
 let item='';
 if(type==='approval'){
  let ticks='';for(let i=0;i<48;i++)ticks+=`<path transform="rotate(${i*7.5})" d="M0 -39v${i%4===0?5:2}"/>`;
  item=`<g transform="matrix(1 .32 0 1 0 -50)"><path d="M-31 16 -43 89 -18 76 -3 95 0 35 9 95 25 78 42 85 31 12Z" fill="#27495c" stroke="#98becd"/><path d="M-23 40 -32 79M-15 41 -19 69M18 41 23 70M26 38 34 76" stroke="#6793a9"/><circle cx="9" cy="-6" r="49" fill="#1c3948" stroke="#bbdce7"/><circle cx="5" cy="-3" r="49" fill="#31576a" stroke="#7c9baa"/><circle r="49" fill="#122b39" stroke="#d3edf5" stroke-width="1.6"/><circle r="44" fill="none" stroke="#86aabc"/><g stroke="#9cc5d4">${ticks}</g><circle r="31" stroke="var(--signal)" fill="#183342"/><path d="M0-23 20-15V-2Q18 13 0 23Q-18 13-20-2V-15Z" stroke="var(--signal)" fill="#274756"/><path d="m-10-2 7 8 14-15" stroke="var(--signal)" stroke-width="3.4" fill="none"/></g>`;
 }else{
  const paper='M-40 -100H19L42 -77V18H-40Z';
  const lines=Array.from({length:6},(_,i)=>`<path d="M-28 ${-53+i*7}h${i===5?34:55}"/>`).join('');
  item=`<g transform="matrix(1 .38 0 1 -4 1)" ${missing?'stroke-dasharray="5 5"':''}><path d="${paper}" transform="translate(12 -7)" stroke="#9fc3d0" fill="#163444"/><path d="${paper}" transform="translate(6 -3.5)" stroke="#98bfcd" fill="#345566"/><path d="${paper}" fill="#193949" stroke="${missing?'var(--maybe)':'#d7f5ff'}" stroke-width="1.6"/><path d="M19-100V-77H42Z" stroke="#b8d9e3" fill="#60849a"/>${missing?'<text x="0" y="-22" text-anchor="middle" fill="var(--maybe)" font-size="49" stroke="none">?</text>':`<path d="M-28-84H4M-28-77H-5" stroke="var(--signal)" stroke-width="2.6"/><path d="M-28-65H28" stroke="#85aebe"/><g stroke="#a7cdda">${lines}</g><path d="M-27 6q8-17 5-6t9-2q-1 8 10 1" fill="none" stroke="#dcecf1"/><circle cx="22" cy="-1" r="10" fill="#102a36" stroke="var(--signal)"/><path d="m17-1 4 4 6-8" stroke="var(--signal)" fill="none" stroke-width="1.8"/>`}</g>`;
 }
 return `<svg class="model" aria-hidden="true" viewBox="-112 -130 224 206" stroke-linejoin="round" stroke-linecap="round">${deck}${item}</svg>`;
}
function schemaRows(){
 const {a,r,d}=example();
 return [
  ['route',[['route_id',r.route_id],['candidate_site_id',r.candidate_site_id],['component_part_id',r.component_part_id],['destination_plant_id',r.destination_plant_id]]],
  ['approval_assertion',[['route_id',a.route_id],['site_id',a.site_id],['part_id',a.part_id],['approval_id',a.approval_id]]],
  ['document',d?[['approval_id',d.approval_id],['document_id',d.document_id],['issued_date',d.issued_date],['source_record_id',d.source_record_id]]:[]]
 ];
}
function dataGraphic(){
 const {a,r,d,validity}=example(),typed=resume==='meaning';
 const nodes=[['Factory',r.candidate_site_id,'Malaysia'],['Approval',a.approval_id,`${a.part_id} for ${a.plant_id}`],['Evidence',d?.document_id||'Missing',d?'Quality record':'No match']];
 return `<div class="mapGrid ${typed?'typed':'keys'} ${d?'':'noDoc'}">${schemaRows().map(([name,items],i)=>{
  const key=dataModels[i], [kind,code,note]=nodes[i];
  const state=i===2&&!d?'gap':i===1&&validity.outcome==='fail'?'lapsed':'';
  return `<div class="column ${state}" data-column="${key}">
   <button class="concept" data-inspect="${key}" aria-pressed="${pinned===key}" aria-label="${kind} ${code}: ${note}" data-tip="${['The plant offering this part, not the company that owns it.','The permission applies to one site, component, destination and time window.','Look for a Quality record linked to this exact approval.'][i]}">${typed?blueprint(key,!d):`<div class="keyForm"><b>${name}</b><span>${['route_id','approval_id','document_id'][i]}</span></div>`}<span class="nodeTitle">${typed?kind:code} <b>${typed?code:''}</b></span><span class="nodeNote">${typed?note:['Supply route M',a.authority,d?'Quality system':'No matching row'][i]}</span></button>
   <div class="drop" aria-hidden="true"></div>
   <button class="recordTile" data-inspect="${key}" aria-pressed="${pinned===key}"><span class="dbTitle">${svg('table')}<span class="fullField">${name}</span><span class="shortField">${i===1?'approval':name}</span></span>${items.length?items.map(([k,v])=>`<span class="pair ${k==='approval_id'?'matchB':k==='route_id'?'matchA':''}"><span title="${k}"><span class="fullField">${k}</span><span class="shortField">${({candidate_site_id:'site',destination_plant_id:'plant',component_part_id:'part',source_record_id:'source',approval_id:'approval',document_id:'document',issued_date:'issued'})[k]||k}</span></span><b>${esc(v)}</b></span>`).join(''):`<span class="noMatch">No row for<br>approval_id = ${a.approval_id}</span>`}</button>
  </div>`}).join('')}${[0,1].map(i=>`<div class="relation rel${i}" aria-hidden="true"><span>${typed?['requires','backed by'][i]:['route_id','approval_id'][i]}</span><i></i></div>`).join('')}</div>`;
}
function inspectNode(key){
 const advance=document.activeElement?.classList.contains('traceButton');
 pinned=key;
 for(const el of all('[data-inspect]'))el.setAttribute('aria-pressed',el.dataset.inspect===key);
 for(const col of all('[data-column]'))col.classList.toggle('marked',col.dataset.column===key);
 const {a,r,d,validity}=example(),expired=validity.outcome==='fail';
 const meaning=resume==='meaning';
 const text={
  site:['Which supplier?',meaning?`Start with ${r.candidate_site_id}, the Malaysian factory offering part ${r.component_part_id} to plant ${r.destination_plant_id}. Approval must cover this site, not just the company that owns it.`:`Start with route ${r.route_id}. Match route_id to approval_assertion, then check the site, part and destination. A matching name alone won’t do.`,'M','Find its approval','approval'],
  approval:[expired?'Approval expired':`Approval ${a.approval_id}`,meaning?`Quality approved ${a.site_id} for ${a.part_id} at ${a.plant_id}. The last valid day was 31 January. ${expired?'The decision is a day too late, even with the document.':'This policy checks approval when you decide, not when the parts arrive.'}`:`The matching row gives you approval_id = ${a.approval_id}. Join document on this key. Keep the approval even if no document matches.`,'Q-077','Find the document','document'],
  document:[d?`Document ${d.document_id}`:'Proof missing',!d?`Approval ${a.approval_id} still exists. There’s no matching document in Quality. Ask for proof of this approval. The model can identify the gap, but it can’t recover a missing file.`:expired?`The document still exists. Approval ${a.approval_id} ended on 1 February, so finding the document no longer qualifies the factory.`:meaning?`The factory ID isn’t on the document. Follow ${a.site_id} to approval ${a.approval_id}, then look for that approval ID in Quality. It leads to this record.`:`Match document.approval_id to ${a.approval_id}. The row gives you ${d.document_id} and its location. SQL can do this lookup without an ontology.`,d?.document_id,'Trace from the factory','site']
 }[key];
 $('#inspector').innerHTML=`<div class="coLabel">${meaning?'Business meaning':'Relational lookup'} · ${two(dataModels.indexOf(key)+1)} / 03</div><h2>${text[0]}</h2><p>${text[1]}</p><button class="locator" data-pop="dataRecord">${esc(key==='document'?d?.locator||'Inspect missing evidence':s.rows[text[2]].locator)} ${svg('open')}</button><div class="outcomeLine"><span>Order ${s.context.order_id}</span><b class="${s.routes.M.verdict}">${labels[s.rule.outcome]}</b></div><button class="traceButton" data-inspect="${text[4]}">${text[3]} ${svg('go')}</button>`;
 if(advance && !$('#inspector').hidden)$('#inspector .traceButton').focus({preventScroll:true});
}
function renderData(){
 dataState=[id,resume];document.title='What an ontology adds · Beyond Relational';
 const {d,a}=example();
 const was=document.activeElement,focusKey=was?.dataset.layer?'layer':was?.dataset.demo?'demo':null;
 $('#dataView').innerHTML=`<div class="dataIntro"><div class="spread"><span class="eyebrow"><b>Rufino Martin</b><i></i>Knowledge engineering</span><span class="dataMeta">Synthetic case · Recorded replay</span></div>
 <h1>What an <em>ontology</em> adds</h1>
 <p>SQL can join the records. An ontology defines <strong>what the links mean</strong>, so every team can follow the same path from a factory to the document that proves its approval.</p></div>
 <div class="dataControls"><div class="seg" role="group" aria-label="Data representation">${[['tables','Tables only'],['meaning','Tables + ontology']].map(([k,l])=>`<button data-layer="${k}" aria-pressed="${resume===k}">${l}</button>`).join('')}</div>
 <div class="seg tests" role="group" aria-label="Evidence replay">${[['T03','Valid proof'],['T05','Missing file'],['T04','Expired approval']].map(([k,l])=>`<button data-demo="${k}" aria-pressed="${id===k}">${l}</button>`).join('')}</div></div>
 <div class="dataStage"><div class="graphic"><div class="spread figTop"><span class="coLabel">${resume==='meaning'?'Shared model · Select an object':'Join path · Match the keys'}</span><span class="coLabel">${date(s.context.as_of)}</span></div>${dataGraphic()}<div class="spread figLow"><span><span class="fullField">Selected fields · Route M</span><span class="shortField">Short labels · M</span></span><button data-pop="joins">How the keys match ${svg('open')}</button></div></div><section id="inspector" aria-label="Selected record" aria-live="polite"></section></div>
 <div class="dataVerdict"><div><span class="coLabel">Where it pays off</span><h2>SQL can find the same document.</h2><p>For one report, a join may be enough. When purchasing, quality and an AI assistant all need to agree on “approved supplier”, a shared model gives them one definition to maintain.</p></div><div><button data-pop="baseline">Compare the SQL ${svg('open')}</button><button data-pop="meaning">What needs modelling? ${svg('open')}</button></div></div>
 <div class="nextData"><button data-read="case">Explore this order ${svg('go')}</button><button data-chapter="1">Start the guided story ${svg('go')}</button><button data-mode="scale">What about 50 disruptions? ${svg('go')}</button><button data-pop="method">Method & data ${svg('open')}</button></div>`;
 inspectNode(pinned);
 if(focusKey)$(`[data-${focusKey}][aria-pressed=true]`)?.focus({preventScroll:true});
}
function dataPanel(key){
 if(!['joins','meaning','baseline','dataRecord'].includes(key))return;
 const {a,r,d,proof,validity}=example(),q=s.relational;
 const topic=`${id} · ${date(s.context.as_of)} · Recorded replay`;
 if(key==='joins')return [topic,'From a factory to a file',`<p class="lead">Start with the supply route for order ${r.order_id}. The keys let you move between tables. The policy tells you which matches count.</p><h3>1 · Find the approval</h3><p>Route ${r.route_id} identifies site ${r.candidate_site_id}. Match it to the approval for part ${a.part_id} at destination ${a.plant_id}. Here’s the lookup in SQL.</p><pre tabindex="0">${esc(`SELECT a.approval_id, d.document_id, d.locator
FROM route AS r
JOIN approval_assertion AS a
  ON a.route_id = r.route_id
 AND a.site_id = r.candidate_site_id
 AND a.part_id = r.component_part_id
 AND a.plant_id = r.destination_plant_id
LEFT JOIN document AS d
  ON d.approval_id = a.approval_id
WHERE r.route_id = 'M' AND a.kind = 'approval';`)}</pre><p class="small">Illustrative lookup, not the executed pilot query or the full qualification rule.</p><h3>2 · Follow the evidence</h3><p>The left join preserves ${a.approval_id} ${d?'and returns '+d.document_id+'.':'even when there is no matching document.'} A row for another approval would not count.</p><h3>3 · Check the policy</h3><p>Proof: ${proof.outcome}. Date: ${validity.outcome}. Availability, scope, quantity and arrival also matter.</p>${button('baseline','See the executed SQL')}${button('why','Inspect the full decision')}`];
 if(key==='meaning')return [topic,'What goes into the model?',`<p class="lead">Someone has to decide what “approved supplier” means and own the definition when it changes.</p><h3>Types and identities</h3><p>A company and a site are different things. Here ${a.site_id} is a site. A company can operate several sites. An approval for one does not automatically qualify the others.</p><h3>Relationships</h3><p>Approval ${a.approval_id} names a site, a part and a destination. A document supports a specific approval. These relationships are the shared vocabulary. The picture is a view of them, not a new storage engine.</p><h3>One definition, applied to these rows</h3><p class="small">Illustrative vocabulary · not an OWL inference</p><div class="vocab"><p>Site → requires approval → Approval</p><code>${a.site_id} → ${a.approval_id} for ${a.part_id} at ${a.plant_id}</code><p>Approval → supported by → Document</p><code>${a.approval_id} → ${d?d.document_id:'no matching record'}</code></div><h3>Rules and evidence</h3><p>The policy separately checks dates and requires documentary proof. Missing proof leaves the check unresolved. An expired approval fails the date check. Those are business choices, not automatic properties of an ontology.</p><h3>Is it worth maintaining?</h3><p>Reuse helps when many teams interpret the same terms differently. A stable monthly report with one source may need only a well-documented SQL view. This study tests correctness, not maintenance savings or AI performance.</p>${button('baseline','Check the relational alternative')}`];
 if(key==='baseline'){
  const result=q.rows.find(rec=>rec[q.columns.indexOf('approval_id')]===a.approval_id);
  const value=k=>result[q.columns.indexOf(k)];
  return [topic,'Same answer, different organisation',`<p class="lead">The relational implementation put these checks in SQL views. The second implementation uses explicit mappings and shared rules. Both run on SQLite.</p><table><thead><tr><th>Check</th><th>SQL view</th><th>Shared rules</th></tr></thead><tbody>${[['Document',JSON.parse(value('document_ids_json')).join(', ')||'None',d?.document_id||'None'],['Proof',value('proof_outcome'),proof.outcome],['Dates',value('dates_outcome'),validity.outcome]].map(tr=>`<tr>${tr.map(v=>`<td>${esc(v)}</td>`).join('')}</tr>`).join('')}</tbody></table><p>For approval ${a.approval_id}, the results agree. A well-designed SQL view can centralise the same logic. The choice is how to share and govern it across consumers.</p><h3>Executed · A1 SQL</h3>${raw(q.sql)}<details><summary>Parameters, columns and returned rows</summary>${raw({params:q.params,columns:q.columns,rows:q.rows})}</details><h3>Executed · A2 SQL</h3><p>These statements load evidence for the shared checks.</p>${['approvals','documents'].map(k=>`<details><summary>${s.queries[k].query_id}</summary>${raw(s.queries[k])}</details>`).join('')}${button('why','Open the decision checks')}`];
 }
 const rid=pinned==='site'?'M':pinned==='approval'?a.approval_id:d?.document_id;
 return [topic,rid?`Source record · ${rid}`:'What’s missing?',(rid?`<p class="lead">${esc(s.rows[rid].locator)}</p><p>Source: ${esc(s.rows[rid].source_system)}. This is a synthetic record locator, not a downloadable file.</p>${raw(facts(rid))}`:`<p class="lead">Quality has no matching document for ${a.approval_id} in this replay. The approval itself is still present.</p>${raw(proof.operands)}${row(a.approval_id)}`)+button('joins','Trace the lookup')+button('why','See all checks')];
}