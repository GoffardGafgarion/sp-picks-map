// The "What should I do?" quiz: five questions, one suggestion, and up to three more for people who have been there.
// QUIZ picks the places and has no screen code. Traits and facts come from data/quiz.json (tools/build_quiz.py).
const QUIZ=(()=>{
  const MORE=3;   // extra suggestions after the first one
  const QUESTIONS=[
    {id:"types",title:"Which of these are you?",sub:"Pick up to 3.",max:3,options:[
      ["morning","Morning person",{m:1}],["night","Night owl",{n:1}],["picky","Picky eater",{}],["vibes","Good vibes only",{v:1}],
      ["posh","Sophisticated",{f:1}],["roots","Grassroots",{g:1}],["art","Art lover",{a:1}],["saver","Money saver",{}],
      ["history","History nerd",{h:1}],["nature","Tree hugger",{t:1}],["thrill","Thrill seeker",{x:1}],["shop","Shopaholic",{s:1}],["building","Architecture admirer",{c:1}],["baller","Baller",{o:1}]]},
    // The last item of each food option is the drawing from food.js
    {id:"food",title:"What's your favorite food ever?",options:[
      ["fries","French fries",r=>has(r.cuisine,"Burger")||has(r.dishes,"Hot Dog"),"Burger"],
      ["meat","Meat",r=>has(r.cuisine,"Barbecue")||has(r.dishes,"Meat"),"Barbecue"],
      ["mom","Whatever mom cooks",r=>has(r.cuisine,"Mineira")||has(r.cuisine,"Brazilian")&&has(r.dishes,"Rice & Beans","Kilo","Brazilian - Kilo"),"Mineira"],
      ["pizza","Pizza",r=>has(r.cuisine,"Pizza"),"Pizza"],
      ["pasta","Pasta",r=>has(r.cuisine,"Italian")&&has(r.dishes,"Pasta"),"Italian"],
      ["chopsticks","Anything with chopsticks",r=>has(r.cuisine,"Japanese","Chinese","Korean","Thai","Vietnamese","Taiwanese"),"Japanese noodles"],
      ["unknown","Things I can't pronounce",r=>has(r.cuisine,"African","Nepalese","Russian","Greek","German","Peruvian","Colombian","Indian","Middle Eastern","Taiwanese"),"Nepalese"],
      ["dessert","Dessert. Just dessert",r=>has(r.cuisine,"Ice Cream","Dessert")||has(r.dishes,"Desserts","Dessert","Chocolate","Cannoli","Brownie"),"Ice Cream"]]},
    {id:"free",title:"You have a free afternoon. Where do we find you?",options:[
      ["grass","On the grass, doing nothing",{v:1,t:.6}],["painting","Staring at one painting",{a:1}],
      ["stall","Digging through a shop",{s:1}],["match","Yelling at a referee",{p:1}],
      ["photo","Somewhere high, taking the photo",{w:1}],["bar","At a bar, making new best friends",{b:1}],
      ["eat","Eating and drinking like a local",{}]]},
    {id:"who",title:"Who's coming with you?",options:[
      ["S","Just me"],["D","A date"],["F","Friends"],["K","Kids"]]},
    {id:"reach",title:"How far would you go for a good story?",options:[
      ["metro","As far as the metro goes"],["city","Anywhere in the city"],["out","Out of town"]]}
  ];
  const has=(list,...any)=>any.some(x=>list.includes(x));
  const km=(a,b)=>111.32*Math.hypot(a.lat-b.lat,(a.lng-b.lng)*Math.cos(a.lat*Math.PI/180));
  const option=(id,key)=>QUESTIONS.find(q=>q.id===id).options.find(o=>o[0]===key);
  // How well a place's traits (0 to 2 each) meet what an answer looks for: 0 to 1
  const meets=(q,want)=>Math.min(1,Object.entries(want).reduce((n,[t,w])=>n+(q.traits[t]||0)/2*w,0));
  // Restaurants aren't tagged one by one: their type and price say enough. The few with tags of their own keep them.
  function tableTraits(p){
    const bar=p.categories.includes("Bars"),price=p.price_usd,fancy=has(p.cuisine,"Fancy")||/^US\$ (40|60)/.test(price),low=/^US\$ (1|10)–/.test(price);
    const traits={...p.traits};
    if(bar)traits.b=traits.n=2;
    if(has(p.cuisine,"Bakery & café"))traits.m=2;
    if(fancy)traits.f=2;
    if(low&&(bar||has(p.cuisine,"Brazilian","Northeastern")))traits.g=2;
    return {...p,traits,own:p.traits||{},cheap:/^US\$ 1–/.test(price)?2:low?1:0,with:bar?["S","D","F"]:fancy?["D","F"]:["S","D","F","K"]};
  }

  // `luck` settles near ties, so equal places take turns between visits. Pass ()=>0 to get the same answer every time.
  function load(places,quiz,luck=Math.random){
    const byName=new Map(places.map(p=>[p.name,p]));
    const outings=quiz.places.map(q=>({...byName.get(q.name),...q,luck:luck()*.15}));
    const byUrl=new Map(places.map(p=>[p.url,p])),tagged=new Map(outings.map(s=>[s.url,s]));
    const tables=quiz.food.map(f=>tagged.get(f.url)||tableTraits({...byUrl.get(f.url),...f,luck:luck()*.15}));
    const spots=[...new Set([...outings,...tables])];
    const kitchens=tables.filter(p=>p.categories.includes("Restaurants"));

    // The closest good place for the favorite food, within 4 km in a straight line, or nothing.
    const found=new Map();
    function eat(spot,a){
      const key=[spot.slug,a.food,a.types.includes("picky"),a.types.includes("saver")].join("|");
      if(!found.has(key))found.set(key,look(spot,a));
      return found.get(key);
    }
    function look(spot,a){
      const likes=option("food",a.food)[2],picky=a.types.includes("picky"),saver=a.types.includes("saver");
      return kitchens.filter(r=>r!==spot&&likes(r)&&(!picky||r.visited)&&(!saver||/^US\$ (1|10)–/.test(r.price_usd)))
        .map(r=>({place:r,km:km(spot,r)})).filter(r=>r.km<=4)
        .sort((x,y)=>x.km-y.km-(x.place.rating-y.place.rating)*.3)[0]||null;
    }

    function score(s,a,seen){
      const why=[];
      let n=0;
      const types=a.types.filter(t=>t!=="picky");
      for(const t of types){
        const m=t==="saver"?(s.cheap||0)/2:meets(s,option("types",t)[2]);
        n+=3*m/types.length;
        if(m>=.5)why.push([m,"types",t]);
      }
      const table=a.free==="eat",m=table?1:meets(s,option("free",a.free)[2]);
      n+=2.5*m;
      if(m>.5)why.push([m,"free",a.free]);
      if(s.with.includes(a.who))n+=1;
      if(a.types.includes("morning")&&!a.types.includes("night")&&s.traits.n)n-=1;
      if(a.types.includes("night")&&!a.types.includes("morning")&&s.traits.m)n-=1;
      n+=(s.rating-4)*.4+(s.visited?.4:0)+s.luck;
      if(table){   // the place to eat is the suggestion itself, so the favorite food counts most
        const serves=option("food",a.food)[2](s);
        if(serves)n+=5;
        // A place the owner tagged for one of these types is a pick whatever the favorite food is
        const own=!serves&&types.some(t=>t!=="saver"&&meets({traits:s.own||{}},option("types",t)[2])>0);
        if(own)n+=4;
        n+=s.luck*5;   // type and price leave many ties, so this turns up different places each visit
        if(a.types.includes("picky")&&!s.visited)n-=2;
        return {place:s,eat:null,serves,own,score:n,why:why.sort((x,y)=>y[0]-x[0])};
      }
      // Places the owner asked for by name rank below visited ones, so chance gives each of them a turn
      if(s.asked_for)n+=.4+s.luck*6;
      const stop=eat(s,a);
      if(stop)n+=stop.km<=1?.8:stop.km<=2?.5:.2;
      // Someone who has been to a museum already shouldn't get museums only
      n-=seen.filter(x=>x.category===s.category).length*.8;
      return {place:s,eat:stop,score:n,why:why.sort((x,y)=>y[0]-x[0])};
    }

    const allowed=(s,a)=>
      (a.reach==="out"?s.reach==="out":a.reach==="city"?s.reach!=="out":s.reach==="metro")&&
      !(a.who==="K"&&!s.with.includes("K"));

    // The best place for these answers, leaving out the ones already suggested
    const next=(a,seen=[])=>(a.free==="eat"?tables:outings).filter(s=>allowed(s,a)&&!seen.includes(s))
      .map(s=>score(s,a,seen)).sort((x,y)=>y.score-x.score||x.place.name.localeCompare(y.place.name))[0]||null;
    // Why one place fits these answers, and where to eat near it
    const about=(place,a)=>score(place,a,[]);
    return {next,about,spots};
  }
  return {MORE,QUESTIONS,load};
})();
if(typeof module!=="undefined")module.exports=QUIZ;
