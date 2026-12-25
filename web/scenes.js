// A prediction changes the commentary, never the recorded outcome.
const answers=new Map();
const prompts={
 call:{to:'T02',strap:'Procurement · 31 January',title:'Do we warn Nordwerk?',intro:'“The chemical plant in Japan has shut down. Nordwerk wants to know if 5 February still holds.”',hint:'Taiwan hasn’t replied yet. What would you say?',skip:'Read Taiwan’s reply',choices:[
 ['Warn them about the risk','An early warning was reasonable. Only Taiwan’s reply tells us the route is blocked.'],
 ['Keep the date as promised','The original commitment looked solid. Taiwan’s reply now gives you a reason to withdraw that assurance.'],
 ['Check with Taiwan first','Checking with Taiwan matters. The same shutdown could have led to a different reply.']]},
 offer:{to:'T03',strap:'Sourcing · 31 January',title:'What changes for this order?',intro:'A plant in Malaysia has approval for this part and this factory. It can supply all 100 components by 3 February without using the Japanese chemical plant.',hint:'Japan is still offline. Predict the result before adding Malaysia.',skip:'Enable second source',choices:[
 ['The order is covered and the warning disappears','The original route still leads back to Japan, so the warning stays.'],
 ['The order is covered and the warning stays','Malaysia gives you a way round the outage.'],
 ['The order is still at risk','Taiwan is still blocked, but just one qualified route is enough. Malaysia supplies the full order.']]},
 file:{to:'T05',strap:'Quality · Back to 31 January',title:'Would you count Malaysia?',intro:'Start again with the original offer. Taiwan still can’t deliver. Malaysia can meet the quantity and date. Its approval is in the register, but the only document supporting it is missing.',hint:'How would you classify the order now?',skip:'Reveal the evidence',choices:[
 ['Covered. The register lists the approval.','The register tells you where to look. The rule also requires the supporting document.'],
 ['At risk. The approval must have failed.','An expired approval rules out a route. A missing document leaves the question open.'],
 ['Unknown. I need the document.','Ask Quality for the document behind Q-077.']]}
};
const headings={
 T01:['01','The call','Can we deliver <em>on time?</em>','You plan production at a German factory. Nordwerk needs <strong>100 controllers by 5 February.</strong> Each needs one component from Taiwan.','31 January · Incoming call'],
 T02:['01','The call','Do we <em>warn Nordwerk?</em>','Japan is offline. Now the factory in Taiwan has replied: <strong>it can’t supply the components.</strong>','Sourcing · A new offer'],
 T20:['01','The other reply','Same outage. <em>Still covered?</em>','Replay the call. This time Taiwan confirms <strong>all 100 components</strong> despite the shutdown in Japan.','Compare the two replies'],
 T03:['03','A second factory','Covered and <em>still exposed?</em>','Malaysia can deliver. Look at the original route: <strong>the outage hasn’t moved.</strong>','31 January · Approval ends 1 February'],
 T04:['04','Break it','What changed <em>overnight?</em>','You waited until <strong>1 February</strong> to decide. Same factory, same 100 components, same promised arrival.','A different test · Rewind one day'],
 T05:['06','Make the call','What can we <em>tell Nordwerk?</em>','Back on <strong>31 January</strong>, the approval is still in date. This time, Quality can’t find the supporting document.','Your handover'],
 T21:['02','Three suppliers?','Do we have <em>another supplier?</em>','Engineering has sent a supplier code: <strong>S201</strong>. Does it identify another place to buy components?','Check the identity'],
 T22:['04','Break it','Which date <em>counts?</em>','Keep the same offer and both site codes. Now require approval <strong>through the promised delivery date.</strong>','Compare policies'],
 T07:['04','Break it','Is <em>99 enough?</em>','You have <strong>no spare stock</strong> and can’t combine sources. Malaysia has one fewer component than you need.','Compare commitments']
};
const poplink=(k,text)=>`<button data-pop="${k}">${text} ${svg('open')}</button>`;
const jump=(k,text)=>`<button data-case="${k}">${text} ${svg('go')}</button>`;
const navRow=(k,text,note='')=>`<button class="choice" data-case="${k}" aria-current="${id===k}"><span><b>${text}</b>${note?`<small>${note}</small>`:''}</span>${svg('go')}</button>`;
function showScene(entry){
 let [n,chapter,title,context,beat]=headings[id];
 if(lens!=='network'&&id==='T03')title='Are we <em>still exposed?</em>';
 $('.eyebrow').innerHTML=`<b>[ ${n} ]</b><i></i>${chapter}`;$('h1').innerHTML=title;
 let answer=answers.get(id);
 $('.brief').innerHTML=answer?`You chose <strong>“${answer[0]}”</strong> &nbsp;·&nbsp; ${answer[1]}`:context;
 $('#beat').textContent=beat;$('#story').textContent=entry[3];$('#action span').textContent=id==='T07'&&lens==='capacity'?'Check Malaysia':entry[4];
 $('#detour').innerHTML=({T02:jump('T20','What if Taiwan says yes?')+poplink('identity','Three suppliers?'),T03:poplink('dates','See approval dates')+poplink('identity','Who counts as a supplier?'),T04:poplink('dates','See why the date matters'),T05:jump('T03','Restore the document')+poplink('missing','Trace the missing proof'),T21:jump('T22','Change the approval rule'),T22:poplink('dates','Compare the dates'),T07:jump('T03','Restore 100 units')})[id]||'';
 document.title=`${chapter} · Beyond Relational`;
}
function choose(key){let [kind,i]=key.split('/'),prompt=prompts[kind];if(!prompt)return;const choice=prompt.choices[i];if(choice)answers.set(prompt.to,choice);else answers.delete(prompt.to);go(prompt.to)}
function contents(){return `<h3>Guided story</h3><div class="indexChapters">${chaptersHTML()}</div><h3>Explore the replays</h3>${choices(['T01','T02','T03','T04','T05'])}${button('lab','Test a different assumption')}${button('guide','How to read the views')}${page==='question'?'':button('why','Inspect this order')}${button('method','Method & data')}`}
function scenePanel(k){
 if(Object.hasOwn(prompts,k)){const p=prompts[k];return [p.strap,p.title,`<p class="lead">${p.intro}</p><p>${p.hint}</p>${p.choices.map(([label],i)=>`<button class="choice" data-pick="${k}/${i}"><span><b>${label}</b></span>${svg('go')}</button>`).join('')}<button class="skip" data-pick="${k}/skip">Skip prediction · ${p.skip} ${svg('go')}</button><p class="small">Simulation only. Your choice stays on this page. Nothing is sent.</p>`]}
 if(k==='identity')return ['02 / Three suppliers?','Who should we call?',`<p class="lead">You ask for the supplier. Three teams send three different names. Which one can tell you whether the parts will ship?</p>${[['V104','Procurement','Formosa Microelectronics Ltd.'],['S201','Engineering','Formosa Microelectronics, Taichung Plant'],['G008','Finance','Formosa Industrial Holdings']].map(([code,team,name])=>`<button class="choice" data-pop="name${code}"><i>${code}</i><span><b>${team}</b><small>${name}</small></span>${svg('go')}</button>`).join('')}<p class="small">Select a record to trace its relationship to the order.</p>`];
 if(k.startsWith('name')){
 const code=k.slice(4), [title,note,keys]=({V104:['The company','Procurement buys from V104. That company operates the factory, but its vendor ID doesn’t tell us whether this site can ship.',['SR-V104','SR-SITE-TW01']],S201:['The factory','Engineering calls this site S201. The dispatch team calls it TW01. Match those codes and you can read the availability notice for the right factory.',['SR-S201','S201','SR-SITE-TW01','AVAIL:TW01']],G008:['The parent company','G008 owns the vendor. Ownership doesn’t give the parent a production line or approval to make this component.',['SR-G008','OWN-G008-V104']]})[code];
 return ['02 / '+code,title,`<p class="lead">${note}</p><div class="lineage">${[['G008','Parent company','owns'],['V104','Operating company','operates'],['S201','Factory · TW01','']].map(([c,label,rel])=>`<button aria-pressed="${c===code}" data-pop="name${c}"><b>${c}</b>${label}</button>${rel?`<small>↓ ${rel}</small>`:''}`).join('')}</div><h3>What an ontology adds</h3><p>A shared model says what each record describes and which conclusions follow. Here, a company operates a site. That doesn’t make the company a site, or give its parent permission to ship parts. An ontology makes distinctions like these explicit. You can implement these rules in SQL too.</p>${keys.map(row).join('')}${button('identity','Compare the original records')}${button('TW01','Check the factory’s notice')}`];
 }
 if(k==='dates'){
 const q=facts('Q-077'),l=facts('L-077'),policy=s.context.policy.require_through_delivery;
 return ['05 / Prove it · '+id,'When must approval hold?',`<p class="lead">${policy?'Approval must cover both the decision and the delivery.':'This policy checks the date you decide, even if the parts arrive later.'}</p><div class="dates">${[['First valid date',q.valid_from],['Decision',s.context.as_of],['First excluded date',q.valid_to],['Promised arrival',l.promised_date],['Order due',s.context.due_date]].map(([label,d])=>`<div class="sum">${label}<b>${date(d)}</b></div>`).join('')}</div><p>On 31 January, the approval still counts. On 1 February it no longer does. Requiring approval through 3 February rules out this offer even if you decide in January.</p>${row('Q-077')}${row('L-077')}${navRow(policy?'T21':'T22',policy?'Check only the decision date':'Require approval through delivery','31 January · Both policy replays include the S201 site mapping.')}`];
 }
 if(k==='missing'){
 const trace=cases.T05.routes.M.tests.find(t=>t.rule_id==='R-PROOF');
 return ['05 / Prove it · T03 and T05','What would settle it?',`<p class="lead">Look for the document behind approval Q-077. Both cases use 31 January. Japan remains offline and Taiwan can’t deliver.</p><div class="dates">${['T03','T05'].map(key=>{let test=cases[key].routes.M.tests.find(t=>t.rule_id==='R-PROOF');return `<div class="sum">${key} · ${esc(test.operands.selected_document_ids.join(', ')||'No document')}<b class="${test.outcome}">${labels[cases[key].rule.outcome]}</b></div>`}).join('')}</div><p>A missing document leaves the route unverified. A document showing that approval expired would rule it out.</p><details><summary>See the check for T05</summary>${raw(trace)}</details>${navRow('T03','Restore the document')}${navRow('T05','See the missing-document replay')}`];
 }
 if(k==='debrief')return ['06 / Make the call · 31 January','A reply to Nordwerk',`<p class="lead">“Our original supplier can’t deliver. We’ve found a second factory that can meet the date, but we still need to verify its approval. I can’t confirm 5 February yet.”</p><p>Ask Quality for the document behind Q-077. If it supports this part and this factory, you can count Malaysia under the decision-date policy. The outage in Japan stays on the map.</p><h3>Your decisions</h3>${Object.entries(prompts).map(([key,p])=>{const a=answers.get(p.to);return `<div class="review"><span class="small">${p.title}</span><p><strong>${a?a[0]:'No prediction recorded'}</strong></p><p>${a?a[1]:content[p.to][2]}</p></div>`}).join('')}${button('missing','Compare the proof')}${navRow('T03','Restore the document')}${button('identity','Why the word “supplier” matters')}${button('method','How the methods compared')}<button class="choice" data-mode="scale">Now try 50 disruptions ${svg('go')}</button>`];
}