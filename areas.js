// The "Areas to avoid" switch: the largest favela groups and the zones picked by hand in red, districts with the most phone robberies per km² in yellow.
// The data comes from data/areas.json, built by tools/build_areas.py. Off until the visitor turns it on.
const AREAS=(()=>{
  const COLOR={yellow:["#f5c400",.22,"#c79a00"],red:["#e5322d",.32,"#c4201b"]};
  // One message per colour, the same everywhere.
  const ABOUT={
    red:["Avoid this area","You'd be vulnerable here without knowing your surroundings."],
    yellow:["Watch your phone","Phone theft is common here, so keep it out of sight on the street."]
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
      const box=document.createElement("div");
      box.className="pop";
      ABOUT[hit.properties.kind].forEach((text,i)=>{const el=document.createElement(i?"p":"h2");el.textContent=text;box.append(el)});
      popup=new maplibregl.Popup({maxWidth:`${Math.min(300,innerWidth-24)}px`}).setLngLat(e.lngLat).setDOMContent(box).addTo(map);
    });
    button.hidden=false;
  }
  return {draw};
})();
