const { chromium }=require("playwright-core");
(async()=>{
 const browser=await chromium.launch({channel:"chrome",headless:true});
 try {
 for(const [role,path,selector,endpoint] of [
  ["civilian","/citizen/legal-research","form input","/research/search"],
  ["lawyer","/lawyer/advanced-research","textarea","/lawyer/advanced-research"],
  ["judge","/judge/precedent-analysis","main input","/judge/precedent-analysis"]
 ]){
 if(process.env.TEST_ROLES && !process.env.TEST_ROLES.split(",").includes(role))continue;
 const context=await browser.newContext({baseURL:"http://localhost:3000"});
 const page=await context.newPage();
 page.setDefaultTimeout(90000);
 page.on("pageerror",err=>console.log("PAGE",err.message.slice(0,100)));
 await page.route("**/api/**",async route=>{
   const url=new URL(route.request().url());
   if(url.hostname!=="localhost" && url.hostname!=="127.0.0.1")return route.abort();
   url.hostname="127.0.0.1";url.port="8011";
   try {const response=await route.fetch({url:url.href,timeout:100000});await route.fulfill({response});}catch(e){console.log("request failed",url.pathname);await route.abort().catch(()=>{});}
 });
 await page.goto("/login");
 await page.locator("input[type=email]").fill(role+"@example.com");
 await page.locator("input[type=password]").fill(process.env.TEST_PASSWORD);
 await page.locator("button[type=submit]").click();
 await page.waitForURL("**/dashboard",{timeout:15000});
 console.log(role,"signed in");
 await page.goto(path);
 const variants=["constitution","அரசியலமைப்பு","संविधान","arasiyalamaippu","samvidhan"];
 const cases=[role==="civilian"?"Section 19 domestic violence":"Kesavananda Bharati",...variants.map(v=>"Kesavananda Bharati "+v)];
 if(role==="civilian")cases.push("Anuradha Bhasin vs Union of India");
 for(const query of cases){
 const field=page.locator(selector).first();
 await field.fill(query,{timeout:16000});
 const response=page.waitForResponse(r=>r.url().includes(endpoint)&&r.request().method()!=="OPTIONS");
 if(role==="civilian")await field.press("Enter");
 else await page.locator("main button.btn-primary").first().click({timeout:15000});
 const result=await response;
 const payload=await result.json();
 const data=payload.data||payload;
 const rows=data.results||data.relevant_judgments||data.precedents||[];
 console.log(role, query, result.status(),rows.length, data.warnings||[],rows.slice(0,2).map(x=>x.doc_id||x.id));
 if(result.status()!==200||(!rows.length&&!query.startsWith("Anuradha"))) throw Error("Research failed "+JSON.stringify(payload).slice(0,170));
 }
 if(role==="civilian"){
  await page.goto("/citizen/legal-repository");
  await page.locator("input[type=search]").first().fill("பிரிவு 19");
  const res=page.waitForResponse(r=>r.url().includes("/research/search"));
  await page.locator("input[type=search]").first().press("Enter");
  const results=await (await res).json();
  console.log("repository",results.results.length,results.provider_query);
  const link=page.locator("article a[href*='/documents/']").first();
  await link.click({timeout:60000});
  await page.waitForURL("**/read");
  await page.waitForFunction(()=>document.querySelector("main")?.innerText.length>350,null,{timeout:15000});
  console.log("reader",page.url());
 }
 await context.close();
 }
 }finally{ await browser.close(); }
})().catch(e=>{console.error(e.message.slice(0,360));process.exitCode=1;});
