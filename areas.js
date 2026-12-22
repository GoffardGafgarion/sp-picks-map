// The "Areas to avoid" switch: the largest favela groups, Cracolândia and Glicério in red, districts with the most phone robberies per km² in yellow.
// The data comes from data/areas.json, built by tools/build_areas.py. Off until the visitor turns it on.
const AREAS=(()=>{
  const COLOR={yellow:["#f5c400",.22,"#c79a00"],red:["#e5322d",.32,"#c4201b"]};
  const about={
    red:p=>p.why?["Avoid this area",p.why]:[`Favela${p.others?` and ${p.others} smaller ${p.others===1?"one":"ones"} next to it`:""}, ${p.city}`,"Don't go in without a local guide."],
    yellow:p=>["Many phone robberies",`Keep your phone out of sight on the street. ${p.robberies.toLocaleString("en-US")} phone robberies recorded ${p.police?`by the ${p.police} police district, `:"in "}${p.period}.`]
  };
  let popup;

  // Under the metro lines, the names and the pins.
  function draw(map,data,button,legend,blocked){
    const under=map.getLayer("transit-edge")?"transit-edge":map.getStyle().layers.find(l=>l.type==="symbol")?.id,ids=[];
    for(const kind of ["yellow","red"]){
      const [fill,opacity,edge]=COLOR[kind],layout={visibility:"none"};
      map.addSource("areas-"+kind,{type:"geojson",data:{type:"FeatureCollection",features:data[kind].map(({shape,...props})=>({type:"Feature",properties:{...props,kind},geometry:{type:"MultiPolygon",coordinates:shape}}))}});
      map.addLayer({id:"areas-"+kind,type:"fill",source:"areas-"+kind,layout,paint:{"fill-color":fill,"fill-opacity":opacity}},under);
      map.addLayer({id:"areas-edge-"+kind,type:"line",source:"areas-"+kind,layout,paint:{"line-color":edge,"line-width":1,"line-opacity":.7}},under);
      ids.push("areas-"+kind,"areas-edge-"+kind);
    }
    let on=false;
    button.addEventListener("click",()=>{
      on=!on;
      button.setAttribute("aria-pressed",on);legend.hidden=!on;
      for(const id of ids)map.setLayoutProperty(id,"visibility",on?"visible":"none");
      if(!on)popup?.remove();
    });
    map.on("click",e=>{
      if(!on||blocked())return;
      const hit=map.queryRenderedFeatures(e.point,{layers:["areas-red","areas-yellow"]})[0];
      if(!hit)return;
      const p=hit.properties,[title,text]=about[p.kind](p),box=document.createElement("div");
      box.className="pop";
      for(const [tag,value] of [["h2",p.name||title],...(p.name?[["p",title]]:[]),["p",text]]){const el=document.createElement(tag);el.textContent=value;box.append(el)}
      popup=new maplibregl.Popup({maxWidth:`${Math.min(300,innerWidth-24)}px`}).setLngLat(e.lngLat).setDOMContent(box).addTo(map);
    });
    button.hidden=false;
  }
  return {draw};
})();
