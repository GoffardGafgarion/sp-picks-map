{
  // The focus ring shows for the keyboard only, not after a click or a tap.
  const root=document.documentElement;
  addEventListener("pointerdown",()=>root.classList.add("by-pointer"),true);
  addEventListener("keydown",e=>{if(!e.ctrlKey&&!e.metaKey)root.classList.remove("by-pointer")},true);

  // Bookstores have their own button and still show up under Shopping.
  const ALSO={"Bookstore":["Shopping"]};
  const BUDGETS=[["1-10","US$ 1–10",1,10],["10-20","US$ 10–20",10,20],["20-40","US$ 20–40",20,40],["40-60","US$ 40–60",40,60],["60+","US$ 60+",60,Infinity]];
  // How posh a bar is: `bar_level` in data/places.json is 1, 2 or 3. Here is the name of each level and its drawing in food.js.
  // The middle one has the drawing of the Bars button, like bars without a level.
  const LEVELS=[["Boteco","Boteco"],["Bar",null],["Upscale","Upscale"]];
  // [pin width, dot width] in px by star rating. Places without stars get the 3-star size.
  const SIZE={5:[54,16],4:[46,14],3:[38,12],2:[32,10],1:[28,9]};
  // Pins and dots shrink as the map zooms out: full size from street level, just over half with the whole city in view.
  const FAR=10,NEAR=14.5,SMALLEST=.55;
  const zoomScale=z=>SMALLEST+(1-SMALLEST)*Math.min(1,Math.max(0,(z-FAR)/(NEAR-FAR)));
  // Fewest stars a place needs for a full pin at each zoom. The rest stay on the map as dots that open the same pop-up.
  const starsNeeded=z=>z<11.5?5:z<13?4:z<14.5?3:0;
  const FEW=15;   // with this many results or fewer, any of them can get a full pin at any zoom
  // With Day Trips picked, the map opens at least this far out, on phones and on computers. Below GROW every other place is a dot.
  const TRIPS="Day Trips",TRIPS_ZOOM={phone:8.6,computer:9.4},GROW=11.5;
  const MAPS="Directions on Google Maps";   // shown as an icon: Google's own needs its approval
  const STORE="sp-picks.search.v1";
  const SP_BOX="-47.0,-23.85,-46.3,-23.3";

  const $=id=>document.getElementById(id);
  const esc=s=>String(s??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
  const blank=()=>({types:[],budget:null,stay:null,seen:"all",cuisines:[],barLevel:null});
  const copy=o=>JSON.parse(JSON.stringify(o));
  const toggle=(list,v)=>list.includes(v)?list.filter(x=>x!==v):[...list,v];
  const calm=matchMedia("(prefers-reduced-motion:reduce)").matches;

  // "Bar" was a cuisine before Bars became a type of place. A search saved back then asks for the type now.
  function barType(s){
    if(!s.cuisines.includes("Bar"))return s;
    s.cuisines=s.cuisines.filter(c=>c!=="Bar");
    s.types=[...new Set([...s.cuisines.length?s.types:s.types.filter(t=>t!=="Restaurants"),"Bars"])];
    return s;
  }
  function load(){try{const s=JSON.parse(localStorage.getItem(STORE));if(!s||!Array.isArray(s.types))return null;for(const k of ["from","to","noDates","rides"])delete s[k];/* saved while the questions still asked for dates and transport */if(!BUDGETS.some(b=>b[0]===s.budget))s.budget=null;/* a range that no longer exists */if(!LEVELS[s.barLevel-1])s.barLevel=null;return barType({...blank(),...s})}catch{return null}}
  function save(){try{localStorage.setItem(STORE,JSON.stringify(search))}catch{/* private mode: the search just isn't remembered */}}

  // Topic pages (tools/build_pages.py) list their places in a panel, and the map shows exactly those.
  // The page of a single place shows that place and the ones nearby.
  const topic=$("topic"),single=topic?.dataset.place,listed=topic&&new Map([...topic.querySelectorAll("[data-url],[data-near]")].map(b=>[b.dataset.url||b.dataset.near,b]));
  if(single)listed.set(single,null);
  const ROOT=new URL(".",document.currentScript.src);

  const saved=load();
  let search=saved||blank();   // what the map shows
  if(topic)search={...blank(),types:[topic.dataset.bar],stay:search.stay};
  let draft=copy(search);      // what an open screen is editing
  let places=[],stations=[],types=[],popup=null,stayMarker=null;

  if(!window.maplibregl){$("count").textContent="The map couldn't load. Check your connection and reload.";throw new Error("maplibre missing")}
  const map=new maplibregl.Map({container:"map",style:"https://tiles.openfreemap.org/styles/positron",center:[-46.655,-23.565],zoom:11.5,attributionControl:{compact:true}});
  // The map credit closes 5 seconds after it can be seen, or when someone moves the map. Its "i" button opens it again.
  const closeCredit=()=>{clearTimeout(creditTimer);document.querySelector(".maplibregl-ctrl-attrib")?.classList.remove("maplibregl-compact-show")};
  let creditTimer;
  const countCredit=()=>{
    const cover=document.querySelector("dialog[open]");
    if(cover)cover.addEventListener("close",()=>setTimeout(countCredit),{once:true});   // a question can hide it
    else creditTimer=setTimeout(closeCredit,5000);
  };
  map.once("load",countCredit);
  map.on("movestart",e=>{if(e.originalEvent)closeCredit()});   // dragging and pinching
  map.on("wheel",closeCredit);
  const styled=new Promise(ok=>map.once("style.load",ok));   // lines can only be added after this

  /* ---------- Data ---------- */

  const km=(a,b)=>{const r=Math.PI/180,h=Math.sin((b.lat-a.lat)*r/2)**2+Math.cos(a.lat*r)*Math.cos(b.lat*r)*Math.sin((b.lng-a.lng)*r/2)**2;return 12742*Math.asin(Math.sqrt(h))};
  const dist=d=>d<1?`${Math.max(50,Math.round(d*20)*50)} m`:`${d.toFixed(1)} km`;
  function priceRange(p){
    const n=(p.price_usd||"").match(/\d+/g);
    return n?[+n[0],p.price_usd.includes("+")?Infinity:+(n[1]??n[0])]:null;
  }

  function matches(p,s){
    const asked=p.types.filter(t=>s.types.includes(t));
    if(s.types.length&&!asked.length)return false;
    // The level is for bars. A bar that also fits another type of the search stays, as that other type.
    if(s.barLevel&&asked.length===1&&asked[0]==="Bars"&&p.bar_level!==s.barLevel)return false;
    if(s.seen==="picks"){if(!p.pick)return false}
    else if(s.seen!=="all"&&(s.seen==="went")!==!!p.visited)return false;
    if(s.cuisines.length&&p.types.includes("Restaurants")&&!(p.cuisine||[]).some(c=>s.cuisines.includes(c)))return false;
    if(s.budget&&p.range){
      const [,,lo,hi]=BUDGETS.find(b=>b[0]===s.budget);
      if(!(p.range[0]<hi&&p.range[1]>lo))return false;
    }
    return true;
  }
  // `pick` in data/places.json marks Gian's picks. Their filter shows only once there are some.
  const anyPicks=()=>places.some(p=>p.pick);
  const stars=p=>p.rating||3;
  // What a pin shows. A bar that is also a restaurant is drawn as a restaurant, unless the search is for bars and not restaurants.
  // With Day Trips picked, every day trip gets the van.
  const tripsOn=()=>search.types.includes(TRIPS),isTrip=p=>p.types.includes(TRIPS);
  const face=p=>tripsOn()&&isTrip(p)?TRIPS:p.types.includes("Bars")&&search.types.includes("Bars")&&!search.types.includes("Restaurants")?"Bars":p.types[0];
  // A bar gets the drawing of its level. Izakayas keep their own drawing under both types.
  const drawing=p=>{const c=face(p),food=c==="Restaurants"||c==="Bars"?foodType(p):null;return c==="Bars"&&food!=="Izakaya"?LEVELS[p.bar_level-1]?.[1]:food};
  const kind=p=>drawing(p)||face(p);
  // Order in which places claim a full pin: Gian's picks first, then more stars, then visited before not visited.
  // Among equals, one of each kind before a second of any, the closest to the stay (or to a station) first.
  function rank(list,s){
    const group=p=>p.url===single?99:(tripsOn()&&isTrip(p)?50:0)+(p.pick?20:0)+stars(p)*2+!!p.visited,seen={};
    for(const p of list)p.score=s.stay?km(s.stay,p):p.station;
    list.sort((a,b)=>group(b)-group(a)||a.score-b.score);
    for(const p of list){const k=group(p)+kind(p);p.turn=seen[k]=(seen[k]||0)+1}
    return list.sort((a,b)=>group(b)-group(a)||a.turn-b.turn||a.score-b.score);
  }

  Promise.all(["data/places.json","data/transit.json","data/areas.json"].map(u=>fetch(new URL(u,ROOT),{cache:"no-cache"})).map(r=>r.then(x=>{if(!x.ok)throw new Error(x.status);return x.json()}))).then(([P,network,areas])=>{
    stations=network.stations;
    styled.then(()=>TRANSIT.draw(map,network,km,$("transit"))).catch(console.error);
    styled.then(()=>AREAS.draw(map,areas,$("areas"),$("areas-key"),()=>picking)).catch(console.error);
    styled.then(()=>BIKES.draw(map,new URL("data/bikes.json",ROOT),$("bikes"))).catch(console.error);
    places=P.filter(p=>p.lat!=null);
    for(const p of places){
      p.categories=p.categories||[p.category];
      p.types=[...new Set(p.categories.flatMap(c=>[c,...ALSO[c]||[]]))].filter(c=>PINS.categories.includes(c));
      p.range=priceRange(p);
      p.station=Math.min(...stations.map(s=>km(p,s)));
      addPin(p);
    }
    types=PINS.categories.filter(c=>places.some(p=>p.types.includes(c)));
    search.types=search.types.filter(t=>types.includes(t));
    if(topic){
      if(!single&&search.stay)showDistances();
      if(!single)for(const p of places)listed.get(p.url)?.addEventListener("click",e=>{
        if(e.ctrlKey||e.metaKey||e.shiftKey)return;   // a new tab opens the place's own page
        e.preventDefault();if(phone.matches)openList(false);TRACK.place(p);goTo(p);openPopup(p);
      });
      show();
      // On phones the list is closed, so the pop-up says what this place is.
      const p=single&&places.find(p=>p.url===single);
      if(p){map.jumpTo({center:[p.lng,p.lat],zoom:15});if(phone.matches)openPopup(p)}
      return;
    }
    repairStay();
    if(search.seen==="picks"&&!anyPicks())search.seen="all";
    if(saved&&(search.types.length||search.seen==="picks"))show();
    else{show(false);openAsk(true)}
  }).catch(e=>{console.error(e);$("count").textContent="The places couldn't load. Reload to try again."});

  /* ---------- Map ---------- */

  function addPin(p){
    const el=document.createElement("div"),b=document.createElement("button");
    el.className="pin mini";b.type="button";b.setAttribute("aria-label",p.name);
    const [w,dot]=SIZE[p.rating]||SIZE[3];
    p.w=w;p.h=w*54/44;
    for(const [k,v] of [["--w",p.w],["--h",p.h],["--dot",dot]])el.style.setProperty(k,v+"px");
    b.addEventListener("click",e=>{e.stopPropagation();TRACK.place(p);openPopup(p)});
    el.append(b);p.el=el;p.button=b;
    p.marker=new maplibregl.Marker({element:el,anchor:"center"}).setLngLat([p.lng,p.lat]);
    drawPin(p);
  }
  function drawPin(p){
    const c=face(p);
    if(p.face===c)return;
    p.face=c;p.button.innerHTML=PINS.pin(c,p.visited,drawing(p))+PINS.dot(c,p.visited);
  }
  let shown=[];
  function show(move=true){
    popup?.remove();
    const hit=rank(places.filter(p=>listed?listed.has(p.url):matches(p,search)),search),on=new Set(hit);
    for(const p of places)if(!on.has(p))p.marker.remove();
    for(const p of hit){drawPin(p);if(!shown.includes(p))p.marker.addTo(map)}
    shown=hit;
    stayMarker?.remove();stayMarker=null;
    if(search.stay){
      const el=document.createElement("div");el.className="stay";
      stayMarker=new maplibregl.Marker({element:el}).setLngLat([search.stay.lng,search.stay.lat]).addTo(map);
      byCar();   // ready by the time a pop-up opens
    }
    paintBar();
    if(move)frame();
    layoutPins();
  }
  let scale=1;
  function sizePins(){
    scale=Math.round(zoomScale(map.getZoom())*50)/50;
    map.getContainer().style.setProperty("--scale",scale);
    popup?.setOffset(popupGap(popup.place));
  }
  // The open pin is drawn 1.2 times bigger, and the pop-up sits on top of it.
  const popupGap=p=>p.h*scale*1.2+1;
  // Full pins where there's room, dots elsewhere, best-ranked first.
  // Places outside the screen count too, so moving the map never changes which ones are pins.
  // Gian's picks don't wait for a zoom level, only for room.
  // With Day Trips picked, day trips are pins at any zoom, closer together than the rest, which wait for GROW.
  function layoutPins(){
    const taken=[],{clientWidth:W,clientHeight:H}=map.getContainer(),z=map.getZoom(),trips=tripsOn();
    const need=p=>trips&&isTrip(p)?0:trips&&z<GROW?Infinity:p.pick?0:shown.length>FEW?starsNeeded(z):0;
    if(search.stay){const s=map.project([search.stay.lng,search.stay.lat]);taken.push({x:s.x,y:s.y+20,w:44,h:54})}
    shown.forEach(p=>{
      const {x,y}=map.project([p.lng,p.lat]),w=p.w*scale,h=p.h*scale;
      const open=p===popup?.place,trip=trips&&isTrip(p);
      const room=open||(stars(p)>=need(p)&&!taken.some(t=>trip&&t.trip?Math.hypot(t.x-x,t.y-y)<w/4:Math.abs(t.x-x)<(t.w+w)/2+2&&y-h<t.y+2&&t.y-t.h<y+2));
      if(room)taken.push({x,y,w,h,trip});
      p.el.classList.toggle("mini",!room);
      p.el.classList.toggle("on",open);
      p.el.style.zIndex=open?4:room?3:1;
      p.button.tabIndex=room&&x>-20&&x<W+20&&y>0&&y<H+40?0:-1;
    });
  }
  sizePins();
  map.on("zoom",sizePins);
  map.on("moveend",layoutPins);
  function frame(){
    const pad={top:130,bottom:50,left:40,right:40},opt={padding:pad,animate:!calm,duration:700};
    const trips=tripsOn()?shown.filter(isTrip):[];
    if(trips.length){
      const box=new maplibregl.LngLatBounds();
      for(const p of search.stay&&!topic?[...trips,search.stay]:trips)box.extend([p.lng,p.lat]);
      map.fitBounds(box,{...opt,maxZoom:TRIPS_ZOOM[phone.matches?"phone":"computer"]});
      return;
    }
    if(search.stay&&!topic){map.easeTo({center:[search.stay.lng,search.stay.lat],zoom:13.5,animate:!calm,duration:700});return}
    if(!shown.length)return;
    // Ignore the farthest tenth on each side, so one place at the coast doesn't zoom the city out.
    const cut=k=>{const v=shown.map(p=>p[k]).sort((a,b)=>a-b),n=v.length>9?Math.floor(v.length/10):0;return [v[n],v[v.length-1-n]]};
    const [w,e]=cut("lng"),[s,n]=cut("lat");
    map.fitBounds([[w,s],[e,n]],{...opt,maxZoom:14});
  }

  function openPopup(p){
    popup?.remove();
    const price=p.price_usd?`${p.price_usd} per person`:"Price not listed";
    const links=[];
    if(/^https:\/\/www\.instagram\.com\//.test(p.instagram||""))links.push(["Instagram",p.instagram]);
    if(/^https:\/\//.test(p.website||""))links.push(["Website",p.website]);   // for places without an Instagram
    links.push([MAPS,/^https:\/\//.test(p.url||"")?p.url:"https://www.google.com/maps/search/?api=1&query="+encodeURIComponent(p.name+", São Paulo")]);
    links.push(["Ride with Uber","https://m.uber.com/ul/?action=setPickup&pickup=my_location"+`&dropoff[latitude]=${p.lat}&dropoff[longitude]=${p.lng}&dropoff[nickname]=${encodeURIComponent(p.name)}`]);
    const box=document.createElement("div");box.className="pop";
    box.innerHTML=`<h2>${esc(p.name)}</h2>
      <p><span class="badge ${p.visited?"went":"want"}">${p.visited?"I went":"Not visited yet"}</span>${p.rating?`${p.visited?"":"Expected "}<span role="img" aria-label="${p.rating} of 5 stars">${"★".repeat(p.rating)}${"☆".repeat(5-p.rating)}</span>`:""}</p>
      <p class="dim">${esc([p.categories.join(", "),(p.cuisine||[]).join(", ")].filter(Boolean).join(" · "))}<br>${esc(price)}</p>
      ${search.stay?`<p class="far" hidden></p>`:""}
      ${p.review?`<p class="take">${esc(p.review)}</p><button type="button" class="more" hidden>Read more</button>`:""}
      <div class="acts">${links.map(([t,u])=>`<a href="${esc(u)}" target="_blank" rel="noopener"${t===MAPS?` class="to-maps" title="${t}" aria-label="${t}"><svg aria-hidden="true"><use href="#directions"/></svg>`:`>${t}`}</a>`).join("")}</div>`;
    popup=new maplibregl.Popup({anchor:"bottom",offset:popupGap(p),maxWidth:`${Math.min(320,innerWidth-24)}px`}).setLngLat([p.lng,p.lat]).setDOMContent(box).addTo(map);
    popup.place=p;
    document.body.classList.add("has-popup");
    const mine=popup;
    popup.on("close",()=>{if(popup===mine){popup=null;document.body.classList.remove("has-popup");layoutPins()}});
    layoutPins();
    const take=box.querySelector(".take"),more=box.querySelector(".more");
    if(take&&take.scrollHeight>take.clientHeight+2){
      more.hidden=false;
      more.addEventListener("click",()=>{take.classList.add("all");more.remove();keepInView()});
    }
    keepInView();
    const far=box.querySelector(".far");
    if(far)byCar().ready.then(km=>{far.textContent=fromYou(p,km);far.hidden=!far.textContent;if(popup===mine&&!far.hidden)keepInView()}).catch(()=>{});
  }
  // Slide the map just enough that the whole pop-up fits under the search bar.
  function keepInView(){
    if(!popup)return;
    const r=popup.getElement().getBoundingClientRect(),top=$("bar").getBoundingClientRect().bottom+10,pin=topic&&innerWidth<720?142:98;
    const {left,right,bottom}=map.getContainer().getBoundingClientRect();
    const dx=r.left<left+12?r.left-left-12:r.right>right-12?r.right-right+12:0;
    const low=bottom-pin-((r.left+r.right)/2-dx>$("switches").getBoundingClientRect().left-30?60:0);   // a pin on the right stays above the round buttons
    const dy=r.top<top?r.top-top:Math.min(r.bottom>low?r.bottom-low:0,r.top-top);
    if(dx||dy)map.panBy([dx,dy],{animate:!calm,duration:300});
  }

  /* ---------- Topic pages ---------- */

  // On phones the list is hidden until the arrow is tapped or swiped up. On computers it is open until it's closed.
  const phone=matchMedia("(max-width:719px)"),isOpen=()=>phone.matches?document.body.classList.contains("list-open"):!document.body.classList.contains("list-closed");
  function paintToggle(){const b=$("topic-toggle"),on=isOpen();b.setAttribute("aria-expanded",on);b.setAttribute("aria-label",on?"Hide the list":"Show the list")}
  function openList(on){
    if(phone.matches){document.body.classList.toggle("list-open",on);if(on)popup?.remove()}
    else{document.body.classList.toggle("list-closed",!on);map.resize();layoutPins();$(on?"topic-close":"topic-toggle").focus({preventScroll:true})}
    paintToggle();
  }
  // The list follows the finger: up from the arrow, down from the arrow or from the top of the list.
  function swipeList(){
    const body=$("topic-body");
    let start=null,moved=0;
    topic.addEventListener("touchstart",e=>{
      start=phone.matches&&e.touches.length===1?{y:e.touches[0].clientY,arrow:$("topic-toggle").contains(e.target),open:isOpen()}:null;moved=0;
    },{passive:true});
    topic.addEventListener("touchmove",e=>{
      if(!start)return;
      const dy=e.touches[0].clientY-start.y;
      if(!topic.classList.contains("dragging")){
        if(!start.arrow&&(body.scrollTop>0||dy<0)){start=null;return}   // reading the list
        if(Math.abs(dy)<6)return;
        topic.classList.add("dragging");
      }
      e.preventDefault();moved=dy;
      const hidden=topic.offsetHeight-44;
      topic.style.transform=`translateY(${Math.min(hidden,Math.max(0,(start.open?0:hidden)+dy))}px)`;
    },{passive:false});
    const end=()=>{
      if(!topic.classList.contains("dragging"))return;
      topic.classList.remove("dragging");topic.style.transform="";
      if(start&&Math.abs(moved)>40)openList(moved<0);
      start=null;
    };
    topic.addEventListener("touchend",end);topic.addEventListener("touchcancel",end);
  }
  // A place picked in the list can be far off the screen: bring it into view before its pop-up opens.
  function goTo(p){
    const {x,y}=map.project([p.lng,p.lat]),{clientWidth:w,clientHeight:h}=map.getContainer();
    if(x<0||x>w||y<0||y>h)map.jumpTo({center:[p.lng,p.lat]});
  }
  // Kilometres by car from the visitor's stay to each place, worked out by routes.js on their device. A place it can't
  // reach, or all of them if it fails, is missing from the answer, and no distance shows.
  let trip=null;
  function byCar(){
    const {lat,lng}=search.stay,key=lat+","+lng;
    if(trip?.key!==key){
      trip?.stop();
      const mine=trip={key,km:null,stop(){}};
      mine.ready=new Promise(ok=>{
        const worker=new Worker(ROOT+"routes.js?v=2"),end=list=>{worker.terminate();mine.km=new Map(places.map((p,i)=>[p,list?.[i]??null]));ok(mine.km)};
        mine.stop=()=>worker.terminate();
        worker.onmessage=e=>end(e.data);worker.onerror=()=>end(null);
        worker.postMessage({roads:ROOT+"data/roads.bin?v=1",stay:{lat,lng},places:places.map(p=>({lat:p.lat,lng:p.lng}))});
      });
      mine.ready.catch(()=>{});   // a browser without workers
    }
    return trip;
  }
  const fromYou=(p,km)=>km?.get(p)!=null?`${dist(km.get(p))} from you`:"";
  // On a list, the address line ends with it.
  function showDistances(){
    byCar().ready.then(km=>{
      for(const p of places){
        const text=fromYou(p,km),li=text&&listed.get(p.url)?.closest("li");
        if(!li)continue;
        let line=li.querySelector(".where");
        if(!line){line=document.createElement("p");line.className="dim where";li.insertBefore(line,li.querySelector(".links"))}
        const far=document.createElement("span");far.className="far";far.textContent=text;
        line.append(line.textContent?" · ":"",far);
      }
    }).catch(()=>{});
  }
  // Long reviews show two lines. A tap on "Read more" opens the rest, and no button is offered where nothing is cut.
  function shortenReviews(){
    const takes=[...topic.querySelectorAll("li .take")];
    if(!takes.length)return;
    for(const take of takes){
      const more=document.createElement("button");
      more.type="button";more.className="more";more.textContent="Read more";more.hidden=true;
      more.setAttribute("aria-label",`Read more about ${take.closest("li").querySelector("h2").textContent}`);
      more.addEventListener("click",()=>{take.classList.add("all");more.remove();take.tabIndex=-1;take.focus({preventScroll:true})});
      take.after(more);
    }
    const check=()=>{
      const cut=takes.map(t=>t.scrollHeight>t.clientHeight+2);
      takes.forEach((t,i)=>{if(!t.classList.contains("all"))t.nextElementSibling.hidden=!cut[i]});
    };
    new ResizeObserver(check).observe(topic.querySelector("ol"));document.fonts?.ready.then(check);
  }
  if(topic){shortenReviews();$("topic-toggle").addEventListener("click",()=>openList(!isOpen()));$("topic-close").addEventListener("click",()=>openList(false));phone.addEventListener("change",paintToggle);paintToggle();swipeList()}
  // Coming from the Lists in the Filters screen, the list is open on phones too.
  if(topic&&phone.matches&&location.hash==="#list")openList(true);
  // A new search leaves the topic for the full map.
  function apply(dlg){save();dlg.close();if(topic)location.href=ROOT;else show()}

  /* ---------- Search bar ---------- */

  function paintBar(){
    const s=search,extra=(s.seen!=="all")+s.cuisines.length+!!s.budget+!!s.barLevel;
    $("trip-types").textContent=s.types.length?s.types.join(", "):s.seen==="picks"?"Gian's picks":"All places";
    $("trip-more").textContent=s.stay?`Near ${s.stay.label}`:"Anywhere in São Paulo";
    $("filter-count").hidden=!extra;$("filter-count").textContent=extra;
    $("count").textContent=shown.length?`${shown.length} ${shown.length===1?"place":"places"}`:"No places match. Try fewer filters.";
  }

  /* ---------- Shared controls ---------- */

  const chips=(box,items,isOn,pick)=>{   // items: key, label and, if it has one, a drawing
    box.innerHTML=items.map(([k,l,icon=""])=>`<button type="button" data-k="${esc(k)}" aria-pressed="${isOn(k)}">${icon}${esc(l)}</button>`).join("");
    box.onclick=e=>{const b=e.target.closest("button");if(!b)return;pick(b.dataset.k);for(const x of box.children)x.setAttribute("aria-pressed",isOn(x.dataset.k))};
  };
  const budgetChips=(box,after=()=>{},items=[["","Any budget"],...BUDGETS.map(([k,l])=>[k,l])])=>chips(box,items,k=>(draft.budget||"")===k,k=>{draft.budget=k||null;after()});
  // The slider asks only once some bars have a level.
  const asksLevel=()=>draft.types.includes("Bars")&&places.some(p=>p.bar_level);
  // Three points, plus a button for no preference. While that button is on, the slider has no handle.
  function levelSlider(box,after=()=>{}){
    box.innerHTML=`<input type="range" min="1" max="${LEVELS.length}" step="1" aria-label="How posh the bar should be"><div class="points" aria-hidden="true">${LEVELS.map(([l,food],i)=>`<span data-level="${i+1}">${PINS.icon(food?"food "+food:"Bars")}${esc(l)}</span>`).join("")}</div><button type="button">Anything goes</button>`;
    const range=box.querySelector("input"),any=box.querySelector("button");
    const paint=()=>{
      const n=draft.barLevel;
      box.classList.toggle("any",!n);
      range.value=n||2;
      range.setAttribute("aria-valuetext",n?LEVELS[n-1][0]:"Anything goes");
      any.setAttribute("aria-pressed",!n);
      for(const s of box.querySelectorAll("span"))s.classList.toggle("on",+s.dataset.level===n);
    };
    const set=n=>{draft.barLevel=n;paint();after()};
    range.addEventListener("input",()=>set(+range.value));
    range.addEventListener("click",()=>set(+range.value));   // a tap on the point it rests on changes no value
    box.querySelector(".points").addEventListener("click",e=>{const s=e.target.closest("span");if(s)set(+s.dataset.level)});
    any.addEventListener("click",()=>set(null));
    paint();
  }
  // Clicking the dimmed map closes a screen, except on the first visit.
  const closeOnBackdrop=(dlg,ok)=>dlg.addEventListener("click",e=>{if(e.target===dlg&&ok())dlg.close()});

  /* ---------- The three questions ---------- */

  const STEPS={
    types:["What are you looking for?","Pick one or more."],
    level:["How posh should the bar be?","Optional. A boteco is a simple neighborhood bar."],
    budget:["What's your budget?","Optional. In US$, per person, per activity."],
    stay:["Where will you stay?","Optional. Places nearby come first."]
  };
  // The level is only asked when bars are picked.
  const steps=()=>Object.keys(STEPS).filter(s=>s!=="level"||asksLevel());
  let step=0,first=false;
  const ask=$("ask");
  function openAsk(isFirst=false){
    first=isFirst;draft=copy(search);step=0;
    $("stay-q").value="";
    $("ask-close").hidden=first;
    popup?.remove();paintAsk();ask.showModal();$("ask-title").focus();
  }
  function paintAsk(){
    stopSearch();
    const now=steps()[step];
    paintStep();
    [$("ask-title").textContent,$("ask-sub").textContent]=STEPS[now];
    for(const s of ask.querySelectorAll("[data-step]"))s.hidden=s.dataset.step!==now;
    $("ask-back").hidden=step===0;$("ask-skip").hidden=step===0;
    if(now==="types"){
      const box=$("ask-types");
      box.innerHTML=types.map(t=>`<button type="button" data-k="${esc(t)}" aria-pressed="${draft.types.includes(t)}">${PINS.icon(t)}<span>${esc(t)}</span></button>`).join("");
      box.onclick=e=>{const b=e.target.closest("button");if(!b)return;draft.types=toggle(draft.types,b.dataset.k);b.setAttribute("aria-pressed",draft.types.includes(b.dataset.k));paintStep();paintNext()};
    }
    if(now==="level")levelSlider($("ask-level"));
    if(now==="budget")budgetChips($("ask-budget"),undefined,[["","Any"],...BUDGETS.map(([k,l])=>[k,l.replace("US$ ","$")])])
    if(now==="stay")paintStay();
    paintNext();
    ask.querySelector(".body").scrollTop=0;
  }
  function paintStep(){$("ask-step").textContent=`Question ${step+1} of ${steps().length}`}
  function paintNext(){$("ask-next").textContent=step===steps().length-1?"Show the map":"Next";$("ask-next").disabled=!draft.types.length}
  function go(n){if(n>=steps().length)return finish();step=n;paintAsk();$("ask-title").focus()}
  function finish(){
    if(!draft.types.includes("Restaurants"))draft.cuisines=[];
    if(!asksLevel())draft.barLevel=null;
    TRACK.search(draft,search);search=copy(draft);first=false;apply(ask);
  }
  $("ask-next").addEventListener("click",()=>go(step+1));
  $("ask-back").addEventListener("click",()=>go(step-1));
  $("ask-skip").addEventListener("click",()=>{
    const now=steps()[step];
    if(now==="level")draft.barLevel=null;
    if(now==="budget")draft.budget=null;
    if(now==="stay")draft.stay=null;
    go(step+1);
  });
  $("ask-close").addEventListener("click",()=>ask.close());
  ask.addEventListener("cancel",e=>{if(first)e.preventDefault()});
  // Browsers let a second Esc through even when cancel is prevented.
  ask.addEventListener("close",()=>{stopSearch();if(first&&!picking&&!ask.open)ask.showModal()});
  closeOnBackdrop(ask,()=>!first);
  $("trip").addEventListener("click",()=>types.length&&openAsk());

  // Stay
  // While search results are listed, they take the place of the fields below, so the screen never scrolls.
  const listing=on=>{for(const id of ["stay-map","stay-note"])$(id).hidden=on};
  function paintStay(){
    const out=$("stay-out");
    listing(false);
    if(!draft.stay){out.textContent="";return}
    out.innerHTML=`<div class="set">${stayText(draft.stay)}<button type="button" class="link">Remove</button></div>`;
    out.querySelector("button").addEventListener("click",()=>{draft.stay=null;paintStay();$("stay-q").focus()});
  }
  // OpenStreetMap leaves the name empty for plain street addresses, so build it from the parts.
  function readHit(h){
    const a=h.address||{},street=[a.road,a.house_number].filter(Boolean).join(", ");
    const label=(/\D/.test(h.name||"")&&h.name)||street||h.display_name.split(",")[0];
    const area=[a.suburb||a.neighbourhood||a.city_district,a.city||a.town||a.municipality,a.postcode];
    const address=[...new Set([street,...area])].filter(x=>x&&x!==label).join(", ");
    return {lat:+h.lat,lng:+h.lon,label,address:h.category==="railway"?`Station, ${address}`:address};
  }
  // Stays saved by the first draft kept only the house number. Look the address up again from the saved point.
  async function repairStay(){
    const s=search.stay,neutral="your saved address";
    if(!s||(/\D/.test(s.label)&&s.label!==neutral))return;
    s.label=neutral;
    try{
      const r=await fetch("https://nominatim.openstreetmap.org/reverse?"+new URLSearchParams({lat:s.lat,lon:s.lng,format:"jsonv2",addressdetails:1,"accept-language":"en"}),{signal:AbortSignal.timeout(10000)});
      if(!r.ok)throw new Error(r.status);
      const {label,address}=readHit(await r.json());
      Object.assign(s,{label,address});
      if(search.stay===s){save();paintBar()}
    }catch{/* keep the neutral label; the next visit tries again */}
  }
  const stayText=s=>`<span><b>${esc(s.label)}</b>${s.address?`<small>${esc(s.address)}</small>`:""}</span>`;
  // Photon (OpenStreetMap data) searches while people type; OpenStreetMap's own Nominatim forbids that.
  // Its free server is for occasional use, so wait for a pause in typing before asking.
  const PAUSE=1000;
  const fromPhoton=({properties:p,geometry:g})=>readHit({lat:g.coordinates[1],lon:g.coordinates[0],name:p.name,category:p.osm_key,display_name:p.name||p.street||p.city||"",
    address:{road:p.street,house_number:p.housenumber,suburb:p.district||p.locality,city:p.city,postcode:p.postcode}});
  let typing=0,asking=null;
  function stopSearch(){clearTimeout(typing);asking?.abort();asking=null}
  async function findStay(){
    stopSearch();
    const q=$("stay-q").value.trim(),out=$("stay-out");
    if(q.length<3)return;
    const mine=asking=new AbortController(),late=setTimeout(()=>mine.abort("late"),10000);
    listing(false);out.textContent="Searching…";
    try{
      const url="https://photon.komoot.io/api/?"+new URLSearchParams({q,limit:4,lang:"en",bbox:SP_BOX,lat:-23.56,lon:-46.65}),request=()=>fetch(url,{signal:mine.signal});
      const r=await request().catch(e=>{if(mine.signal.aborted)throw e;return request()});   // one more try if the connection drops
      if(!r.ok)throw new Error(r.status);
      const hits=(await r.json()).features.map(fromPhoton).filter((h,i,l)=>l.findIndex(o=>o.label===h.label&&o.address===h.address)===i);
      if(asking!==mine)return;
      if(!hits.length){out.textContent="Nothing found in São Paulo. Try the street or neighborhood, or choose on the map.";return}
      out.innerHTML=hits.map((h,i)=>`<button type="button" class="hit" data-i="${i}">${stayText(h)}</button>`).join("");
      listing(true);
      out.onclick=e=>{const b=e.target.closest(".hit");if(!b)return;out.onclick=null;stopSearch();
        draft.stay=hits[b.dataset.i];paintStay()};
    }catch{if(asking===mine)out.textContent="The search isn't answering. Press Enter to try again, or choose on the map."}
    finally{clearTimeout(late)}
  }
  $("stay-q").addEventListener("input",()=>{
    stopSearch();
    if($("stay-q").value.trim().length<3)paintStay();else typing=setTimeout(findStay,PAUSE);
  });
  $("stay-q").addEventListener("keydown",e=>{if(e.key==="Enter"){e.preventDefault();findStay()}});
  let picking=false;
  function pick(on){picking=on;document.body.classList.toggle("is-picking",on);$("picking").hidden=!on;if(on)ask.close();else{paintAsk();ask.showModal()}}
  $("stay-map").addEventListener("click",()=>pick(true));
  $("pick-cancel").addEventListener("click",()=>pick(false));
  map.on("click",e=>{if(!picking)return;draft.stay={lat:+e.lngLat.lat.toFixed(5),lng:+e.lngLat.lng.toFixed(5),label:"your spot on the map"};pick(false)});

  /* ---------- Filters ---------- */

  const filters=$("filters");
  function paintFilters(){
    chips($("f-types"),types.map(t=>[t,t,PINS.icon(t)]),k=>draft.types.includes(k),k=>{draft.types=toggle(draft.types,k);paintShow()});
    budgetChips($("f-budget"),paintShow);
    chips($("f-seen"),[["all","All"],...anyPicks()?[["picks","Gian's picks"]]:[],["went","I went"],["want","Not visited yet"]],k=>draft.seen===k,k=>{draft.seen=k;paintShow()});
    const all=[...new Set(places.flatMap(p=>p.cuisine||[]))].sort((a,b)=>(a==="Other")-(b==="Other")||a.localeCompare(b));
    chips($("f-cuis"),all.map(c=>[c,c,PINS.icon("food "+c)]),k=>draft.cuisines.includes(k),k=>{draft.cuisines=toggle(draft.cuisines,k);paintShow()});
    levelSlider($("f-level"),paintShow);
    paintShow();
  }
  function paintShow(){
    const food=draft.types.includes("Restaurants");
    $("f-cuis-box").hidden=!food;if(!food)draft.cuisines=[];
    const level=asksLevel();
    if($("f-level-box").hidden===level){$("f-level-box").hidden=!level;if(!level)draft.barLevel=null;levelSlider($("f-level"),paintShow)}
    const n=places.filter(p=>matches(p,draft)).length;
    $("f-show").textContent=n?`Show ${n} ${n===1?"place":"places"}`:"No places match";
    $("f-show").disabled=!n;
  }
  $("open-filters").addEventListener("click",()=>{if(!types.length)return;draft=copy(search);popup?.remove();paintFilters();filters.showModal()});
  $("filters-close").addEventListener("click",()=>filters.close());
  $("f-clear").addEventListener("click",()=>{Object.assign(draft,{types:[],budget:null,seen:"all",cuisines:[],barLevel:null});paintFilters()});
  $("f-show").addEventListener("click",()=>{TRACK.search(draft,search);search=copy(draft);apply(filters)});
  closeOnBackdrop(filters,()=>true);
  // The Lists: the page opens with its list showing, on phones too.
  filters.querySelector("nav").addEventListener("click",e=>{
    const a=e.target.closest("a");
    if(!a||e.ctrlKey||e.metaKey||e.shiftKey)return;
    e.preventDefault();
    if(topic&&a.pathname===location.pathname){filters.close();openList(true)}
    else location.href=a.href+"#list";
  });
  for(const f of document.querySelectorAll("dialog form"))f.addEventListener("submit",e=>e.preventDefault());
}
