// The "Bike paths" switch: the city's official bike network. Off until the visitor turns it on.
// Solid lines are ciclovias (separated from cars), dashed lines are ciclofaixas (painted on the street).
// The data comes from data/bikes.json, built by tools/build_bikes.py, and is only downloaded when first needed.
const BIKES=(()=>{
  const KEY="sp-picks.bikes",COLOR="#b4532f",ids=["bikes-lane","bikes-path"];

  function draw(map,url,button){
    let on=false,loaded;
    try{on=localStorage.getItem(KEY)==="on"}catch{/* private mode: always starts off */}

    // Where a path runs along a metro line, as on Avenida Paulista, it is drawn next to it. Over the metro lines, under the names, the stations and the pins.
    function add({paths,lanes}){
      const under=map.getStyle().layers.find(l=>l.type==="symbol")?.id;
      const width=["interpolate",["linear"],["zoom"],9,.3,12,.55,14,.8,17,1.3];
      for(const [id,lines,look,cap] of [["bikes-lane",lanes,{"line-dasharray":[6,4]},"butt"],["bikes-path",paths,{},"round"]]){
        const line=(coordinates,side,level)=>({type:"Feature",properties:{side,level},geometry:{type:"LineString",coordinates}});
        const features=[...lines.plain.map(l=>line(l,0,-1)),...TRANSIT.pieces(lines.moved).map(p=>line(p.path,p.side,p.level))];
        map.addSource(id,{type:"geojson",data:{type:"FeatureCollection",features}});
        map.addLayer({id,type:"line",source:id,filter:TRANSIT.filter,layout:{"line-join":"round","line-cap":cap,visibility:"none"},paint:{"line-color":COLOR,"line-width":width,"line-offset":TRANSIT.offset,...look}},under);
      }
    }
    const load=()=>loaded??=fetch(url,{cache:"no-cache"}).then(r=>{if(!r.ok)throw new Error(r.status);return r.json()}).then(add);
    function paint(){
      button.setAttribute("aria-pressed",on);
      if(!on&&!loaded)return;
      load().then(()=>{for(const id of ids)map.setLayoutProperty(id,"visibility",on?"visible":"none")})
        .catch(e=>{console.error(e);loaded=undefined;on=false;button.setAttribute("aria-pressed",false)});
    }
    button.addEventListener("click",()=>{on=!on;paint();try{localStorage.setItem(KEY,on?"on":"off")}catch{/* not remembered */}});
    paint();
    button.hidden=false;
  }
  return {draw};
})();
