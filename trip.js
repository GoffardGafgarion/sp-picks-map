// The trip engine: turns the picks into a day-by-day plan. Fixed rules, no AI, no network, nothing about the visitor is sent.
// The same answers always give the same plan. Not used by the map yet.
//
// TRIP.plan({places, stations, areas}, {stay, likes, cuisines, days, budget, rides, unvisited})
//   stay       {lat, lng} or null       likes     place types, such as ["Museums","Parks"]; empty means all
//   cuisines   restaurant types that go first, never a filter
//   days       1 to 7                   budget    most a meal should cost, US$ per person, or null
//   rides      "metro", "car", "walk"   unvisited true lets in places not visited yet that are expected to be 5 stars
const TRIP=(()=>{
  const MIN_STARS=4;                    // fewer stars never enter a plan
  const REACH={walk:2.5,metro:15,car:15}; // farthest straight-line km from the stay
  const HOP={walk:1.5,metro:3,car:5};   // farthest straight-line km between the two visits of a day
  const MEAL=2;                         // farthest km from a visit to its meal
  // The data has no opening hours, so these keep a meal to places that fit it by type.
  const TREATS=["Ice Cream","Dessert"],SWEETS=/^(coffee|ice cream|desserts?|cannoli|brownie|chocolate)$/i,MORNING=["Bakery & café"],NIGHT=["Bar"];
  const NOT_YET=["Samba School"];       // only open on event nights, and the data has no dates
  const CHECK=["Stadiums","Theaters","Cinema & Theater"]; // worth a visit only when something is on

  const km=(a,b)=>{const r=Math.PI/180,h=Math.sin((b.lat-a.lat)*r/2)**2+Math.cos(a.lat*r)*Math.cos(b.lat*r)*Math.sin((b.lng-a.lng)*r/2)**2;return 12742*Math.asin(Math.sqrt(h))};
  const nearest=(p,stations)=>stations.reduce((best,s)=>{const d=km(p,s);return !best||d<best.d?{name:s.name,d}:best},null);
  function price(p){const n=(p.price_usd||"").match(/\d+/g);return n?[+n[0],p.price_usd.includes("+")?Infinity:+(n[1]??n[0])]:null}
  const inRing=(p,ring)=>{let hit=false;for(let i=0,j=ring.length-1;i<ring.length;j=i++){const [x,y]=ring[i],[u,v]=ring[j];if(y>p.lat!==v>p.lat&&p.lng<(u-x)*(p.lat-y)/(v-y)+x)hit=!hit}return hit};
  const inside=(p,areas)=>areas.some(a=>a.shape.some(([edge,...holes])=>inRing(p,edge)&&!holes.some(h=>inRing(p,h))));
  // Checking every place against every area is the slow part, so it's done once per set of places.
  const safe=new WeakMap();
  const outside=(places,areas)=>{if(!safe.has(places))safe.set(places,places.filter(p=>p.lat!=null&&!inside(p,areas?.red||[])));return safe.get(places)};
  const best=(list,score)=>{let top=null,most=-Infinity;for(const p of list){const s=score(p);if(s>most){most=s;top=p}}return top};

  function plan({places,stations,areas},{stay=null,likes=[],cuisines=[],days=1,budget=null,rides=[],unvisited=false}){
    days=Math.min(7,Math.max(1,Math.round(days)||1));
    const mode=rides.includes("car")?"car":rides.includes("metro")||!rides.length?"metro":"walk";
    const byMetro=rides.includes("metro")&&!rides.includes("car")&&stations.length;
    const home=stay&&byMetro&&nearest(stay,stations).d,station=new Map();
    const toStation=p=>{if(!station.has(p))station.set(p,nearest(p,stations)?.d??0);return station.get(p)};
    // How far a place is from the stay. By metro, mostly the walks to and from the stations. With no stay, how far it is from a station.
    const far=p=>{
      if(!stay)return toStation(p);
      const direct=km(stay,p);
      return byMetro?Math.min(direct,home+toStation(p)+direct*.1):direct;
    };
    const cats=p=>p.categories||[p.category],food=p=>cats(p).includes("Restaurants");
    const good=p=>p.visited?p.rating>=MIN_STARS:unvisited&&p.rating===5;
    const open=outside(places,areas).filter(p=>good(p)&&(!stay||km(stay,p)<=REACH[mode]));
    // Bookstores also count as Shopping, like on the map.
    const liked=p=>!likes.length||cats(p).some(c=>likes.includes(c)||c==="Bookstore"&&likes.includes("Shopping"));
    const sights=open.filter(p=>!food(p)&&liked(p)&&!cats(p).some(c=>NOT_YET.includes(c)));
    const meals=open.filter(p=>food(p)&&(p.cuisine||[]).some(c=>!TREATS.includes(c))&&!(p.dishes?.length&&p.dishes.every(d=>SWEETS.test(d))));
    const fits=p=>{const r=price(p);return budget==null||!r||r[1]<=budget};
    const only=(p,list)=>(p.cuisine||[]).every(c=>list.includes(c)||TREATS.includes(c));
    const lunches=meals.filter(p=>fits(p)&&!only(p,NIGHT)),dinners=meals.filter(p=>fits(p)&&!only(p,MORNING)&&!(p.dishes||[]).some(d=>/kilo/i.test(d)));

    const used=new Set(),seen={},free=list=>list.filter(p=>!used.has(p.url));
    const take=p=>{used.add(p.url);for(const k of food(p)?p.cuisine:[cats(p)[0]])seen[k]=(seen[k]||0)+1;return p};
    // Landmarks go a little ahead of other places with the same stars, so a short trip gets the city's icons first.
    const stars=p=>p.rating*1.5+(p.visited?.5:0)+(cats(p).includes("Landmarks")?1:0);
    const again=p=>Math.max(0,...(food(p)?p.cuisine:[cats(p)[0]]).map(k=>seen[k]||0));   // how often this kind is already in the plan
    const wanted=p=>(p.cuisine||[]).some(c=>cuisines.includes(c))?2:0;

    const out=[];
    for(let n=1;n<=days;n++){
      // A day starts from the best visit left, but one with nothing else around it waits until the end.
      const left=free(sights),eatery=free(lunches);
      const alone=p=>(left.some(q=>q!==p&&km(p,q)<=HOP[mode])?0:3)+(eatery.some(q=>km(p,q)<=MEAL)?0:3);
      const first=best(left,p=>stars(p)-far(p)*.4-again(p)*.8-alone(p));
      if(first)take(first);
      const second=first&&best(free(sights).filter(p=>km(first,p)<=HOP[mode]),p=>stars(p)-km(first,p)-again(p)*.8);
      if(second)take(second);
      const spots=[first,second].filter(Boolean),at=spots.length?spots:stay?[stay]:[];
      const gap=p=>at.length?Math.min(...at.map(s=>km(s,p))):toStation(p);
      const eat=(list,score)=>best(free(list).filter(p=>gap(p)<=MEAL||stay&&km(stay,p)<=MEAL),score);
      const lunch=eat(lunches.filter(p=>gap(p)<=MEAL),p=>stars(p)-at.reduce((d,s)=>d+km(s,p),0)-again(p)+wanted(p));
      if(lunch)take(lunch);
      // Dinner can be near the last visit or near the stay.
      const dinner=eat(dinners,p=>stars(p)-gap(p)*.6-(stay?far(p)*.6:0)-again(p)+wanted(p));
      if(dinner)take(dinner);
      // Visit first whichever makes the day's path shorter.
      const path=l=>[stay,...l,dinner,stay].filter(Boolean).reduce((d,p,i,a)=>i?d+km(a[i-1],p):0,0);
      const turned=spots.length===2&&path([second,lunch,first])<path([first,lunch,second]);
      const [morning,afternoon]=turned?[second,first]:[first,second];
      const stops=[["Morning",morning],["Lunch",lunch],["Afternoon",afternoon],["Dinner",dinner]];
      let from=stay;
      out.push({day:n,
        stops:stops.map(([when,p])=>{
          if(!p)return {when,place:null};
          const stop={when,place:p,from:from?km(from,p):null,station:nearest(p,stations),
            // What the data can't promise. Hours are missing for every place.
            gaps:[!price(p)&&"price",cats(p).some(c=>CHECK.includes(c))&&"event"].filter(Boolean)};
          from=p;return stop;
        }),
        meals:[lunch,dinner].map(p=>p&&price(p)).filter(Boolean).reduce((t,[lo,hi])=>[t[0]+lo,t[1]+hi],[0,0])});
    }
    return out;
  }
  return {plan,km,price,inside,MIN_STARS};
})();
if(typeof module!=="undefined")module.exports=TRIP;
