// The quiz screens. The choosing is in quiz.js.
{
  const $=id=>document.getElementById(id);
  const esc=s=>String(s).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
  const MAP="https://map.saopauloforforeigners.com/";
  const {QUESTIONS,MORE}=QUIZ;
  const blank=()=>({step:0,answers:{types:[]},seen:[]});   // seen: slugs of the places suggested so far, the last one is on the screen
  let state=blank(),engine=null;

  const YOU={morning:"a morning person",night:"a night owl",vibes:"all about good vibes",posh:"sophisticated",roots:"into the grassroots side of things",
    art:"an art lover",saver:"a money saver",history:"a history nerd",nature:"a tree hugger",thrill:"a thrill seeker",shop:"a shopaholic",building:"an architecture admirer",baller:"a baller"};
  const FOUND={grass:"on the grass",painting:"in front of a painting",stall:"digging through a shop",match:"yelling at a referee",
    photo:"somewhere high with a camera",bar:"at a bar",eat:"eating and drinking like a local"};
  const WHO={S:"going alone",D:"a date",F:"a group of friends",K:"kids"};
  const FOOD_NAME={fries:"French fries",meat:"meat",mom:"what mom cooks",pizza:"pizza",pasta:"pasta",chopsticks:"chopstick food",unknown:"something you can't pronounce",dessert:"dessert"};

  // "" at the end of `seen` stands for: nothing more to suggest
  const ended=()=>state.seen.at(-1)==="";

  function paint(){
    const {step,seen}=state,question=QUESTIONS[step];
    document.body.classList.toggle("answer",!question);
    $("q-pin").hidden=true;
    $("q-back").hidden=!question||step===0;$("q-back").textContent="Back";
    $("q-next").hidden=true;
    if(question)paintQuestion(question);
    else if(ended())paintEnd();
    else paintPlace();
  }

  function drawing(q,key,food){
    const art=food?FOOD[food]:q.id==="types"?QUIZ_ART[key]:"";
    return art?`<svg class="icon" viewBox="0 0 40 40" aria-hidden="true">${art}</svg>`:"";
  }
  function paintQuestion(q){
    $("q-step").textContent=`Question ${state.step+1} of ${QUESTIONS.length}`;
    $("q-title").textContent=q.title;
    $("q-sub").textContent=q.sub||"";
    const long=q.options.length<4||q.options.some(o=>o[1].length>26);
    $("q-main").innerHTML=`<div class="tiles${long?" one":""}">${q.options.map(([key,label,,food])=>
      `<button type="button" data-k="${key}">${drawing(q,key,food)}<span>${esc(label)}</span></button>`).join("")}</div>`;
    const buttons=[...$("q-main").querySelectorAll("button")];
    const mark=()=>{
      for(const b of buttons){
        const on=q.max?state.answers[q.id].includes(b.dataset.k):state.answers[q.id]===b.dataset.k;
        b.setAttribute("aria-pressed",on);
        b.disabled=!!q.max&&!on&&state.answers[q.id].length>=q.max;
      }
      if(q.max){$("q-next").hidden=false;$("q-next").textContent="Next";$("q-next").disabled=!state.answers[q.id].length}
    };
    for(const b of buttons)b.addEventListener("click",()=>{
      const k=b.dataset.k,a=state.answers;
      if(q.max){a[q.id]=a[q.id].includes(k)?a[q.id].filter(x=>x!==k):[...a[q.id],k];mark()}
      else{a[q.id]=k;advance()}   // one answer only: go straight on
    });
    mark();
  }

  function advance(){
    state.step++;
    if(state.step===QUESTIONS.length){state.seen=[];suggest()}
    show();
  }
  const placed=slugs=>slugs.map(n=>engine.spots.find(s=>s.slug===n)).filter(Boolean);
  function suggest(){state.seen.push(engine.next(state.answers,placed(state.seen))?.place.slug||"")}
  function show(){paint();scrollTo(0,0);$("q-title").focus()}

  const DAYS={Mo:"Mon",Tu:"Tue",We:"Wed",Th:"Thu",Fr:"Fri",Sa:"Sat",Su:"Sun"};
  const hours=h=>h==="Mo-Su 00:00-24:00"?"Always open":h.replace(/^Mo-Su /,"Every day ").replace(/\b(Mo|Tu|We|Th|Fr|Sa|Su)\b/g,d=>DAYS[d]).replace(/,(?=\w)/g,", ").replace(/-/g,"–").replace(/24:00/g,"midnight").replace(/\b0(\d:)/g,"$1").replace(/; /g,", ").replace(/(\d|midnight), /g,"$1 · ");

  function reason(r,a){
    if(r.own)return because(r,a);
    if(a.free==="eat")return `${because(r,a)} ${r.serves?`Yes, they have ${FOOD_NAME[a.food]}.`:`We're out of picks for ${FOOD_NAME[a.food]} here.`}`;
    return because(r,a);
  }
  function because(r,a){
    const you=r.why.filter(w=>w[1]==="types").map(w=>YOU[w[2]]),found=r.why.find(w=>w[1]==="free");
    const list=you.length>1?you.slice(0,-1).join(", ")+" and "+you.at(-1):you[0];
    if(list)return `Because you're ${list}${found?`, usually found ${FOUND[found[2]]}`:""}.`;
    if(found)return `Because we'd find you ${FOUND[found[2]]}.`;
    return r.place.with.includes(a.who)?`Nothing here matches you perfectly, but it's good for ${WHO[a.who]}.`:"Nothing here matches you perfectly, but this one comes closest.";
  }

  function paintPlace(){
    const a=state.answers,p=placed(state.seen).at(-1),r=engine.about(p,a),n=state.seen.length;
    const maps=/^https:\/\//.test(p.url)?p.url:"";
    $("q-step").textContent=n===1?"Our suggestion":`Extra suggestion ${n-1} of ${MORE}`;
    $("q-pin").hidden=false;
    const type=foodType(p),food=p.category==="Restaurants"||p.category==="Bars"&&type==="Izakaya"?type:null;
    $("q-pin").innerHTML=PINS.pin(p.category,p.visited,food);
    $("q-title").textContent=p.name;
    $("q-sub").textContent=reason(r,a);
    const facts=[[...(p.cuisine||[]),...(p.dishes||[])].filter((x,i,all)=>all.indexOf(x)===i).join(", "),p.hours?hours(p.hours):p.event?`Only for ${p.event}`:"",p.ticket||"",p.price_usd?`${p.price_usd} per person`:""].filter(Boolean);
    const eat=r.eat,eatUrl=eat&&/^https:\/\//.test(eat.place.url)?eat.place.url:"";
    $("q-main").innerHTML=`
      <p class="center"><span class="badge ${p.visited?"went":"want"}">${p.visited?"I went":"Not visited yet"}</span>${p.visited?"":"Expected "}<span role="img" aria-label="${p.rating} of 5 stars">${"★".repeat(p.rating)}${"☆".repeat(5-p.rating)}</span></p>
      <p class="take short">${esc(p.review||p.about||"")}</p><button type="button" class="link" id="q-more" hidden>Read more</button>
      ${facts.length||p.check?`<p class="dim">${facts.map(esc).join("<br>")}${p.check?`${facts.length?"<br>":""}Check the details before you go.`:""}</p>`:""}
      ${p.warning?`<p class="warning">${esc(p.warning)}</p>`:""}
      ${a.free==="eat"?"":`<div class="eat"><svg class="icon" viewBox="0 0 40 40" aria-hidden="true">${FOOD[QUESTIONS[1].options.find(o=>o[0]===a.food)[3]]}</svg>${eat
        ?`<p>For ${FOOD_NAME[a.food]}: ${eatUrl?`<a href="${esc(eatUrl)}" target="_blank" rel="noopener">${esc(eat.place.name)}</a>`:`<b>${esc(eat.place.name)}</b>`}<br><span class="dim">${eat.km<1?`${Math.max(50,Math.round(eat.km*20)*50)} m`:`${eat.km.toFixed(1)} km`} away in a straight line${eat.place.visited?"":" · not visited yet"}</span></p>`
        :`<p>No pick for ${FOOD_NAME[a.food]} near here yet.</p>`}</div>`}
      <div class="acts">${maps?`<a href="${esc(maps)}" target="_blank" rel="noopener">Google Maps</a>`:""}<a href="${MAP}places/${encodeURIComponent(p.slug)}" target="_blank" rel="noopener">See it on the map</a></div>`;
    const take=$("q-main").querySelector(".take"),more=$("q-more");
    more.hidden=take.scrollHeight<=take.clientHeight+2;
    more.addEventListener("click",()=>{take.classList.remove("short");more.hidden=true});
    $("q-back").hidden=false;$("q-back").textContent="Start over";
    $("q-next").hidden=false;$("q-next").disabled=false;$("q-next").textContent="I've already been there";
  }

  function paintEnd(){
    const been=placed(state.seen);
    $("q-step").textContent="The end";
    $("q-title").textContent="Well then, you're too seasoned for our suggestions!";
    $("q-sub").textContent=`You've already been to all ${been.length}:`;
    $("q-main").innerHTML=`<ul>${been.map(p=>`<li>${esc(p.name)}</li>`).join("")}</ul><div class="acts"><a href="${MAP}" target="_blank" rel="noopener">Browse the whole map</a></div>`;
    $("q-next").hidden=false;$("q-next").disabled=false;$("q-next").textContent="Play again";
  }

  $("q-back").addEventListener("click",()=>{
    if(state.step===QUESTIONS.length)state=blank();else state.step--;
    show();
  });
  $("q-next").addEventListener("click",()=>{
    if(state.step<QUESTIONS.length)return advance();
    if(ended())state=blank();
    else if(state.seen.length>MORE)state.seen.push("");
    else suggest();
    show();
  });
  document.querySelector("#quiz form").addEventListener("submit",e=>e.preventDefault());

  const get=u=>fetch(u).then(r=>{if(!r.ok)throw new Error(u+" "+r.status);return r.json()});
  (window.QUIZ_DATA?Promise.resolve(window.QUIZ_DATA):Promise.all([get("data/places.json"),get("data/quiz.json")])).then(([places,quiz])=>{
    engine=QUIZ.load(places,quiz);
    const hot=window.claude?.hot;   // only on the test page: keeps a game going when a new version is published
    hot?.snapshot?.(()=>state);
    const start=d=>{if(d?.answers?.types&&Array.isArray(d.seen)&&d.seen.every(n=>!n||engine.spots.some(s=>s.slug===n)))state=d;paint()};
    if(hot?.ready)hot.ready(start);else paint();
  }).catch(e=>{console.error(e);$("q-wait").textContent="The places couldn't load. Check your connection and reload."});
}
