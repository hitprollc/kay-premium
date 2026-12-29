// 3D house, room pictures and camera views. Needs THREE (r149). Used by index.html as House(canvas, opts).
window.House=(cv,{onTap,still})=>{
const T=THREE;T.ColorManagement.enabled=true;T.ColorManagement.legacyMode=false;
const R=new T.WebGLRenderer({canvas:cv,antialias:true,alpha:true});
R.outputEncoding=T.sRGBEncoding;R.toneMapping=T.ACESFilmicToneMapping;R.shadowMap.enabled=true;R.shadowMap.type=T.PCFSoftShadowMap;
let seed=7;const rnd=()=>(seed=seed*16807%2147483647)/2147483647;
const tex=(w,h,f,rx=1,ry=1)=>{const c=document.createElement('canvas');c.width=w;c.height=h;f(c.getContext('2d'),w,h);const t=new T.CanvasTexture(c);t.wrapS=t.wrapT=T.RepeatWrapping;t.repeat.set(rx,ry);t.encoding=T.sRGBEncoding;t.anisotropy=4;return t};
const planks=(a,n,dir)=>tex(256,256,(g,w)=>{g.fillStyle=a;g.fillRect(0,0,w,w);const s=w/n;for(let i=0;i<n;i++){g.fillStyle=`rgba(${rnd()>.5?'255,220,170':'20,8,0'},${rnd()*.16})`;dir?g.fillRect(i*s,0,s,w):g.fillRect(0,i*s,w,s);for(let k=0;k<9;k++){g.fillStyle=`rgba(30,12,0,${rnd()*.12})`;const p=rnd()*s;dir?g.fillRect(i*s+p,0,1,w):g.fillRect(0,i*s+p,w,1)}g.fillStyle='rgba(15,6,0,.55)';dir?g.fillRect(i*s,0,2,w):g.fillRect(0,i*s,w,2)}});
const speck=(a,n,cols,rx)=>tex(256,256,(g,w)=>{g.fillStyle=a;g.fillRect(0,0,w,w);for(let i=0;i<n;i++){g.fillStyle=cols[i%cols.length];const s=1+rnd()*3;g.fillRect(rnd()*w,rnd()*w,s,s)}},rx,rx);
const tiles=tex(256,256,(g,w)=>{for(let y=0;y<4;y++)for(let x=0;x<4;x++){const v=168+rnd()*26|0;g.fillStyle=`rgb(${v},${v-9},${v-24})`;g.fillRect(x*64,y*64,64,64)}g.strokeStyle='rgba(60,48,34,.55)';g.lineWidth=2;for(let i=0;i<=4;i++){g.strokeRect(i*64,-2,64,260);g.strokeRect(-2,i*64,260,64)}},.35,.35);
const WOOD=planks('#a8703c',8,1),FLOOR=planks('#9a6c42',6,0),GRASS=speck('#4a7a3c',9000,['#5b8f47','#3b6630','#6fa052','#456f35'],5),MARB=speck('#e9e4da',500,['#d9d2c4','#f5f1ea','#cfc6b4'],1);
const LV={},mats=[],all=[];
// a material that belongs to a room glows with that room's light level
const M=(col,rough=.7,metal=0,o={})=>{const m=new T.MeshStandardMaterial({color:col,roughness:rough,metalness:metal,...o});all.push(m);return m};
const kit=room=>{const c={};return(col,rough=.75,metal=0,map)=>{const k=[col,rough,metal,map?.uuid].join();if(!c[k]){const m=M(col,rough,metal,map?{map}:{});m.emissive=m.color.clone().multiply(new T.Color('#ffb060'));if(map)m.emissiveMap=map;m.emissiveIntensity=0;mats.push([room,m,.42]);c[k]=m}return c[k]}};
const bulb=(room,k=2.6,col='#ffd9a0')=>{const m=M('#fff3dc',.5,0,{emissive:col,emissiveIntensity:0});mats.push([room,m,k]);return m};
const add=(p,g,m,x,y,z,sh=1)=>{const o=new T.Mesh(g,m);o.position.set(x,y,z);o.castShadow=!!sh;o.receiveShadow=true;p.add(o);return o};
const gc={};
const rb=(w,h,d,r)=>gc['r'+[w,h,d,r]]||=(()=>{const b=Math.min(r,h/2.02),q=Math.min(r*1.6,w/2-b-.001,d/2-b-.001),a=w/2-b,c=d/2-b,s=new T.Shape;s.moveTo(-a+q,-c);s.lineTo(a-q,-c);s.quadraticCurveTo(a,-c,a,-c+q);s.lineTo(a,c-q);s.quadraticCurveTo(a,c,a-q,c);s.lineTo(-a+q,c);s.quadraticCurveTo(-a,c,-a,c-q);s.lineTo(-a,-c+q);s.quadraticCurveTo(-a,-c,-a+q,-c);const g=new T.ExtrudeGeometry(s,{depth:Math.max(h-2*b,.001),bevelSize:b,bevelThickness:b,bevelSegments:3,curveSegments:5});g.rotateX(-Math.PI/2);g.translate(0,b,0);return g})();
const B=(p,m,x,y,z,w,h,d,r,sh)=>r?add(p,rb(w,h,d,r),m,x,y,z,sh):add(p,gc['b'+[w,h,d]]||=new T.BoxGeometry(w,h,d),m,x,y+h/2,z,sh);
const C=(p,m,x,y,z,a,b,h,n=24)=>add(p,gc['c'+[a,b,h,n]]||=new T.CylinderGeometry(a,b,h,n),m,x,y+h/2,z);
const S=(p,m,x,y,z,r)=>add(p,gc['s'+r]||=new T.SphereGeometry(r,20,14),m,x,y,z);
const tvm=[];const TV=(p,x,y,z,w,ry)=>{const g=new T.Group;g.position.set(x,y,z);g.rotation.y=ry;p.add(g);B(g,M('#0c0c0e',.3,.4),0,0,0,w,w*.57,.06,.02);const t=tex(256,144,(c,w,h)=>{const a=c.createLinearGradient(0,0,0,h);a.addColorStop(0,'#1c4f7a');a.addColorStop(.6,'#e58a4e');a.addColorStop(1,'#12303f');c.fillStyle=a;c.fillRect(0,0,w,h);c.fillStyle='#ffe0a0';c.beginPath();c.arc(170,70,20,0,7);c.fill();c.fillStyle='#0f2431';c.beginPath();c.moveTo(0,144);c.lineTo(0,100);c.lineTo(60,64);c.lineTo(120,108);c.lineTo(170,92);c.lineTo(256,120);c.lineTo(256,144);c.fill()});const m=M('#050506',.18,.2,{emissive:'#fff',emissiveMap:t,emissiveIntensity:0});tvm.push(m);add(g,new T.PlaneGeometry(w*.95,w*.52),m,0,w*.285,.034,0);return g};
const plant=(p,k,x,z,s=1)=>{C(p,k('#e6dccb',.8),x,0,z,.19*s,.14*s,.36*s);for(let i=0;i<9;i++){const g=new T.SphereGeometry(.26*s,8,6);g.scale(.28,1.25,.08);g.translate(0,.32*s,0);const o=add(p,g,k(i%2?'#3d7046':'#558a52',.7),x,.36*s,z);o.rotation.set(.25+rnd()*.55,i*.7,0,'YXZ')}};

const KIT={
s:p=>{const k=kit('s');const c=k('#d9c6a8',.9),c2=k('#b98f5a',.9),w=k('#6d4526',.5);
 C(p,k('#efe4d0',.95),.1,.005,-.1,1.75,1.75,.03,48);B(p,c,0,.12,-1.35,2.7,.34,1,.09);B(p,c,0,.3,-1.76,2.7,.66,.26,.1);B(p,c,-1.35,.12,-1.35,.26,.6,1.02,.09);B(p,c,1.35,.12,-1.35,.26,.6,1.02,.09);
 for(const x of[-.6,.6])B(p,k('#e6d6bb',.95),x,.44,-1.26,1.16,.18,.82,.08);const q=B(p,c2,-.85,.62,-1.5,.46,.42,.16,.07);q.rotation.z=.18;B(p,k('#3f5a4c',.9),.9,.62,-1.5,.42,.4,.16,.07);
 C(p,w,.1,.34,-.05,.62,.62,.06,40);C(p,w,.1,.03,-.05,.1,.26,.32);C(p,k('#f4ead6',.4),.25,.4,-.1,.09,.06,.14);
 B(p,k('#3f5a4c',.9),-1.55,.14,.55,.86,.32,.84,.1);B(p,k('#3f5a4c',.9),-1.9,.3,.55,.2,.56,.84,.08);
 C(p,k('#caa25c',.25,.9),1.85,.03,-1.6,.17,.17,.03);C(p,k('#caa25c',.25,.9),1.85,.05,-1.6,.018,.018,1.5);C(p,bulb('s',1.9),1.85,1.5,-1.6,.17,.27,.32);
 plant(p,k,-1.95,-1.75,1.15);TV(p,2.12,.75,.15,1.7,-Math.PI/2);B(p,w,2,.1,.15,.36,.36,1.9,.03)},
k:p=>{const k=kit('k');const cab=k('#2f3d38',.55),top=k('#efe9dd',.25,0,MARB),w=k('#a8703c',.6);
 B(p,cab,-.35,0,-1.9,3.1,.86,.6,.02);B(p,top,-.35,.86,-1.88,3.16,.06,.66);B(p,cab,-1.3,1.55,-2.02,1.2,.7,.36,.02);B(p,cab,.75,1.55,-2.02,.9,.7,.36,.02);B(p,k('#c9a262',.25,.9),-.2,1.5,-1.98,.7,.14,.44);B(p,k('#c9a262',.25,.9),-.2,1.64,-2.08,.26,.7,.22);
 for(let i=0;i<4;i++)B(p,k('#c9a262',.25,.9),-1.6+i*.8,.62,-1.585,.3,.025,.025);B(p,k('#101010',.2,.4),-.2,.925,-1.86,.62,.012,.42);
 B(p,k('#b9bcbc',.28,.85),1.7,0,-1.85,.82,1.95,.7,.04);B(p,k('#6c6f70',.3,.8),1.43,.75,-1.48,.03,.7,.04);
 B(p,w,-.1,0,-.05,2.1,.84,.72,.03);B(p,top,-.1,.84,-.05,2.34,.07,.92);for(const x of[-.8,-.1,.6]){C(p,w,x,.6,.75,.2,.2,.06);C(p,k('#c9a262',.25,.9),x,0,.75,.025,.025,.6);C(p,k('#c9a262',.25,.9),x,0,.75,.16,.17,.02)}
 for(const x of[-.65,.45]){C(p,k('#15130f',.5),x,1.85,-.05,.008,.008,.6);S(p,bulb('k',2.1),x,1.78,-.05,.13)}
 C(p,k('#d98b3a',.5),.5,.91,-.05,.2,.12,.09);for(const[a,b]of[[.44,.02],[.56,-.1],[.52,.06]])S(p,k('#e9b13f',.5),a,1.02,b-.02,.07);plant(p,k,-1.95,.5,.9)},
c:p=>{const k=kit('c');const w=k('#6d4526',.5),l=k('#f1e9dc',.95);
 C(p,k('#d8c7ab',.95),0,.005,.1,1.8,1.8,.03,48);B(p,w,0,.06,-.65,2.1,.24,2.4,.04);B(p,k('#a5845c',.9),0,0,-1.95,2.9,1.2,.16,.05);B(p,l,0,.3,-.65,1.98,.26,2.3,.1);B(p,k('#40584f',.95),0,.46,-.2,2.08,.16,1.5,.07);B(p,k('#caa66e',.95),0,.6,.22,2.1,.06,.5,.03);
 for(const x of[-.5,.5]){const q=B(p,k('#fffaf0',.95),x,.52,-1.5,.84,.2,.5,.09);q.rotation.x=.25}
 for(const x of[-1.45,1.45]){B(p,w,x,.08,-1.7,.5,.4,.45,.03);C(p,k('#caa25c',.25,.9),x,.48,-1.7,.05,.08,.18);C(p,bulb('c',1.9),x,.66,-1.7,.11,.17,.22)}
 B(p,k('#b98f5a',.9),0,.06,1.05,1.4,.36,.46,.08);plant(p,k,1.85,.7,1)},
t:p=>{const k=kit('t');const w=k('#fbf8f2',.18),g=k('#caa25c',.22,.95),wd=k('#8a5a32',.6);
 B(p,w,-1.1,.02,-1.2,1.05,.6,2,.24);B(p,k('#8fd0d4',.08),-1.1,.6,-1.2,.78,.03,1.7,.012);C(p,g,-1.1,0,-2.05,.025,.025,1.02);B(p,g,-1.1,1,-1.92,.05,.05,.3);
 B(p,wd,.95,.32,-1.85,1.7,.44,.56,.03);B(p,k('#efe9dd',.25,0,MARB),.95,.76,-1.85,1.76,.05,.6);C(p,w,.95,.81,-1.82,.27,.19,.13);C(p,g,.95,.81,-2.06,.02,.02,.32);
 const r=C(p,bulb('t',1.5),.95,0,-2.14,.52,.52,.02,48);r.rotation.x=Math.PI/2;r.position.y=1.62;const m=C(p,M('#cfdadb',.05,1),.95,0,-2.11,.46,.46,.02,48);m.rotation.x=Math.PI/2;m.position.y=1.62;
 C(p,w,1.6,0,-.35,.2,.17,.38);C(p,w,1.6,.38,-.35,.27,.22,.08);B(p,w,1.96,.34,-.35,.2,.52,.52,.05);
 C(p,wd,-.1,.4,.1,.22,.22,.05);C(p,wd,-.1,0,.1,.03,.12,.4);B(p,k('#e9dcc4',.95),-.1,.45,.1,.3,.12,.24,.05);B(p,k('#d9cbb2',.95),.1,.005,.95,1.3,.03,.7,.014);plant(p,k,-1.85,.6,.9)}};
// outside things
const leafA=M('#3c7440',.75,0,{side:T.DoubleSide}),leafB=M('#558f4b',.75,0,{side:T.DoubleSide}),bark=M('#8a6a45',.95);
const palm=(p,x,z,h,s,lean=.12)=>{const g=new T.Group;g.position.set(x,0,z);g.rotation.y=rnd()*6;p.add(g);const n=9,at=t=>[Math.sin(t*1.3)*h*lean,t*h];for(let i=0;i<n;i++){const[a,b]=at(i/n),r=.17*s*(1-i/n*.45);C(g,bark,a,b,0,r*.92,r*1.12,h/n+.03,10)}
 const[a,b]=at(1);for(let i=0;i<13;i++){const L=(1.9+rnd()*.5)*s,q=new T.PlaneGeometry(.62*s,L,4,9);q.translate(0,L/2,0);const v=q.attributes.position,dr=.35+(i%3)*.3;for(let j=0;j<v.count;j++){const t=v.getY(j)/L,w=Math.sin(Math.min(1,t*1.08+.06)*Math.PI)*1.05;v.setXYZ(j,v.getX(j)*w,Math.sin(t*1.5)*L*.5*(1-dr*t*1.5)+(-Math.abs(v.getX(j))*.45),t*L*.93)}q.computeVertexNormals();const o=add(g,q,i%2?leafA:leafB,a,b,0);o.rotation.y=i/13*6.283*2.001+i*.1}
 for(let i=0;i<3;i++)S(g,bark,a+Math.cos(i*2)*.15*s,b-.1,Math.sin(i*2)*.15*s,.1*s)};
const bush=(p,x,z,r)=>{for(let i=0;i<4;i++){const o=S(p,i%2?leafA:leafB,x+(rnd()-.5)*r*1.3,r*.55,z+(rnd()-.5)*r*1.3,+(r*(.6+rnd()*.35)).toFixed(2));o.scale.y=.85}};
const gt=tex(64,64,(g,w)=>{const a=g.createRadialGradient(32,32,0,32,32,32);a.addColorStop(0,'rgba(255,220,160,.9)');a.addColorStop(.3,'rgba(255,190,110,.35)');a.addColorStop(1,'rgba(255,170,80,0)');g.fillStyle=a;g.fillRect(0,0,w,w)});
const halos=[];const halo=(p,room,x,y,z,s,k=.8)=>{const m=new T.SpriteMaterial({map:gt,blending:T.AdditiveBlending,depthWrite:false,transparent:true,opacity:0});const o=new T.Sprite(m);o.position.set(x,y,z);o.scale.setScalar(s);p.add(o);halos.push([room,m,k])};
const lounger=(p,x,z,ry)=>{const g=new T.Group;g.position.set(x,.14,z);g.rotation.y=ry;p.add(g);const w=M('#a8703c',.6),c=M('#f3ebdc',.95);B(g,w,0,.18,.2,.72,.06,1.5,.02);for(const a of[-.28,.28])for(const b of[-.4,.8])B(g,w,a,0,b,.06,.2,.06);B(g,c,0,.24,.25,.66,.1,1.35,.04);const q=B(g,c,0,.3,-.62,.66,.1,.75,.04);q.rotation.x=.75};
const waters=[];const water=(p,x,y,z,w,d)=>{const m=M('#1c8f9b',.06,.1,{emissive:'#1fd0d6',emissiveIntensity:0,transparent:true,opacity:.93});mats.push(['l',m,.75]);const g=new T.PlaneGeometry(w,d,30,14);g.rotateX(-Math.PI/2);const o=add(p,g,m,x,y,z,0);waters.push(g);return o};
const pool=(p,x,z,w,d)=>{const m=M('#efe6d6',.7);B(p,m,x,.02,z-d/2-.17,w+.7,.16,.34,.03);B(p,m,x,.02,z+d/2+.17,w+.7,.16,.34,.03);B(p,m,x-w/2-.17,.02,z,.34,.16,d,.03);B(p,m,x+w/2+.17,.02,z,.34,.16,d,.03);water(p,x,.12,z,w,d)};
const plight=(p,x,z)=>{C(p,M('#1b1815',.5,.5),x,0,z,.035,.045,.5,10);C(p,bulb('l',2.4),x,.5,z,.07,.07,.12,12);halo(p,'l',x,.56,z,1.5,.75)};

// lighting environment for reflections
const env=(()=>{const s=new T.Scene,b=(c,i,x,y,z,w,h,d)=>{const o=new T.Mesh(new T.BoxGeometry(w,h,d),new T.MeshBasicMaterial({color:new T.Color(c).multiplyScalar(i),side:T.DoubleSide}));o.position.set(x,y,z);s.add(o)};b('#3a3f4c',.8,0,0,0,40,40,40);b('#ffe2b4',3.2,-8,9,6,7,5,.2);b('#bcd0ff',1.8,10,8,-4,.2,7,9);b('#ffffff',2.2,0,15,0,10,.2,10);b('#2a1d10',1,0,-12,0,40,.2,40);const g=new T.PMREMGenerator(R),t=g.fromScene(s,.04).texture;g.dispose();return t})();

// studio pictures
const studio=new T.Scene;studio.environment=env;const key=new T.DirectionalLight('#ffe9c8',2.1);key.position.set(4,7,6);key.castShadow=true;key.shadow.mapSize.set(1024,1024);Object.assign(key.shadow.camera,{left:-4,right:4,top:4,bottom:-4});key.shadow.bias=-.0006;key.shadow.normalBias=.03;studio.add(key,new T.HemisphereLight('#cfdcff','#4a3520',.45));const sl=new T.PointLight('#ffc27a',0,6,1.4);sl.position.set(.3,1.9,-.2);studio.add(sl);
const applyLv=()=>{for(const[r,m,k]of mats)m.emissiveIntensity=(LV[r]||0)*k;for(const[r,m,k]of halos)m.opacity=(LV[r]||0)*k*.6;for(const w of['s','k'])if(LG[w])LG[w].intensity=(LV[w]||0)*1.7;for(const w of['c','t'])if(LG[w])LG[w].intensity=(LV[w]||0)*1.25;if(LG.l)LG.l.intensity=(LV.l||0)*1.8};
const LG={},pics={},disp=new T.PerspectiveCamera(26,1,.1,60);
const snap=(sc,cam,w,h)=>{R.setPixelRatio(1);R.setSize(w,h,false);R.setClearColor(0,0);R.render(sc,cam)};
const shoot=()=>{R.toneMappingExposure=1.05;for(const id of['s','k','c','t','l']){const g=new T.Group;studio.add(g);
  if(id==='l'){B(g,M('#6a4a2e',.9),0,-.4,0,4.7,.3,4.700,.1);B(g,M('#fff',.95,0,{map:GRASS}),0,-.12,0,4.6,.12,4.6,.05);pool(g,-.3,.75,2.9,1.7);palm(g,1.45,-1.25,2.500,.72,.1);lounger(g,-1.150,-1,.5);lounger(g,-.1,-1.150,.5);bush(g,-1.8,-1.9,.35);plight(g,1.75,.9);plight(g,-2,-.2)}
  else{const k=kit(id);B(g,M('#1d1813',.6),0,-.32,0,4.900,.26,4.900,.1);B(g,k('#fff',id==='t'?.35:.6,0,id==='t'?tiles:FLOOR),0,-.07,0,4.6,.07,4.6);const wl=k({s:'#e8dcc7',k:'#e3dccf',c:'#8f9d8c',t:'#d6e0dc'}[id],.9);B(g,wl,0,0,-2.3,4.700,2.350,.1);B(g,wl,-2.3,0,0,.1,2.350,4.700);if(id!=='t')B(g,k('#caa25c',.4,.6),id==='k'?-2.23:0,1.25,id==='k'?.1:-2.23,id==='k'?.03:1.2,.65,id==='k'?.9:.03,.01);KIT[id](g)}
  disp.position.set(8.6,7.6,10.4);disp.lookAt(0,id==='l'?.55:.72,0);
  for(const on of[0,1]){for(const r in LV)LV[r]=0;LV[id]=on;applyLv();sl.intensity=id==='l'?0:on*1.6;key.intensity=on?1.5:.5;snap(studio,disp,300,300);pics[id+on]=cv.toDataURL('image/png')}studio.remove(g)}
 key.intensity=2;sl.intensity=0;for(const id of['tv','amp','game','plug']){const g=new T.Group;studio.add(g);const blk=M('#26282b',.32,.55),gold=M('#caa25c',.22,.95),wh=M('#f3efe7',.35);
  if(id==='tv'){TV(g,0,.42,0,3.3,.35);tvm[tvm.length-1].emissiveIntensity=.9;B(g,blk,0,0,.05,1.3,.06,.6,.02);C(g,blk,0,.05,-.05,.07,.07,.45)}
  if(id==='amp'){B(g,blk,0,0,0,3,1,2,.07);const kn=C(g,gold,.95,0,1.03,.3,.3,.16,40);kn.rotation.x=Math.PI/2;kn.position.y=.52;for(let i=0;i<4;i++){const b=C(g,gold,-1.15+i*.3,0,1.02,.07,.07,.07,20);b.rotation.x=Math.PI/2;b.position.y=.3}const d=B(g,M('#1a1206',.2,0,{emissive:'#ffb45a',emissiveIntensity:.9}),-.55,.52,1.005,1.4,.26,.02);d.castShadow=false}
  if(id==='game'){B(g,wh,0,0,0,.8,2.1,1.7,.12);B(g,M('#17181a',.3,.3),0,.1,0,.4,2.06,1.76,.05);const e=B(g,M('#0b2430',.3,0,{emissive:'#4cc3ff',emissiveIntensity:1.300}),0,1.300,.885,.04,.6,.02);e.castShadow=false;const c=new T.Group;c.position.set(1.25,.12,.75);c.rotation.set(-.2,-.4,0);g.add(c);B(c,wh,0,0,0,1.05,.24,.55,.12);for(const x of[-.42,.42]){const q=B(c,wh,x,-.02,.35,.32,.22,.62,.1);q.rotation.y=x}for(const x of[-.18,.18])C(c,M('#17181a',.5),x,.22,.12,.09,.09,.1)}
  if(id==='plug'){const b=C(g,wh,0,0,0,1,1.05,.95,48);b.rotation.x=Math.PI/2;b.position.y=1.05;const f=C(g,M('#e4dfd5',.5),0,0,.5,.74,.74,.08,48);f.rotation.x=Math.PI/2;f.position.y=1.05;for(const x of[-.25,.25]){const h=C(g,M('#1a1714',.6),x,0,.55,.1,.1,.02,20);h.rotation.x=Math.PI/2;h.position.y=1.05}const e=new T.Mesh(new T.TorusGeometry(.88,.035,12,60),M('#fff',.3,0,{emissive:'#ffb45a',emissiveIntensity:1.6}));e.position.set(0,1.05,.5);g.add(e)}
  disp.position.set(4.6,4,8.500);disp.lookAt(0,id==='tv'?1.2:id==='amp'?.5:1,0);disp.fov=24;disp.updateProjectionMatrix();snap(studio,disp,220,220);pics[id]=cv.toDataURL('image/png');studio.remove(g)}
 for(const r in LV)LV[r]=0};
shoot();mats.length=0;tvm.length=0;halos.length=0;waters.length=0;

// the house
const sc=new T.Scene;sc.environment=env;const hits=[];const low=new T.Group,up=new T.Group,roof=new T.Group;sc.add(low,up,roof);
const wall=M('#efe7d9',.85),dark=M('#2a2622',.6,.2),wood=M('#ffffff',.6,0,{map:WOOD}),stone=M('#ffffff',.85,0,{map:tiles}),gl=M('#a9c4cc',.05,.2,{transparent:true,opacity:.2,depthWrite:false}),ledM=M('#ffe3b0',.4,0,{emissive:'#ffc36a',emissiveIntensity:1.500});
const base=C(low,M('#54391f',.95),0,-1.05,0,10,9.300,.85,96);C(low,M('#fff',.95,0,{map:GRASS}),0,-.2,0,10.05,10.05,.2,96);
const ringM=M('#caa25c',.3,.6,{emissive:'#ffb95e',emissiveIntensity:.5}),ring=new T.Mesh(new T.TorusGeometry(10.08,.05,10,160),ringM);ring.rotation.x=Math.PI/2;ring.position.y=-.22;low.add(ring);
B(low,stone,-.4,0,2.200,11.600,.07,7.900,.03);B(low,stone,6.100,0,-2,2,.05,5.500,.02);for(let i=0;i<5;i++)B(low,M('#d7cbb6',.8),4.3+Math.sin(i)*.12,.0,6.500+i*.68,1.300,.07,.5,.03);
B(low,M('#d9cfbe',.8),0,.02,-2,10.300,.16,6.300);
const room=(p,id,x,y,z,w,d,s)=>{const g=new T.Group;g.position.set(x,y,z);p.add(g);const k=kit(id);B(g,k('#fff',id==='t'?.35:.6,0,id==='t'?tiles:FLOOR),0,0,0,w,.03,d);const wl=k({s:'#eadfcb',k:'#e3dccf',c:'#9aa793',t:'#d6e0dc'}[id],.9);B(g,wl,0,0,-d/2+.03,w,2.500,.04);B(g,wl,-w/2+.03,0,0,.04,2.500,d);const q=new T.Group;q.scale.setScalar(s);q.position.set(0,.03,-d/2+2.250*s);g.add(q);KIT[id](q);const l=new T.PointLight('#ffbd72',0,5.500,1.500);l.position.set(0,1.900,.4);g.add(l);LG[id]=l;const h=new T.Mesh(new T.BoxGeometry(w,2.500,d+.7),new T.MeshBasicMaterial({visible:false}));h.position.y=1.300;h.userData.id=id;g.add(h);hits.push(h);return g};
const glassF=(p,x0,x1,y,h,z,n)=>{B(p,gl,(x0+x1)/2,y,z,x1-x0,h,.04,0,0);const w=(x1-x0)/n;for(let i=0;i<=n;i++)B(p,dark,x0+i*w,y,z,.07,h,.1);B(p,dark,(x0+x1)/2,y+h-.07,z,x1-x0,.07,.1);B(p,dark,(x0+x1)/2,y,z,x1-x0,.06,.1)};
const glassS=(p,z0,z1,y,h,x,n)=>{B(p,gl,x,y,(z0+z1)/2,.04,h,z1-z0,0,0);const w=(z1-z0)/n;for(let i=0;i<=n;i++)B(p,dark,x,y,z0+i*w,.1,h,.07);B(p,dark,x,y+h-.07,(z0+z1)/2,.1,.07,z1-z0);B(p,dark,x,y,(z0+z1)/2,.1,.06,z1-z0)};
room(low,'s',-2.100,.18,-2,5.700,5.900,1.200);room(low,'k',2.900,.18,-2,4.100,5.900,.92);
B(low,wall,0,.18,-5,10.200,2.700,.15);B(low,wall,-5,.18,-2,.15,2.700,6);B(low,wall,.8,.18,-3,.12,2.650,4);
glassF(low,-4.950,3,.18,2.700,.98,7);B(low,wood,4,.18,.98,2.050,2.700,.16);B(low,M('#3b2615',.5),4.150,.18,1.080,1.050,2.250,.06);B(low,M('#caa25c',.2,.95),3.780,1,1.140,.04,.75,.04);
B(low,wall,5,.18,-4.400,.15,2.700,1.200);B(low,wall,5,.18,.2,.15,2.700,1.550);B(low,wall,5,.18,-2.180,.15,.85,3.300);B(low,wall,5,2.530,-2.180,.15,.35,3.300);glassS(low,-3.800,-.58,1.030,1.500,5,3);
B(low,dark,-5.750,.07,1.900,.12,2.850,.12);
// upper floor
B(up,wall,-1.300,2.900,-1.400,9.700,.24,7.500);B(up,wood,4.450,2.900,-1.400,1.800,.24,7.500);
room(up,'c',-3.450,3.140,-1.700,5,6.500,1.080);room(up,'t',1.250,3.140,-1.700,4.250,6.500,.95);
B(up,wall,-1.300,3.140,-5,9.500,2.600,.15);B(up,wall,-6,3.140,-1.400,.16,2.600,7.400);B(up,wall,3.400,3.140,-3.800,.16,2.600,2.500);B(up,wall,3.400,3.140,1.350,.16,2.600,2);B(up,wall,3.400,3.140,-1.100,.16,.9,2.900);B(up,wall,3.400,5.250,-1.100,.16,.5,2.900);glassS(up,-2.540,.34,4.040,1.210,3.400,2);B(up,wall,-.9,3.140,-2.500,.1,2.550,5);
glassF(up,-5.900,-1.700,3.140,2.600,1.580,4);B(up,wood,-.95,3.140,1.600,1.500,2.600,.16);B(up,wall,1.600,3.140,1.600,3.600,1.100,.14);B(up,wall,1.600,5.350,1.600,3.600,.4,.14);B(up,wall,.0,4.240,1.600,.45,1.110,.14);B(up,wall,3.150,4.240,1.600,.45,1.110,.14);glassF(up,.2,2.950,4.240,1.110,1.600,3);
for(const[x,z,w,d]of[[5.300,-1.400,.04,7.400],[4.350,2.270,1.900,.04],[-3.900,2.270,4.100,.04]]){B(up,gl,x,3.140,z,w,.85,d,0,0);B(up,M('#caa25c',.25,.9),x,3.990,z,w+.02,.04,d+.02)}
{const g=new T.Group;g.position.set(4.350,3,-1.600);g.scale.setScalar(.85);up.add(g);lounger(g,0,0,.2);plant(g,(c,r)=>M(c,r),.3,-2.300,1.2)}
add(up,new T.BoxGeometry(9.500,.04,.05),ledM,-1.300,2.890,2.340,0);
// roof
B(roof,dark,-1.300,5.760,-1.400,10.200,.26,8.100,.04);B(roof,M('#4a443c',.9),-1.300,6.020,-1.400,9.700,.03,7.600);add(roof,new T.BoxGeometry(10.100,.05,.04),ledM,-1.300,5.770,2.660,0);add(roof,new T.BoxGeometry(.04,.05,8),ledM,3.810,5.770,-1.400,0);B(roof,M('#6f8f9c',.05,.6),-3.500,6.040,-1.600,2,.05,2,.02);B(roof,wall,1.900,6.040,-3.600,1.100,.45,1,.03);
// garden
pool(low,-2.300,4.900,5.200,2.200);lounger(low,1.700,4.300,-.25);lounger(low,2.750,4.200,-.25);
palm(low,-7.700,1.700,5.200,1.150);palm(low,7.900,-2.600,6.100,1.250,.08);palm(low,7,4.300,3.600,.9,.16);palm(low,-7.300,-4.600,5.800,1.150);
for(const[x,z,r]of[[6.200,1.900,.55],[7,.9,.4],[-7.200,4.200,.5],[-8.200,-.6,.6],[2.200,7.900,.5],[-.6,8.700,.42],[-5.700,6.700,.55],[8.500,1.600,.5],[5.900,6.400,.45],[8.800,-.4,.4],[6.400,-6.300,.6]])bush(low,x,z,r);
for(const[x,z]of[[5.300,5.900],[3.300,7.700],[-5.850,3.300],[-5.600,6.050],[6.600,-4.200],[6.700,.4]])plight(low,x,z);
LG.l=new T.PointLight('#a8e4f0',0,6,1.600);LG.l.position.set(-2.300,1.300,4.900);sc.add(LG.l);
{const l=new T.PointLight('#ffc27a',.9,6,1.700);l.position.set(4,2.500,2);sc.add(l);LG.p=l}
const sun=new T.DirectionalLight('#fff',1);sun.castShadow=true;sun.shadow.mapSize.set(2048,2048);Object.assign(sun.shadow.camera,{left:-12,right:12,top:12,bottom:-12,near:1,far:60});sun.shadow.bias=-.0005;sun.shadow.normalBias=.04;const hemi=new T.HemisphereLight('#fff','#443322',1);sc.add(sun,hemi);R.shadowMap.autoUpdate=false;
const TM={maten:['#fff1d8',2.900,'#cfe3ff','#8a7350',.7,.75,.95,[9,14,11]],solèy:['#ff9b54',2.200,'#c9a0b8','#5a3a24',.5,.5,1.1,[-13,6,9]],lannwit:['#b4c2ea',.7,'#6a78a4','#2a2018',.35,.22,1.25,[8,14,6]]};
let time='lannwit',exp=1,tl='';const setTime=t=>{time=t;const[a,b,c,d,e,f,g,p]=TM[t];sun.color.set(a);sun.intensity=b;hemi.color.set(c);hemi.groundColor.set(d);hemi.intensity=e;for(const m of all)m.envMapIntensity=f;exp=g;sun.position.set(...p);LG.p.intensity=t==='maten'?0:.9;ledM.emissiveIntensity=t==='maten'?.35:1.500;R.shadowMap.needsUpdate=true;wake()};
const cam=new T.PerspectiveCamera(28,1,1,120);let az=.62,azT=.62,el=.4,elT=.4,ex=0,exT=0,W=0,H=0,pr=Math.min(devicePixelRatio||1,2),zoom=1,tgt={},tv=0,tvT=0,arm=0,armT=0,raf=0,last=0,act=0,slow=0,on=true;
const place=()=>{const a=W/H,v=Math.tan(cam.fov*Math.PI/360),D=Math.max(11/(v*a),(7.900+ex*3.200)/v)*zoom,y=.9+ex*3.300;cam.aspect=a;cam.position.set(Math.sin(az)*Math.cos(el)*D,y+Math.sin(el)*D,Math.cos(az)*Math.cos(el)*D);cam.lookAt(0,y,0);cam.updateProjectionMatrix()};
const size=()=>{const r=cv.parentElement.getBoundingClientRect();if(!r.width)return;W=r.width;H=r.height;R.setPixelRatio(pr);R.setSize(W,H,false);wake()};
const wave=t=>{for(const g of waters){const v=g.attributes.position;for(let i=0;i<v.count;i++){const x=v.getX(i),z=v.getZ(i);v.setY(i,Math.sin(x*3.100+t*1.500)*.018+Math.sin(z*4.300+x*1.700-t*1.900)*.016)}v.needsUpdate=true;g.computeVertexNormals()}};wave(0);
const draw=()=>{if(!W)return;R.toneMappingExposure=exp;place();R.render(sc,cam)};
const near=(a,b,k)=>Math.abs(b-a)<.002?b:a+(b-a)*k;
const step=n=>{raf=0;if(!on||!W)return;const dt=n-last;const idle=!still&&!slow&&n-act<45000;let mv=false;if(dt<15)return raf=requestAnimationFrame(step);if(dt<200&&dt>60&&++step.c>25&&!slow){slow=1;pr=Math.min(pr,1.250);R.setPixelRatio(pr);R.setSize(W,H,false)}last=n;const k=still?1:Math.min(1,dt/1000*5.500);
 const go=(a,b)=>{const r=near(a,b,k);if(r!==b)mv=true;return r};for(const r of['s','k','c','t','l'])LV[r]=go(LV[r]||0,tgt[r]||0);const e0=ex;ex=go(ex,exT);tv=go(tv,tvT);arm=go(arm,armT);az=go(az,azT+(idle&&!drag?Math.sin(n/5200)*.07:0));el=go(el,elT);
 if(e0!==ex){up.position.y=ex*3.600;roof.position.y=ex*6.500;R.shadowMap.needsUpdate=true}
 for(const m of tvm)m.emissiveIntensity=tv*1.150;ringM.emissive.set(arm>.5?'#ff5a3c':'#ffb95e');ringM.emissiveIntensity=.35+arm*(1.600+(still?0:Math.sin(n/300)*.7));if(idle)wave(n/1000);applyLv();draw();if(mv||idle||drag)raf=requestAnimationFrame(step)};step.c=0;
const wake=()=>{act=performance.now();if(!raf){last=act-16;raf=requestAnimationFrame(step)}};
let drag=null;cv.style.touchAction='pan-y';cv.addEventListener('pointerdown',e=>{drag={x:e.clientX,y:e.clientY,a:azT,e:elT,m:0};try{cv.setPointerCapture(e.pointerId)}catch{}wake()});
cv.addEventListener('pointermove',e=>{if(!drag)return;const dx=e.clientX-drag.x,dy=e.clientY-drag.y;drag.m=Math.max(drag.m,Math.hypot(dx,dy));azT=drag.a-dx*.008;if(e.pointerType==='mouse')elT=Math.max(.16,Math.min(1.150,drag.e+dy*.005));wake()});
const ray=new T.Raycaster;cv.addEventListener('pointerup',e=>{const d=drag;drag=null;if(d&&d.m<8){const r=cv.getBoundingClientRect();ray.setFromCamera(new T.Vector2((e.clientX-r.left)/r.width*2-1,1-(e.clientY-r.top)/r.height*2),cam);let h=ray.intersectObjects(hits)[0]?.object.userData.id;if(!h){const p=ray.ray.intersectPlane(new T.Plane(new T.Vector3(0,1,0),-.1),new T.Vector3);if(p&&p.x>-5.200&&p.x<.7&&p.z>3.500&&p.z<6.300)h='l'}if(h)onTap(h)}wake()});
cv.addEventListener('pointercancel',()=>{drag=null});
new ResizeObserver(size).observe(cv.parentElement);
new IntersectionObserver(e=>{on=e[0].isIntersecting;if(on)wake()}).observe(cv);
// security cameras look at the same scene
const VC={lakou:[[8.500,4.600,8.500],[-1.500,.6,3]],pòt:[[7.600,3.300,6.200],[3.700,1.200,.8]],salon:[[.3,2.650,.7],[-3.200,.6,-4]]};const c2=new T.PerspectiveCamera(58,16/9,.1,80);
const view=(id,out)=>{const v=VC[id];if(!v||!out)return;const w=out.width,h=out.height,e0=ex;up.position.y=roof.position.y=0;c2.position.set(...v[0]);c2.lookAt(...v[1]);R.toneMappingExposure=exp*1.250;for(const r in tgt)LV[r]=tgt[r];applyLv();for(const m of tvm)m.emissiveIntensity=tvT;snap(sc,c2,w,h);const g=out.getContext('2d');g.fillStyle='#0a0d10';g.fillRect(0,0,w,h);g.drawImage(cv,0,0,w,h);const s=g.createRadialGradient(w/2,h/2,h*.4,w/2,h/2,w*.62);s.addColorStop(0,'#0000');s.addColorStop(1,'#000a');g.fillStyle=s;g.fillRect(0,0,w,h);up.position.y=e0*3.600;roof.position.y=e0*6.500;R.setPixelRatio(pr);if(W)R.setSize(W,H,false);wake()};
setTime(time);size();
return{pics,view,setTime,size,set:(rooms,o)=>{tgt=rooms;tvT=o.tv?1:0;armT=o.arm?1:0;wake()},explode:v=>{exT=v?1:0;elT=v?.55:.4;wake()},get time(){return time},turn:a=>{azT+=a;wake()}}};
