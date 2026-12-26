const { chromium } = require("playwright-core");
const assert = require("node:assert/strict");

(async () => {
  const browser = await chromium.launch({channel:"chrome",headless:true});
  try {
    const live = process.env.CHECK_LIVE === "1";
    for (const role of live ? ["lawyer"] : ["lawyer","civilian","judge"]) {
      const context = await browser.newContext({baseURL:process.env.WEB_URL});
      const page = await context.newPage();
      page.setDefaultTimeout(115000);
      const errors = [];
      page.on("pageerror", e => errors.push(e.name));
      await page.route("**/*",async r=>{
        const url = new URL(r.request().url());
        if (!["localhost","127.0.0.1"].includes(url.hostname)) return r.abort();
        if (url.pathname.startsWith("/api/")) {
          // Keep Chrome's original multipart stream, including file bytes.
          if (url.pathname.endsWith("/documents/upload"))
            return r.continue({url:process.env.API_URL+url.pathname+url.search});
          const response = await r.fetch({url:process.env.API_URL+url.pathname+url.search,timeout:110000});
          return r.fulfill({response,headers:{...response.headers(),"access-control-allow-origin":process.env.WEB_URL}});
        }
        return r.continue();
      });
      await page.goto("/login");
      await page.locator("input[type=email]").fill(role+"@example.com");
      await page.locator("input[type=password]").fill(process.env.TEST_PASSWORD);
      await page.locator("button[type=submit]").click();
      await page.waitForURL("**/dashboard",{timeout:25000});
      if (role === "civilian") {
        for (const locale of ["ta","hi","en"]) {
          await page.evaluate(lang=>localStorage.setItem("nyayaai_language",lang),locale);
          await page.reload();
          const nav = page.locator("div[role=navigation]");
          await nav.waitFor({timeout:20000});
          await page.waitForFunction(lang=>document.documentElement.lang===lang,locale);
          const links = await nav.locator("a").evaluateAll(nodes=>nodes.map(n=>n.getAttribute("href")));
          assert.equal(new Set(links).size,6);
          for (const target of links) {
            await nav.locator('a[href="'+target+'"]').click({timeout:12000});
            await page.waitForURL(url=>url.pathname===target,{timeout:10000});
            await page.goto("/dashboard");
          }
          console.log("Citizen navigation",locale,"six routes passed");
        }
      }
      const lawyer = role === "lawyer";
      const path = lawyer ? "/lawyer/advanced-research" : role === "civilian" ? "/citizen/legal-repository" : "/repository";
      const link = href => page.locator('a[href="'+href+'"]').filter({visible:true}).last();
      await link(path).click({timeout:15000});
      if (live) {
        await page.locator("textarea").first().fill("Consumer rights against defective products");
        const [result] = await Promise.all([page.waitForResponse(r=>r.url().endsWith("/lawyer/advanced-research")),
          page.getByRole("button",{name:"Run analysis"}).click()]);
        assert.equal(result.status(),200);
        const response = (await result.json()).data;
        const rows = response.relevant_judgments.filter(x=>x.origin==="live");
        console.log("live judgments",rows.length,"warnings",response.warnings);
        assert.ok(rows.length);
        const item = rows.sort((a,b)=>Number(a.docsize||1e9)-Number(b.docsize||1e9))[0];
        const base = "/documents/ik-"+item.id;
        const [reader,exam] = await Promise.all([
          page.waitForResponse(r=>r.url().endsWith(base+"/reader")),
          page.waitForResponse(r=>r.url().endsWith("/intelligence/private")),
          link(base+"/read?examine=1").click({timeout:12000})]);
        assert.equal(reader.status(),200);
        console.log("live characters",(await reader.json()).text.length,"exam status",exam.status());
        assert.equal(exam.status(),200);
        const data=await exam.json();
        assert.equal(data.mode,"hybrid");
        console.log("entities",data.entities.length,"roles",Object.values(data.sources).filter(s=>s.predicted_role).length);
        const input=page.getByRole("textbox",{name:"Ask about this document"});
        for (const q of ["What was the final decision?","Why was that?"]) {
          await input.fill(q);
          const [answer]=await Promise.all([page.waitForResponse(r=>r.url().endsWith("/intelligence/private")),input.press("Enter")]);
          assert.equal(answer.status(),200);
          console.log("passages",Object.keys((await answer.json()).matches).length);
        }
        assert.deepEqual(errors,[]);
        await context.close();
        continue;
      }
      const query = "petition for relief";
      if (lawyer) {
        await page.locator("textarea").first().fill(query);
        await page.getByRole("button",{name:"Run analysis"}).click();
      } else {
        const field = page.getByRole("searchbox").last();
        await field.fill(query);
        await field.locator("xpath=ancestor::form").locator("select").first().selectOption("local");
        await field.press("Enter");
      }
      const reader = "/documents/1/read";
      await link(reader).waitFor({timeout:45000});
      if (lawyer) {
        assert.doesNotMatch(await page.locator("body").innerText(),/lawyer\.tools\./);
        const [opened] = await Promise.all([page.waitForResponse(r=>r.url().endsWith("/documents/1/reader")),
          page.getByRole("link",{name:"View judgment",exact:true}).click()]);
        assert.equal(opened.status(),200);
        await page.getByRole("button",{name:"Examine document",exact:true}).waitFor();
        await page.goBack();
        await page.locator("textarea").first().fill(query);
        await page.getByRole("button",{name:"Run analysis"}).click();
        await link(reader).waitFor({timeout:45000});
      }
      console.log(role, "search returned the local reader link");
      const next = () => page.waitForResponse(r=>r.url().endsWith("/intelligence") && r.request().method()==="POST");
      const action = lawyer ? page.getByRole("link",{name:"Examine document",exact:true}) : link(reader);
      const [source, direct] = await Promise.all([page.waitForResponse(r=>r.url().endsWith("/documents/1/reader")),
        lawyer ? next() : null, action.click()]);
      assert.equal(source.status(),200);
      assert.ok((await source.json()).text.length > 6000);
      const r = lawyer ? direct : (await Promise.all([next(),
        page.getByRole("button",{name:"Examine document",exact:true}).click({timeout:18000})]))[0];
      assert.equal(r.status(),200);
      const data = await r.json();
      assert.equal(data.mode,"hybrid");
      assert.equal(data.role,role.toUpperCase());
      assert.ok(data.entities.some(e=>["model","both"].includes(e.method)));
      assert.ok(data.explanation?.length);
      for (const title of ["In simpler words","Facts","Party submissions","Reasoning","Decision","References in original text"]) {
        const heading = page.locator("summary").filter({hasText:new RegExp("^"+title+"( |$)")}).first();
        await heading.waitFor({timeout:7000});
        if (!await heading.evaluate(el=>el.parentElement.open)) await heading.click();
      }
      await page.locator("small:visible").filter({hasText:"Model prediction"}).first().waitFor({timeout:7000});
      const original = page.locator("summary:visible").filter({hasText:/^Original passage/}).first();
      await original.click({timeout:7000});
      await page.locator("blockquote:visible").first().waitFor({timeout:7000});
      const input = page.getByRole("textbox",{name:"Ask about this document"});
      async function ask(q) {
        await input.fill(q);
        const response = next();
        await input.press("Enter");
        const answer = await (await response).json();
        return Object.values(answer.matches);
      }
      const matches = await ask("What was the final decision?");
      assert.ok(matches.some(m=>/petition is allowed/i.test(m.text)));
      await page.locator('[aria-live="polite"]').filter({hasText:/petition is allowed/i}).first().waitFor();
      const why = await ask("Why was that?");
      assert.ok(why.length);
      assert.equal((await ask("Was Exhibit Z999999 admitted?")).length,0);
      assert.deepEqual(errors,[]);
      console.log(role,"reader, hybrid entities, explanation, decision, follow-up and absent exhibit passed");
      {
        await page.goto("/dashboard");
        await link("/examine-pdf").click({timeout:15000});
        await page.locator('form input[type=file]').setInputFiles(process.env.TEST_SCAN);
        await page.locator('form button[type=button]').filter({hasText:/\w/}).first().click();
        const [upload] = await Promise.all([page.waitForResponse(r=>r.url().includes("/upload") && r.request().method()==="POST",{timeout:30000}),page.locator('form button[type=submit]').click()]);
        assert.equal(upload.status(),201);
        const [check] = await Promise.all([page.waitForResponse(r=>r.url().endsWith("/intelligence/private") && r.request().method()==="POST",{timeout:35000}),
          page.getByRole("button",{name:"Examine document",exact:true}).click({timeout:30000})]);
        const privateResult = await check.json();
        assert.equal(privateResult.method,"ocr");
        assert.equal(privateResult.mode,"hybrid");
        assert.ok(privateResult.sections.decision.length);
        assert.deepEqual(errors,[]);
        console.log(role,"Private scanned upload and examination passed");
      }
      await context.close();
    }
  } finally {await browser.close();}
})().catch(e=>{console.error(e.stack.slice(0,550));process.exitCode=1;});
