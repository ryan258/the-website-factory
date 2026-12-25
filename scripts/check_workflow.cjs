/* Bounded workflow regression: isolated browser storage, persistence, recovery, and a11y. */
const {chromium}=require('playwright');
const {AxeBuilder}=require('@axe-core/playwright');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const os=require('node:os');
const path=require('node:path');
const {spawnSync}=require('node:child_process');
const {ROOT,launchOptions,preview}=require('./qa-paths.cjs');
const KEY='website-factory-projects-v1';
(async()=>{
 let site;let browser;const results=[];
 try{
 site=await preview('public-workshop');
 browser=await chromium.launch(launchOptions());const context=await browser.newContext();const page=await context.newPage();const url=site.base+'site-kit/';
 const errors=[];page.on('pageerror',e=>errors.push(e.message));await page.goto(url);
 await page.locator('.wf-start-blank summary').click();
 await page.getByLabel('New project name',{exact:true}).fill('Regression fixture');await page.getByRole('button',{name:'Start project',exact:true}).click();
 await page.getByLabel('What does the business do?',{exact:true}).fill('Example service');await page.getByRole('button',{name:'2. Page plan',exact:true}).click();
 await page.getByLabel('Purpose: what does this page help the visitor do?',{exact:true}).fill('Understand the service');await page.getByRole('button',{name:'Shape this page',exact:true}).click();
 await page.getByRole('button',{name:'Show all section fields',exact:true}).click();
 await page.getByLabel('Main page heading',{exact:true}).fill('<img src=x onerror=alert(1)>');await page.getByLabel('Section copy',{exact:true}).fill('Persistent copy');
 await page.getByLabel('Section to add',{exact:true}).selectOption('Services');await page.getByRole('button',{name:'Add section',exact:true}).click();
 await page.getByRole('button',{name:'Move Services section 2 up',exact:true}).click();
 assert.match(await page.locator('.wf-wire').first().innerText(),/Services/);assert.match(await page.evaluate(()=>document.activeElement.textContent),/Section options/);
 await page.getByRole('button',{name:'Undo',exact:true}).click();assert.match(await page.locator('.wf-wire').first().innerText(),/Introduction/);
 await page.reload();await page.getByRole('button',{name:'Open project',exact:true}).click();assert.equal(await page.getByLabel('Main page heading',{exact:true}).inputValue(),'<img src=x onerror=alert(1)>');assert.equal(await page.locator('.wf-wire img').count(),0);assert.equal(await page.locator('.wf-wire').count(),2);await page.getByLabel('Section copy',{exact:true}).first().fill('Changed after resume');assert.equal(await page.getByRole('button',{name:'Undo',exact:true}).isEnabled(),true);await page.getByRole('button',{name:'Undo',exact:true}).click();assert.equal(await page.getByLabel('Section copy',{exact:true}).first().inputValue(),'Persistent copy');results.push('Reload resumes the page editor; copy and section order persist; undo and HTML escaping work.');
 const downloadPromise=page.waitForEvent('download');await page.getByRole('button',{name:'Export backup',exact:true}).click();const download=await downloadPromise;const backup=fs.readFileSync(await download.path());assert.equal(JSON.parse(backup).projects.length,1);
 await page.getByRole('button',{name:'All projects',exact:true}).click();await page.locator('#import-project').setInputFiles({name:'backup.json',mimeType:'application/json',buffer:backup});assert.equal(await page.getByLabel('Project name',{exact:true}).inputValue(),'Regression fixture (imported)');
 await page.getByRole('button',{name:'All projects',exact:true}).click();const before=await page.evaluate(key=>localStorage.getItem(key),KEY);await page.locator('#import-project').setInputFiles({name:'bad.json',mimeType:'application/json',buffer:Buffer.from('{"version":1,"projects":[{}]}')});await page.waitForFunction(()=>document.querySelector('#wf-status').textContent.includes('Import failed'));assert.match(await page.locator('#wf-status').innerText(),/Import failed/);assert.equal(await page.evaluate(key=>localStorage.getItem(key),KEY),before);results.push('Downloaded backup imports as a separate project; malformed imports leave saved data unchanged.');
 // A backup the app writes must import, and work must stop before it cannot.
 await page.locator('.wf-start-blank summary').click();
 await page.getByLabel('New project name',{exact:true}).fill('Capacity fixture');await page.getByRole('button',{name:'Start project',exact:true}).click();
 const filled=await page.evaluate(async()=>{
  const sleep=()=>new Promise(r=>setTimeout(r,0));
  const refusal=()=>{const text=document.querySelector('#wf-status').textContent;return text.includes('undone')?text:'';};
  const click=async selector=>{const el=document.querySelector(selector);if(el){el.click();await sleep();}return !!el;};
  const stage=n=>click(`[data-action="step"][data-step="${n}"]`);
  const paragraph='R\u00e9\u00e9valuation des priorit\u00e9s \u2014 '.repeat(500).slice(0,11990); // multibyte, at the field limit
  let refused='';
  for(let p=0;p<5&&!refused;p++){
   if(p){await stage(1);await click('[data-action="add-page"]');}
   await stage(2);
   for(let i=0;i<29&&!refused;i++){await click('[data-action="add-section"]');refused=refusal();}
   for(const field of document.querySelectorAll('[data-copy="body"]')){
    if(field.value)continue;
    field.value=paragraph;field.dispatchEvent(new Event('input',{bubbles:true}));await sleep();
    refused=refusal();if(refused)break;
   }
  }
  return refused;
 });
 assert.match(filled,/backup limit/,'editing past the backup limit must be refused and undone');
 const near=page.waitForEvent('download');await page.getByRole('button',{name:'Export backup',exact:true}).click();const large=fs.readFileSync(await (await near).path());
 assert.ok(large.length>500000,`capacity fixture should be a large backup, got ${large.length} bytes`);
 assert.ok(large.length<=2000000,`the app must not write a backup it refuses to read: ${large.length} bytes`);
 await page.getByRole('button',{name:'All projects',exact:true}).click();await page.locator('#import-project').setInputFiles({name:'large.json',mimeType:'application/json',buffer:large});
 await page.waitForFunction(()=>!document.querySelector('#wf-status').textContent.includes('Import failed'));
 assert.match(await page.getByLabel('Project name',{exact:true}).inputValue(),/\(imported\)$/);
 results.push(`A ${large.length}-byte backup with multibyte copy round-trips; oversized edits are refused (status: ${filled.slice(0,40)}).`);
 await page.getByRole('button',{name:'All projects',exact:true}).click();
 await page.getByRole('button',{name:'Open project',exact:true}).first().click();await page.getByRole('button',{name:'5. Design handoff',exact:true}).click();assert.equal(await page.getByRole('button',{name:'Mark plan ready for design',exact:true}).isEnabled(),false);
 for(const name of ['1. Brief','2. Page plan','3. Shape pages','4. Review','5. Design handoff']){await page.getByRole('button',{name,exact:true}).click();const axe=await new AxeBuilder({page}).include('#workflow').withTags(['wcag2a','wcag2aa','wcag21aa','wcag22aa']).analyze();assert.deepEqual(axe.violations.map(x=>({id:x.id,nodes:x.nodes.map(n=>n.target)})),[],name);for(const width of [320,900,1440]){await page.setViewportSize({width,height:900});assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false,`${name} overflow at ${width}`);}}
 await page.emulateMedia({colorScheme:'dark'});await page.getByRole('button',{name:'3. Shape pages',exact:true}).click();const darkAxe=await new AxeBuilder({page}).include('#workflow').withTags(['wcag2a','wcag2aa','wcag21aa','wcag22aa']).analyze();assert.deepEqual(darkAxe.violations.map(x=>({id:x.id,nodes:x.nodes.map(n=>n.target)})),[],'Dark mode editor');await page.emulateMedia({colorScheme:'light'});
 results.push('Incomplete handoff is blocked; five workflow stages pass scoped axe checks and 320/900/1440px overflow checks.');
 await page.getByRole('button',{name:'1. Brief',exact:true}).click();for(const label of ['Who is the site for?','What should visitors be able to do?','Agreed scope and constraints','Confirmed facts and their sources'])await page.getByLabel(label,{exact:true}).fill('Explicit fictional test material');
 await page.getByRole('button',{name:'2. Page plan',exact:true}).click();await page.getByLabel('Primary visitor action',{exact:true}).fill('Contact');await page.getByRole('button',{name:'3. Shape pages',exact:true}).click();
 for(let i=0;i<2;i++){await page.locator('.wf-wire input').nth(i).fill('Reviewed fixture heading');await page.getByLabel('Section copy',{exact:true}).nth(i).fill('Reviewed fictional copy');await page.getByRole('button',{name:'Section options',exact:true}).nth(i).click();await page.getByLabel('Accessibility and image notes',{exact:true}).fill('No image or form in this test section.');await page.getByLabel('Copy state',{exact:true}).selectOption('approved');}
 await page.getByRole('button',{name:'4. Review',exact:true}).click();assert.match(await page.locator('.wf-progress').innerText(),/^0 open/);for(const checkbox of await page.locator('[data-check]').all())await checkbox.check();await page.getByRole('button',{name:'5. Design handoff',exact:true}).click();await page.getByRole('button',{name:'Mark plan ready for design',exact:true}).click();assert.match(await page.locator('#wf-stage').innerText(),/Plan marked ready/);
 await page.getByRole('button',{name:'3. Shape pages',exact:true}).click();await page.getByLabel('Section copy',{exact:true}).first().fill('Changed after review');await page.getByRole('button',{name:'4. Review',exact:true}).click();assert.equal(await page.locator('[data-check]:checked').count(),0);await page.getByRole('button',{name:'5. Design handoff',exact:true}).click();assert.equal(await page.getByRole('button',{name:'Mark plan ready for design',exact:true}).isEnabled(),false);assert.equal((await page.locator('#wf-stage').innerText()).includes('Plan marked ready'),false);results.push('Ready-for-design requires complete content and explicit review; subsequent copy edits revoke readiness and review confirmations.');
 const second=await context.newPage();await second.goto(url);await second.getByRole('button',{name:'Open project',exact:true}).first().click();await second.getByRole('button',{name:'1. Brief',exact:true}).click();await second.getByLabel('What does the business do?',{exact:true}).fill('Second tab edit');await page.waitForFunction(()=>document.querySelector('#wf-status').textContent.includes('Another tab'));const protectedValue=await second.evaluate(key=>localStorage.getItem(key),KEY);await page.getByRole('button',{name:'1. Brief',exact:true}).click();await page.getByLabel('What does the business do?',{exact:true}).fill('Stale tab edit');assert.equal(await second.evaluate(key=>localStorage.getItem(key),KEY),protectedValue);results.push('Competing tab edits cannot overwrite the newer saved version.');
 const failure=await browser.newContext();await failure.addInitScript(()=>{Storage.prototype.setItem=()=>{throw new DOMException('Quota exceeded','QuotaExceededError');};});const failed=await failure.newPage();await failed.goto(url);await failed.locator('.wf-start-blank summary').click();await failed.getByLabel('New project name',{exact:true}).fill('Unsaved fixture');await failed.getByRole('button',{name:'Start project',exact:true}).click();assert.match(await failed.locator('#wf-status').innerText(),/Save failed/);assert.equal(await failed.getByRole('button',{name:'Export backup',exact:true}).isEnabled(),true);results.push('Storage failure is visible and backup export remains available.');
 // Undo must never delete a project it cannot bring back.
 const undoContext=await browser.newContext();const undoPage=await undoContext.newPage();await undoPage.goto(url);await undoPage.locator('[data-action=start-starter]').click();
 assert.equal(await undoPage.getByRole('button',{name:'Undo',exact:true}).isEnabled(),false,'creating a project is not an undo step');
 await undoPage.locator('[data-copy=title]').first().fill('One edit');await undoPage.getByRole('button',{name:'Undo',exact:true}).click();
 assert.equal(await undoPage.evaluate(key=>JSON.parse(localStorage.getItem(key)).projects.length,KEY),1);await undoContext.close();
 // Leaving with unsaved work must still warn after opening another project.
 const guarded=()=>failed.evaluate(()=>{const e=new Event('beforeunload',{cancelable:true});window.dispatchEvent(e);return e.defaultPrevented;});
 assert.equal(await guarded(),true);await failed.getByRole('button',{name:'All projects',exact:true}).click();await failed.getByRole('button',{name:'Open project',exact:true}).first().click();
 assert.equal(await guarded(),true,'opening a project must not switch the unsaved-work warning off');results.push('Undo cannot delete a project; the unsaved-work warning survives switching projects.');
 // Typing saves once it pauses, leaving the page keeps the last words, and a full browser store is not the end of saving.
 const deskContext=await browser.newContext();await deskContext.addInitScript(()=>{const set=Storage.prototype.setItem;window.writes=0;window.full=false;Storage.prototype.setItem=function(...a){if(window.full)throw new DOMException('Quota exceeded','QuotaExceededError');window.writes++;return set.apply(this,a);};});
 const desk=await deskContext.newPage();desk.on('pageerror',e=>errors.push(e.message));await desk.goto(url);await desk.locator('[data-action=start-starter]').click();await desk.getByRole('button',{name:'1. Brief',exact:true}).click();
 const stored=()=>desk.evaluate(key=>JSON.parse(localStorage.getItem(key)).projects,KEY),status=text=>desk.waitForFunction(t=>document.querySelector('#wf-status').textContent.includes(t),text);
 const business=desk.getByLabel('What does the business do?',{exact:true});await business.focus();const writes=await desk.evaluate(()=>window.writes);await desk.keyboard.type('Repairs bicycles');
 await desk.waitForFunction(n=>window.writes>n,writes);assert.equal(await desk.evaluate(()=>window.writes)-writes,1,'a run of typing is one save');assert.equal((await stored())[0].business,'Repairs bicycles');
 await desk.keyboard.type(' and scooters');await desk.reload();assert.equal((await stored())[0].business,'Repairs bicycles and scooters','words typed just before leaving are kept');
 await desk.getByRole('button',{name:'Open project',exact:true}).click();await desk.evaluate(()=>{window.full=true;});await business.focus();await desk.keyboard.type('A');await status('storage may be full');
 await desk.evaluate(()=>{window.full=false;});await desk.keyboard.type('B');await status('Saved in this browser');assert.match((await stored())[0].business,/AB/,'saving resumes once there is room');
 results.push('A run of typing is one save, the last words survive a reload, and saving resumes after a full store.');
 // A redraw keeps the keyboard where it was, or moves it somewhere sensible when that control is gone.
 const active=()=>desk.evaluate(()=>document.activeElement.dataset.action||document.activeElement.id||document.activeElement.tagName);
 await desk.getByRole('button',{name:'3. Shape pages',exact:true}).click();await desk.locator('[data-action=toggle-sections]').focus();await desk.keyboard.press('Enter');assert.equal(await active(),'toggle-sections');
 await desk.locator('[data-action=undo]').focus();while(await desk.locator('[data-action=undo]').isEnabled())await desk.keyboard.press('Enter');assert.equal(await active(),'wf-stage','a control that can no longer be used hands focus to the stage');
 await desk.locator('[data-action=home]').focus();await desk.keyboard.press('Enter');assert.equal(await active(),'wf-projects-title');
 // Projects can be duplicated, and deleted only after a yes and with a backup in hand.
 const original=(await stored())[0];await desk.locator('[data-action=duplicate]').focus();await desk.keyboard.press('Enter');assert.equal(await active(),'duplicate');
 let [first,copy]=await stored();assert.deepEqual(first,original);assert.equal(copy.name,`${original.name} (copy)`);const ids=p=>[p.id,...p.pages.flatMap(g=>[g.id,...g.sections.map(x=>x.id)])];
 assert.equal(new Set([...ids(first),...ids(copy)]).size,ids(first).length*2,'a copy shares no ids');assert.deepEqual(copy.pages.map(g=>g.sections.map(x=>x.content)),first.pages.map(g=>g.sections.map(x=>x.content)));
 const homeAxe=await new AxeBuilder({page:desk}).include('#workflow').withTags(['wcag2a','wcag2aa','wcag21aa','wcag22aa']).analyze();assert.deepEqual(homeAxe.violations.map(x=>({id:x.id,nodes:x.nodes.map(n=>n.target)})),[],'Project list');
 const remove=desk.getByRole('button',{name:`Delete ${copy.name}`,exact:true});desk.once('dialog',d=>d.dismiss());await remove.click();assert.equal((await stored()).length,2,'a no keeps the project');
 desk.once('dialog',d=>d.accept());const parting=desk.waitForEvent('download');await remove.focus();await desk.keyboard.press('Enter');const kept=fs.readFileSync(await (await parting).path());await status('Deleted');
 assert.deepEqual((await stored()).map(p=>p.id),[first.id]);assert.equal(await active(),'wf-projects-title');assert.equal(JSON.parse(kept).projects[0].id,copy.id);
 await desk.locator('#import-project').setInputFiles({name:'kept.json',mimeType:'application/json',buffer:kept});await desk.waitForFunction(key=>JSON.parse(localStorage.getItem(key)).projects.length===2,KEY);
 // A dollar sign in a project name is text, not a pattern for the page to fill in.
 const priced="Under $$500 or $' more";await desk.evaluate(([key,name])=>{const db=JSON.parse(localStorage.getItem(key));db.projects[0].name=name;localStorage.setItem(key,JSON.stringify(db));},[KEY,priced]);await desk.reload();
 assert.equal(await desk.locator('.wf-box h3').first().textContent(),priced);assert.equal(await desk.getByRole('button',{name:`Delete ${priced}`,exact:true}).count(),1);await deskContext.close();
 results.push('Redraws keep keyboard focus; a project can be duplicated, and deleted only after a yes with its backup downloaded.');
 // Every offered starter must survive load -> export -> compile. The planner writes display
 // titles and prose; a starter that cannot become a preset again is a starter that cannot become
 // a site. Runs in its own storage so the capacity fixture above cannot crowd it out.
 const starterContext=await browser.newContext();const starterPage=await starterContext.newPage();
 const starterErrors=[];starterPage.on('pageerror',e=>starterErrors.push(e.message));
 await starterPage.goto(url);
 const starterSlugs=await starterPage.locator('#starter-preset option').evaluateAll(els=>els.map(e=>e.value));
 assert.ok(starterSlugs.length>=8,`expected at least 8 offered starters, got ${starterSlugs.length}`);
 const scratch=fs.mkdtempSync(path.join(os.tmpdir(),'starter-roundtrip-'));
 for(const slug of starterSlugs){
  await starterPage.locator('#starter-preset').selectOption(slug);
  await starterPage.locator('[data-action=start-starter]').click();
  const project=await starterPage.evaluate(key=>JSON.parse(localStorage.getItem(key)).projects.at(-1),KEY);
  const planFile=path.join(scratch,`${slug}.json`);
  fs.writeFileSync(planFile,JSON.stringify({version:1,projects:[project]}));
  const compiled=spawnSync('python3',[path.join(ROOT,'scripts/from_plan.py'),planFile],{encoding:'utf8'});
  assert.equal(compiled.status,0,`${slug} starter does not compile back into a preset:\n${compiled.stderr}`);
  const preset=JSON.parse(compiled.stdout);
  for(const page of project.pages){
   assert.ok(page.slug,`${slug}: exported page ${page.name} carries no page key`);
   assert.ok(preset.pages[page.slug],`${slug}: page key ${page.slug} was renamed to something else (got ${Object.keys(preset.pages).join(', ')})`);
  }
  const compiledActions=new Set(Object.values(preset.sections).map(s=>s&&s.action&&s.action.url).filter(Boolean));
  for(const target of new Set(project.pages.flatMap(p=>p.sections.map(s=>s.target)).filter(Boolean))){
   assert.ok(compiledActions.has(target),`${slug}: planned destination ${target} is missing from the compiled preset (got ${[...compiledActions].join(', ')})`);
  }
  const plannedGroups=project.pages.flatMap(p=>p.sections.flatMap(s=>(s.content?.items||s.items||[]).map(i=>i.group))).filter(Boolean);
  if(plannedGroups.length){
   const compiledGroups=Object.values(preset.sections).flatMap(s=>((s&&s.items)||[]).map(i=>i.group)).filter(Boolean);
   assert.deepEqual([...plannedGroups].sort(),[...compiledGroups].sort(),`${slug}: fit/alternative classifications changed in compilation`);
  }
  await starterPage.getByRole('button',{name:'All projects',exact:true}).click();
 }
 fs.rmSync(scratch,{recursive:true,force:true});
 assert.deepEqual(starterErrors,[]);
 await starterContext.close();
 results.push(`All ${starterSlugs.length} offered starters compile back into a valid preset with their page keys, planned destinations, and item classifications intact.`);
 assert.deepEqual(errors,[]);fs.mkdirSync(path.join(ROOT,'reports'),{recursive:true});fs.writeFileSync(path.join(ROOT,'reports/workflow-checks.json'),JSON.stringify({status:'passed',results},null,2));console.log(`Workflow checks passed: ${results.length} behavior groups; isolated fixtures only.`);
 }finally{if(browser)await browser.close().catch(()=>{});if(site)await site.close().catch(()=>{})}
})().catch(e=>{console.error(e);process.exitCode=1;});
