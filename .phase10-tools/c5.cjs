// Local production bundle, mocked API. No credentials or provider calls.
const {chromium} = require("playwright-core");
const path = require("node:path");
const assert = require("node:assert/strict");
const root = path.resolve(__dirname, "../frontend/build");
(async () => {
  const browser = await chromium.launch({channel:"chrome",headless:true});
  try {
    for (const lang of ["en","ta","hi"]) {
      const labels = require("../frontend/src/i18n/translations/"+lang+".json");
      const page = await browser.newPage({viewport:{width:lang === "en" ? 1280 : 390,height:900}});
      const errors = [], calls = [];
      page.on("pageerror",err=>errors.push(err.message));
      page.setDefaultTimeout(12000);
      await page.addInitScript(locale=>{
        localStorage.setItem("nyayaai_language",locale);
        localStorage.setItem("token","fixture."+btoa(JSON.stringify({exp:Date.now()/1000+600}))+".fixture");
      },lang);
      await page.route("**/*", async route=>{
        const url = new URL(route.request().url());
        const pathname = url.pathname;
        const headers = {"access-control-allow-origin":"*","access-control-allow-headers":"Authorization, Content-Type"};
        if (route.request().method()==="OPTIONS") return route.fulfill({status:204,headers});
        if (pathname.endsWith("/user/me")) return route.fulfill({headers,json:{data:{role:"CIVILIAN",fullName:"Test Citizen"}}});
        if (pathname.endsWith("/lawyers/search")) {
          const more = url.searchParams.get("continuation");
          calls.push([more || "", url.searchParams.get("locale")]);
          return route.fulfill({headers,json:{results:[],retrievedCases:more?50:25,checkedCases:more?49:25,
            searchDepth:more?2:1,moreAvailable:!more,hasMore:!more,continuation:more?null:"cursor",
            exhausted:!!more,budgetReached:!more,uniqueVerifiedAdvocates:0,distinctAdvocateNames:more?1:0,
            appearanceCount:more?1:0,appearances:more?[{name:"Synthetic Counsel",cnr:"TEST000000000001"}]:[]}});
        }
        if (pathname.startsWith("/api/")) return route.fulfill({headers,json:{data:[]}});
        if (url.hostname!=="localhost") return route.abort();
        const asset = path.resolve(root,"."+(pathname==="/find-lawyer"?"/index.html":pathname));
        if(!asset.startsWith(root+path.sep)) return route.abort();
        return route.fulfill({path:asset});
      });
      await page.goto("http://localhost:3040/find-lawyer");
      await page.locator("form input").first().fill("partition");
      await page.locator("form input").first().press("Enter");
      await page.getByText(labels.discovery.emptyList,{exact:true}).waitFor();
      await page.getByText(labels.discovery.load,{exact:true}).click();
      await page.getByText("Synthetic Counsel",{exact:true}).waitFor();
      await page.getByText(labels.discovery.recordOnly,{exact:true}).waitFor();
      assert.deepEqual(calls,[["",lang],["cursor",lang]]);
      assert.deepEqual(errors,[]);
      assert.equal(await page.getByText(labels.discovery.load,{exact:true}).count(),0);
      assert.equal(await page.locator("dl").count(),0);
      assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>window.innerWidth),false);
      console.log(lang,"passed",await page.locator("article h3").innerText(), "overflow",
        await page.evaluate(()=>document.documentElement.scrollWidth>window.innerWidth));
      await page.close();
    }
  } finally {await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});

