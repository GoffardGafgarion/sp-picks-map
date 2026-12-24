/* Driving distances, worked out in the visitor's browser (a Web Worker), so where they stay is never sent anywhere.
   The streets are data/roads.bin, made by tools/build_roads.py, which explains the format. */
"use strict";
// Typical speeds in km/h for motorway, trunk, primary, secondary, tertiary, minor and ramp. They only choose the quickest way: the answer is its length.
const SPEED=[80,60,48,42,36,24,40],CROSSING=3;   // seconds lost where streets meet
const FAR=3000;   // metres: a place farther than this from any street gets no distance

function read(buffer){
  const b=new Uint8Array(buffer);let i=4;
  if(String.fromCharCode(...b.subarray(0,4))!=="SPR1")throw new Error("not a roads file");
  const int=()=>{let n=0,m=1,x;do{x=b[i++];n+=(x&127)*m;m*=128}while(x>127);return n},signed=()=>{const n=int();return n%2?-(n+1)/2:n/2};
  const n=int(),lat=new Float64Array(n),lng=new Float64Array(n),door=new Uint8Array(n),from=[],to=[],metres=[],kind=[];
  let la=0,ln=0;
  for(let k=0;k<n;k++){
    lat[k]=(la+=signed())/1e5;lng[k]=(ln+=signed())/1e5;door[k]=int();
    for(let e=int();e>0;e--){
      const t=k+int(),m=int(),c=int(),way=c&3;
      if(way!==2){from.push(k);to.push(t);metres.push(m);kind.push(c>>2)}
      if(way!==1){from.push(t);to.push(k);metres.push(m);kind.push(c>>2)}
    }
  }
  // Some nodes only break up a long street: they have two neighbours, and nobody slows down there.
  const ways=Array.from({length:n},()=>[]);
  from.forEach((f,e)=>{const t=to[e];if(!ways[f].includes(t))ways[f].push(t);if(!ways[t].includes(f))ways[t].push(f)});
  // The edges that leave node k are first[k] to first[k+1].
  const first=new Uint32Array(n+1),end=new Uint32Array(to.length),len=new Uint16Array(to.length),cost=new Float32Array(to.length);
  for(const f of from)first[f+1]++;
  for(let k=0;k<n;k++)first[k+1]+=first[k];
  const next=first.slice();
  from.forEach((f,e)=>{const at=next[f]++;end[at]=to[e];len[at]=metres[e];cost[at]=metres[e]*3.6/SPEED[kind[e]]+(ways[to[e]].length>2?CROSSING:0)});
  const rows=new Map();   // the nodes where a trip can start or end, by latitude
  for(let k=0;k<n;k++)if(door[k]){const r=Math.floor(lat[k]*100);if(!rows.has(r))rows.set(r,[]);rows.get(r).push(k)}
  return {n,lat,lng,rows,first,end,len,cost};
}

// The streets next to a point: the nearest node, and the others almost as close.
function near(g,p){
  const kx=111320*Math.cos(p.lat*Math.PI/180),ky=110700,all=[],row=Math.floor(p.lat*100);
  let best=FAR;
  // Rows of 0.01 degrees (about 1.1 km), from the point's own outwards.
  for(let away=0;away<2||(away-1)*ky/100<best+60;away++)for(const r of away?[row-away,row+away]:[row])for(const k of g.rows.get(r)||[]){
    const d=Math.hypot((g.lat[k]-p.lat)*ky,(g.lng[k]-p.lng)*kx);
    if(d<best+60){all.push([k,d]);if(d<best)best=d}
  }
  return all.filter(a=>a[1]<best+60).sort((a,b)=>a[1]-b[1]).slice(0,8);
}

// Dijkstra's algorithm: the quickest way from the start to every node, and its length.
function drive(g,start){
  const time=new Float64Array(g.n).fill(Infinity),length=new Float64Array(g.n),done=new Uint8Array(g.n);
  let keys=[],nodes=[];
  const push=(t,k)=>{let i=keys.length;while(i){const up=(i-1)>>1;if(keys[up]<=t)break;keys[i]=keys[up];nodes[i]=nodes[up];i=up}keys[i]=t;nodes[i]=k};
  const pop=()=>{
    const top=nodes[0],t=keys.pop(),k=nodes.pop(),n=keys.length;
    if(n){let i=0;for(;;){let c=2*i+1;if(c>=n)break;if(c+1<n&&keys[c+1]<keys[c])c++;if(keys[c]>=t)break;keys[i]=keys[c];nodes[i]=nodes[c];i=c}keys[i]=t;nodes[i]=k}
    return top;
  };
  for(const [k,d] of near(g,start)){time[k]=d*3.6/SPEED[5];length[k]=d;push(time[k],k)}
  while(nodes.length){
    const k=pop();if(done[k])continue;done[k]=1;
    for(let e=g.first[k];e<g.first[k+1];e++){
      const t=g.end[e],w=time[k]+g.cost[e];
      if(w<time[t]){time[t]=w;length[t]=length[k]+g.len[e];push(w,t)}
    }
  }
  return {time,length};
}

// Kilometres by car from `start` to each place, or null where there is no way to tell.
function distances(g,start,places){
  const {time,length}=drive(g,start);
  return places.map(p=>{
    let best=Infinity,metres=null;
    for(const [k,d] of near(g,p)){const t=time[k]+d*3.6/SPEED[5];if(t<best){best=t;metres=length[k]+d}}
    return metres===null?null:metres/1000;
  });
}

if(typeof module!=="undefined")module.exports={read,distances};
else onmessage=async e=>{
  const {roads,stay,places}=e.data;
  try{
    const r=await fetch(roads);
    if(!r.ok)throw new Error(r.status);
    postMessage(distances(read(await r.arrayBuffer()),stay,places));
  }catch{postMessage(null)}
};
