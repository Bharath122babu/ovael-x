import { chromium } from '../node_modules/playwright/index.mjs';
const browser=await chromium.launch({headless:true});
try {
 const page=await browser.newPage({viewport:{width:1280,height:800}}); const errors=[]; page.on('pageerror', e=>errors.push(e.message));
 await page.goto('http://127.0.0.1:5173/',{waitUntil:'domcontentloaded'});
 await page.locator('#auth-username').fill('synthetic-teacher'); await page.locator('#auth-password').fill('synthetic-teacher-password');
 await page.getByRole('button',{name:'Sign in to workspace'}).click();
 await page.waitForTimeout(1000);
 if(await page.getByLabel('Course Title').count()) {
  await page.getByLabel('Course Title').fill('DBMS teacher verification'); await page.getByLabel('Academic Subject').fill('Databases');
  await page.getByRole('button',{name:'Create Class Course'}).click();
 }
 await page.getByRole('combobox',{name:'Select active course'}).waitFor({timeout:20000});
 const course=await page.getByRole('combobox',{name:'Select active course'}).inputValue();
 for(const name of ['Overview','Students','Materials','Curriculum','Insights']) {
  await page.getByRole('button',{name:new RegExp(name)}).click();
  if(await page.getByRole('combobox',{name:'Select active course'}).inputValue()!==course) throw Error('Class context changed');
 }
 await page.screenshot({path:'backend/runtime/frontend-teacher.png',fullPage:true});
 console.log(JSON.stringify({teacherSignedIn:true,classCreatedOrPresent:true,classContextPreservedAcrossTabs:true,pageErrors:errors}));
 if(errors.length) throw Error('Teacher page runtime errors');
} finally {await browser.close()}
