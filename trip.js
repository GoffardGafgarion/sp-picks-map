// The trip engine: suggests where to go, day by day, with times and the best way to move between stops.
// Fixed rules, no AI, no network, nothing about the visitor is sent. The same answers always give the same plan. Not used by the map yet.
//
// TRIP.plan({places, stations, areas, visits, rides}, {stay, likes, must, cuisines, days, start, month, budget, rides, unvisited})
//   visits, rides  data/visits.json (hours, time to explore) and data/rides.json (station order and minutes)
//   stay       {lat, lng} or null       likes     place types, such as ["Museums","Parks"]; empty means all
//   must       urls of places the visitor asked for by name; they go first and skip every rule but opening hours
//   cuisines   restaurant types that go first, never a filter
//   days       1 to 7                   budget    most a meal should cost, US$ per person, or null
//   start      "2027-01-15" or null: with a date, places closed on the day stay out
//   month      1 to 12 or null, used when there is no date
//   rides      any of "metro", "car", "walk"; empty means all, and the plan picks the best for each stretch
//   unvisited  true lets in places not visited yet that are expected to be 5 stars
const TRIP=(()=>{
  // ---- Sourced: TomTom Traffic Index 2025, São Paulo city, minutes for 10 km at each time of day.
  const CAR={normal:27.65,morning:34.1,evening:37.5};
  // ---- Sourced: half the usual gap between trains (metro up to 3 min; trains 10 to 28 min, 35 on weekends). Rounded.
  const WAIT={metro:2,train:10,weekend:18};
  // ---- Our assumptions, no source.
  const DETOUR=1.3;                     // streets are this much longer than a straight line
  const WALK=60/4.8;                    // minutes per km on foot, 4.8 km/h
  const GATE=3,CHANGE=4,PICKUP=5;       // in and out of a station, changing lines, waiting for a car
  const TOO_FAR=60;                     // no suggested walk is longer than this
  const STROLL=20;                      // up to this many minutes, walking is the suggestion
  const WORTH=15;                       // metro is suggested if it takes at most this much longer than a car, since it costs less
  const MIN_STARS=4,DAY=9*60,HOME=18*60+30,LUNCH=[12*60,14*60],EAT=60,DINNER=19*60,DINE=90,VISITS=4,IDLE=30;
  const MEAL=1.5;                       // farthest straight-line km from a visit to its meal
  const OUTING=75,ON_FOOT=40,HOP=35;    // most minutes from the stay, the same when only walking, and between two visits
  const TREATS=["Ice Cream","Dessert"],SWEETS=/^(coffee|ice cream|desserts?|cannoli|brownie|chocolate)$/i,MORNING=["Bakery & café"],NIGHT=["Bar"];
  const OUTDOORS=["Parks","Hikes"],WET=[10,11,12,1,2,3]; // over 120 mm of rain a month, climatestotravel.com
  const WEATHER="https://www.google.com/search?q=weather+sao+paulo&hl=en";
  const WEEK=["Su","Mo","Tu","We","Th","Fr","Sa"];

  const km=(a,b)=>{const r=Math.PI/180,h=Math.sin((b.lat-a.lat)*r/2)**2+Math.cos(a.lat*r)*Math.cos(b.lat*r)*Math.sin((b.lng-a.lng)*r/2)**2;return 12742*Math.asin(Math.sqrt(h))};
  function price(p){const n=(p.price_usd||"").match(/\d+/g);return n?[+n[0],p.price_usd.includes("+")?Infinity:+(n[1]??n[0])]:null}
  const inRing=(p,ring)=>{let hit=false;for(let i=0,j=ring.length-1;i<ring.length;j=i++){const [x,y]=ring[i],[u,v]=ring[j];if(y>p.lat!==v>p.lat&&p.lng<(u-x)*(p.lat-y)/(v-y)+x)hit=!hit}return hit};
  const inside=(p,areas)=>areas.some(a=>a.shape.some(([edge,...holes])=>inRing(p,edge)&&!holes.some(h=>inRing(p,h))));
  const cats=p=>p.categories||[p.category],food=p=>cats(p).includes("Restaurants");
  const best=(list,score)=>{let top=null,most=-Infinity;for(const p of list){const s=score(p);if(s>most){most=s;top=p}}return top};
  const middle=l=>{l=[...l].sort((a,b)=>a-b);return l.length?l[l.length>>1]:null};
  const minutes=t=>{const [h,m]=t.split(":");return h*60+ +m};

  // "Tu-Fr 10:00-18:00; Sa,Su 10:00-19:00" to one [open, close] per weekday, Sunday first; null when closed.
  // Fixed start times read the same way: "Sa 13:00,15:00" gives [13:00, 15:00] in minutes.
  function week(text){
    const out=Array(7).fill(null);
    for(const rule of text.split("; ")){
      const [days,time]=rule.split(" "),span=time.split(/[-,]/).map(minutes);
      for(const part of days.split(",")){const [a,b=a]=part.split("-").map(d=>WEEK.indexOf(d));for(let d=a;;d=(d+1)%7){out[d]=span;if(d===b)break}}
    }
    return out;
  }
  const shut=(list,day)=>(list||[]).some(r=>{const [a,b=a]=r.split(">");return a<=b?day>=a&&day<=b:day>=a||day<=b});

  // Everything that depends only on the data is worked out once.
  const ready=new WeakMap();
  function prepare(data){
    if(ready.has(data.places))return ready.get(data.places);
    const {places,stations,areas,visits=[],rides=[]}=data,facts=new Map(visits.map(v=>[v.url,v]));
    // A place with no time found borrows the middle time of its own kind, or of all places when its kind has none.
    const kinds={},all=[];
    for(const p of places){const v=facts.get(p.url);if(v?.min&&v.full){all.push(v);for(const c of cats(p))(kinds[c]??=[]).push(v)}}
    const time=p=>{
      const v=facts.get(p.url)||{},like=cats(p).map(c=>kinds[c]).find(k=>k?.length>=3)||all;
      let min=v.min??middle(like.map(x=>x.min))??60,full=v.full??middle(like.map(x=>x.full))??min;
      if(v.min==null)min=Math.min(min,full);else full=Math.max(min,full);
      return {min,full,guess:v.min==null||v.full==null};
    };
    const info=new Map(places.map(p=>{const v=facts.get(p.url)||{};return [p,{...v,...time(p),week:v.hours?week(v.hours):null,starts:v.starts?week(v.starts):null}]}));
    const safe=places.filter(p=>p.lat!=null&&!inside(p,areas?.red||[]));

    // The metro as a graph: one point per station and line, joined by trains and by changes of line.
    const at=new Map(stations.map((s,i)=>[s.name+"|"+s.system,i])),nodes=[],edges=[],stops=stations.map(()=>[]);
    rides.forEach((line,l)=>{
      let last=null;
      line.stops.forEach(([name,system],i)=>{
        const s=at.get(name+"|"+system);let n=nodes.findIndex(x=>x.s===s&&x.line.ref===line.ref);
        if(n<0){n=nodes.push({s,line})-1;edges.push([]);stops[s].push(n)}
        if(last!=null){edges[last].push([n,line.minutes[i-1],0]);edges[n].push([last,line.minutes[i-1],0])}
        last=n;
      });
    });
    nodes.forEach((a,i)=>nodes.forEach((b,j)=>{
      if(a.line.ref===b.line.ref)return;
      const d=a.s===b.s?0:km(stations[a.s],stations[b.s]);
      if(d<=.4)edges[i].push([j,CHANGE+d*WALK*DETOUR,1]);
    }));
    const trees=new Map();
    // Quickest way from one station to all others. The wait for each train counts.
    const tree=(s,weekend)=>{
      const key=s+(weekend?"w":"");if(trees.has(key))return trees.get(key);
      const wait=n=>nodes[n].line.system==="train"?weekend?WAIT.weekend:WAIT.train:WAIT.metro;
      const d=nodes.map(()=>Infinity),from=nodes.map(()=>-1),todo=new Set(stops[s]);
      for(const n of stops[s])d[n]=wait(n);
      while(todo.size){
        let n=-1;for(const x of todo)if(n<0||d[x]<d[n])n=x;todo.delete(n);
        for(const [m,t,change] of edges[n]){const v=d[n]+t+(change?wait(m):0);if(v<d[m]){d[m]=v;from[m]=n;todo.add(m)}}
      }
      trees.set(key,{d,from});return trees.get(key);
    };
    const near=new Map(),close=p=>{
      if(!near.has(p))near.set(p,stations.map((s,i)=>({i,d:km(p,s)})).filter(x=>stops[x.i].length).sort((a,b)=>a.d-b.d).slice(0,4));
      return near.get(p);
    };
    const metro=(a,b,weekend)=>{
      let top=null;
      for(const x of close(a)){const t=tree(x.i,weekend);for(const y of close(b)){if(x.i===y.i)continue;for(const n of stops[y.i]){
        const walk=(x.d+y.d)*DETOUR*WALK,total=walk+GATE+t.d[n];
        if(!top||total<top.total)top={total,walk,n,t,on:x.i};
      }}}
      if(!top||top.total===Infinity)return null;
      const legs=[];for(let n=top.n;n>=0;n=top.t.from[n]){const l=nodes[n].line;if(legs[0]?.ref===l.ref)legs[0].on=stations[nodes[n].s].name;
        else legs.unshift({ref:l.ref,name:l.name,system:l.system,on:stations[nodes[n].s].name,off:stations[nodes[n].s].name})}
      return {minutes:Math.round(top.total),walk:Math.round(top.walk),legs};
    };
    const ways=new Map();
    const travel=(a,b,weekend)=>{
      let m=ways.get(a);if(!m)ways.set(a,m=new Map());
      const k=weekend?"w":"d";let e=m.get(b);if(!e)m.set(b,e={});
      return e[k]??={km:km(a,b)*DETOUR,metro:metro(a,b,weekend)};
    };
    const out={info,safe,travel};ready.set(places,out);return out;
  }

  // The suggested way for one stretch, and what else would work.
  function move(data,a,b,{when=DAY,weekend=false,rides=[]}={}){
    const {km:road,metro}=prepare(data).travel(a,b,weekend),can=r=>!rides.length||rides.includes(r);
    const pace=!weekend&&when>=7*60&&when<10*60?CAR.morning:!weekend&&when>=17*60&&when<20*60?CAR.evening:CAR.normal;
    const walk={by:"walk",minutes:Math.round(road*WALK)},car={by:"car",minutes:Math.round(road*pace/10)+PICKUP},train=metro&&{by:"metro",...metro};
    let pick;
    if(walk.minutes<=STROLL)pick=walk;
    else{
      const list=[can("metro")&&train&&train.minutes<walk.minutes&&train.walk<=(can("car")?25:60)&&train,can("car")&&car].filter(Boolean);
      const quick=best(list,x=>-x.minutes);
      pick=list[0]?.by==="metro"&&list[0].minutes<=quick.minutes+WORTH?list[0]:quick||walk;
      if(pick===walk&&walk.minutes>TOO_FAR)pick={...car,forced:true}; // none of the chosen ways is practical
    }
    const others=[train&&can("metro")&&train,can("car")&&car,can("walk")&&walk.minutes<=45&&walk].filter(x=>x&&x.by!==pick.by);
    return {...pick,km:road,others};
  }

  function plan(data,{stay=null,likes=[],must=[],cuisines=[],days=1,start=null,month=null,budget=null,rides=[],unvisited=false}){
    days=Math.min(7,Math.max(1,Math.round(days)||1));
    const {info,safe}=prepare(data),{areas,places}=data;
    const date=n=>{if(!start)return null;const [y,m,d]=start.split("-").map(Number);return new Date(Date.UTC(y,m-1,d+n))};
    const good=p=>p.visited?p.rating>=MIN_STARS:unvisited&&p.rating===5;
    // Bookstores also count as Shopping, like on the map.
    const liked=p=>!likes.length||cats(p).some(c=>likes.includes(c)||c==="Bookstore"&&likes.includes("Shopping"));
    const asked=must.map(u=>places.find(p=>p.url===u)).filter(p=>p&&p.lat!=null);
    const wantedSights=asked.filter(p=>!food(p)&&!info.get(p).event),wantedMeals=asked.filter(food);
    // Event places have no dates in the data, so they never get a time. One asked for by name is returned in `events`.
    const sights=safe.filter(p=>!food(p)&&good(p)&&liked(p)&&!info.get(p).event&&!asked.includes(p));
    const meals=safe.filter(p=>food(p)&&good(p)&&(p.cuisine||[]).some(c=>!TREATS.includes(c))&&!(p.dishes?.length&&p.dishes.every(d=>SWEETS.test(d))));
    const fits=p=>{const r=price(p);return budget==null||!r||r[1]<=budget};
    const only=(p,list)=>(p.cuisine||[]).every(c=>list.includes(c)||TREATS.includes(c));
    const lunches=meals.filter(p=>fits(p)&&!only(p,NIGHT)),dinners=meals.filter(p=>fits(p)&&!only(p,MORNING)&&!(p.dishes||[]).some(d=>/kilo/i.test(d)));

    const used=new Set(),seen={},free=list=>list.filter(p=>!used.has(p.url));
    const take=p=>{used.add(p.url);for(const k of food(p)?p.cuisine:[cats(p)[0]])seen[k]=(seen[k]||0)+1;return p};
    const stars=p=>p.rating*1.5+(p.visited?.5:0)+(cats(p).includes("Landmarks")?1:0);
    const again=p=>Math.max(0,...(food(p)?p.cuisine:[cats(p)[0]]).map(k=>seen[k]||0));
    const wanted=p=>(asked.includes(p)?100:0)+((p.cuisine||[]).some(c=>cuisines.includes(c))?2:0);

    const out=[];
    for(let n=0;n<days;n++){
      const today=date(n),iso=today?.toISOString().slice(5,10);
      // With no date the day is planned as a Wednesday, or as another weekday when only that lets in a place asked for by name.
      const opens=(p,w)=>{const i=info.get(p),l=i.starts||i.week;return !l||l[w]};
      const dow=today?today.getUTCDay():[3,6,0,1,2,4,5].find(w=>free(wantedSights).some(p=>opens(p,w)))??3,weekend=dow===0||dow===6;
      const mon=today?today.getUTCMonth()+1:month,wet=WET.includes(mon);
      const go=(a,b,when)=>a?move(data,a,b,{when,weekend,rides}):null;
      const span=p=>{const i=info.get(p);if(!i.week)return [0,1440,1440];
        const w=i.week[dow];
        if(!w||today&&shut(i.closed,iso))return null;
        const last=i.last?i.last[0]==="-"?w[1]+ +i.last:minutes(i.last):w[1];
        const starts=i.starts?.[dow];
        return i.starts&&!starts?null:[w[0],w[1],last,starts]};
      // When a visit can begin: at once, at opening, or at the next guided visit.
      const begin=(t,s)=>{t=Math.max(t,s[0]);return s[3]?s[3].find(x=>x>=t)??Infinity:t};
      // Walks through the day in one order. Returns the stops with times, or null when something doesn't fit.
      const walkThrough=(order,long,lunch)=>{
        let t=DAY,from=stay,ate=false;const stops=[];
        const eat=()=>{ate=true;
          if(!lunch){t=Math.max(t,LUNCH[0])+EAT+10;return} // time kept for a meal nearby, even with none picked
          const way=go(from,lunch,t);t=Math.max(t+(way?.minutes||0),LUNCH[0]);stops.push({kind:"lunch",place:lunch,way,arrive:t,leave:t+=EAT});from=lunch};
        for(const p of order){
          const s=span(p),i=info.get(p);if(!s)return null;
          const stayFor=long.has(p)?i.full:i.min;
          let way=go(from,p,t),arrive=begin(t+(way?.minutes||0),s);
          if(!ate&&(arrive>=LUNCH[0]||arrive+stayFor>LUNCH[1])){eat();way=go(from,p,t);arrive=begin(t+(way?.minutes||0),s)}
          if(stops.length&&arrive-t-(way?.minutes||0)>(s[3]?IDLE*2:IDLE)||arrive+stayFor>s[1]||arrive>s[2]||arrive+stayFor>HOME)return null;
          stops.push({kind:"visit",place:p,way,arrive,leave:t=arrive+stayFor});from=p;
        }
        if(!ate)eat();
        if(t>HOME)return null;
        return {stops,end:t,moving:stops.reduce((a,x)=>a+(x.way?.minutes||0),0)};
      };
      const orders=l=>l.length<2?[l]:l.flatMap((p,i)=>orders([...l.slice(0,i),...l.slice(i+1)]).map(r=>[p,...r]));
      // Outdoor stops come early in the wet months, so a rainy afternoon spoils less.
      const cost=(r,order)=>r.moving+(wet?order.reduce((a,p,i)=>a+(cats(p).some(c=>OUTDOORS.includes(c))?i*8:0),0):0)+r.end*.05;
      const arrange=(list,lunch,long=new Set())=>best(orders(list).map(o=>{const r=walkThrough(o,long,lunch);return r&&{...r,order:o}}).filter(Boolean),r=>-cost(r,r.order));

      let chosen=[],day=null;
      const add=p=>{const r=arrange([...chosen,p],null);if(!r)return false;chosen=r.order;day=r;take(p);return true};
      const reach=p=>stay?go(stay,p,DAY).minutes:0;
      for(const p of free(wantedSights))if(chosen.length<VISITS&&(!chosen.length||Math.min(...chosen.map(q=>go(q,p,LUNCH[1]).minutes))<=HOP*1.5))add(p);
      const left=free(sights).filter(p=>span(p)&&reach(p)<=(rides.length===1&&rides[0]==="walk"?ON_FOOT:OUTING));
      const value=p=>stars(p)-again(p)*.8-(info.get(p).week?0:.5);
      // A day starts from the best place left; one with nothing else around waits until later.
      const alone=p=>left.some(q=>q!==p&&km(p,q)<=3)?0:2;
      if(!chosen.length)for(const p of [...left].sort((a,b)=>value(b)-reach(b)/12-alone(b)-value(a)+reach(a)/12+alone(a)))if(add(p))break;
      for(let tries=0;chosen.length&&chosen.length<VISITS&&tries<VISITS;tries++){
        const hop=p=>Math.min(...chosen.map(q=>go(q,p,LUNCH[1]).minutes));
        const more=free(left).map(p=>[p,hop(p)]).filter(x=>x[1]<=HOP).map(([p,h])=>[p,value(p)-h/8]).sort((a,b)=>b[1]-a[1]);
        if(!more.some(([p])=>add(p)))break;
      }
      // Lunch goes next to the visit just before it or just after it.
      const gap=(p,list)=>Math.min(...list.map(s=>km(s,p))),near=(l,list)=>best(free(l).filter(p=>gap(p,list)<=MEAL||asked.includes(p)),p=>stars(p)-gap(p,list)*2-again(p)+wanted(p));
      let lunch=null;
      if(chosen.length||stay){
        const at=chosen.length?chosen:[stay],pool=free([...wantedMeals.filter(p=>!only(p,NIGHT)),...lunches.filter(p=>!asked.includes(p))]).filter(p=>gap(p,at)<=MEAL||asked.includes(p));
        for(const p of pool.sort((a,b)=>stars(b)-gap(b,at)*2-again(b)+wanted(b)-(stars(a)-gap(a,at)*2-again(a)+wanted(a))).slice(0,12)){
          const r=arrange(chosen,p);if(r){lunch=take(p);day=r;break}
        }
      }
      // What is left of the day goes to seeing places thoroughly, best places first. Borrowed times are not stretched.
      const long=new Set();
      for(const p of chosen.filter(p=>!info.get(p).guess).sort((a,b)=>stars(b)-stars(a))){const r=arrange(chosen,lunch,new Set([...long,p]));if(r){long.add(p);day=r}}
      day||={stops:[],end:DINNER};
      const stops=day.stops,last=stops.at(-1)?.place||stay;
      const spots=[stops.filter(s=>s.kind==="visit").at(-1)?.place,stay].filter(Boolean);
      const dinner=spots.length?near([...wantedMeals,...dinners.filter(p=>!asked.includes(p))],spots):null;
      if(dinner){take(dinner);const way=go(last,dinner,Math.max(day.end,DINNER-30)),arrive=Math.max(DINNER,day.end+(way?.minutes||0));
        stops.push({kind:"dinner",place:dinner,way,arrive,leave:arrive+DINE})}
      const end=stops.at(-1),home=stay&&end?go(end.place,stay,end.leave):null;
      for(const s of stops){
        const p=s.place,i=info.get(p),w=s.kind==="visit"&&span(p);
        s.asked=asked.includes(p);s.outdoors=cats(p).some(c=>OUTDOORS.includes(c));
        if(s.kind==="visit")Object.assign(s,{min:i.min,full:i.full,thorough:long.has(p),open:i.week?w.slice(0,2):null,hours:i.starts?null:i.hours||null,starts:i.starts?.[dow]||null,ticket:i.ticket||null});
        // What the data can't promise.
        s.gaps=[food(p)?"hours":!i.week&&"hours",food(p)&&!price(p)&&"price",!food(p)&&i.guess&&"time",asked.includes(p)&&inside(p,areas?.red||[])&&"area"].filter(Boolean);
        if(i.check)s.check=i.check;
      }
      // The weekdays on which every visit of the day is open at these times.
      const works=[1,2,3,4,5,6,0].filter(w=>stops.every(s=>{const i=info.get(s.place),h=i.week?.[w];return s.kind!=="visit"||!i.week||h&&s.arrive>=h[0]&&s.leave<=h[1]&&(!i.starts||i.starts[w]?.includes(s.arrive))}));
      out.push({day:n+1,works,date:today?.toISOString().slice(0,10)||null,wet,stops,home,
        moving:stops.reduce((a,s)=>a+(s.way?.minutes||0),0)+(home?.minutes||0),
        meals:stops.filter(s=>s.kind!=="visit").map(s=>price(s.place)).filter(Boolean).reduce((t,[lo,hi])=>[t[0]+lo,t[1]+hi],[0,0])});
    }
    return {days:out,weather:WEATHER,events:asked.filter(p=>info.get(p).event),missed:asked.filter(p=>!used.has(p.url)&&!info.get(p).event)};
  }
  return {plan,move,km,price,inside,week,MIN_STARS};
})();
if(typeof module!=="undefined")module.exports=TRIP;
