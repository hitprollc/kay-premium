// Flat drawing of the house, shown until the 3D one is ready and where WebGL is missing.
// isometric house
const iso=(x,y,z=0)=>[((x-y)*22.500).toFixed(1),((x+y)*13-z*27).toFixed(1)].join();
const pg=(ps,f,x='')=>`<polygon points="${ps.map(p=>iso(...p)).join(' ')}" fill="${f}" ${x}/>`;
const box=(x0,x1,y0,y1,z0,z1,t,l,r)=>pg([[x0,y0,z1],[x1,y0,z1],[x1,y1,z1],[x0,y1,z1]],t)+pg([[x0,y1,z0],[x1,y1,z0],[x1,y1,z1],[x0,y1,z1]],l)+pg([[x1,y0,z0],[x1,y1,z0],[x1,y1,z1],[x1,y0,z1]],r);
const fy=(y,a,b,c,d)=>[[a,y,c],[b,y,c],[b,y,d],[a,y,d]],fx=(x,a,b,c,d)=>[[x,b,c],[x,a,c],[x,a,d],[x,b,d]];
const win=(id,face,k,a,b,c,d,n)=>{const q=(a,b,c,d,f,x)=>pg(face(k,a,b,c,d),f,x);let m='',w=(b-a)/n;
 for(let i=1;i<n;i++)m+=q(a+w*i-.05,a+w*i+.05,c,d,'#15110d');
 const h=d-c,inside={s:q(a+.4,a+2.800,c,c+.6,'#7a4a1c')+q(a+.4,a+2.800,c+.6,c+.95,'#93602a')+q(b-1,b-.9,c,c+1.200,'#6b4218')+q(b-1.300,b-.6,c+1.100,c+1.550,'#fff6d8'),k:q(a+.2,b-.2,c,c+.75,'#8a5a28')+q(a+.8,a+1,c+1.200,d,'#5c3a16')+q(a+.6,a+1.200,c+1.050,c+1.250,'#fff6d8'),c:q(a+.5,a+3,c,c+.5,'#a87a48')+q(a+.5,a+.8,c,c+1,'#7a4a1c')+q(b-1.200,b-.5,c+1.100,c+1.500,'#fff6d8'),t:q(a+.5,b-.5,c+.5,c+1.300,'#fff3d2')}[id];
 return`<g class="win" data-w="${id}" data-a="room:${id}" tabindex="0" role="button">${q(a,b,c,d,'url(#gl)')}${q(a+w*.25,a+w*.55,c,d,'#fff','opacity=".06"')}<g class="lit">${q(a,b,c,d,'url(#li)')}${inside}</g>${m}${q(a,b,c,d,'none','class="fr" stroke="#15110d" stroke-width="2"')}</g>`};
const palm=(x,y,h,s)=>{const[a,b]=iso(x,y).split(',').map(Number),t=b-h;let o=`<ellipse cx="${a+8}" cy="${b+2}" rx="${34*s}" ry="${11*s}" fill="#000" opacity=".28"/><path d="M${a-4} ${b}Q${a+7} ${b-h/2} ${a} ${t}h5Q${a+13} ${b-h/2} ${a+5} ${b}z" fill="#6d5131"/>`;
 [[-50,14,-28,-24],[-40,34,-30,-2],[-16,42,-20,4],[50,16,30,-24],[42,34,32,-2],[18,42,22,4],[-30,-20,-18,-28],[32,-20,20,-28]].forEach(([dx,dy,cx,cy],i)=>o+=`<path d="M${a+2} ${t}Q${a+cx*s} ${t+(cy-10)*s} ${a+dx*s} ${t+dy*s}Q${a+cx*s*.7} ${t+(cy+12)*s} ${a+2} ${t}z" fill="${['#2f5a38','#3f7245','#264c30','#4b8150'][i%4]}"/>`);return o};
