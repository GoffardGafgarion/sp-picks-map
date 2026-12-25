// Opens the map in a real browser and uses it. Run tools/build_pages.py first, then: node --test tests/browser.test.cjs
// Needs Playwright with Chromium. The map's tiles are left out and nothing reaches the visit statistics.
const {test,before,after}=require("node:test"),assert=require("node:assert/strict");
const http=require("node:http"),fs=require("node:fs"),path=require("node:path");
const {chromium}=require("playwright");

const ROOT=path.join(__dirname,"..");
const PLACES=JSON.parse(fs.readFileSync(path.join(ROOT,"data/places.json"),"utf8"));
const TYPES={".html":"text/html",".js":"text/javascript",".css":"text/css",".json":"application/json"};
let server,browser,site;

before(async()=>{
  // Like GitHub Pages: /restaurants answers with restaurants.html
  server=http.createServer((q,r)=>{
    const name=decodeURIComponent(new URL(q.url,"http://x").pathname).replace(/\/$/,"/index.html");
    const file=[name,name+".html"].map(f=>path.join(ROOT,f)).find(f=>f.startsWith(ROOT+path.sep)&&fs.statSync(f,{throwIfNoEntry:false})?.isFile());
    r.writeHead(file?200:404,{"content-type":TYPES[path.extname(file||"")]||"application/octet-stream"});
    r.end(file?fs.readFileSync(file):"");
  }).listen(0);
  await new Promise(r=>server.once("listening",r));
  site=`http://localhost:${server.address().port}/`;
  browser=await chromium.launch();
});
after(async()=>{await browser?.close();server?.close()});

async function open(t,address,search){
  const context=await browser.newContext({viewport:{width:390,height:844}}),page=await context.newPage(),errors=[];
  t.after(()=>context.close());
  await page.route(u=>!u.href.startsWith(site)&&u.hostname!=="unpkg.com",r=>
    r.request().url().includes("tiles.openfreemap.org/styles/")?r.fulfill({json:{version:8,sources:{},layers:[],glyphs:"https://tiles.openfreemap.org/fonts/{fontstack}/{range}.pbf"}}):r.abort());
  page.on("pageerror",e=>errors.push(e.message));
  page.on("response",r=>{if(r.url().startsWith(site)&&r.status()>=400)errors.push(`${r.status()} ${r.url()}`)});
  await page.goto(site+address);
  return {page,errors};
}

test("first visit: the questions lead to a map with pins",async t=>{
  const {page,errors}=await open(t,"");
  await page.locator("#ask[open]").waitFor();
  await page.locator("#ask-types button",{hasText:"Museums"}).click();
  for(let i=0;i<6&&await page.locator("#ask[open]").count();i++)await page.locator("#ask-next").click();
  const n=PLACES.filter(p=>p.categories.includes("Museums")).length;
  await page.locator("#count",{hasText:`${n} places`}).waitFor({state:"attached"});
  await page.locator(".maplibregl-marker").first().waitFor({state:"attached"});
  assert.deepEqual(errors,[]);
});

test("a list page shows its places and the filters open",async t=>{
  const {page,errors}=await open(t,"parks");
  await page.locator("#topic").waitFor();
  assert.equal(await page.locator("#topic .name").count(),PLACES.filter(p=>p.categories.includes("Parks")).length);
  await page.locator(".maplibregl-marker").first().waitFor({state:"attached"});
  await page.locator("#open-filters").click();
  await page.locator("#filters[open]").waitFor();
  assert.match(await page.locator("#f-show").textContent(),/^Show \d+ places?$/);
  assert.deepEqual(errors,[]);
});

test("the page of a place opens on that place",async t=>{
  const {page,errors}=await open(t,"places/masp-sao-paulo-art-museum");
  await page.locator(".maplibregl-marker").first().waitFor({state:"attached"});
  assert.match(await page.locator("#topic h1").textContent(),/MASP/);
  assert.deepEqual(errors,[]);
});

test("the quiz starts",async t=>{
  const {page,errors}=await open(t,"quiz");
  await page.locator("#q-main button").first().waitFor();
  assert.match(await page.locator("#q-step").textContent(),/Question 1 of/);
  assert.deepEqual(errors,[]);
});
