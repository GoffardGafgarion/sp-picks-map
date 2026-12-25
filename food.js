// Restaurant drawings by type (the "cuisine" values in data/places.json), on the same 40x40 canvas as pins.js.
// Shared parts keep the set consistent: same background, plate and cutlery. Only the food changes,
// hashi replace the cutlery where people eat with them, and food not eaten from a plate stands alone.
const FOOD=(()=>{
  const c=(x,y,r,f)=>`<circle cx="${x}" cy="${y}" r="${r}" fill="${f}"/>`;
  const e=(x,y,rx,ry,f,a=0)=>`<ellipse cx="${x}" cy="${y}" rx="${rx}" ry="${ry}" fill="${f}"${a?` transform="rotate(${a} ${x} ${y})"`:""}/>`;
  const r=(x,y,w,h,q,f,a=0)=>`<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${q}" fill="${f}"${a?` transform="rotate(${a} ${x+w/2} ${y+h/2})"`:""}/>`;
  const p=(f,d)=>`<path fill="${f}" d="${d}"/>`;
  const l=(s,w,d)=>`<path fill="none" stroke="${s}" stroke-width="${w}" d="${d}"/>`;
  const g=(t,s)=>`<g transform="${t}">${s}</g>`;
  const many=(pts,f)=>pts.map(a=>f(...a)).join("");

  const WOOD="#a8502f",STEEL="#8795a5",LEAF="#4fa84a",RED="#e0452f",CREAM="#fff3d6",GOLD="#f2b134",CRUST="#d98a3a",MEAT="#9c4a2f",RICE="#fffaf0";
  const bg=`<path fill="#ffd9ae" d="M0 0h40v40H0z"/>`;
  const plate=(centre="#f3e9de")=>c(20,21,12,"#eeb57e")+c(20,20,12,"#fff")+c(20,20,10,centre);
  const BLUE="#7fb6d1"; // centre for pale food, so it stands out
  const fork=l(WOOD,1.6,"M2.4 12.5v4a2 2 0 0 0 4 0v-4M4.4 12.5v15.5");
  const knife=p(WOOD,"M34.4 11.5c3 1.5 3.8 6.5 3 11h-1.2V28a.9.9 0 0 1-1.8 0z");
  const spoon=(s=WOOD)=>e(35.7,14.5,2,3.2,s)+l(s,1.6,"M35.7 17v11");
  const sticks=(s=WOOD)=>l(s,1.5,"M33.8 8.5L32.8 31M37 10L35.4 30.5");
  // On a plate with fork and knife, with fork and spoon, or with hashi (the plate moves over to make room).
  const dish=(s,centre)=>bg+plate(centre)+fork+knife+s;
  const hashi=(s,centre)=>bg+g("translate(-2.5 0)",plate(centre)+s)+sticks();
  const alone=s=>bg+s;
  // Bowl seen from the side. `top` is drawn behind the rim.
  const bowl=(f,shade,top,by=20)=>e(20,by+13.5,9,1.5,"#eeb57e")+top+p(f,`M6.5 ${by}h27c0 8-5.5 13-13.5 13S6.5 ${by+8} 6.5 ${by}z`)+p(shade,`M6.5 ${by}h27l-.3 2.5H6.8z`);
  const inBowl=l(WOOD,1.5,"M24 19L35 5.5M27 19.5L37.5 8.5");
  const egg=(x,y,s=1)=>e(x,y,4.2*s,3.7*s,"#fff")+c(x+.3*s,y,1.9*s,"#ffc02e");
  const steak=(f=MEAT)=>p(f,"M13 17c1-4 6-5.5 10-4s6 5 4 8.5-6 2-8 3.5-6 1-6.5-2.5c-.3-2 .1-3.5.5-5.5z")+l("#6f2f1d",1.3,"M16.5 16l3 5M20.5 14.7l3 5");
  const lime=(x,y,q=3)=>c(x,y,q,"#6fb52c")+c(x,y,q*.75,"#d8f08c")+l("#8cc63f",.7,`M${x-q*.6} ${y}h${q*1.2}M${x} ${y-q*.6}v${q*1.2}`);
  const shrimp=(x,y,a=0)=>g(`rotate(${a} ${x} ${y})`,l("#ff8a5c",2.4,`M${x-2.5} ${y+1.5}a2.8 2.8 0 1 1 4.5 1`)+p("#e0452f",`M${x+1.5} ${y+2}l2.8.3-1.6 1.9z`));
  const dumpling=(x,y,f="#fff4e0",s="#dcbf94")=>p(f,`M${x-4} ${y+2.5}c-.5-4 2-6 4-6s4.5 2 4 6q-4 1.5-8 0z`)+l(s,.9,`M${x} ${y-3}v2.5M${x-1.8} ${y-2}l.6 2.2M${x+1.8} ${y-2}l-.6 2.2`);
  const steam=l("#fff",1.4,"M14 13c-1.5-2 1.5-3 0-5.5M19 12c-1.5-2 1.5-3 0-5.5");
  const patty=(x=0)=>p(CRUST,`M${9+x} 17c0-6 5-9 11-9s11 3 11 9z`)+many([[15,12],[20,10.7],[25,12]],(a,b)=>e(a+x,b,.9,.6,CREAM))
    +p("#58b348",`M${7.5+x} 18q2-2 4.2 0t4.2 0 4.2 0 4.2 0 4.2 0 4 0v2.5h-25z`)+r(8.5+x,20,23,2.2,.5,"#ffc629")+r(8.5+x,21.8,23,4.4,2,"#7a3b22")+p(CRUST,`M${9+x} 27h22v1.5a4 4 0 0 1-4 4H${13+x}a4 4 0 0 1-4-4z`);
  const cup=(x,y)=>p("#fff",`M${x-6} ${y-4}h12v5a5 5 0 0 1-5 5h-2a5 5 0 0 1-5-5z`)+l("#fff",1.8,`M${x+6} ${y-2.5}h1a2.3 2.3 0 0 1 0 4.6h-1.5`)+e(x,y-4,6,1.5,"#7a4a2b")+e(x,y+7,8,1.3,"#fff");

  return {
    // Steak with a fried egg on top, rice on the side
    "Brazilian":dish(e(15.5,23.5,4.5,3.6,RICE)+g("translate(1.5 -1)",steak())+egg(21.5,17)+e(24.5,25,3,1.6,LEAF,-20)),
    // Nigiri
    "Japanese":hashi(many([[15.5,16.5,"#ff7f50"],[21,24,"#e8483b"]],(x,y,f)=>r(x-5.5,y-1,11,5,2.4,RICE)+p(f,`M${x-6.5} ${y+.5}c0-4 3-4.5 6.5-4.5s6.5.5 6.5 4.5q-6.5-1.8-13 0z`)+l("#ffc9b5",1,`M${x-2.5} ${y-3.2}l-1 2.5M${x+1.5} ${y-3.3}l-.7 2.5`)),BLUE),
    // Coffee and croissant
    "Bakery & café":alone(g("translate(-4 -3)",cup(20,20))+l("#fff",1.3,"M14 9.5c-1.3-1.7 1.3-2.5 0-4.5M18 9.5c-1.3-1.7 1.3-2.5 0-4.5")+p("#c9742c","M17.5 33c0-7 5-10.5 10-10.5 4.5 0 8 3 8.5 8.5-2 .5-3.5-.5-4.5-2-2.5-1.5-5.5-1-7 1-1.5 2.5-4 3.8-7 3z")+l("#f0ab5c",1.3,"M22 26.5l2.5 3M27 24l.5 4M32 25.5l-1.5 3.3")),
    // Caipirinha
    "Bar":alone(e(20,33.5,9,1.3,"#eeb57e")+l(RED,1.7,"M22 26L27.5 5")+p("#eaf6d2","M10 13h20l-2 18.5a1.5 1.5 0 0 1-1.5 1.5h-13a1.5 1.5 0 0 1-1.5-1.5z")+p("#c6e58a","M10.5 17h19l-1.5 14a1.5 1.5 0 0 1-1.5 1.5h-13A1.5 1.5 0 0 1 12 31z")+r(13.5,18.5,5,5,1,"#fff",15)+r(21,20,5,5,1,"#fff",-12)+lime(17,27.5,3.2)+lime(24,28,2.6)+lime(11.5,12.5,4.6)),
    // Beer bottle in a bucket of ice, for bars of the first level
    "Boteco":alone(e(20,35.300,9,1.300,"#eeb57e")+`<g transform="rotate(9 20 24)">`+p("#a8540f","M18 6.500h4.400v6c0 2.700 3.400 3.800 3.400 7.500v12h-11.200V20c0-3.700 3.400-4.800 3.400-7.500z")+p("#dc8a2a","M18 8.500h1.500v4.500c0 2.700-3.200 3.700-3.200 7v5h-1.700v-5c0-3.700 3.400-4.800 3.400-7.500z")+r(18,9.700,4.400,2.300,0,"#fff3c4")+r(14.600,18.700,11.200,5,0,"#fff3c4")+c(20.200,21.200,1.500,"#e0a21b")+`</g>`+r(9.800,19.600,5.6,5.6,1,"#fff",-14)+r(25.300,19.400,5.6,5.6,1,"#fff",16)+r(13.700,22.500,4.500,4.500,1,"#d8effa",10)+r(21.700,22.700,4.500,4.500,1,"#d8effa",-12)+p("#8fb0c4","M8.500 24.500h23l-2.700 9.500a1.500 1.500 0 0 1-1.400 1H12.600a1.500 1.500 0 0 1-1.400-1z")+p("#b4cedd","M8.500 24.500h7l1.500 10.500h-4.400a1.500 1.500 0 0 1-1.400-1z")+r(7.500,23.600,25,2.300,1.100,"#dbe8ef")),
    // Martini with an olive, for bars of the third level
    "Upscale":alone(e(20,34.300,8.500,1.300,"#eeb57e")+p("#fff","M6.500 9h27L21.200 22.500V31.500l5.300 1.300v1.400h-13v-1.400l5.300-1.300V22.500z")+p("#cfe39a","M10.300 12h19.400L20 22z")+p("#e3f0bd","M10.300 12h9.700v10z")+l(WOOD,1.200,"M14 20L29.500 5")+c(21.300,13.200,3,"#5d9c35")+c(22.300,12.300,1.100,RED)),
    // Steak on a board
    "Barbecue":alone(r(5,11,27,20,4,"#c47d3e")+r(5,10,27,19.5,4,"#dc9a55")+c(8.5,13.5,1.2,"#b06a30")+g("translate(-1 .5) scale(1.02)",steak())+p("#ffe0c2","M13.5 16c1.5-3.5 6-4.5 9.5-3l-.5 1.6c-3-1-6.5 0-7.7 2.6z")+p(STEEL,"M33 7c3 2 3.5 8 2.5 13H33z")+r(32.8,20,2.6,11,1.2,WOOD)),
    // Ravioli
    "Italian":dish(p(RED,"M12.5 21c0-6 4-8 8-7.5s7.5 3 7 8-5 6-8.5 5.5-6.5-2-6.5-6z")+many([[13.5,13.5,-8],[20.5,15,10],[16.5,20.5,4]],(x,y,a)=>g(`rotate(${a} ${x+3} ${y+3})`,r(x,y,6.6,6.6,1,"#f9dc8b")+r(x+1.5,y+1.5,3.6,3.6,1.2,"#eebf55")))+e(24.5,24,2,1.1,LEAF,30)),
    // Burger
    "Burger":alone(e(20,33,12,1.3,"#eeb57e")+patty()),
    // Whole pizza with a slice pulled out
    "Pizza":alone(c(19,22,13.5,"#eeb57e")+c(19,21,13.5,"#c9742c")+c(19,21,11.2,"#ffcb45")+p("#ffd9ae","M19 21L23.5 5h13v14z")+g("translate(2.8 -2.8)",p("#c9742c","M19 21L23.8 8.4A13.5 13.5 0 0 1 31.6 16.2z")+p("#ffcb45","M19 21l3.9-10.5a11.2 11.2 0 0 1 6.6 6.6z")+c(24.7,15.3,1.7,"#d1402c"))+many([[14,15],[12.5,22.5],[19.5,27],[26,24]],(x,y)=>c(x,y,2.2,"#d1402c"))+e(17.5,20,1.6,.9,LEAF,-30)+e(21.5,22.8,1.5,.8,LEAF,40)),
    // Tiny portion with drops of sauce
    "Fancy":dish(r(16.7,16.5,6.5,5.5,1.5,"#ff8a6b")+r(16.7,16.5,6.5,2,1,"#ffc0a8")+l(LEAF,1.2,"M20 16.5c0-2.5 1.5-3.5 3-4M20 16.5c0-2-1.5-3-2.5-3.2")+many([[13.5,24,1.5],[16.8,26.2,1.2],[20.2,27,.95],[23.3,26.6,.75]],(x,y,q)=>c(x,y,q,"#c2264b"))),
    // Hummus with olive oil and pita
    "Middle Eastern":dish(c(19,20.5,7.3,"#ecc98a")+l("#cfa257",1.4,"M14.5 20.5a4.5 4.5 0 1 1 4.5 4.5 2.7 2.7 0 1 1 1.5-5")+c(19.3,20.6,1.7,"#b9b422")+many([[16,16.7],[23,23]],(x,y)=>c(x,y,.8,RED))+p("#d98a3a","M22 11.5l8 2.5-5 6.5z")+p("#f3c27c","M23 12.8l5.2 1.7-3.4 4.2z")),
    // Steak with chimichurri
    "Argentinian":dish(g("translate(-1 0)",steak("#a5432c"))+p("#ffe0c2","M12.5 16c1.5-3.5 6-4.5 9.5-3l-.5 1.6c-3-1-6.5 0-7.7 2.6z")+c(25.5,24.3,3,"#fff")+c(25.5,24.3,2.3,"#5d9c35")+c(25,23.8,.6,RED)+c(26.3,25,.5,RED)),
    // Cuscuz with coalho cheese
    "Northeastern":dish(p("#f7bb2a","M13 23.5c0-7 2.5-10.5 7-10.5s7 3.5 7 10.5q-7 3-14 0z")+many([[16.5,18],[20,16],[23,19],[18.5,21.5],[22,23]],(x,y)=>c(x,y,.7,"#db9510"))+many([[12.5,23.5,-10],[22.5,24,12]],(x,y,a)=>r(x,y,5.5,3.3,.7,CREAM,a)+r(x+.8,y+1,3.9,1,.4,"#dba050",a))),
    // Kraken
    "Seafood":dish((()=>{
      const K="#8b4fa8",DARK="#6d3a88",dots=a=>many(a,(x,y)=>c(x,y,.5,"#f0c9ef"));
      const half=l(K,2.5,"M17 23c-2 2.5-6 2-6.5-1.2-.3-1.9 2.2-2.5 2.8-.8M18.5 24c-.5 3-3 4.5-5 3.5")+dots([[12.6,23.5],[14.9,23.7]]);
      const face=c(-3.3,1.2,2.2,"#fff")+l(DARK,1.1,"M-5.7-2.3L-1.6-.7");
      return half+g("translate(40 0) scale(-1 1)",half)+g("translate(20 18.7) scale(.74)",p(K,"M0-13C6-12 9-7 8.5-1.5 8.2 2 6.5 4 6.5 8h-13C-6.5 4-8.2 2-8.5-1.5-9-7-6-12 0-13z")+p("#a96fc4","M-1-11.3c-4 .8-6 4-6 7.5 1.5-3.5 3-5.5 6-7.5z")
        +face+g("scale(-1 1)",face)+c(-3,1.5,1.15,"#3a2147")+c(3.6,1.5,1.15,"#3a2147"));
    })(),BLUE),
    // A bit of everything
    "Other":dish(many([[16.5,16.8,"#f26b3f"],[24,17.5,GOLD],[19.7,24,LEAF]],(x,y,f)=>c(x,y,3.5,f))),
    // Table grill
    "Korean":bg+g("translate(-2.5 0)",c(20,21,12,"#eeb57e")+c(20,20,12,"#5a606c")+c(20,20,9.8,"#ff9a4d")+l("#5a606c",1.2,"M13 13.5v13M16.5 11v18M20 10.5v19M23.5 11v18M27 13.5v13")+many([[15.5,16,-15],[23.5,18.5,20],[17,24,8]],(x,y,a)=>g(`rotate(${a} ${x} ${y})`,r(x-4,y-1.9,8,3.8,1.8,"#b5452f")+r(x-3,y-.6,6,1.2,.6,"#ffc9b0"))))+sticks(STEEL),
    // Cup with a spoon
    "Ice Cream":alone(e(20,33.5,8,1.2,"#eeb57e")+l(STEEL,1.7,"M27 17l5-9.5")+c(14.5,16,5.2,"#8a5236")+c(25.5,16,5.2,"#ff9ec4")+c(20,12,5.5,CREAM)+p("#5cc0d6","M9 18.5h22l-3 13.5a1.5 1.5 0 0 1-1.5 1H13.5A1.5 1.5 0 0 1 12 32z")+p("#8bd8e8","M9 18.5h22l-.6 2.7H9.6z")),
    // Curry with naan
    "Indian":dish(p("#f0c78a","M20 11.5c5-2 9 2.5 8.5 7.5s-4 7.5-6.5 6z")+many([[25,14.5],[26.5,18.5]],(x,y)=>c(x,y,.9,"#c98b43"))+c(17.5,21,6.5,"#c67a2e")+c(17.5,21,5.2,"#f08a1d")+l("#ffe3b3",1.2,"M14.8 21a2.8 2.8 0 1 1 2.9 2.7")+e(19.5,18.8,1.4,.8,LEAF,-30)),
    // Dumplings in a steamer
    "Chinese":bg+g("translate(-2.5 0)",c(20,21,12,"#eeb57e")+c(20,20,12,"#c98f4a")+c(20,20,10.2,"#f0d29b")+l("#dcb674",.9,"M13 14v12M16.5 11.5v17M20 10.5v19M23.5 11.5v17M27 14v12")+dumpling(15.5,17.5)+dumpling(24.5,17.5)+dumpling(20,24.5))+sticks(),
    // Green curry
    "Thai":bg+bowl("#2f8fa3","#5cb7c8",l(STEEL,1.6,"M27 18l7-11")+e(20,19.5,13,4.5,"#a9cf6b")+many([[14,18.5],[20,17]],(x,y)=>e(x,y,2.3,1.4,CREAM))+e(26,18.7,2.2,1.2,LEAF,-20)+l(RED,1.8,"M15.5 16.2q2.5-2.5 5.5-1.5")),
    // Taco
    "Mexican":alone(e(20,30.5,14,1.4,"#eeb57e")+p("#e09a2e","M8 28a13.5 13.5 0 0 1 27-1z")+p("#58b348","M7.5 24q-1-3 1.8-4 0-3 3-3.5 1-3 4-2.6 2-2.4 4.7-1.2 2.8-1.2 4.5 1.2 3 .3 3.5 3 2.5 1.5 2 4l-3 6H9z")+many([[12.5,18.5],[19.5,14.7],[26.5,17]],(x,y)=>c(x,y,1.9,RED))+p("#f9c24a","M6 30a13 13.5 0 0 1 26 0 1 1 0 0 1-1 .8H7a1 1 0 0 1-1-.8z")+many([[13,25],[19,22],[24.5,26],[17,27.5]],(x,y)=>c(x,y,.8,"#dd952a"))),
    // Pho
    "Vietnamese":bg+bowl("#fff","#e3d5c6",steam+e(20,19.5,13,4.5,"#e8b05a")+l("#fff6df",1.3,"M10 19.5q3-2.5 6 0t6 0 6 0")+e(14.5,17.8,2.6,1.3,"#b5604a",-10)+e(20.5,17.2,2.3,1.1,LEAF,20)+inBowl)+l("#3f7fb5",1.3,"M10 26q2.5 2 5 0t5 0 5 0 5 0"),
    // Beans in an iron pot
    "Mineira":alone(e(20,32.5,12,1.5,"#eeb57e")+l("#4a4e58",2,"M7 21H4.5M33 21h2.5")+p("#4a4e58","M7 18h26v7a7.5 7.5 0 0 1-7.5 7.5h-11A7.5 7.5 0 0 1 7 25z")+e(20,18,13,4.2,"#6b717e")+e(20,18,11,3.1,"#7a3b22")+many([[14,17.5],[18,19],[25,17.3]],(x,y)=>e(x,y,1.5,.9,"#b5674a",20))+e(21.5,16.9,2,.9,LEAF,-15)+l("#fff",1.4,"M16 11.5c-1.5-2 1.5-3 0-5M23 11.5c-1.5-2 1.5-3 0-5")),
    // Ceviche
    "Peruvian":dish(p("#dff0a8","M12 20.5c0-5 3.5-7.5 8-7.5s8 2.5 8 7.5-3.5 7-8 7-8-2-8-7z")+many([[13.5,16.5,10],[19,14.7,-12],[17.5,20.5,15],[23,19,-5]],(x,y,a)=>r(x,y,4.5,3.7,1.2,"#fff",a))+l("#b03a8c",1.3,"M15 21.5q2.5-3 5 0M20.5 18q2.5-2.5 4.5 0")+c(25,24.3,2.3,"#ff8f2e")+many([[15.5,24.5],[17.5,25.3]],(x,y)=>c(x,y,1.1,GOLD)),BLUE),
    // Slice of cake
    "Dessert":dish(p("#f0568c","M12 18L25 13.5a4 4 0 0 1 3 4.5z")+p("#fff","M12 18h16v2.5H12z")+p("#f3b562","M12 20.5h16V22H12z")+p("#d62f6d","M12 22h16v1.5H12z")+p("#f3b562","M12 23.5h16V26H12z")+c(23.5,13,2.2,RED)),
    // Paella
    "Spanish":alone(l("#4a4e58",2.6,"M4 20h32")+c(20,21,12.8,"#eeb57e")+c(20,20,12.8,"#4a4e58")+c(20,20,10.7,"#f7b92b")+shrimp(16,16)+shrimp(24.5,18,40)+p("#38445c","M16.5 23a3.5 3.5 0 0 1 5 3.5c-2.5 0-4.5-1.2-5-3.5z")+many([[20.5,13.5],[14,21.5],[26,24]],(x,y)=>c(x,y,1,LEAF))+l(RED,1.4,"M19 19.5l3-1M23.5 22.5l2-2")),
    // Greek salad with feta
    "Greek":dish(many([[14,16],[25.5,23.5],[15.5,24]],(x,y)=>c(x,y,2.7,RED)+c(x,y,1.5,"#ff8f7a"))+many([[25,15.5],[20.5,26]],(x,y)=>c(x,y,2.6,"#4fa84a")+c(x,y,1.9,"#d5efb0"))+many([[19.5,13.5],[13,20.3],[27,19.5]],(x,y)=>c(x,y,1.5,"#4b3560"))+r(16.3,16.5,7.5,6.5,.8,"#fff",10)+r(16.3,20.5,7.5,2.5,.6,"#dfe7ee",10)+l(LEAF,1,"M18.5 18.5l1 .8M21.5 18.5l-.8 1"),BLUE),
    // Red wine and cheese
    "French":alone(e(20,33.5,14,1.4,"#eeb57e")+p("#fff","M7.5 6.5h12l.7 7.5c.2 4-2.5 6.7-5.7 7v9.5l4 1.2v1.3h-10v-1.3l4-1.2V21c-3.2-.3-5.9-3-5.7-7z")+p("#a3173f","M7.7 12.5h11.6l.2 1.7c.1 3.3-2.3 5.3-6 5.3s-6.1-2-6-5.3z")+p("#ffd45e","M18.5 27L35 20.5V33H18.5z")+p("#fff0c4","M18.5 27L31 18.5q3.5 0 4 2z")+c(24,30,1.6,"#e0a02a")+c(30.5,26.5,1.9,"#e0a02a")+c(31.5,31,1,"#e0a02a")),
    // Sausages with mustard and potato
    "German":dish(many([[15,-14],[20.5,-14]],(y,a)=>g(`rotate(${a} 19 ${y})`,r(11.5,y-2.3,15,4.6,2.3,"#b5502e")+l("#7d2f1a",1,`M15 ${y-1}l1 2M18.5 ${y-1}l1 2M22 ${y-1}l1 2`)))+l("#ffc629",1.5,"M13.5 17.8q1.5-1.8 3-.5t3-1 3-.7")+many([[17,25.5],[21.5,26]],(x,y)=>c(x,y,2.2,"#f7d978"))+e(26,24,2.2,1.5,"#cfe08a")),
    // Arepa with cheese and shredded meat
    "Colombian":dish(c(20,20.6,7.8,"#c98322")+c(20,20,7.8,"#f7c95c")+l("#c98322",1.3,"M14.5 16l3-2.3M13.2 20.5l3-2.3M23.5 26l3-2.3M20.5 26.8l2-1.5")+p("#fff3c9","M15.5 20.5c0-3.5 3-4.5 5.5-4s4.5 2 3.8 4.8-3 3.2-5 3-4.3-1-4.3-3.8z")+l(MEAT,1.5,"M17.5 20.5l3-2M19 22.3l4-2.5M21.3 18.2l1.7 1")+e(22,22.7,1.3,.7,LEAF,-20)),
    // Salad bowl
    "Vegan":bg+bowl("#c98f4a","#e3b173",many([[12,17,5],[19,13.5,6],[27,16.5,5.5]],(x,y,q)=>c(x,y,q,"#4fa84a"))+many([[15.5,14.5,3.5],[23.5,13.5,3.5]],(x,y,q)=>c(x,y,q,"#8fd16a"))+c(12,16.5,2.6,RED)+c(20.5,16.7,2.6,"#ff9a3c")+c(27.5,16.5,2.4,"#e55b8a")),
    // Pelmeni
    "Russian":dish(many([[15.5,16.5],[23.5,15.8],[14.8,23],[24.8,22.8]],(x,y)=>c(x,y,3.8,"#e3c290")+c(x,y-.4,3.3,"#fff0d2")+l("#d9b47c",1,`M${x-1.7} ${y+.2}a1.8 1.8 0 0 1 3.4 0`))+c(20,20,2.9,"#fff")+l(LEAF,1.1,"M19 20l1.7-1M20.5 21l1-1.3"),BLUE),
    // Fufu with stew
    "African":dish(p("#c9481f","M12 21c0-5 4-8 8-8s8 3 8 8-4 7-8 7-8-2-8-7z")+many([[14.7,23.7],[25,23.5],[20,26]],(x,y)=>c(x,y,1.4,"#7a2f1a"))+c(20,18.5,5,"#eadfc8")+c(19,17.3,3.3,"#fffaf0")+e(25,18,1.8,1,LEAF,-40)+e(15,20.3,1.5,.9,LEAF,40)),
    // Pasteis de nata
    "Portuguese":dish(many([[16,16.5],[24,17],[19.5,24]],(x,y)=>c(x,y,4.4,"#c9742c")+c(x,y,3.3,"#ffd24a")+e(x-.7,y-.6,1.3,.9,"#8f4c1c",20)+c(x+1.3,y+1,.7,"#b9692b"))),
    // Momos around a red sauce
    "Nepalese":dish(many([[20,14],[14,19],[26,19],[16.5,25.3],[23.5,25.3]],(x,y)=>dumpling(x,y,"#fff4e0","#cfa878"))+c(20,20,2.9,"#fff")+c(20,20,2.2,RED),BLUE),
    // Gua bao
    "Taiwanese":hashi(p("#e6d3b4","M11.5 22a8.5 9 0 0 1 17 0q-8.5-3.5-17 0z")+p("#fff8ea","M11.5 20.5a8.5 8.5 0 0 1 17 0q-8.5-3-17 0z")+r(13,19.5,14,3.2,1.5,MEAT)+l("#58b348",1.9,"M12.5 23.5q2-1.5 3.8 0t3.8 0 3.8 0 3.5 0")+p("#fff8ea","M12 24.3q8 2 16 0c.3 2.5-2.5 4-8 4s-8.3-1.5-8-4z"),BLUE),
    // Bowl of ramen, for Japanese places with noodles
    "Japanese noodles":bg+bowl("#c93a2b","#a52a1e",steam+e(20,19.5,13,4.8,"#f0b860")+l("#fff0c0",1.4,"M9.5 19q2.5-2.5 5 0t5 0 5 0M11 21.3q2.5-2 5 0t5 0")+p("#2f4a40","M24.5 9.5l7 1.5-1.5 9-6.5-1z")+g("rotate(-8 14 17)",e(14,17,4,3.4,"#fff")+c(14.2,17,1.9,"#ffa62b"))+c(21.5,17.8,2.7,"#fff")+l("#ff7fa8",1.1,"M20.3 18a1.3 1.3 0 1 1 1.5 1.2"))+l("#ffd9a0",1.3,"M10 27q2.5-2 5 0t5 0 5 0 5 0"),
    // Skewer and beer
    "Izakaya":alone(e(21,33.7,14,1.3,"#eeb57e")+g("translate(10.5 6.8) scale(.8)",l("#f7f0e6",2.8,"M26 17h3.5a2.5 2.5 0 0 1 2.5 2.5v5a2.5 2.5 0 0 1-2.5 2.5H26")+p("#f5a81c","M11 13h16v18.5a1.5 1.5 0 0 1-1.5 1.5h-13a1.5 1.5 0 0 1-1.5-1.5z")+l("#ffd066",1.8,"M15.5 19v9M19 19v9M22.5 19v9")+p("#fff","M9.5 14a3.5 3.5 0 0 1 3-5 4.5 4.5 0 0 1 8-1.5 4 4 0 0 1 6.5 3 2.8 2.8 0 0 1 .5 5z"))+g("rotate(-14 12 20)",l("#c58a4e",1.6,"M12 4V36")+many([[7,1],[13.5,0],[17.7,1]],(q,m)=>m?r(8,q,8,6.2,2.2,"#b5562c")+l("#7a3216",1.2,`M10 ${q+2}l4 2`):r(8.8,q,6.4,3.8,1.2,"#5fae4a")+r(8.8,q,6.4,1.3,.6,"#a8d878"))+r(8.8,24.2,6.4,3.8,1.2,"#5fae4a")+r(8.8,24.2,6.4,1.3,.6,"#a8d878")))
  };
})();

// The drawing a restaurant gets, in the owner's order: with several types, the first one in this list wins.
// It only decides the pin: the filters still find a restaurant by any of its types.
// "*" stands for every type not named here. Between those, the first one in the data wins.
const foodType=(()=>{
  const ORDER=["Fancy","Argentinian","Korean","Barbecue","*","Italian","Brazilian","Other"];
  const rank=t=>ORDER.indexOf(ORDER.includes(t)?t:"*");
  return ({name,categories=[],cuisine=[],dishes=[]})=>{
    if(/izakaya/i.test(name)||categories.includes("Bars")&&cuisine.includes("Japanese"))return "Izakaya";
    const type=cuisine.filter(t=>FOOD[t]).sort((a,b)=>rank(a)-rank(b))[0];
    return type==="Japanese"&&dishes.includes("Noodles")?"Japanese noodles":type;
  };
})();
