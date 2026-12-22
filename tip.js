// The tip card. It asks once, when someone comes back from opening directions, Uber or a place's Instagram.
// LINK is the public address of a Stripe payment link. While it is empty, nothing about tips shows.
(()=>{
  const LINK="";
  const card=document.getElementById("tip"),more=document.getElementById("tip-more");
  if(!LINK||!card)return;
  const KEY="sp-tip-asked";
  const asked=()=>{try{return !!localStorage.getItem(KEY)}catch{return true}};   // never nag when the answer can't be saved
  const show=on=>{card.hidden=!on;document.body.classList.toggle("has-tip",on)};
  const done=()=>{try{localStorage.setItem(KEY,"1")}catch{}show(false)};
  for(const a of document.querySelectorAll("[data-tip]"))a.href=LINK;
  more.hidden=false;
  let left=false;
  document.addEventListener("click",e=>{
    if(e.target.closest("[data-tip],#tip-close"))done();
    else if(e.target.closest(".acts a,.to-maps"))left=true;
  });
  document.addEventListener("visibilitychange",()=>{
    if(document.visibilityState==="visible"&&left&&!asked()){left=false;show(true)}
  });
})();
