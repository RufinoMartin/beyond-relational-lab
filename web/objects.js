// Draw the three supply-chain objects in a shared axonometric projection.
function object(kind){
 let s='';const a='#accdd9',b='#608a9d',c='#37566b',e='#e2f6ff',lo='#142c3b',hi='#31576a',lit='#97cbdc',ink='#0d202d',lime='var(--signal)';
 const fmt=n=>Math.round(100*n)/100, pos=([x,y,z])=>`${fmt(.91*(x-y))},${fmt(.44*(x+y)-z)}`;
 const line=(v,col=b,w=.75,f='none',op=1,close=false)=>{s+=`<path d="M${v.map(pos).join('L')}${close?'Z':''}" fill="${f}" stroke="${col}" stroke-width="${w}" opacity="${op}"/>`};
 const face=(v,f=lo,col=b,w=.8)=>line(v,col,w,f,1,true);
 function box(x,y,z,w,d,h,top=hi,l=lo,r=ink,edge=b,weight=.85){let u=x+w,v=y+d,t=z+h;face([[x,v,z],[u,v,z],[u,v,t],[x,v,t]],l,edge,weight);face([[u,y,z],[u,v,z],[u,v,t],[u,y,t]],r,edge,weight);face([[x,y,t],[u,y,t],[u,v,t],[x,v,t]],top,edge,weight)}
 const circ=(x,y,z,r,f,col=b,w=.8)=>s+=`<ellipse cx="${fmt((x-y)*.91)}" cy="${fmt((x+y)*.44-z)}" rx="${fmt(1.287*r)}" ry="${fmt(.622*r)}" fill="${f}" stroke="${col}" stroke-width="${w}"/>`;
 function drum(x,y,z,r,h,band=false){let u=1.287*r,v=.622*r,X=.91*(x-y),Y=.44*(x+y)-z;
  s+=`<path d="M${fmt(X-u)},${fmt(Y-h)}v${h}a${fmt(u)},${fmt(v)} 0 0 0 ${fmt(2*u)},0v-${h}Z" fill="url(#metal${kind})" stroke="${a}" stroke-width=".8"/>`;
  for(let k=1;k<=10;k++){let i=k/11*Math.PI;let j=fmt(X+u*Math.cos(i)),m=fmt(Y+v*Math.sin(i));s+=`<path d="M${j} ${m}v-${h}" opacity=".53" stroke="${k>6?lit:b}" stroke-width=".47"/>`}
  for(let i of [2,h*.42,h*.83,h-2])s+=`<path d="M${fmt(X-u)} ${fmt(Y-i)}a${fmt(u)},${fmt(v)} 0 0 0 ${fmt(2*u)},0" stroke="${band&&i==h*.83?lime:a}" stroke-width="${i==h*.83&&band?2.25:.75}" fill="none"/>`;
  circ(x,y,z+h,r,'#396479',e);circ(x,y,z+h,r*.75,'none',a,.53);circ(x,y,z+h,1.5,ink,a,.6)
 }
 function pipe(v){line(v,ink,4);line(v,a,2.65);line(v.map(([x,y,z])=>[x,y,z+.57]),e,.78)}
 function wall(x,y,z,w,d,h,rows){
  box(x,y,z,w,d,h,'#32566a','#1a394a','#102837',a);
  for(let i=2;i<w-1;i+=2.4)line([[x+i,y+d,z+1],[x+i,y+d,z+h-1]],b,.48);
  for(let i=2;i<d-1;i+=2.4)line([[x+w,y+i,z+1],[x+w,y+i,z+h-1]],c,.6);
  for(let j=0;j<rows;j++){
   let z1=z+h-9-j*9;
   for(let i=3;i<w-5;i+=7)face([[x+i,y+d,z1],[x+i+5,y+d,z1],[x+i+5,y+d,z1+4],[x+i,y+d,z1+4]],j===0&&i<18?lime:lit,a,.32);
   for(let i=3;i<d-5;i+=7)face([[x+w,y+i,z1],[x+w,y+i+5,z1],[x+w,y+i+5,z1+4],[x+w,y+i,z1+4]],'#548193',a,.32)
  }
 }
 s=`<defs><linearGradient id="metal${kind}"><stop stop-color="#27485a"/><stop offset=".24" stop-color="#608597"/><stop offset=".59" stop-color="#264759"/><stop offset="1" stop-color="#112735"/></linearGradient></defs>`;
 box(-50,-50,-9,100,100,4,lo,ink,ink,c);box(-52,-52,-5,104,104,5,'#102633','#1c3646','#0d1d29',b);
 for(let t=-48;t<=48;t+=8){line([[t,-52,0],[t,52,0]],c,.43);line([[-52,t,0],[52,t,0]],c,.43)}
 for(let x of [-47,47])for(let y of [-47,47])circ(x,y,0,1.1,'none',b);
 line([[-52,52,-2],[-26,52,-2]],lime,1.55);line([[52,-37,-2],[52,-16,-2]],a,1.2);
 if(kind==='jp'){
  drum(-24,-27,0,9,90,true);drum(-2,-29,0,6.5,69);drum(19,-29,0,5,58,true);
  for(let z of [30,55,76]){circ(-24,-27,z,11,'none',lit);circ(-24,-27,z+4,11,'none',a,.6);for(let i=0;i<6;i++){let x=-24+11*Math.cos(i*.57-.6),y=-27+11*Math.sin(i*.57-.6);line([[x,y,z],[x,y,z+4]],a,.55)}}
  for(let i=0;i<18;i++)line([[-30,-16,i*4.2+5],[-25,-16,i*4.2+5]],e,.8);
  for(let x of [-30,-25])line([[x,-16,2],[x,-16,83]],a,.8);
  pipe([[-24,-27,90],[-24,-27,98],[-19,-27,101],[-7,-27,101],[-2,-27,98],[-2,-27,69]]);
  pipe([[-2,-29,69],[-2,-29,77],[1,-29,80],[16,-29,80],[19,-29,77],[19,-29,58]]);
  wall(-43,-7,0,33,26,22,1);wall(3,-10,0,35,24,35,2);box(7,-5,35,19,13,5,hi,lo,ink,lit);
  for(let x=10;x<25;x+=3)line([[x,-4,40],[x,7,40]],a,.55);
  drum(-23,29,0,13,33,true);drum(5,29,0,12,26);drum(32,27,0,9,22,true);
  for(let v of [0,5])pipe([[-19+v,26,33],[-19+v,26,43],[-19+v,22,46],[-19+v,8,46],[-19+v,5,43],[-19+v,5,22]]);
  pipe([[5,29,26],[5,29,36],[9,29,39],[28,29,39],[32,29,36],[32,29,22]])
 }else if(kind==='tw'){
  for(let i=-33;i<=33;i+=6)for(let j of [-1,1])for(let k of [false,true]){let tr=(u,v,z)=>k?[u,v,z]:[v,u,z];line([tr(i,34*j,21),tr(i,42*j,21),tr(i,45*j,16),tr(i,45*j,6),tr(i,48*j,3),tr(i,51*j,3)],a,2.3);line([tr(i+1,34*j,22),tr(i+1,42*j,22),tr(i+1,45*j,17),tr(i+1,45*j,7),tr(i+1,49*j,4)],e,.65)}
  for(let z of [10,15,20,25,30])box(-38,-38,z,76,76,4,'#254b5e',lo,ink,z===25?lime:lit,.9);
  box(-35,-35,34,70,70,4,'#193848',lo,ink,a);
  for(let i=-30;i<=30;i+=4)for(let j of [-1,1])for(let k of [false,true]){let tr=(u,v)=>k?[u,v,38.3]:[v,u,38.3];let v=Math.max(19,Math.abs(i));if(v<31){line([tr(i,j*35),tr(i,j*(v+2)),tr(i*.65,j*v),tr(i*.65,j*17)],b,.7);circ(...tr(i,j*32),.72,lit)}}
  box(-19,-19,38,38,38,5,'#3c6170',lo,ink,e);box(-16,-16,43,32,32,3,'#2b4343',lo,ink,lime,1.1);
  for(let i=-14;i<15;i+=5)for(let j=-14;j<15;j+=5)face([[i,j,46],[i+3.8,j,46],[i+3.8,j+3.8,46],[i,j+3.8,46]],(i+j)%3===0?'#89996a':'#647950',lime,.48);
  circ(-30,30,38,1.65,lime,lime)
 }else{
  for(let x of [-32,-16]){drum(x,-29,0,4.8,x===-32?75:61,true)}
  wall(6,-37,0,30,29,53,5);box(9,-34,53,24,23,2,hi,lo,ink,lit);box(15,-28,55,12,11,7,hi,lo,ink,a);
  wall(-41,-14,0,82,50,28,1);
  for(let i=0;i<4;i++){let x=-41+i*20.5,X=x+20.5;face([[x,-14,28],[x,36,28],[x,36,41],[x,-14,41]],'#385a68',a);face([[x,36,28],[x,36,41],[X,36,28]],lo,a);face([[x,-14,41],[x,36,41],[X,36,28],[X,-14,28]],hi,a);for(let j=2;j<50;j+=3)line([[x,j-14,41],[X,j-14,28]],b,.55);line([[x+3,36,31],[x+3,36,36],[x+11,36,31],[x+3,36,31]],lit,.4,lit)}
  for(let x of [-35,-15,5]){face([[x,36,0],[x+15,36,0],[x+15,36,14],[x,36,14]],ink,a,.8);for(let j=2;j<14;j+=2.3)line([[x+1,36,j],[x+14,36,j]],b,.55);line([[x,36,16],[x+15,36,16]],lime,1.65)}
  box(28,33,0,18,11,12,hi,lo,ink,lit);box(29,34,12,16,9,2,hi,lo,ink,a);
  for(let j=0;j<3;j++)box(42,16-j*12,0,7,9,6,hi,lo,ink,a,.62)
 }
 return `<svg class="model" aria-hidden="true" viewBox="-106 -133 212 195" stroke-linejoin="round" stroke-linecap="round">${s}</svg>`;
}
