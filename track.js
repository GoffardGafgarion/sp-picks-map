// Visit statistics with Umami Cloud (https://umami.is): no cookies. Loaded by every page.
// WEBSITE is the public id from Umami, under Settings > Websites. While it is empty, nothing is loaded or sent.
// Never send where someone is staying, or anything they typed: that can be a home address.
// On the free plan each event counts once, plus once for each detail sent with it.
const TRACK={
  WEBSITE:"41f156c2-552e-4c7b-bbe8-81c9d905035d",
  // Opening the map once with #ignore-me at the end of the address stops counting that browser.
  start(){
    if(location.hash==="#ignore-me")try{localStorage.setItem("umami.disabled",1)}catch{/* private mode: nothing to remember */}
    if(!this.WEBSITE)return;
    const s=document.createElement("script");
    s.src="https://cloud.umami.is/script.js";s.defer=true;
    s.dataset.websiteId=this.WEBSITE;
    s.dataset.domains="map.saopauloforforeigners.com";   // drafts and local copies don't count
    s.dataset.excludeHash="true";
    document.head.append(s);
  },
  send(name,data){try{window.umami?.track(name,data)}catch(e){console.error(e)}},
  place(p){this.send("Opened a place",{place:p.name})},
  // Only what was added since the last search, so changing one filter doesn't count the rest again.
  search(now,before){
    this.send("Search");
    for(const type of now.types)if(!before.types.includes(type))this.send("Searched a type",{type});
    for(const cuisine of now.cuisines)if(!before.cuisines.includes(cuisine))this.send("Searched a cuisine",{cuisine});
    if(now.budget&&now.budget!==before.budget)this.send("Searched a budget",{budget:now.budget});
  }
};
TRACK.start();
