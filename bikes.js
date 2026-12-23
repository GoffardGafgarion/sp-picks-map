// The "Bike paths" switch: the city's official bike network. Off until the visitor turns it on.
// Solid lines are ciclovias (separated from cars), dashed lines are ciclofaixas (painted on the street).
// The data comes from data/bikes.json, built by tools/build_bikes.py, and is only downloaded when first needed.
const BIKES=(()=>{
  const KEY="sp-picks.bikes",COLOR="#b4532f",ids=["bikes-lane","bikes-path"];

  function draw(map,url,button){
    let on=false,loaded;
    try{on=localStorage.getItem(KEY)==="on"}catch{/* private mode: always starts off */}

    // Over the metro lines, which would hide the path on Avenida Paulista, and under the names, the stations and the pins.
    function add({paths,lanes}){
      const under=map.getStyle().layers.find(l=>l.type==="symbol")?.id;
      const width=["interpolate",["linear"],["zoom"],9,.6,12,1.1,14,1.6,17,2.5];
      for(const [id,lines,look,cap] of [["bikes-lane",lanes,{"line-dasharray":[3,2]},"butt"],["bikes-path",paths,{},"round"]]){
        map.addSource(id,{type:"geojson",data:{type:"Feature",properties:{},geometry:{type:"MultiLineString",coordinates:lines}}});
        map.addLayer({id,type:"line",source:id,layout:{"line-join":"round","line-cap":cap,visibility:"none"},paint:{"line-color":COLOR,"line-width":width,...look}},under);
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
