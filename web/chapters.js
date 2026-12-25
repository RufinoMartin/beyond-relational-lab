// A chapter is a view over a recorded case. Questions have no verdict of their own.
const chapters = [
 ['The call','T01',''], ['Three suppliers?','T02','teams'], ['A second factory','T03',''],
 ['Break it','T04',''], ['Prove it','T04','proof'], ['Make the call','T03','question']
];
const allowedPages = {teams:['T02'],proof:['T04','T03','T21','T22'],question:['T03']};
let page='', chapter=1, resume='', selectedTeam='';
const two=n=>String(n).padStart(2,'0');
const chaptersHTML = () => chapters.map(([name],i)=>`<button data-chapter="${i+1}" aria-label="${i+1}. ${name}" aria-current="${chapter===i+1?'step':'false'}"><b>${two(i+1)}</b><span>${name}</span></button>`).join('');
function openChapter(n){const [,key,screen]=chapters[n-1];go(key,lens,screen)}
function routeState(){
 const [k,v,p='',anchor='',...rest]=location.hash.slice(1).split('/');
 if(location.hash==='#scale')return [lastReader?.id||dataState[0],'network','scale',''];
 if(!location.hash||location.hash==='#data')return ['T03','network','data','meaning'];
 if(k==='data')return !rest.length&&!anchor&&dataCases.includes(v)&&['meaning','tables'].includes(p)&&cases[v]?.relational?[v,'network','data',p]:null;
 if(anchor && (p!=='explore'||!Object.hasOwn(allowedPages,anchor)||!allowedPages[anchor].includes(k)))return null;
 if(rest.length||!order.includes(k)||!views.includes(v)||!Object.hasOwn(cases,k))return null;
 if(p&&!(['explore'].includes(p)||(Object.hasOwn(allowedPages,p)&&allowedPages[p].includes(k))))return null;
 return [k,v,p,anchor];
}
function unavailable(){
 if(dialog.open)dialog.close();
 $('#scaleView').hidden=true;$('#dataView').hidden=true;$('#readerError').hidden=false;$('main').hidden=true;
 for(const b of all('nav button'))b.disabled=true;
 $('#result').replaceChildren();$('#plot').replaceChildren();$('#other').replaceChildren();
}
function edgeProof(part){
 return Object.values(s.edges).filter(e=>[e.subject_id,e.object_id].includes(part)).map(e=>`<details><summary>${esc(e.subject_id)} ${esc(e.predicate_label)} ${esc(e.object_id)}</summary><p>${esc(e.edge_id)} · ${esc(e.source_system)} · ${date(e.effective_from)} until ${date(e.effective_to)} (exclusive)</p>${row(e.source_record_id)}</details>`).join('');
}
function chapterTitle(n,question,context,beat,text,action){
 $('.eyebrow').innerHTML=`<b>[ ${two(n)} ]</b><i></i>${chapters[n-1][0]}`;
 $('h1').innerHTML=question;$('.brief').innerHTML=context;
 $('#beat').textContent=beat;$('#story').textContent=text;$('#action span').textContent=action;
 $('#detour').replaceChildren();document.title=chapters[n-1][0]+' · Beyond Relational';
}
function teamScene(){
 chapterTitle(2,'Three names. <em>How many suppliers?</em>', 'You ask who supplies the component. Three teams send three records. Which one identifies the factory that can confirm a shipment?', 'Sourcing · A new offer','A factory in Malaysia offers all 100 components. Would that change your reply?', 'Check the offer');
 const teams=[['V104','Procurement','Formosa Microelectronics Ltd.'],['S201','Engineering','Formosa Microelectronics · Taichung Plant'],['G008','Finance','Formosa Industrial Holdings']];
 $('#chapterBody').innerHTML=`<div class="teams"><div class="directory"><span class="tag">Source records · Select a name</span>${teams.map(([code,team,label])=>`<button data-team="${code}" aria-pressed="false"><span><small>${team}</small>${label}</span><b>${code}</b>${svg('go')}</button>`).join('')}</div><div class="identityTree" aria-label="Company hierarchy">${[['G008','Parent company','owns'],['V104','Operating company','operates'],['S201','Site · TW01','']].map(([code,label,rel])=>`<button data-team="${code}" aria-pressed="false"><b>${code}</b>${label}</button>${rel?`<small>↓ ${rel}</small>`:''}`).join('')}</div><section id="explain" aria-live="polite"><span class="tag">Order O-1042</span><h2>Who can ship?</h2><p>Match a name to its role. Follow the link from a company to the place that actually makes the part.</p>${poplink('TW01','Read the dispatch notice')}</section></div>`;
}
function highlight(code){
 selectedTeam=code;
 const [title,copy]=({V104:['The company','V104 operates the Taichung plant. A contract with the company doesn’t establish whether that particular factory can ship.'],S201:['One site, two codes','Engineering calls the factory S201. Dispatch calls it TW01. That’s the same plant that just said it can’t deliver. There’s no extra source here.'],G008:['The parent','Finance groups purchases under G008. That tells us who owns the vendor, not whether the parent can make this part.']})[code];
 for(const b of all('[data-team]'))b.setAttribute('aria-pressed',b.dataset.team===code);
 $('#explain').innerHTML=`<span class="tag">${code} · Order O-1042</span><h2>${title}</h2><p>${copy}</p>${poplink('name'+code,'What an ontology adds')}`;
}
function approvalScene(){
 const q=facts('Q-077'),arr=facts('L-077').promised_date,day=s.context.as_of,due=s.context.due_date;
 const rule=s.routes.M.tests.find(t=>t.rule_id==='R-DATES'),strict=!!s.context.policy.require_through_delivery;
 const start=Date.parse(q.valid_from),pos=d=>100*(Date.parse(d)-start)/(Date.parse(due)-start);
 const events=[['Approval begins',q.valid_from],['Your decision',day],['Approval ends',q.valid_to],['Parts promised',arr],['Order due',due]];
 chapterTitle(5,'Which date <em>counts?</em>','Quality approved Malaysia for this component at the German plant. Try changing the date of your decision, then the rule itself.','06 / Make the call','Return to the original offer on 31 January. This time you’ll have to make the call yourself.','Reopen the file');
 const options=[['T03','31 Jan'],['T04','1 Feb'],['T21','On decision'],['T22','Through delivery']];
 $('#chapterBody').innerHTML=`<div class="proofLayout"><div class="ruler"><div class="tag">Q-077 · Malaysia · Calendar days</div><div id="timeline" role="img" aria-label="${events.map(([name,d])=>name+': '+date(d)).join('; ')}. End date excluded."><div class="axis"><i style="width:${pos(q.valid_to)}%"></i></div>${events.map(([label,d],i)=>`<div class="track t${i}"><span>${label}</span><i><b style="left:${pos(d)}%"></b></i><strong>${date(d).slice(0,-5)}</strong></div>`).join('')}</div><div class="small">○ First day outside the approval period</div></div><section class="testRule"><span class="tag">Date check · ${id}</span><h2 class="${rule.outcome}">${rule.outcome==='pass'?'In date':'Outside approval'}</h2><p>${strict?'The promised delivery falls after the approval ends.':rule.outcome==='pass'?'31 January is the last valid day. Under this rule, the later arrival is allowed.':'The end date itself is excluded. No shipment date or quantity changed.'}</p>${poplink('dateCheck','Inspect the rule and record')}</section></div><div class="switches">${['Decision date','Policy on 31 Jan'].map((name,n)=>`<div role="group" aria-label="${name}"><span>${name}</span>${options.slice(n*2,n*2+2).map(([k,label])=>`<button data-proof="${k}" aria-pressed="${id===k}">${label}</button>`).join('')}</div>`).join('')}</div><p class="small probeNote">Date test: original policy. Policy test: both replays include the same S201 site mapping. Each test replaces the previous one.</p>`;
}
function finalScene(){
 const p=prompts.file;
 chapterTitle(6,'Would you <em>count Malaysia?</em>', 'Back to <strong>31 January</strong>. Taiwan still can’t deliver. The offer from Malaysia is unchanged.','O-1042 · Your judgement','What would you need to see before confirming 5 February to Nordwerk?','Reveal without choosing');
 $('#chapterBody').innerHTML=`<div class="finalScene"><div><span class="tag">Quality · File Q-077</span><h2>“We have the approval number. We can’t find the document.”</h2><p>The dates in the register cover today. Malaysia can send all 100 components by 3 February. The document is the only missing item.</p></div><div><span class="tag">How would you classify this order?</span>${p.choices.map(([text],i)=>`<button data-pick="file/${i}">${text} ${svg('go')}</button>`).join('')}</div></div>`;
}
function displayChapter(){
 const special=!!page&&page!=='explore';
 chapter=({teams:2,proof:5,question:6})[page]||Number(headings[id][0]);
 $('#chapterNav').innerHTML=chaptersHTML();$('#chapterNav').hidden=page==='explore';
 $('#steps').hidden=page!=='explore';
 $('.stage').hidden=special;$('#chapterBody').hidden=!special;$('#chapterBody').replaceChildren();
 if(page==='teams'){teamScene();if(selectedTeam)highlight(selectedTeam)}else if(page==='proof')approvalScene();else if(page==='question')finalScene();
 else if(page!=='explore'&&id==='T02'){
  $('#beat').textContent='02 / Three suppliers?';$('#story').textContent='Three teams have sent supplier records. Is there another factory in the list?';$('#action span').textContent='Compare the names';
  $('#detour').innerHTML=jump('T20','What if Taiwan says yes?')+poplink('offer','Skip to the second source');
 }else if(page!=='explore'&&id==='T04'){
  $('#beat').textContent='05 / Prove it';$('#story').textContent='The parts are still due on 3 February. Why did waiting one day change our answer?';$('#action span').textContent='Check the dates';$('#detour').replaceChildren();
 }
}
function followStory(){
 if(page==='teams')return panel('offer');
 if(page==='proof')return openChapter(6);
 if(page==='question')return choose('file/skip');
 if(page!=='explore'&&id==='T02')return openChapter(2);
 if(page!=='explore'&&id==='T04')return openChapter(5);
 const actions={T01:()=>panel('call'),T02:()=>panel('offer'),T03:()=>go('T04'),T04:()=>panel('file'),T05:()=>panel('debrief'),T07:()=>lens==='capacity'?panel('MY02'):go(id,'capacity'),T20:()=>go('T02'),T21:()=>panel('S201'),T22:()=>go('T21')};
 actions[id]();
}