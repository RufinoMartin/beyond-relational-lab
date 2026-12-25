(()=>{
'use strict';
const $=q=>document.querySelector(q), all=q=>[...document.querySelectorAll(q)], cases=JSON.parse($('#evidence').textContent), dialog=$('dialog'), tip=$('#tooltip');
const svg=id=>`<svg viewBox="0 0 24 24" aria-hidden="true"><use href="#${id}"/></svg>`, esc=v=>String(v).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
const raw=v=>`<pre tabindex="0">${esc(typeof v==='string'?v:JSON.stringify(v,null,2))}</pre>`;
const date=v=>new Intl.DateTimeFormat('en-GB',{day:'numeric',month:'short',year:'numeric',timeZone:'UTC'}).format(new Date(v+'T00:00:00Z'));
const content={
 T01:['The call','Start before the outage.','Taiwan has confirmed all 100 components for 3 February. You have two days to spare.','Procurement is calling about the chemical plant in Japan.','Take the call'],
 T02:['Disruption','Read Taiwan’s reply.','Taiwan says it can’t supply the order. The register is complete, and it lists no other source.','A factory in Malaysia offers all 100 components. What changes if you accept?','Check the offer'],
 T03:['A second factory','Check the offer from Malaysia.','Malaysia can deliver all 100 by 3 February without using the Japanese plant.','Would the same offer qualify if you waited until tomorrow?','Move to 1 February'],
 T04:['One day later','Change only the decision date.','The approval ended as 1 February began. Malaysia can still make the parts, but no longer qualifies.','Go back to 31 January. This time, one piece of evidence is missing.','Reopen the file'],
 T05:['The missing document','Return to 31 January. Remove only the supporting document.','The register lists an approval, but nobody can verify it. You can’t count the route or rule it out.','Nordwerk is waiting. What can you tell them, and what would settle it?','Review your calls'],
 T07:['Offer 99 units','Reduce the Malaysian commitment by one unit.','Malaysia falls one unit short. The order needs a single source that can supply all 100.','Does the capacity chart tell you why Taiwan cannot fill the gap?','Compare capacity'],
 T20:['Keep Taiwan available','Replay the outage with a positive reply from Taiwan.','Japan is offline, but Taiwan remains available. An upstream outage alone does not prove a missed delivery.','Switch back to the reply that puts the order at risk.','Replay the original reply'],
 T21:['Resolve a second site code','Check whether engineering code S201 adds another source.','S201 and TW01 refer to the same site. Only Malaysia qualifies. Counting codes would overstate our options.','Which record ties the two names to a single site?','See the crosswalk'],
 T22:['Require approval through delivery','Keep 31 January. Change the policy, not the supplier.','Malaysia’s approval is valid today but ends before delivery. The stricter rule rejects the route.','Would the same records pass under the original policy?','Restore original policy']};
const order=Object.keys(content), names={P:'Taiwan',M:'Malaysia'}, labels={covered:'Covered',at_risk:'At risk',unknown:'Unknown'}, tones={covered:'lime',at_risk:'bad',unknown:'maybe'};
const checks={'R-AVAIL':'Site available','R-PART':'Correct component','R-PLANT':'Approved for this destination','R-PROOF':'Supporting document','R-DATES':'Approval in force','R-CAPACITY':'Enough units','R-DELIVERY':'On-time delivery'};
const views=['network','capacity','records'], models=Object.fromEntries(['jp','tw','de'].map(t=>[t,object(t)]));
let id,lens,s,winning,rr;
const outcome=r=>({pass:'Qualifies',fail:'Blocked',unknown:'Unverified'})[r.verdict];
const button=(key,label)=>`<button class="choice" data-pop="${key}"><span><b>${label}</b></span>${svg('go')}</button>`;
const facts=k=>s.rows[k]?.fields, available=k=>!!facts('AVAIL:'+k)?.available;
const links=()=>s.paths.map(p=>`<p><code>${esc(p.nodes.join(' → '))}</code></p>`).join('');
function diagram(){
 const jp=!available('JP01'),tw=!available('TW01'),m=s.routes.M;
 function site(t,k,name,what,off,info){return `<button class="place ${t} ${off?'off':''}" data-pop="${k}" data-tip="${info}" aria-label="${name}, ${what}. ${info}">${models[t]}<span class="name"><i></i>${name}</span><span class="label">${what}</span></button>`}
 function arrow(k,off,info){return `<button class="link ${k==='C47'?'two':''} ${off?'off':''}" data-pop="${k}" data-tip="${info}" aria-label="${k}. ${info}"><b>${k}</b><i>${off?svg('x'):''}</i></button>`}
 return `<div style="width:100%"><div class="chain">${site('jp','JP01','Japan','Chemical plant',jp,`JP01 · ${jp?'Offline':'Available'}. Supplies chemical X17 to Taiwan.`)}${site('tw','TW01','Taiwan','Component fab',tw,`TW01 · ${tw?'Cannot supply':'Available'}. Makes component C47 for Germany.`)}${site('de','DE01','Germany','Assembly plant',false,'DE01 · Needs 100 units of C47 by 5 February for order O-1042.')}${arrow('X17',jp,'Chemical input · Japan to Taiwan. Select to trace the dependency.')}${arrow('C47',tw,'Component · Taiwan to Germany. Select to see the eligible routes.')}</div>${m?`<button class="branch" data-pop="MY02" data-tip="MY02 · Independent source of C47. Inspect all seven checks.">Malaysia ${svg('go')} Germany · ${s.counts.route_units.M} units · ${outcome(m)} ${svg('open')}</button>`:''}</div>`;
}
function bars(){return `<div class="bars"><p class="small">Committed units by source · Target ${s.counts.required_units}</p>${rr.map(r=>{let n=s.counts.route_units[r.route_id];return `<button class="bar ${r.verdict}" data-pop="${r.site_id}"><span class="spread">${names[r.route_id]}<b>${n} / ${s.counts.required_units}</b></span><span class="meter" style="display:block"><i style="width:${100*n/s.counts.required_units}%"></i></span><span class="small">${outcome(r)} · ${r.tests.filter(t=>t.outcome!=='pass').map(t=>checks[t.rule_id]+': '+t.outcome).join(', ')||'All checks passed'}</span></button>`}).join('')}</div>`}
function records(){return `<table><thead><tr><th>Source</th><th class="optional">Site</th><th>Units</th><th class="optional">Promised</th><th>Decision</th></tr></thead><tbody>${rr.map(r=>`<tr><td><button data-pop="${r.site_id}">${names[r.route_id]} ${svg('open')}</button></td><td class="optional">${r.site_id}</td><td>${s.counts.route_units[r.route_id]}</td><td class="optional">${date(facts(r.route_id==='P'?'L-001':'L-077').promised_date)}</td><td class="${r.verdict}">${outcome(r)}</td></tr>`).join('')}</tbody></table>`}
// @scenes
function render(){
 const stateLink=routeState();
 if(!stateLink)return unavailable();
 [id,lens,page,resume]=stateLink;
 $('#readerError').hidden=true;$('main').hidden=['data','scale'].includes(page);$('#scaleView').hidden=page!=='scale';$('#dataView').hidden=page!=='data';for(const b of all('nav button'))b.disabled=false;
 s=cases[id];rr=['P','M'].map(k=>s.routes[k]).filter(Boolean);winning=rr.find(r=>r.winning);
 const state=s.rule.outcome, exposed=s.counts.distinct_exposed_orders>0, entry=content[id];
 tip.hidden=true;if(dialog.open)dialog.close();document.documentElement.style.setProperty('--tone',`var(--${tones[state]})`);
 const active=['data','scale'].includes(page)?page:page==='explore'?'explore':'guided';
 for(const b of all('#modes button'))b.setAttribute('aria-pressed',b.dataset.mode===active);
 if(page==='scale'){$('#dataView').replaceChildren();renderScale();return}
 $('#scaleView').replaceChildren();
 if(page==='data'){renderData();return}
 $('#dataView').replaceChildren();
 rememberReader();
 for(const b of all('[data-lens]'))b.setAttribute('aria-pressed',b.dataset.lens===lens);
 for(const b of all('#steps button'))b.setAttribute('aria-pressed',b.dataset.case===id);
 $('#clock').dateTime=s.context.as_of;$('#clock').textContent=date(s.context.as_of);
 $('#plot').hidden=lens!=='network';$('#other').hidden=lens==='network';$('#plot').innerHTML=lens==='network'?diagram():'';$('#other').innerHTML=lens==='capacity'?bars():lens==='records'?records():'';
 $('#caption').textContent={network:exposed?(id==='T20'?'Japan offline · Taiwan available':'Japan offline · Taiwan unavailable'):'Select a site or link to trace the order.',capacity:'A commitment is not proof of availability.',records:'Select a source to see the checks.'}[lens];
 $('#result').innerHTML=`<div class="verdict"><i>${state==='unknown'?'<b>?</b>':svg(state==='covered'?'tick':'x')}</i>${labels[state]}</div><p class="summary">${entry[2]}</p><div class="sum">Exposed to outage<b class="${exposed?'alert':''}">${exposed?'Yes':'No'}</b></div><div class="sum">Qualified source<b>${winning?names[winning.route_id]:state==='unknown'?'Unverified':'None'}</b></div><div class="sum">Required by<b>${date(s.context.due_date)}</b></div>`;
 showScene(entry);displayChapter();
}
function go(k,v=lens,p=page==='explore'?'explore':''){
 const anchor=p==='explore'&&k===id&&!['data','scale'].includes(page)?(page==='explore'?resume:page):'';
 const h='#'+k+'/'+v+(p?'/'+p:'')+(anchor?'/'+anchor:''),changed=k!==id||dialog.open||p!==page;
 if(dialog.open)dialog.close();
 if(location.hash!==h)location.hash=h;else render();
 if(changed)window.scrollTo(0,0);
}
function choices(ids){return ids.map(k=>`<button class="choice" data-case="${k}" aria-current="${k===id}"><i>${k}</i><span><b>${content[k][0]}</b><small>${content[k][1]}</small></span>${svg('go')}</button>`).join('')}
function row(k){let r=s.rows[k];return r?`<details><summary>${esc(k)} · ${esc(r.source_system)}</summary>${raw(r.fields)}<p class="small">${esc(r.locator)}</p>${r.limitations?.length?raw(r.limitations):''}</details>`:''}
function route(r){return `<h3>${names[r.route_id]} · ${r.site_id} <span class="kind ${r.verdict}">${outcome(r)}</span></h3>${r.tests.map(t=>`<details><summary><span class="kind ${t.outcome}">${t.outcome}</span>${checks[t.rule_id]||esc(t.condition)}</summary><p>${esc(t.reason.replaceAll('_',' '))}</p><code>${esc(t.rule_id)} · ${esc(t.operator)}</code>${raw(t.operands)}${t.supporting_row_ids.map(row).join('')}</details>`).join('')}`}
function panel(k){
 tip.hidden=true;let title,html,sub=`${id} · ${date(s.context.as_of)}`;const proof=button('why','Inspect evidence'),sql=button('sql','View executed SQL'),method=button('method','Method & data');
 switch(k){
 case 'dateCheck':{
  const r=s.routes.M.tests.find(t=>t.rule_id==='R-DATES');
  title='Approval Q-077';html=`<p class="lead">${esc(s.context.policy.description)}</p><h3>${esc(r.rule_id)} · ${esc(r.outcome)}</h3><code>${esc(r.operator)}</code>${raw(r.operands)}${row('Q-077')}${row('L-077')}${sql}`;break}
 case 'index':title='Beyond Relational';sub='Study index';html=modeIndex()+contents();break;
 case 'lab':title='What would change the answer?';sub='Scenario index';html='<p class="lead">Choose a recorded case. Each starts fresh, so changes don’t accumulate.</p><h3>Start from the second source</h3>'+choices(['T04','T05','T07','T22','T21'])+'<h3>Start from the disruption</h3>'+choices(['T20'])+button('index','Back to index');break;
 case 'guide':title='Two different questions';html='<p class="lead">Exposure asks whether the outage can reach this order. Coverage asks whether a supplier can still deliver.</p><h3>Network</h3><p>Follow the arrows from input to customer. They show dependencies, not shipments. A dashed line with a cross marks an unavailable source. The Malaysian route bypasses the Japanese plant.</p><h3>Capacity</h3><p>Bars show recorded commitments against 100 units. A full bar can still fail. This policy does not combine partial commitments.</p><h3>Records</h3><p>Each row represents a candidate route. Select a source to inspect the checks, then expand a check for its inputs.</p>'+button('lab','Try a counterexample');break;
 case 'why':title=labels[s.rule.outcome]+' · O-1042';html=`<p class="lead">${content[id][2]}</p><p>${s.context.policy.require_through_delivery?'Approval must hold through delivery.':'Approval must hold on the decision date.'} One source must pass every check.</p>${rr.map(route).join('')}<h3>Route register</h3><p>${s.context.register_complete?'Complete':'Incomplete'} for C47 at DE01 under the planner’s access rights.</p>${row('REG-C47-DE01')}${sql}${method}`;break;
 case 'method':title='Method & data';html=`<p class="lead">One synthetic order, shown three ways. The factory has no spare stock and can’t split orders. Parts arriving on the due date count as on time.</p><h3>What counts as covered?</h3><p>One route passing all seven checks is enough. If none passes, missing evidence or an incomplete register can leave the answer unknown. With a complete register and all routes ruled out, the order is at risk.</p><h3>What the replay establishes</h3><p>This chapter selects nine cases from the pilot. Two SQL implementations and a Python implementation matched the expected answers on all 24 frozen cases. The graph view here doesn’t require a graph database. That checks consistency here, not the superiority of a technology or performance in production.</p><p>These are separate scenarios, not a historical timeline. Dates test policy against fixed evidence. No queries run in your browser.</p><h3>Current case · ${id}</h3><p>${esc(s.context.policy.label)} · ${esc(s.context.viewer_id)}</p>${links()}<details><summary>Decision rule and inputs</summary>${raw(s.rule)}</details><details><summary>Measures and scope</summary>${raw(s.counts)}</details>${sql}${button('index','Back to index')}`;break;
 case 'sql':title='Executed SQL';sub=`A2 SQL / ${id}`;html='<p class="lead">Selected queries from the recorded run. Expand a query for its parameters, columns and returned rows.</p>'+Object.values(s.queries).map(q=>`<details><summary>${esc(q.query_id)}</summary><p>${esc(q.purpose)}</p>${raw(q.sql)}${raw({parameters:q.params,columns:q.columns,rows:q.rows})}</details>`).join('')+proof;break;
 case 'TW01':case 'MY02':{let r=rr.find(r=>r.site_id===k);title=names[r.route_id]+' · '+k;html=`<p class="lead">${k==='TW01'?'The availability notice tells us whether Taiwan can supply. A connection to Japan alone cannot tell us that.':'Malaysia supplies C47 directly. It does not depend on JP01 in this model.'}</p>${edgeProof(k)}${row(r.route_id)}${route(r)}${k==='TW01'?row('S201'):''}${proof}`;break}
 case 'S201':title='Two codes, one site';html='<p class="lead">The engineering system calls it S201. The route register calls it TW01. The crosswalk identifies one facility.</p>'+row('S201')+row('P')+button('identity','Whose supplier is it?')+proof;break;
 case 'JP01':case 'X17':title=k==='JP01'?'Japan · JP01':'Chemical input · X17';html=`<p class="lead">Japan supplies X17 to Taiwan. ${available('JP01')?'The plant is available.':'The plant is offline. Check Taiwan’s own notice before deciding whether it can supply.'}</p>${edgeProof(k)}${row('AVAIL:JP01')}${row('DSP-JP01')}${row('AVAIL:TW01')}<h3>Dependency</h3><p><code>${esc(s.paths.find(p=>p.route_id==='P').nodes.join(' → '))}</code></p>${button('TW01','Check Taiwan’s evidence')}`;break;
 case 'DE01':case 'C47':title=k==='DE01'?'Germany · DE01':'Component · C47';html='<p class="lead">The assembly plant needs 100 units of C47 for order O-1042. A second path to the order does not create a second order.</p>'+links()+edgeProof(k)+row('SR-O1042')+row('REG-C47-DE01')+proof;break;
 default:{let page=scalePanel(k)||dataPanel(k)||scenePanel(k);if(!page)return;[sub,title,html]=page}
 }
 $('#sub').textContent=sub;$('#dialogTitle').textContent=title;$('#paper').innerHTML=html;if(!dialog.open)dialog.showModal();dialog.scrollTop=0;$('#paper').scrollTop=0;$('#close').focus({preventScroll:true});
}
function present(){let on=document.body.classList.toggle('presenting');$('#presenter span').textContent=on?'Exit':'Present';$('#presenter').setAttribute('aria-pressed',on);$('#presenter').ariaLabel=on?'Exit presentation':'Present';}
$('#reset').ariaLabel='Reset story';$('#presenter').ariaLabel='Present';
document.addEventListener('click',e=>{
 if(e.target===dialog){let r=dialog.getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)dialog.close();return}
 const b=e.target.closest('button');if(!b)return;tip.hidden=true;
 if(b.dataset.chapter)return openChapter(Number(b.dataset.chapter));
 if(b.dataset.proof)return go(b.dataset.proof,lens,'proof');
 if(b.dataset.team)return highlight(b.dataset.team);
 if(b.dataset.mode)return changeMode(b.dataset.mode);
 if(b.dataset.layer)return changeData(id,b.dataset.layer);
 if(b.dataset.demo)return changeData(b.dataset.demo,resume);
 if(b.dataset.inspect)return inspectNode(b.dataset.inspect);
 if(b.dataset.read)return go(id,'network','explore');
 if(b.dataset.pick)return choose(b.dataset.pick);
 if(b.dataset.pop)return panel(b.dataset.pop);if(b.dataset.case)return go(b.dataset.case);if(b.dataset.lens)return go(id,b.dataset.lens);
 if(b.id==='close')dialog.close();if(b.id==='presenter')present();if(b.id==='reset'){answers.clear();selectedTeam='';go('T01','network','')}
 if(b.id==='action')followStory();
});
function hint(e){let b=e.target.closest('[data-tip]');if(!b||dialog.open||e.pointerType==='touch')return;tip.textContent=b.dataset.tip;tip.hidden=false;let r=b.getBoundingClientRect(),w=tip.offsetWidth,h=tip.offsetHeight;tip.style.left=Math.max(6,Math.min(innerWidth-w-6,r.left+(r.width-w)/2))+'px';tip.style.top=(r.top>h+85?r.top-h-6:Math.min(innerHeight-h-6,r.bottom+5))+'px'}
document.addEventListener('pointerover',hint);document.addEventListener('focusin',e=>{if(e.target.matches(':focus-visible'))hint(e)});for(let event of ['focusout','pointerout','scroll','resize'])window.addEventListener(event,()=>tip.hidden=true,true);
window.addEventListener('keydown',e=>{if(e.key==='Escape'){if(!tip.hidden)tip.hidden=true;else if(!dialog.open&&document.body.classList.contains('presenting'))present()}});
window.addEventListener('hashchange',render);render();
})();