const lamp=(x,y)=>{const[a,b]=iso(x,y).split(',').map(Number);return`<path d="M${a} ${b}v-15" stroke="#1a1511" stroke-width="3"/><g class="spill" data-s="l"><ellipse cx="${a}" cy="${b}" rx="26" ry="13" fill="url(#gw)"/><circle cx="${a}" cy="${b-16}" r="4" fill="#fff0c4"/></g>`};
const bush=(x,y,r)=>{const[a,b]=iso(x,y).split(',').map(Number);return`<ellipse cx="${a}" cy="${b-r*.55}" rx="${r}" ry="${r*.8}" fill="#2a5033"/><ellipse cx="${a-r*.25}" cy="${b-r*.8}" rx="${r*.6}" ry="${r*.45}" fill="#427048"/>`};
export const houseSvg=`<svg class="house" viewBox="-350 -150 700 590" role="group" aria-label="Kay la. Touche yon fenèt pou limen oswa etenn chanm nan."><defs>
<linearGradient id="gl" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#3d4549"/><stop offset="1" stop-color="#1b2022"/></linearGradient><linearGradient id="li" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#ffe7ae"/><stop offset="1" stop-color="#e2a04a"/></linearGradient>
<linearGradient id="wa" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#2d8d93"/><stop offset="1" stop-color="#17565f"/></linearGradient><radialGradient id="gw"><stop stop-color="#ffd98a" stop-opacity=".75"/><stop offset="1" stop-color="#ffd98a" stop-opacity="0"/></radialGradient></defs>
<ellipse cx="0" cy="235" rx="345" ry="196" fill="#000" opacity=".3"/>
${box(0,15,0,15,-.7,0,'#345a38','#4a3823','#36281a')}
${pg([[1.500,1.500],[13,1.500],[13,14],[1.500,14]],'#b9ab95')}${pg([[11,2],[15,2],[15,4.500],[11,4.500]],'#8f8474')}
${pg([[11,2.500],[13,4],[13,11.500],[11,10]],'#5d5344','opacity=".55"')}
${pg([[1.800,10],[11,10],[11,12],[1.800,12]],'#4b4236','opacity=".7"')}
${palm(1.200,1.500,150,1.050)}
<g class="spill" data-s="s">${pg([[2.500,10],[9,10],[10,12.300],[2.500,12.300]],'#ffcf7d','opacity=".6"')}</g><g class="spill" data-s="k">${pg([[11,5],[13,5],[13,9.500],[11,9]],'#ffcf7d','opacity=".55"')}</g>
${pg([[2.500,12.300],[11.500,12.300],[11.500,14.500],[2.500,14.500]],'#e9dfcd')}${pg([[2.900,12.600],[11.100,12.600],[11.100,14.200],[2.900,14.200]],'url(#wa)')}<g class="win" data-w="l" data-a="room:l" tabindex="0" role="button">${pg([[2.900,12.600],[11.100,12.600],[11.100,14.200],[2.900,14.200]],'#6fe0de','class="lit fr"')}${pg([[4,12.900],[7,12.900],[7,13.050],[4,13.050]],'#fff','opacity=".35"')}${pg([[7,13.600],[10,13.600],[10,13.750],[7,13.750]],'#fff','opacity=".25"')}</g>
${box(2,11,2,10,0,3,'#cfc3ae','#d8ccb8','#8d7f6a')}
${pg(fy(10,2,11,2.200,3),'#6f6351','opacity=".55"')}
${pg(fx(11,2.500,4,0,2.300),'#4e3114')}${pg(fx(11,2.700,2.800,.9,1.400),'#ecc98a')}
${win('s',fy,10,2.600,8.800,.15,2.150,4)}${win('k',fx,11,4.800,9.200,.8,2.300,3)}
${pg([[9,2.300,3],[10.700,2.300,3],[10.700,10,3],[9,10,3]],'#8a6a42')}
${box(1.200,9,2.600,11.200,3,6,'#3b332a','#f1e8d8','#a99a82')}
${pg(fy(11.200,6.900,9,3,6),'#7c5a33')}${[0,1,2,3,4,5,6].map(i=>pg(fy(11.200,6.900+i*.3,6.950+i*.3,3,6),'#5d4124')).join('')}
${win('c',fy,11.200,1.700,6.500,3.500,5.500,3)}${win('t',fx,9,4,7.500,3.900,5.400,2)}
${pg(fx(11,2,10,3.100,3.900),'#bfe0e0','opacity=".28" stroke="#e8d9bb" stroke-width="2"')}${pg(fy(10,9,11,3.100,3.900),'#bfe0e0','opacity=".28" stroke="#e8d9bb" stroke-width="2"')}
${box(.8,9.400,2.200,11.700,6,6.400,'#2b2520','#ecc98a','#8f6c38')}${box(3,6.500,4,7,6.400,6.550,'#24384f','#16202c','#121a24')}${pg([[4.700,4,6.560],[4.800,4,6.560],[4.800,7,6.560],[4.700,7,6.560]],'#7f9dbd')}
${bush(12.300,1.600,17)}${palm(13.900,6.500,118,.95)}${bush(13.800,8.300,15)}${bush(13.700,9.600,19)}${bush(1.200,13.600,18)}${bush(14,14,16)}
${lamp(13.300,5)}${lamp(12.600,11.600)}${lamp(1.700,12)}</svg>`;
