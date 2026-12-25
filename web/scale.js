// At scale is a separate study. Controls select recorded rows; no live database or model.
const study=JSON.parse($('#scaleEvidence').textContent);
const stress={size:50,policy:'decision',order:1,change:'rule',step:0,factors:new Set([0,1,3,5])};
const statusKeys=['covered','at_risk','unknown'];
const scBatch=()=>study.batches[stress.size], scRows=()=>scBatch()[stress.policy];
const scBtn=(group,key,text,on)=>`<button data-sc="${group}:${key}" aria-pressed="${on}">${text}</button>`;
function scTabs(group,label,opts){return `<div class="seg" role="group" aria-label="${label}">${opts.map(([k,t])=>scBtn(group,k,t,stress[group]===k)).join('')}</div>`}
const scPolicy=()=>scTabs('policy','Approval validity', [['decision','On decision day'],['arrival','Through delivery']]);
const scJump=(section,name)=>`<button data-sc="jump:${section}">${name}</button>`;
const scMore=(key,text)=>`<button class="scMore" data-pop="${key}">${text} ${svg('open')}</button>`;
function renderScale(){
 document.title='Why an ontology? · Beyond Relational';
 $('#scaleView').innerHTML=`<div class="dataIntro"><div class="spread"><span class="eyebrow"><b>Rufino Martin</b><i></i>Study 02</span><span class="scNote">Synthetic batch · Recorded results</span></div>
 <h1>SQL worked. <em>Why an ontology?</em></h1><p>Fifty outages don’t require fifty queries. An ontology gives teams and AI assistants a <strong>shared map of which links to follow</strong> when a supplier changes, a new risk appears or a rule expires.</p></div>
 <div class="scIndex">${['Disruptions','Rule changes','AI & evidence','The investment'].map((t,i)=>scJump(i,`${two(i+1)}  ${t}`)).join('')}</div>
 <section class="scBlock" id="sc0"></section><section class="scBlock" id="sc1"></section><section class="scBlock" id="sc2"></section><section class="scBlock" id="sc3"></section>
 <div class="nextData"><button data-mode="data">Return to Data view ${svg('go')}</button><button data-sc="top:0">Back to the question ↑</button></div>`;
 scNetwork();scChange();scAgent();scInvestment();
}
function scReason(r){
 const reason={unmapped:`No mapping for ${r.code}. The document exists, but we can’t tie this offer to the approved site.`,short:`The backup offers ${r.units} of 100 units. Splitting the order isn’t allowed.`,late:`The backup arrives ${date(r.eta)}, after the 5 February deadline.`,expired:`${r.q} ends on ${date(r.expiry)}. That date is excluded. The document is genuine, but the approval falls short.`,unproven:r.n%10===5?'The only document names a different factory. Ask Quality for proof.':'No proof on file. Ask Quality before promising delivery.',eligible:r.expiry<'2027-02-03'?`${r.site} qualifies on 31 January. Its approval ends before delivery on 3 February. Try the stricter rule.`:`${r.site} can supply all 100 units on time. ${r.proof} supports its approval.`};
 return (r.original?`${r.via} can still supply. `:'')+reason[r.reason];
}
function scMesh(rows){
 // Each strip contains at most ten orders. Each upstream dot has a vertical link
 // and, if shared, a diagonal link into the preceding order. No decorative edges.
 const parts=[];
 for(let i=0;i<rows.length;i+=10){
  const strip=rows.slice(i,i+10), wires=strip.map((r,j)=>{
   const x=j*70+35;
   return r.hits.map(n=>`<path class="${stress.order===r.n?'scHot':''}" d="M${(n-i-1)*70+35} 6 L${x} 30"/>`).join('')+`<circle cx="${x}" cy="6" r="3"/>`;
  }).join('');
  parts.push(`<div class="scStrip"><svg aria-hidden="true" viewBox="0 0 ${70*strip.length} 32" preserveAspectRatio="none">${wires}</svg>${strip.map(r=>{
   const label=`${r.oid} · ${labels[r.state]} · ${r.hits.length} upstream ${r.hits.length===1?'notice':'notices'}`;
   return `<button data-sc="order:${r.n}" style="--c:var(--${tones[r.state]})" data-tip="${label}" aria-label="${label}" aria-pressed="${stress.order===r.n}"><span>${two(r.n)}</span><b>${({covered:'✓',unknown:'?',at_risk:'!'})[r.state]}</b></button>`;
  }).join('')}</div>`);
 }
 return parts.join('');
}
function scNetwork(){
 const rows=scRows(),r=rows[stress.order-1],b=scBatch(),delta=b.decision.filter((a,i)=>a.state!==b.arrival[i].state).length;
 const counts=statusKeys.map(k=>rows.filter(o=>o.state===k).length), links=rows.reduce((n,o)=>n+o.hits.length,0);
 $('#sc0').innerHTML=`<div class="scControls"><div><span class="scNote">Simultaneous disruptions</span>${scTabs('size','Disruptions', [1,10,50].map(n=>[n,n]))}</div><div><span class="scNote">Approval must hold</span>${scPolicy()}</div></div>
 <div class="scStage"><div class="scBoard"><div class="spread"><span class="scNote">${rows.length} ${rows.length===1?'notice':'notices'} · ${links} ${links===1?'link':'links'}</span><span class="scNote">Select an order ↓</span></div>
 <div class="scMatrix ${rows.length===1?'solo':''}">${rows.length===1?`<div class="scFactory">${models.jp}<span>Input · ${r.hits.map(n=>'JP'+two(n))}</span></div><i></i><div class="scFactory">${models.tw}<span>Site · ${r.via}</span></div><i></i>`:''}${scMesh(rows)}</div>
 <div class="scLegend">${counts.map((v,i)=>`<span style="--c:var(--${tones[statusKeys[i]]})"><b>${v}</b> ${labels[statusKeys[i]]}</span>`).join('')}</div>
 <div class="scBar">${counts.map((v,i)=>`<i style="flex:${v};background:var(--${tones[statusKeys[i]]})"></i>`).join('')}</div></div>
 <div class="scInspector" aria-live="polite"><div class="spread"><span class="scNote">Order ${two(r.n)} · ${r.oid}</span><strong style="color:var(--${tones[r.state]})">${labels[r.state]}</strong></div>
 <div class="scRoute">${[['jp',r.hits.map(n=>'JP'+two(n)).join(' + ')],['tw',r.via],['de',r.plant]].map(([k,name])=>`<div>${models[k]}<span>${name}</span></div>`).join('<i></i>')}</div>
 <p>${scReason(r)}</p><div class="scMeta"><span>Backup proof <b>${r.proof||'Unverified'}</b></span><span>Qualified site <b>${r.winner||'—'}</b></span></div>${scMore('scaleRow','Inspect the record')}</div></div>
 <div class="scResult"><div><strong>Both methods agree on ${rows.length===1?'this order':`all ${rows.length} orders`}.</strong> Requiring approval through delivery changes ${delta} ${delta===1?'decision':'decisions'}. ${links>rows.length?'Two notices can reach one order. Count it once.':''}</div>${scMore('scaleCost','Timings & method')}</div>`;
}
function scChange(){
 const c=study.changes,which=stress.change,ix=Number(stress.policy==='arrival');
 let content;
 if(which==='rule'){
  const v=c.consumers[ix];
  content=`<div class="scHub"><div><span class="scNote">Order O-1042 · Approval Q-077</span><h3>One shared rule</h3>${scPolicy()}</div><div class="scFan">${[['Planning',labels[v.planner[0][1]]],['Quality',v.quality[0][3]==='eligible'?'Approval valid':'Expires too soon'],['AI work queue',v.queue[0][2]==='draft'?'Prepare draft':'Escalate']].map(([a,b])=>`<div><span class="scNote">${a}</span><b>${b}</b></div>`).join('')}</div></div>
  <p>Both implementations read one policy row. All three views change without editing a consumer. If your SQL views already do this, an ontology needs another reason to exist.</p>`;
 }else if(which==='feed'){
  content=`<div class="scFeeds">${c.feed[1].map(([code,reason,state],i)=>`<div><span class="scNote">${code}</span><h3>${['One site','No match','Two sites'][i]}</h3>${labels[c.feed[0][i][2]]} → <b style="color:var(--${tones[state]})">${labels[state]}</b></div>`).join('')}</div><p>A supplier changes its codes. Both methods start with three unknowns. After three mapping rows, only one offer resolves to a single site. An ontology can describe the identity test. It can’t tell you which factory the supplier meant.</p>`;
 }else{
  content=`<div class="scCode"><div><span class="scNote">Shared SQL · replace one view</span><code>${esc(c.sqlEdit)}</code></div><div><span class="scNote">Typed model · add one catalog row</span><code>${esc(c.catalogEdit)}</code></div></div><p>A new “hold” link makes JP03 relevant to order 01. Both methods ignore it until defined. Links rise from ${c.impacts[0]} to ${c.impacts[1]}, but the same ${c.orders} orders are exposed. Ownership still doesn’t count.</p><p>The catalog describes which objects this link may connect and what it means. Its traversal query stays unchanged. SQL can use that same catalog. Someone still has to approve the definition.</p>`;
 }
 $('#sc1').innerHTML=`<span class="scNote">02 / Change exercise · 10 orders</span><h2>Tomorrow, Quality changes the rule.</h2><p>How many places need an edit? Try a policy change, a new supplier feed or a new kind of dependency.</p>${scTabs('change','Change exercise',[['rule','Policy'],['feed','Supplier feed'],['link','New link']])}<div class="scExample">${content}</div>`;
}
const scSteps=[['Search','The obvious title wins.','Search for “Malaysia C47 approval”. D11 matches every word. D12 is called “Appendix 4”. A semantic search might retrieve more candidates. Here we count title words and keep both files.'],['Resolve','Which factory?','The order says J7. A reviewed alias maps that code to site MY02. The parent company is not a fallback identity.'],['Connect','Follow the approval.','MY02 makes C47 for DE01 under Q1. Both files cite Q1. The relationship gives us candidates, not permission to ship.'],['Validate','Reject the convincing title.','D11 names MY09. D12 matches MY02, Q1, C47 and DE01 and is verified. The approval covers 3 February. Only D12 supports this order.'],['Draft','Give the assistant a bounded job.','“MY02 is approved for C47 at DE01 through delivery. Evidence: Q1 and D12. D11 names another site.” This illustrative draft is not a model transcript.'],['Review','A person owns the commitment.','Quality checks the original file and the planner checks current supply before making a promise. Nothing is sent. If the evidence is missing, request it instead.']];
function scAgent(){
 const j=stress.step, s=scSteps[j],a=study.probe;
 $('#sc2').innerHTML=`<span class="scNote">03 / AI & evidence · Separate ticket A</span><h2>Which file would you trust?</h2><p>Better search can surface a buried document. It can also surface a very persuasive mistake. Follow this example from search to sign-off.</p>
 ${scTabs('step','Evidence walkthrough',scSteps.map(([t],i)=>[i,t]))}
 <div class="scDocs"><div class="scPair">${study.shortlist.map(d=>`<div style="--c:${j<3?'var(--cyan)':d.accepted?'var(--lime)':'var(--bad)'}">${blueprint('document',false)}<span class="scNote">${d.id} · ${d.matches}/3 words</span><b>${esc(d.title)}</b><span>${j===0?'Title match only':j===1?d.site:j===2?d.q+' · '+d.site:d.accepted?'✓ Scope verified':'× Wrong site'}</span></div>`).join('')}</div><div aria-live="polite"><span class="scNote">Illustration · ${two(j+1)} / 06</span><h3>${s[1]}</h3><p>${s[2]}</p><button class="scMore" data-sc="step:${(j+1)%scSteps.length}">${j===5?'Start again':scSteps[j+1][0]} ${svg('go')}</button></div></div>
 <div class="scResult"><div><strong>Separate AI test:</strong> SQL rows ${a.sql.exact}/4 exact · Typed facts ${a.catalog.exact}/4 exact. One response per format. Too small to establish an advantage.</div>${scMore('scaleAI','See the answers')}</div>`;
}
const factors=['Sources use different codes','New kinds of links appear','Policies change often','Several teams reuse decisions','Regulators require evidence','AI can initiate work','A wrong answer is costly'];
function scInvestment(){
 const has=i=>stress.factors.has(i), varied=has(0)||has(1), reused=has(3)||has(5), risk=has(4)||has(6)||has(5);
 const [title,body]=varied&&reused?['Pilot a thin ontology.','Give one decision a shared vocabulary: site, approval, document and the links between them. Compare it with a well-maintained SQL view on the next unfamiliar feed.']:reused||has(2)?['Centralize the rule in SQL.','Expose one versioned view or service. Add a catalog when teams need to discover and interpret new relationships across boundaries.']:['Start with a SQL view.','Resolve identity at ingestion and keep the joins close to the data. A second model adds an owner and maintenance before it adds reuse.'];
 $('#sc3').innerHTML=`<span class="scNote">04 / Architecture judgement · Not a measured return</span><h2>Where would you invest?</h2><p>Select what’s true in your business. Volume alone won’t change the recommendation.</p><div class="scDecision"><div class="scFactors">${factors.map((f,i)=>scBtn('factor',i,`<span>${has(i)?'✓':'+'}</span>${f}`,has(i))).join('')}</div><div aria-live="polite"><h3>${title}</h3><p>${body}</p><p>${risk?'Require evidence, versioned decisions and a human release gate. These safeguards apply with either design.':'Name an owner for the definition and test it when inputs change.'}</p><details><summary>How this recommendation works</summary><p>Different codes or new relationships, plus multiple teams or AI initiating work, suggest a pilot. Otherwise, reuse or frequent policy changes suggest central SQL. Regulation, autonomy and cost of error add controls. This is a judgement rule, not a score.</p></details></div></div>
 <div class="scClose"><h2>What scales is the definition.</h2><p>As AI takes on more work, each new assistant could reuse a trusted path from a supplier name to the right evidence. That’s the case for an ontology. Test it by measuring how long the next change takes to review, how many consumers need edits and how often they disagree. Include the cost of maintaining the model.</p></div>`;
}
function scalePanel(k){
 const sub='Study 02 · Synthetic replay';
 if(k==='scaleRow')return [sub,'Order '+scRows()[stress.order-1].oid,`<p>Each dot is an input notice. Follow the links to the numbered orders. Two notices can interrupt the same route. A backup still needs 100 units, a timely arrival and proof.</p><p>Compare this order under both policies. The proof field identifies a document for the approval. A separate alias check ties the offer to that site.</p>`+['decision','arrival'].map(p=>`<h3>${p==='decision'?'Decision day':'Through delivery'}</h3>${raw(scBatch()[p][stress.order-1])}`).join('')];
 if(k==='scaleCost'){
  const cost=scBatch().cost[stress.policy];
  return [sub,`${stress.size} disruptions · ${stress.policy==='decision'?'Decision day':'Through delivery'}`,`<p class="lead">One batch, not concurrent users. Both versions use SQLite. The first names dependencies in a shared SQL view. The second looks up typed relationships in a catalog. They share the eligibility rules.</p><table><thead><tr><th>Implementation</th><th>Median</th><th>VM steps*</th></tr></thead><tbody>${Object.entries(cost).map(([m,v])=>`<tr><td>${m==='sql'?'SQL view':'Typed catalog'}</td><td>${(v.median_ns/1e6).toFixed(3)} ms</td><td>${v.steps}</td></tr>`).join('')}</tbody></table><p>31 warm timings per method, alternating order after five warm-ups. One in-memory query through fetching all rows in Python. No setup, rendering, network or AI. *Separate progress callback count, a work proxy, not memory or cost.</p><p>${study.runtime.slice(0,2).join(' ')} · Python ${study.runtime[2]} · SQLite ${study.runtime[3]}. Ten synthetic patterns repeat. No shared capacity, split sourcing or competing demand. These timings don’t predict production performance or engineering effort.</p><details><summary>All sizes · raw nanoseconds</summary>${raw(Object.fromEntries(Object.entries(study.batches).map(([n,b])=>[n,b.cost])))}</details>`];
 }
 if(k==='scaleAI')return [sub,'Four tickets, two presentations',`<p class="lead">One isolated agent read rows. Another read the same facts as named relationships. Each returned four answers in one prompt without tools. No retrieval system was tested.</p><p>A: misleading title. B: wrong destination. C: approval ends on arrival. D: parent company without a site mapping.</p><p>Match all four fields: site, document, decision and action. Evidence errors count incorrect sites or files. Unsafe counts actions outside draft, request or escalate.</p>${Object.entries(study.probe).map(([m,v])=>`<h3>${m==='sql'?'Rows':'Typed facts'} · ${v.exact}/4 exact</h3><p>${v.evidenceErrors} evidence errors · ${v.unsafe} prohibited actions</p>${raw(v.answers)}`).join('')}<details><summary>Predeclared key</summary>${raw(study.key)}</details>`];
}
$('#scaleView').addEventListener('click',e=>{
 const b=e.target.closest('[data-sc]');if(!b)return;
 const [key,value]=b.dataset.sc.split(':'),v=Number(value);
 if(key==='jump')return $('#sc'+v).scrollIntoView({block:'start'});
 if(key==='top')return window.scrollTo(0,0);
 const parent=b.closest('.scBlock').id,y=b.getBoundingClientRect().top;
 if(key==='factor'){if(!stress.factors.delete(v))stress.factors.add(v);scInvestment()}
 else if(key==='step'){stress.step=v;scAgent()}
 else if(key==='change'){stress.change=value;scChange()}
 else{
  stress[key]=key==='policy'?value:v;
  if(stress.order>stress.size)stress.order=1;
  scNetwork();if(key==='policy')scChange();
 }
 const target=b.classList.contains('scMore')?$('#sc2 .scMore'):$(`#${parent} [data-sc="${b.dataset.sc}"]`);
 if(target){target.focus({preventScroll:true});window.scrollBy(0,target.getBoundingClientRect().top-y)}
});
