const {chromium}=require("playwright-core");
const path=require("path");
const root=path.resolve(__dirname,"../frontend/build");
(async()=>{
 const browser=await chromium.launch({channel:"chrome",headless:true});
 try {
 for(const lang of ["en","ta","hi"]){
 const page=await browser.newPage({viewport:{width:lang==="en"?1280:390,height:880}});
 page.setDefaultTimeout(30000);
 page.on("pageerror",e=>console.log("ERROR",e.message.slice(0,100)));
 page.on("console",e=>{if(e.type()==="error")console.log("console error",e.text().slice(0,75))});
 await page.addInitScript(l=>localStorage.setItem("nyayaai_language",l),lang);
 await page.route("**/*",async route=>{
 const u=new URL(route.request().url());
 if(!["localhost","127.0.0.1"].includes(u.hostname))return route.abort();
 if(u.pathname.startsWith("/api/")){
 if(route.request().method()==="OPTIONS")return route.fulfill({status:204,headers:{"access-control-allow-origin":"*","access-control-allow-headers":"Authorization,Content-Type"}});
 u.hostname="127.0.0.1";u.port="8021";
 try{const response=await route.fetch({url:u.href,timeout:110000});
 if(!response.ok())console.log("network",u.pathname,response.status());
 return route.fulfill({response,headers:{...response.headers(),"access-control-allow-origin":"*"}})}catch{return route.abort().catch(()=>{})}
 }
 const file=path.resolve(root,"."+(u.pathname.includes(".")?u.pathname:"/index.html"));
 return file.startsWith(root+path.sep)?route.fulfill({path:file}):route.abort();
 });
 const go=p=>page.goto("http://localhost:3018"+p);
 await go("/login");
 await page.locator("input[type=email]").fill("lawyer@example.com");
 await page.locator("input[type=password]").fill(process.env.LAW_TEST_PASSWORD);
 await page.locator("button[type=submit]").click();
 await page.waitForURL("**/dashboard");
 console.log(lang,"authenticated");
 const labels=require("../frontend/src/i18n/translations/"+lang+".json");
 for(const [name,endpoint,action] of [["advanced-research","advanced-research","runAnalysis"],["argument-research","argument-research","prepareReport"],["citation-finder","citation-finder","extractCitations"],["case-intelligence","case-similarity","findSimilarCases"],["case-brief-generation","case-brief/999","brief"],["../citizen/ask-question","assistant","assistant"]]){
 await go("/lawyer/"+name);
 const brief=action==="brief";
 if(brief){
 await page.locator('button[aria-pressed="false"]').click();
 await page.locator('input[inputmode="numeric"]').fill("999");
 }else{
 await page.locator("textarea").first().fill(action==="assistant"?"hello":"written consent was required");
 if(action==="findSimilarCases")await page.locator("textarea").nth(1).fill("written consent");
 }
 const wait=page.waitForResponse(r=>r.url().split("?")[0].endsWith("/"+endpoint)&&r.request().method()!=="OPTIONS",{timeout:115000});
 if(action==="assistant")await page.locator("textarea").first().press("Enter");
 else if(brief)await page.locator('input[inputmode="numeric"]').press("Enter");
 else await page.getByText(labels.lawyer.tools[action],{exact:true}).first().click();
 const response=await wait;
 await page.waitForTimeout(450);
 console.log(lang,endpoint,response.status(),await page.evaluate(()=>({overflow:document.documentElement.scrollWidth>innerWidth,raw:/lawyer\.tools\.|lawWorkspace\./.test(document.body.innerText),brief:document.body.innerText.includes("Synthetic order")})));
 }
 await page.close();
 }
 }finally{await browser.close()}
})().catch(e=>{console.log(e.message.slice(0,350));process.exitCode=1});
