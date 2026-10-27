/* Browser -> API -> material parsing/index -> context -> controlled model. */
const assert=require('node:assert/strict');
const fs=require('node:fs/promises');
const path=require('node:path');
const {chromium}=require('playwright');
async function main(){
 const output=path.resolve(__dirname,'../../docs/reviews/2026-10-23-learning-logic/browser');
 await fs.mkdir(output,{recursive:true});
 const browser=await chromium.launch({headless:true});
 const context=await browser.newContext({viewport:{width:1440,height:1050}});
 const page=await context.newPage();page.setDefaultTimeout(20000);
 const errors=[];page.on('pageerror',e=>errors.push(e.message));const steps=[];
 try{
  await page.goto('http://127.0.0.1:58817');
  await page.getByRole('button',{name:'Create account',exact:true}).click();
  await page.getByLabel('Learner ID or Username',{exact:true}).fill('learning_qa_'+Date.now());
  await page.getByLabel('Password',{exact:true}).fill('Synthetic-browser-test-2026!');
  await page.getByRole('button',{name:'Create learner account'}).click();
  await page.locator('#confirm-recovery-saved').check();
  await page.getByRole('button',{name:'I have saved my key — Continue to Workspace'}).click();
  await page.getByRole('button',{name:'I saved it',exact:true}).click();
  await page.getByLabel('Upload learning materials',{exact:true}).setInputFiles({name:'photosynthesis.md',mimeType:'text/markdown',buffer:Buffer.from('# Photosynthesis\n\nPhotosynthesis uses light energy. First observe a leaf. Then compare observations. SOURCEWILLOWMARKER')});
  await page.getByText(/photosynthesis.md: ready to use/).waitFor();
  await page.getByLabel('Start a learning conversation',{exact:true}).fill('Explain photosynthesis from my uploaded notes');
  await page.getByRole('button',{name:'Send message',exact:true}).click();
  await page.getByText('First step: observe the supplied material. Second step: compare observations.',{exact:false}).first().waitFor();
  let stats=await (await context.request.get('http://127.0.0.1:58817/fixture-stats')).json();
  assert(stats.payloads.some(p=>p.selected_sources?.length&&p.trusted_source_excerpt.includes('SOURCEWILLOWMARKER')));
  steps.push('Upload Markdown, resolve its course, attach its version, and teach from its indexed text');
  await page.getByLabel('Message OVAEL-X',{exact:true}).fill('Explain the second step');
  await page.getByRole('button',{name:'Send message',exact:true}).click();
  await page.getByText('The second step compares the observations using your selected source.',{exact:false}).first().waitFor();
  stats=await(await context.request.get('http://127.0.0.1:58817/fixture-stats')).json();
  assert(stats.payloads.at(-1).conversation_history_untrusted.some(e=>e.text.includes('Second step')));
  steps.push('Follow-up reaches the model with the previous explanation and selected source');
  await page.reload();
  await page.getByText('The second step compares the observations using your selected source.',{exact:false}).first().waitFor();
  await page.getByText('First step: observe the supplied material. Second step: compare observations.',{exact:false}).first().waitFor();
  steps.push('Reload restores opted-in server conversation exchanges');
  await page.getByRole('button',{name:'Practice',exact:true}).click();
  await page.getByText('Which source term did we study?',{exact:true}).first().waitFor();
  assert.equal(await page.getByRole('tab',{name:'Answer',exact:true}).getAttribute('aria-selected'),'true');
  await page.getByLabel('Message OVAEL-X',{exact:true}).fill('photosynthesis');
  const assessed=page.waitForResponse(response=>response.url().includes('/turns')&&response.request().method()==='POST');
  await page.getByRole('button',{name:'Send message',exact:true}).click();
  const graded=await(await assessed).json();assert.equal(graded.evidence.score,1);
  steps.push('Free-text assessment selects Answer automatically and records a verified score');
  await page.getByRole('button',{name:'Materials',exact:true}).first().click();
  await page.getByText('photosynthesis.md',{exact:true}).first().waitFor();
  const docs=await(await context.request.get('http://127.0.0.1:58817/v1/documents')).json();assert.equal(docs.length,1);
  // Use the material card's own inspection action, then correct its extracted text.
  const inspect=page.getByRole('button',{name:/Inspect|Preview|Read material/i}).first();
  if(await inspect.count()){
    await inspect.click();
    await page.getByRole('button',{name:'Correct page text',exact:true}).click();
    await page.getByLabel('Correct extracted page text').fill('Photosynthesis CORRECTEDBROWSERFAWN uses light energy.');
    await page.getByRole('button',{name:'Save correction',exact:true}).click();
    await page.getByRole('button',{name:'Correct page text',exact:true}).waitFor();
    const updated=await(await context.request.get(`http://127.0.0.1:58817/v1/documents/${docs[0].document_id}`)).json();assert.equal(updated.version,2);
    steps.push('Material inspection correction creates a new indexed source version');
  }else throw new Error('Material inspection action missing');
  await page.screenshot({path:path.join(output,'corrected-material.png'),fullPage:true});
  assert.deepEqual(errors,[]);
  await fs.writeFile(path.join(output,'results.json'),JSON.stringify({passed:true,steps,pageErrors:errors,model:'controlled fixture; no external model calls'},null,2));
  process.stdout.write(JSON.stringify({passed:true,steps},null,2));
 }catch(e){await page.screenshot({path:path.join(output,'failure.png'),fullPage:true});throw e;}
 finally{await browser.close();}
}
main().catch(e=>{console.error(e);process.exitCode=1;});
