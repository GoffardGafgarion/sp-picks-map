// Pin artwork. Each category has a colour and an illustration drawn on a 40x40 canvas, which the pin crops to a circle.
// To change a pin, edit its drawing here: the map, the questions and the filters all use the same one.
const PINS=(()=>{
  const INK="#2b2d33";
  const ART={
    // Shared by all restaurants until they get their own drawings.
    "Restaurants":{color:"#e4572e",art:`<path fill="#ffe3c2" d="M0 0h40v40H0z"/><g stroke="${INK}"><circle cx="20" cy="20" r="9.5" fill="#fff"/><circle cx="20" cy="20" r="5" fill="#ff8a5c"/><path fill="none" d="M4.5 12v4a2.5 2.5 0 0 0 5 0v-4M7 12v17"/><path fill="#fff" d="M33 29V11.500c3 1.5 4 6 3 10.500h-3"/></g>`},
    "Parks":{color:"#2e8b57",art:`<path fill="#cdeefa" d="M0 0h40v40H0z"/><path fill="#8fd16a" d="M0 31q20-6 40 0v9H0z"/><g stroke="${INK}"><path fill="#a8693a" d="M17.5 21h5l1 12h-7z"/><path fill="#3fae5a" d="M13 25a6 6 0 0 1-3.5-10.500A6.5 6.5 0 0 1 16 7a6.5 6.5 0 0 1 10 .8 6.5 6.5 0 0 1 4.5 7.700A5.5 5.5 0 0 1 27 25z"/></g><path fill="none" stroke="#8be08f" d="M14 14.500a4.5 4.5 0 0 1 4-4"/>`},
    "Hikes":{color:"#6b8e23",art:`<path fill="#cdeefa" d="M0 0h40v40H0z"/><circle cx="31" cy="11" r="4" fill="#ffd34d"/><g stroke="${INK}"><path fill="#7aa66a" d="M17 34l11-17 13 17z"/><path fill="#8b7bb0" d="M-1 34L15 8l15 26z"/><path fill="#fff" d="M10.3 15.700L15 8l4.5 7.8-2.5 2-2.2-2.3-2.3 2.500z"/></g><path fill="#8fd16a" stroke="${INK}" d="M-2 33h44v9H-2z"/>`},
    "Museums":{color:"#6c3483",art:`<path fill="#eadcf5" d="M0 0h40v40H0z"/><g stroke="${INK}" fill="#fff"><path fill="#f6c453" d="M20 7l13 8.500H7z"/><path d="M10 15.500h4V28h-4zM18 15.500h4V28h-4zM26 15.500h4V28h-4z"/><path fill="#f6c453" d="M7 28h26v4H7z"/></g>`},
    "Shopping":{color:"#1f77b4",art:`<path fill="#d6ebfb" d="M0 0h40v40H0z"/><g stroke="${INK}"><path fill="none" d="M15 16v-3a5 5 0 0 1 10 0v3"/><path fill="#ffcf3f" d="M10.5 15h19L31 32H9z"/></g><path fill="none" stroke="${INK}" d="M15.5 21a4.5 4.5 0 0 0 9 0"/>`},
    "Landmarks":{color:"#b8860b",art:`<path fill="#ffeab0" d="M0 0h40v40H0z"/><g stroke="${INK}"><path fill="#c9ced6" d="M5 22h8v14H5zM27 19h8v17h-8z"/><path fill="none" d="M20 10V4"/><path fill="#e4572e" d="M20 4l6 2-6 2z"/><path fill="#fff" d="M17 10h6v5h3v6h3v15H11V21h3v-6h3z"/><path fill="none" d="M18 20v10M22 20v10"/></g>`},
    "Football Stadiums":{color:"#16a085",art:`<path fill="#cdeefa" d="M0 0h40v40H0z"/><path fill="#7ccf6b" d="M0 27h40v13H0z"/><g stroke="${INK}"><circle cx="20" cy="20" r="12" fill="#fff"/><path fill="none" d="M20 15V8.500M24.8 18.500l6-2M23 24l3.7 5.200M17 24l-3.7 5.200M15.2 18.500l-6-2"/><path fill="${INK}" d="M20 15l4.8 3.500L23 24h-6l-1.8-5.500z"/></g>`},
    "Day Trips":{color:"#8e5a2b",art:`<path fill="#ffe3c2" d="M0 0h40v40H0z"/><path fill="#8fd16a" d="M0 22q10-9 20-3t20-3v24H0z"/><path fill="#6d727a" d="M0 30h40v10H0z"/><g stroke="${INK}"><path fill="#3fb6c9" d="M6 20h28v8a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2z"/><path fill="#fff" d="M6 20v-5a4 4 0 0 1 4-4h19q3 0 4 4l1 5z"/><path fill="none" d="M15 11v9M24 11v9"/><circle cx="13" cy="30" r="3.3" fill="#fff"/><circle cx="27" cy="30" r="3.3" fill="#fff"/></g>`},
    "Nightclubs":{color:"#2c3e50",art:`<path fill="#4b3a86" d="M0 0h40v40H0z"/><path fill="#ff6fb5" opacity=".55" d="M20 20L-4 40h16zM20 20l24 20H28z"/><g stroke="${INK}"><path stroke="#fff" fill="none" d="M20 0v9"/><circle cx="20" cy="19" r="10.5" fill="#dfe6f5"/><path fill="none" stroke-width="1.2" d="M9.5 19h21M11.5 13.500h17M11.5 24.500h17M20 8.500v21M20 8.500q-10 10.5 0 21M20 8.500q10 10.5 0 21"/></g><path fill="#fff" d="M32 7l1 2.5 2.5 1-2.5 1-1 2.5-1-2.5-2.5-1 2.5-1z"/>`},
    "Seasonals":{color:"#ec7fa9",art:`<path fill="#d9f2e4" d="M0 0h40v40H0z"/><g stroke="${INK}" fill="#ff9ec4">${[0,72,144,216,288].map(a=>`<path transform="rotate(${a} 20 20.5)" d="M20 20.500c-7-4-6.5-12-2.5-13.500l2.5 2 2.5-2c4 1.5 4.5 9.5-2.5 13.500z"/>`).join("")}<circle cx="20" cy="20.5" r="3.2" fill="#ffd34d"/></g>`}
  };
  const OTHER="#555";
  const id=c=>"art-"+c.replace(/\W+/g,"-").toLowerCase();

  // Each drawing is put in the page once, and every pin points to it.
  document.body.insertAdjacentHTML("afterbegin",`<svg width="0" height="0" style="position:absolute" aria-hidden="true"><clipPath id="art-clip"><circle cx="20" cy="20" r="20"/></clipPath>${Object.entries(ART).map(([c,{art}])=>`<symbol id="${id(c)}" viewBox="0 0 40 40"><g clip-path="url(#art-clip)" stroke-width="1.7" stroke-linejoin="round" stroke-linecap="round">${art}</g></symbol>`).join("")}</svg>`);

  const color=c=>ART[c]?.color||OTHER;
  // Solid colour when visited, white with a dashed edge when not.
  const pin=(c,went,w=44)=>`<svg class="full" width="${w}" height="${w*54/44}" viewBox="0 0 44 54" aria-hidden="true"><path d="M22 52.500C18 45 2 37 2 22a20 20 0 0 1 40 0c0 15-16 23-20 30.500z" ${went?`fill="${color(c)}" stroke="#fff" stroke-width="2"`:`fill="#fff" stroke="${color(c)}" stroke-width="2.5" stroke-dasharray="5 3.5"`}/>${ART[c]?`<use href="#${id(c)}" x="6" y="6" width="32" height="32"/>`:`<circle cx="22" cy="22" r="8" fill="${went?"#fff":OTHER}"/>`}</svg>`;
  const dot=(c,went)=>`<svg class="dot" width="14" height="14" viewBox="0 0 14 14" aria-hidden="true"><circle cx="7" cy="7" r="5" ${went?`fill="${color(c)}" stroke="#fff"`:`fill="#fff" stroke="${color(c)}"`} stroke-width="2"/></svg>`;
  return {categories:Object.keys(ART),pin,dot};
})();
