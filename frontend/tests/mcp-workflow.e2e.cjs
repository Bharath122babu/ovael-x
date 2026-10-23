/* Real browser -> FastAPI -> official HTTP MCP SDK -> synthetic tool provider.
   Start backend/tests/mcp_browser_fixture.py and this directory's Vite config. */
const assert = require("node:assert/strict");
const fs = require("node:fs/promises");
const path = require("node:path");
const { chromium } = require("playwright");
async function main() {
  const output = path.resolve(__dirname,"../../docs/reviews/2026-10-23-harness/browser-mcp");
  await fs.mkdir(output,{recursive:true});
  const browser=await chromium.launch({headless:true});
  const context=await browser.newContext({viewport:{width:1440,height:1050}});
  const page=await context.newPage();
  page.setDefaultTimeout(20000);
  const errors=[];page.on("pageerror",e=>errors.push(e.message));
  const steps=[];
  // The disposable fixture may serve successive browser test runs.
  const before=await (await context.request.get("http://127.0.0.1:58815/fixture-stats")).json();
  const baseline=before.calls.length;
  async function getStats() {
    const data=await (await context.request.get("http://127.0.0.1:58815/fixture-stats")).json();
    return {...data,calls:data.calls.slice(baseline)};
  }
  try {
    await page.goto("http://127.0.0.1:58815");
    await page.getByRole("button",{name:"Create account",exact:true}).click();
    await page.getByLabel("Learner ID or Username",{exact:true}).fill(`mcp_qa_${Date.now()}`);
    await page.getByLabel("Password",{exact:true}).fill("Synthetic-browser-test-only-2026!");
    await page.getByRole("button",{name:"Create learner account"}).click();
    await page.locator("#confirm-recovery-saved").check();
    await page.getByRole("button",{name:"I have saved my key — Continue to Workspace"}).click();
    await page.getByRole("button",{name:"I saved it",exact:true}).click();
    await page.getByRole("button",{name:"Connections",exact:true}).first().click();
    await page.getByRole("button",{name:"Find the right tool",exact:true}).waitFor();
    assert.equal(await page.getByLabel("Tool",{exact:true}).isVisible(),false);
    assert.equal((await getStats()).active_connections,0);
    steps.push("Configured metadata opens no MCP connection; manual controls are hidden by default");
    await page.getByLabel("Your education request",{exact:true}).fill("Create a photosynthesis course with five MCQs");
    await page.getByRole("button",{name:"Find the right tool",exact:true}).click();
    await page.getByRole("heading",{name:"Review before sending",exact:true}).waitFor();
    await page.getByText(/Tool: create_course/).waitFor();
    assert.deepEqual((await getStats()).calls,[]);
    await page.screenshot({path:path.join(output,"approval.png"),fullPage:true});
    await page.getByRole("button",{name:"Approve and run once",exact:true}).click();
    await page.getByRole("heading",{name:"Photosynthesis course draft",exact:true}).waitFor();
    assert.equal(await page.evaluate(()=>window.mcpInjected),undefined);
    assert.equal(await page.getByRole("button",{name:"Approve and run once",exact:true}).count(),0);
    let stats=await getStats();
    assert.deepEqual(stats.calls,["create_course"]);assert.equal(stats.active_connections,0);
    steps.push("Prompt automatically selects course service/tool; explicit approval sends once; script markup remains inert");
    await page.getByRole("button",{name:"Save as material",exact:true}).click();
    await page.getByRole("button",{name:"Added to Materials",exact:true}).waitFor();
    steps.push("Returned draft explicitly imported as study material");
    await page.getByLabel("Your education request",{exact:true}).fill("Create a photosynthesis video");
    await page.getByRole("button",{name:"Find the right tool",exact:true}).click();
    await page.getByRole("heading",{name:"Review before sending",exact:true}).waitFor();
    await page.getByText(/Tool: create_video/).waitFor();
    await page.getByRole("button",{name:"Approve and run once",exact:true}).click();
    for(let i=0;i<30;i++) {
      stats=await getStats();
      if(stats.calls.includes("create_video")) break;
      await new Promise(resolve=>setTimeout(resolve,100));
    }
    assert(stats.calls.includes("create_video"));
    await page.getByRole("button",{name:"Stop call",exact:true}).click();
    await page.getByRole("button",{name:"Check last action status",exact:true}).click();
    await page.getByText(/Action status: unknown/).waitFor();
    for(let i=0;i<30;i++) {
      stats=await getStats();
      if(stats.active_connections===0) break;
      await new Promise(resolve=>setTimeout(resolve,100));
    }
    assert.equal(stats.active_connections,0);
    assert.deepEqual(stats.calls,["create_course","create_video"]);
    steps.push("Stopping a call closes locally, records unknown outcome and never repeats the remote job");
    await page.getByLabel("Your education request",{exact:true}).fill("Make a video from my document");
    await page.getByRole("button",{name:"Find the right tool",exact:true}).click();
    await page.getByText(/Which source document should the video use/).waitFor();
    assert.equal(await page.getByRole("button",{name:"Approve and run once",exact:true}).count(),0);
    assert.deepEqual((await getStats()).calls,["create_course","create_video"]);
    steps.push("Missing source details produce a clarification without a tool call");
    await page.getByText("Advanced: inspect or run a specific tool",{exact:true}).click();
    await page.getByLabel("Server HTTP endpoint",{exact:true}).fill("http://127.0.0.1:58814/fixture-mcp/");
    await page.getByRole("button",{name:"Discover tools",exact:true}).click();
    await page.getByLabel("Tool",{exact:true}).waitFor();
    assert.equal(await page.getByLabel("Tool",{exact:true}).inputValue(),"");
    await page.getByLabel("Tool",{exact:true}).selectOption("create_course");
    await page.getByLabel("Exact JSON arguments",{exact:true}).fill('{"topic":"Photosynthesis","questions":5}');
    await page.getByRole("button",{name:"Prepare action",exact:true}).click();
    await page.getByRole("heading",{name:"Review before sending",exact:true}).waitFor();
    await page.getByRole("button",{name:"Discard action",exact:true}).click();
    assert.deepEqual((await getStats()).calls,["create_course","create_video"]);
    await page.getByText("Advanced: inspect or run a specific tool",{exact:true}).click();
    steps.push("Advanced manual inspection remains optional, starts with no selected tool and can discard without execution");
    await page.getByRole("button",{name:"Clear credentials",exact:true}).click();
    await page.setViewportSize({width:390,height:844});
    await page.waitForFunction(()=>document.querySelector(".app-body").getBoundingClientRect().width>=window.innerWidth-2);
    assert(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth+1),"Connections must fit a narrow viewport");
    await page.screenshot({path:path.join(output,"mobile.png"),fullPage:true});
    assert.equal(await page.getByLabel("Bearer token (optional, kept only on this screen)").inputValue(),"");
    assert.deepEqual(errors,[]);
    await fs.writeFile(path.join(output,"results.json"),JSON.stringify({passed:true,steps,pageErrors:errors,provider:"synthetic loopback only"},null,2));
    console.log(JSON.stringify({passed:true,steps:steps.length,output}));
  } catch(error) {
    const alerts=await page.getByRole("alert").allTextContents();
    await fs.writeFile(path.join(output,"failure.txt"),String(error)+"\n"+alerts.join("\n"));
    if(!await page.locator("#confirm-recovery-saved").isVisible().catch(()=>false))
      await page.screenshot({path:path.join(output,"failure.png"),fullPage:true});
    throw error;
  } finally {await context.close();await browser.close();}
}
main().catch(error=>{console.error(error.message);process.exitCode=1;});
