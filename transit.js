// Metro and train lines and stations, drawn on the map itself so they always stay under the place pins.
// The data comes from data/transit.json, built by tools/build_transit.py.
const TRANSIT=(()=>{
  // The two network symbols, on a 100x100 square: Metrô (blue) and the trains (red, on white).
  const METRO="M50 8 84.5 42.7 77 50 55.5 28.200V71.800L77 50 84.5 57.3 50 92 15.5 57.3 23 50 44.5 71.800V28.200L23 50 15.5 42.700Z";
  const TRAIN="M33 0H58L100 42.4 75 67.400H50.200L75 42.400ZM25 17.200H50L25 42.4 67.7 85H42.700L0 42.400Z";
  const SIZE=22,EDGE=1.5,GAP=2,SCALE=3;

  // The airport shuttle belongs to neither network: its stops are plain dots in the colour of its line.
  function dot(){
    const c=document.createElement("canvas"),w=SIZE-6;
    c.width=c.height=w*SCALE;
    const g=c.getContext("2d");
    g.scale(SCALE,SCALE);
    for(const [r,color] of [[8,"#fff"],[6.5,"#3c4146"],[4,"#fff"]]){g.fillStyle=color;g.beginPath();g.arc(w/2,w/2,r,0,2*Math.PI);g.fill()}
    return g.getImageData(0,0,c.width,c.height);
  }
  // One tile per system, side by side for stations with both.
  function symbol(systems){
    const c=document.createElement("canvas"),w=systems.length*SIZE+(systems.length-1)*GAP+2*EDGE,h=SIZE+2*EDGE;
    c.width=w*SCALE;c.height=h*SCALE;
    const g=c.getContext("2d");
    g.scale(SCALE,SCALE);
    g.fillStyle="#fff";g.beginPath();g.roundRect(0,0,w,h,4);g.fill();
    systems.forEach((s,i)=>{
      g.save();
      g.translate(EDGE+i*(SIZE+GAP),EDGE);
      if(s==="metro"){g.fillStyle="#0053a0";g.beginPath();g.roundRect(0,0,SIZE,SIZE,2.5);g.fill();g.scale(SIZE/100,SIZE/100);g.fillStyle="#fff";g.fill(new Path2D(METRO))}
      else{g.scale(SIZE/100,SIZE/100);g.translate(4,10.9);g.scale(.92,.92);g.fillStyle="#da342f";g.fill(new Path2D(TRAIN))}
      g.restore();
    });
    return g.getImageData(0,0,c.width,c.height);
  }

  const point=(s,props)=>({type:"Feature",geometry:{type:"Point",coordinates:[s.lng,s.lat]},properties:{name:s.name,rank:-s.lines.length,...props}});
  // Zoomed out, a metro and a train station that connect share one double symbol. Zoomed in, each has its own spot.
  function points(stations,km){
    const used=new Set(),far=[];
    for(const m of stations.filter(s=>s.system==="metro")){
      const t=stations.find(s=>s.system==="train"&&!used.has(s)&&km(m,s)<.3);
      if(!t)continue;
      used.add(m).add(t);
      far.push(point({name:m.name,lat:(m.lat+t.lat)/2,lng:(m.lng+t.lng)/2,lines:[...m.lines,...t.lines]},{icon:"station-both"}));
    }
    const alone=s=>point(s,{icon:"station-"+s.system});
    return {far:[...far,...stations.filter(s=>!used.has(s)).map(alone)],near:stations.flatMap(s=>(s.platforms||[s]).map(p=>alone({...s,...p})))};
  }

  // Width of one place across a corridor, in pixels, by zoom.
  const PLACE=[[9,2],[12,4],[16,6.5]],LEVELS=Array.from({length:16},(_,i)=>i+5);
  function placeWidth(zoom){
    if(zoom<=PLACE[0][0])return PLACE[0][1];
    const i=PLACE.findIndex(([z])=>z>=zoom);
    if(i<0)return PLACE.at(-1)[1];
    const [[z0,w0],[z1,w1]]=[PLACE[i-1],PLACE[i]];
    return w0+(w1-w0)*(zoom-z0)/(z1-z0);
  }
  // Where a line moves from one place to the next, it is one slanted piece with its own shape for each zoom level.
  // The map moves the piece to the middle of the two places, so only the way there from each end is in the shape.
  function slant({path,side,to},level){
    const cos=Math.cos(path[0][1]*Math.PI/180),middle=(side+to)/2;
    const size=placeWidth(level+.5)*360/512/2**(level+.5);   // one place, in degrees of longitude
    return {level,side:middle,path:path.map(([x,y],i)=>{
      const [a,b]=[path[Math.max(0,i-1)],path[Math.min(path.length-1,i+1)]],dx=(b[0]-a[0])*cos,dy=b[1]-a[1],length=Math.hypot(dx,dy);
      const t=i/(path.length-1),off=(side+(to-side)*t*t*(3-2*t)-middle)*size;
      return [x+dy/length*off,y-dx/length*off*cos];
    })};
  }
  // For the bike paths too: they sit next to the metro lines in the same way.
  const pieces=parts=>parts.flatMap(p=>p.to===undefined?[{...p,level:-1}]:LEVELS.map(z=>slant(p,z)));
  const shown=z=>["in",["get","level"],["literal",[-1,z]]],filter=["step",["zoom"],shown(LEVELS[0]),...LEVELS.slice(1).flatMap(z=>[z,shown(z)])];
  // Lines sharing a corridor sit side by side at every zoom: each place is a little wider than a line.
  const offset=["interpolate",["linear"],["zoom"],...PLACE.flatMap(([z,w])=>[z,["*",["get","side"],w]])];

  function draw(map,{lines,stations},km,button){
    const zoom=(...stops)=>["interpolate",["linear"],["zoom"],...stops];
    const data=features=>({type:"geojson",data:{type:"FeatureCollection",features}});
    for(const [id,systems] of [["metro",["metro"]],["train",["train"]],["both",["metro","train"]]])map.addImage("station-"+id,symbol(systems),{pixelRatio:SCALE});
    map.addImage("station-shuttle",dot(),{pixelRatio:SCALE});

    map.addSource("transit-lines",data(lines.flatMap(l=>pieces(l.parts).map(({path,side,level})=>
      ({type:"Feature",geometry:{type:"LineString",coordinates:path},properties:{color:l.color,side,wide:l.thin?.5:1,level}})))));
    const under=map.getStyle().layers.find(l=>l.type==="symbol")?.id;   // keep street and area names readable
    const layout={"line-join":"round","line-cap":"round"};
    // The Airport Express and the airport shuttle are thinner than the other lines.
    const wide=w=>["*",["get","wide"],w];
    map.addLayer({id:"transit-edge",type:"line",source:"transit-lines",filter,layout,paint:{"line-color":"#fff","line-width":zoom(9,wide(2.5),12,wide(5),16,wide(8)),"line-offset":offset}},under);
    map.addLayer({id:"transit-lines",type:"line",source:"transit-lines",filter,layout,paint:{"line-color":["get","color"],"line-width":zoom(9,wide(1.5),12,wide(3),16,wide(5)),"line-offset":offset}},under);

    const {far,near}=points(stations,km),FAR=11.75,SPLIT=14.5;   // zoomed out past FAR, only the lines show
    for(const [id,features,range] of [["far",far,{minzoom:FAR,maxzoom:SPLIT}],["near",near,{minzoom:SPLIT}]]){
      map.addSource("stations-"+id,data(features));
      map.addLayer({id:"stations-"+id,type:"symbol",source:"stations-"+id,...range,
        layout:{
          "icon-image":["get","icon"],"icon-size":zoom(FAR,.42,13,.6,14.5,.8,16,1),"icon-padding":1,"symbol-sort-key":["get","rank"],
          "text-field":["step",["zoom"],"",13,["get","name"]],"text-font":["Noto Sans Regular"],"text-size":zoom(13,11,16,13),"text-max-width":9,
          "text-variable-anchor":["top","bottom","left","right"],"text-radial-offset":1,"text-justify":"auto","text-optional":true
        },
        paint:{"text-color":"#3c4146","text-halo-color":"#fff","text-halo-width":1.5}});
    }
    addSwitch(map,button);
  }
  // On until the visitor turns it off. The choice is kept in this browser.
  function addSwitch(map,button){
    const KEY="sp-picks.transit",ids=["transit-edge","transit-lines","stations-far","stations-near"];
    let on=true;
    try{on=localStorage.getItem(KEY)!=="off"}catch{/* private mode: always starts on */}
    const paint=()=>{button.setAttribute("aria-pressed",on);for(const id of ids)map.setLayoutProperty(id,"visibility",on?"visible":"none")};
    button.addEventListener("click",()=>{on=!on;paint();try{localStorage.setItem(KEY,on?"on":"off")}catch{/* not remembered */}});
    paint();
    button.hidden=false;
  }
  return {draw,pieces,filter,offset};
})();
