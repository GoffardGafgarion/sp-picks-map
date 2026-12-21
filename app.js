{
  // Placeholder pin colours per category. Final illustrated pins are still to be designed.
  const CAT={"Restaurants":"#e4572e","Parks":"#2e8b57","Hikes":"#6b8e23","Museums":"#6c3483","Shopping":"#1f77b4","Landmarks":"#b8860b","Football Stadiums":"#16a085","Day Trips":"#8e5a2b","Nightclubs":"#2c3e50","Seasonals":"#ec7fa9"};
  // Tags in the data that aren't a category of their own on the site.
  const ALIAS={"Bookstore":"Shopping"};
  const BUDGETS=[["0-10","US$ 0–10",0,10],["10-50","US$ 10–50",10,50],["50-100","US$ 50–100",50,100],["100+","US$ 100+",100,Infinity]];
  const RIDES={metro:"metro and train",car:"Uber or taxi",walk:"on foot"};
  const STORE="sp-picks.search.v1";
  const SP_BOX="-47.0,-23.3,-46.3,-23.85";

  const $=id=>document.getElementById(id);
  const esc=s=>String(s??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
  const blank=()=>({types:[],budget:null,from:null,to:null,noDates:false,stay:null,rides:[],seen:"all",cuisines:[]});
  const copy=o=>JSON.parse(JSON.stringify(o));
  const toggle=(list,v)=>list.includes(v)?list.filter(x=>x!==v):[...list,v];
  const calm=matchMedia("(prefers-reduced-motion:reduce)").matches;

  function load(){try{const s=JSON.parse(localStorage.getItem(STORE));return s&&Array.isArray(s.types)?{...blank(),...s}:null}catch{return null}}
  function save(){try{localStorage.setItem(STORE,JSON.stringify(search))}catch{/* private mode: the search just isn't remembered */}}

  const saved=load();
  let search=saved||blank();   // what the map shows
  let draft=copy(search);      // what an open screen is editing
  let places=[],stations=[],types=[],popup=null,stayMarker=null;

  if(!window.maplibregl){$("count").textContent="The map couldn't load. Check your connection and reload.";throw new Error("maplibre missing")}
  const map=new maplibregl.Map({container:"map",style:"https://tiles.openfreemap.org/styles/positron",center:[-46.655,-23.565],zoom:11.5,attributionControl:{compact:true}});

  /* ---------- Data ---------- */

  const km=(a,b)=>{const r=Math.PI/180,h=Math.sin((b.lat-a.lat)*r/2)**2+Math.cos(a.lat*r)*Math.cos(b.lat*r)*Math.sin((b.lng-a.lng)*r/2)**2;return 12742*Math.asin(Math.sqrt(h))};
  const dist=d=>d<1?`${Math.max(50,Math.round(d*20)*50)} m`:`${d.toFixed(1)} km`;
  const nearest=p=>stations.reduce((best,s)=>{const d=km(p,s);return !best||d<best.d?{name:s.name,d}:best},null);
  function priceRange(p){
    const n=(p.price_usd||"").match(/\d+/g);
    return n?[+n[0],p.price_usd.includes("+")?Infinity:+(n[1]??n[0])]:null;
  }
  // Placeholder pins: solid when visited, dashed when not.
  const pinSvg=(c,went,w=34)=>`<svg class="full" width="${w}" height="${w*42/34}" viewBox="0 0 34 42"><path d="M17 41C17 41 2 25 2 16a15 15 0 0 1 30 0c0 9-15 25-15 25z" ${went?`fill="${c}" stroke="#fff" stroke-width="2"`:`fill="#fff" stroke="${c}" stroke-width="2.5" stroke-dasharray="4 3"`}/><circle cx="17" cy="16" r="6" fill="${went?"#fff":c}"/></svg>`;
  const dotSvg=(c,went)=>`<svg class="dot" width="14" height="14" viewBox="0 0 14 14"><circle cx="7" cy="7" r="5" ${went?`fill="${c}" stroke="#fff"`:`fill="#fff" stroke="${c}"`} stroke-width="2"/></svg>`;

  function matches(p,s){
    if(s.types.length&&!p.types.some(t=>s.types.includes(t)))return false;
    if(s.seen!=="all"&&(s.seen==="went")!==!!p.visited)return false;
    if(s.cuisines.length&&p.types.includes("Restaurants")&&!(p.cuisine||[]).some(c=>s.cuisines.includes(c)))return false;
    if(s.budget&&p.range){
      const [,,lo,hi]=BUDGETS.find(b=>b[0]===s.budget);
      if(!(p.range[0]<hi&&p.range[1]>lo))return false;
    }
    return true;
  }
  // Kilometres that stand between the stay and a place, in a straight line.
  // By metro only the walks to and from the stations count, plus a little for the ride itself.
  function effort(p,s){
    const direct=km(s.stay,p);
    if(!s.rides.includes("metro")||!stations.length)return direct;
    return Math.min(direct,nearest(s.stay).d+p.station.d+direct*.1);
  }
  // Order in which places claim a full pin: visited and liked first, then not visited, then visited but rated 1-2 stars.
  function rank(list,s){
    const tier=p=>p.visited?(p.rating&&p.rating<3?2:0):1;
    for(const p of list)p.score=s.stay?effort(p,s):-(p.rating||0);
    return list.sort((a,b)=>tier(a)-tier(b)||a.score-b.score);
  }

  Promise.all(["data/places.json","data/stations.json"].map(u=>fetch(u,{cache:"no-cache"})).map(r=>r.then(x=>{if(!x.ok)throw new Error(x.status);return x.json()}))).then(([P,S])=>{
    stations=S.map(([name,lat,lng])=>({name,lat,lng}));
    places=P.filter(p=>p.lat!=null);
    for(const p of places){
      p.categories=p.categories||[p.category];
      p.types=[...new Set(p.categories.map(c=>ALIAS[c]||c))].filter(c=>CAT[c]);
      p.range=priceRange(p);
      p.station=nearest(p);
      addPin(p);
    }
    types=Object.keys(CAT).filter(c=>places.some(p=>p.types.includes(c)));
    search.types=search.types.filter(t=>types.includes(t));
    repairStay();
    if(saved&&search.types.length)show();
    else{show(false);openAsk(true)}
  }).catch(e=>{console.error(e);$("count").textContent="The places couldn't load. Reload to try again."});

  /* ---------- Map ---------- */

  function addPin(p){
    const el=document.createElement("div"),b=document.createElement("button"),c=CAT[p.types[0]]||"#555";
    el.className="pin mini";b.type="button";b.setAttribute("aria-label",p.name);
    b.innerHTML=pinSvg(c,p.visited)+dotSvg(c,p.visited);
    b.addEventListener("click",e=>{e.stopPropagation();openPopup(p)});
    el.append(b);p.el=el;p.button=b;
    p.marker=new maplibregl.Marker({element:el,anchor:"center"}).setLngLat([p.lng,p.lat]);
  }
  let shown=[];
  function show(move=true){
    popup?.remove();
    const hit=rank(places.filter(p=>matches(p,search)),search),on=new Set(hit);
    for(const p of places)if(!on.has(p))p.marker.remove();
    for(const p of hit)if(!shown.includes(p))p.marker.addTo(map);
    shown=hit;
    stayMarker?.remove();stayMarker=null;
    if(search.stay){
      const el=document.createElement("div");el.className="stay";
      stayMarker=new maplibregl.Marker({element:el}).setLngLat([search.stay.lng,search.stay.lat]).addTo(map);
    }
    paintBar();
    if(move)frame();
    layoutPins();
  }
  // Full pins where there's room, dots elsewhere, best-ranked first.
  function layoutPins(){
    const taken=[],W=innerWidth,H=innerHeight;
    if(search.stay){const s=map.project([search.stay.lng,search.stay.lat]);taken.push([s.x,s.y+20])}
    shown.forEach((p,i)=>{
      const {x,y}=map.project([p.lng,p.lat]);
      const open=p===popup?.place;
      const room=open||(x>-20&&x<W+20&&y>0&&y<H+40&&!taken.some(([a,b])=>Math.abs(a-x)<38&&Math.abs(b-y)<44));
      if(room)taken.push([x,y]);
      p.el.classList.toggle("mini",!room);
      p.el.classList.toggle("on",open);
      p.el.style.zIndex=open?4:room?3:1;
      p.button.tabIndex=room?0:-1;
    });
  }
  map.on("moveend",layoutPins);
  function frame(){
    const pad={top:130,bottom:50,left:40,right:40},opt={padding:pad,animate:!calm,duration:700};
    if(search.stay){map.easeTo({center:[search.stay.lng,search.stay.lat],zoom:13.5,animate:!calm,duration:700});return}
    if(!shown.length)return;
    // Ignore the farthest tenth on each side, so one place at the coast doesn't zoom the city out.
    const cut=k=>{const v=shown.map(p=>p[k]).sort((a,b)=>a-b),n=v.length>9?Math.floor(v.length/10):0;return [v[n],v[v.length-1-n]]};
    const [w,e]=cut("lng"),[s,n]=cut("lat");
    map.fitBounds([[w,s],[e,n]],{...opt,maxZoom:14});
  }

  function openPopup(p){
    popup?.remove();
    const price=p.price?`${p.price}${p.price_usd?` (${p.price_usd})`:""} per person`:"Price not listed";
    const links=[],to=`${p.lat},${p.lng}`;
    const ride=["Ride with Uber","https://m.uber.com/ul/?action=setPickup&pickup=my_location"+`&dropoff[latitude]=${p.lat}&dropoff[longitude]=${p.lng}&dropoff[nickname]=${encodeURIComponent(p.name)}`];
    if(search.rides.includes("metro"))links.push(["Transit directions","https://www.google.com/maps/dir/?api=1&travelmode=transit&destination="+to+(search.stay?`&origin=${search.stay.lat},${search.stay.lng}`:"")]);
    if(search.rides.includes("car"))links.push(ride);
    links.push(["Google Maps",/^https:\/\//.test(p.url||"")?p.url:"https://www.google.com/maps/search/?api=1&query="+encodeURIComponent(p.name+", São Paulo")]);
    if(!search.rides.length)links.push(ride);
    const near=[search.stay&&`${dist(km(search.stay,p))} from your stay`,search.rides.includes("metro")&&`${dist(p.station.d)} from ${p.station.name} station`].filter(Boolean);
    const box=document.createElement("div");box.className="pop";
    box.innerHTML=`<h2>${esc(p.name)}</h2>
      <p><span class="badge ${p.visited?"went":"want"}">${p.visited?"I went":"Not visited yet"}</span>${p.rating?`<span role="img" aria-label="${p.rating} of 5 stars">${"★".repeat(p.rating)}${"☆".repeat(5-p.rating)}</span>`:""}</p>
      <p class="dim">${esc([p.categories.join(", "),(p.cuisine||[]).join(", ")].filter(Boolean).join(" · "))}<br>${esc(price)}</p>
      ${near.length?`<p>${esc(near.join(" · "))} <span class="dim">(straight line)</span></p>`:""}
      ${p.review?`<p class="take">${esc(p.review)}</p><button type="button" class="more" hidden>Read more</button>`:""}
      <div class="acts">${links.map(([t,u])=>`<a href="${esc(u)}" target="_blank" rel="noopener">${t}</a>`).join("")}</div>`;
    popup=new maplibregl.Popup({anchor:"bottom",offset:p.el.classList.contains("mini")?48:52,maxWidth:`${Math.min(320,innerWidth-24)}px`}).setLngLat([p.lng,p.lat]).setDOMContent(box).addTo(map);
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
  }
  // Slide the map just enough that the whole pop-up fits under the search bar.
  function keepInView(){
    if(!popup)return;
    const r=popup.getElement().getBoundingClientRect(),top=$("bar").getBoundingClientRect().bottom+10,pin=70;
    const dx=r.left<12?r.left-12:r.right>innerWidth-12?r.right-innerWidth+12:0;
    const dy=r.top<top?r.top-top:r.bottom+pin>innerHeight?r.bottom+pin-innerHeight:0;
    if(dx||dy)map.panBy([dx,dy],{animate:!calm,duration:300});
  }

  /* ---------- Search bar ---------- */

  const day=s=>{const [y,m,d]=s.split("-").map(Number);return new Date(y,m-1,d)};
  const iso=d=>`${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,"0")}-${String(d.getDate()).padStart(2,"0")}`;
  const short=s=>day(s).toLocaleDateString("en-US",{month:"short",day:"numeric"});
  const datesText=s=>s.from?(s.to&&s.to!==s.from?`${short(s.from)} – ${short(s.to)}`:short(s.from)):"";
  function paintBar(){
    const s=search,extra=(s.seen!=="all")+s.cuisines.length+!!s.budget;
    $("trip-types").textContent=s.types.length?s.types.join(", "):"All places";
    $("trip-more").textContent=[datesText(s)||"Any dates",s.stay?`Near ${s.stay.label}`:"Anywhere in São Paulo"].join(" · ");
    $("filter-count").hidden=!extra;$("filter-count").textContent=extra;
    $("count").textContent=shown.length?`${shown.length} ${shown.length===1?"place":"places"}`:"No places match. Try fewer filters.";
  }

  /* ---------- Shared controls ---------- */

  const chips=(box,items,isOn,pick)=>{
    box.innerHTML=items.map(([k,l])=>`<button type="button" data-k="${esc(k)}" aria-pressed="${isOn(k)}">${esc(l)}</button>`).join("");
    box.onclick=e=>{const b=e.target.closest("button");if(!b)return;pick(b.dataset.k);for(const x of box.children)x.setAttribute("aria-pressed",isOn(x.dataset.k))};
  };
  const budgetChips=(box,after=()=>{},items=[["","Any budget"],...BUDGETS])=>chips(box,items,k=>(draft.budget||"")===k,k=>{draft.budget=k||null;after()});
  // Clicking the dimmed map closes a screen, except on the first visit.
  const closeOnBackdrop=(dlg,ok)=>dlg.addEventListener("click",e=>{if(e.target===dlg&&ok())dlg.close()});

  /* ---------- The three questions ---------- */

  const STEPS=[
    ["What are you looking for?","Pick one or more."],
    ["When are you coming?","Dates and budget are optional."],
    ["Where will you stay?","Optional. Places nearby or easy to reach come first."]
  ];
  let step=0,first=false,month=0;
  const ask=$("ask");
  function openAsk(isFirst=false){
    first=isFirst;draft=copy(search);step=0;month=0;
    if(draft.from){const a=day(draft.from),n=new Date();month=Math.max(0,(a.getFullYear()-n.getFullYear())*12+a.getMonth()-n.getMonth())}
    $("stay-q").value="";
    $("ask-close").hidden=first;
    popup?.remove();paintAsk();ask.showModal();$("ask-title").focus();
  }
  function paintAsk(){
    $("ask-step").textContent=`Question ${step+1} of 3`;
    [$("ask-title").textContent,$("ask-sub").textContent]=STEPS[step];
    for(const s of ask.querySelectorAll("[data-step]"))s.hidden=+s.dataset.step!==step;
    $("ask-back").hidden=step===0;$("ask-skip").hidden=step===0;
    if(step===0){
      const box=$("ask-types");
      box.innerHTML=types.map(t=>`<button type="button" data-k="${esc(t)}" aria-pressed="${draft.types.includes(t)}">${pinSvg(CAT[t],true,24)}<span>${esc(t)}</span></button>`).join("");
      box.onclick=e=>{const b=e.target.closest("button");if(!b)return;draft.types=toggle(draft.types,b.dataset.k);b.setAttribute("aria-pressed",draft.types.includes(b.dataset.k));paintNext()};
    }
    if(step===1){paintCal();budgetChips($("ask-budget"),undefined,[["","Any"],...BUDGETS.map(([k,l])=>[k,l.replace("US$ ","$")])])}
    if(step===2){paintStay();for(const c of ask.querySelectorAll("[data-ride]"))c.checked=draft.rides.includes(c.dataset.ride)}
    paintNext();
    ask.querySelector(".body").scrollTop=0;
  }
  function paintNext(){$("ask-next").textContent=step===2?"Show the map":"Next";$("ask-next").disabled=!draft.types.length}
  function go(n){if(n>2)return finish();step=n;paintAsk();$("ask-title").focus()}
  function finish(){
    if(!draft.types.includes("Restaurants"))draft.cuisines=[];
    search=copy(draft);save();first=false;ask.close();show();
  }
  $("ask-next").addEventListener("click",()=>go(step+1));
  $("ask-back").addEventListener("click",()=>go(step-1));
  $("ask-skip").addEventListener("click",()=>{
    if(step===1)Object.assign(draft,{from:null,to:null,noDates:false,budget:null});
    if(step===2)Object.assign(draft,{stay:null,rides:[]});
    go(step+1);
  });
  $("ask-close").addEventListener("click",()=>ask.close());
  ask.addEventListener("cancel",e=>{if(first)e.preventDefault()});
  // Browsers let a second Esc through even when cancel is prevented.
  ask.addEventListener("close",()=>{if(first&&!picking&&!ask.open)ask.showModal()});
  closeOnBackdrop(ask,()=>!first);
  $("trip").addEventListener("click",()=>types.length&&openAsk());
  for(const c of ask.querySelectorAll("[data-ride]"))c.addEventListener("change",()=>{draft.rides=toggle(draft.rides,c.dataset.ride)});

  // Dates
  function paintCal(){
    const now=new Date(),today=iso(now);
    $("cal").innerHTML=[0,1].map(i=>{
      const m=new Date(now.getFullYear(),now.getMonth()+month+i,1),days=new Date(m.getFullYear(),m.getMonth()+1,0).getDate();
      let h="";
      for(let d=1;d<=days;d++){
        const date=new Date(m.getFullYear(),m.getMonth(),d),k=iso(date);
        const end=k===draft.from||k===draft.to,mid=draft.to&&k>draft.from&&k<draft.to;
        h+=`<button type="button" data-d="${k}" class="${end?"end":mid?"mid":""}" aria-pressed="${end||!!mid}" aria-label="${date.toLocaleDateString("en-US",{weekday:"long",month:"long",day:"numeric",year:"numeric"})}" ${k<today?"disabled":""} ${d===1?`style="grid-column-start:${m.getDay()+1}"`:""}>${d}</button>`;
      }
      return `<div class="month"><b>${m.toLocaleDateString("en-US",{month:"long",year:"numeric"})}</b><div class="grid">${["Su","Mo","Tu","We","Th","Fr","Sa"].map(x=>`<span aria-hidden="true">${x}</span>`).join("")}${h}</div></div>`;
    }).join("");
    $("cal-range").textContent=draft.from?(draft.to?datesText(draft):`${short(draft.from)} – pick the last day`):"Pick your first day";
    $("cal-prev").disabled=month===0;$("cal-next").disabled=month>=17;
    $("no-dates").checked=draft.noDates;
  }
  $("cal").addEventListener("click",e=>{
    const k=e.target.closest("button")?.dataset.d;if(!k)return;
    if(!draft.from||draft.to||k<draft.from)Object.assign(draft,{from:k,to:null});else draft.to=k;
    draft.noDates=false;paintCal();
    $("cal").querySelector(`[data-d="${k}"]`)?.focus();
  });
  $("cal-prev").addEventListener("click",()=>{month--;paintCal()});
  $("cal-next").addEventListener("click",()=>{month++;paintCal()});
  $("no-dates").addEventListener("change",e=>{Object.assign(draft,{noDates:e.target.checked,from:null,to:null});paintCal()});

  // Stay
  // While search results are listed, they take the place of the fields below, so the screen never scrolls.
  const listing=on=>{for(const id of ["stay-map","rides","stay-note"])$(id).hidden=on};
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
  // One request per press of Search: OpenStreetMap's free service doesn't allow search-as-you-type.
  let busy=false;
  async function findStay(){
    const q=$("stay-q").value.trim(),out=$("stay-out");
    if(!q||busy)return;
    busy=true;listing(false);out.textContent="Searching…";
    try{
      const r=await fetch("https://nominatim.openstreetmap.org/search?"+new URLSearchParams({q,format:"jsonv2",limit:4,addressdetails:1,bounded:1,viewbox:SP_BOX,countrycodes:"br","accept-language":"en"}),{signal:AbortSignal.timeout(10000)});
      if(!r.ok)throw new Error(r.status);
      const hits=(await r.json()).map(readHit).filter((h,i,l)=>l.findIndex(o=>o.label===h.label&&o.address===h.address)===i);
      if(!hits.length){out.textContent="Nothing found in São Paulo. Try the street or neighborhood, or choose on the map.";return}
      out.innerHTML=hits.map((h,i)=>`<button type="button" class="hit" data-i="${i}">${stayText(h)}</button>`).join("");
      listing(true);
      out.onclick=e=>{const b=e.target.closest(".hit");if(!b)return;out.onclick=null;
        draft.stay=hits[b.dataset.i];paintStay()};
    }catch{out.textContent="The search isn't answering. Try again, or choose on the map."}
    finally{busy=false}
  }
  $("stay-go").addEventListener("click",findStay);
  $("stay-q").addEventListener("keydown",e=>{if(e.key==="Enter"){e.preventDefault();findStay()}});
  let picking=false;
  function pick(on){picking=on;document.body.classList.toggle("is-picking",on);$("picking").hidden=!on;if(on)ask.close();else{paintAsk();ask.showModal()}}
  $("stay-map").addEventListener("click",()=>pick(true));
  $("pick-cancel").addEventListener("click",()=>pick(false));
  map.on("click",e=>{if(!picking)return;draft.stay={lat:+e.lngLat.lat.toFixed(5),lng:+e.lngLat.lng.toFixed(5),label:"your spot on the map"};pick(false)});

  /* ---------- Filters ---------- */

  const filters=$("filters");
  function paintFilters(){
    chips($("f-types"),types.map(t=>[t,t]),k=>draft.types.includes(k),k=>{draft.types=toggle(draft.types,k);paintShow()});
    budgetChips($("f-budget"),paintShow);
    chips($("f-seen"),[["all","All"],["went","I went"],["want","Not visited yet"]],k=>draft.seen===k,k=>{draft.seen=k;paintShow()});
    const all=[...new Set(places.flatMap(p=>p.cuisine||[]))].sort((a,b)=>(a==="Other")-(b==="Other")||a.localeCompare(b));
    chips($("f-cuis"),all.map(c=>[c,c]),k=>draft.cuisines.includes(k),k=>{draft.cuisines=toggle(draft.cuisines,k);paintShow()});
    paintShow();
  }
  function paintShow(){
    const food=!draft.types.length||draft.types.includes("Restaurants");
    $("f-cuis-box").hidden=!food;if(!food)draft.cuisines=[];
    const n=places.filter(p=>matches(p,draft)).length;
    $("f-show").textContent=n?`Show ${n} ${n===1?"place":"places"}`:"No places match";
    $("f-show").disabled=!n;
  }
  $("open-filters").addEventListener("click",()=>{if(!types.length)return;draft=copy(search);popup?.remove();paintFilters();filters.showModal()});
  $("filters-close").addEventListener("click",()=>filters.close());
  $("f-clear").addEventListener("click",()=>{Object.assign(draft,{types:[],budget:null,seen:"all",cuisines:[]});paintFilters()});
  $("f-show").addEventListener("click",()=>{search=copy(draft);save();filters.close();show()});
  closeOnBackdrop(filters,()=>true);
  for(const f of document.querySelectorAll("dialog form"))f.addEventListener("submit",e=>e.preventDefault());
}
