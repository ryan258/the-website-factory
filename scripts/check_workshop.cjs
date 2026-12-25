/* Focused checks for visible module variants, native controls, and no-JS previews. */
const {chromium}=require('playwright');
const {AxeBuilder}=require('@axe-core/playwright');
const fs=require('node:fs');
const path=require('node:path');
const {ROOT,launchOptions,preview,watchCSP,faintRings}=require('./qa-paths.cjs');
const expectedVariants=Object.values(JSON.parse(fs.readFileSync(path.join(ROOT,'data/modules.json'),'utf8'))).reduce((n,m)=>n+m.variants.length,0);
(async()=>{
 let site;let browser;
 const results=[];const failures=[];
 const out=path.join(ROOT,'reports');fs.mkdirSync(out,{recursive:true});
 try {
  site=await preview('public-workshop');const base=site.base;
  browser=await chromium.launch(launchOptions());
  const context=await browser.newContext();const page=await context.newPage();
  const errors=[];page.on('pageerror',e=>errors.push(e.message));watchCSP(page,errors);
  // The ring check has to notice a ring that cannot be seen: clear, hairless, or the page's own color. One plain ring is the control.
  const probe=await context.newPage();await probe.setContent('<body style="background:#fff"><button style="outline:2px solid transparent">clear</button><button style="outline:0 solid #000">no width</button><button style="outline:2px solid rgba(0,0,0,.1)">faint</button><button style="outline:2px solid #000">plain</button>');
  const unseen=await faintRings(probe);await probe.close();if(unseen.length!==3||unseen.some(x=>x.includes('plain')))failures.push(`the focus ring check missed an unseen ring: ${JSON.stringify(unseen)}`);
  for(const mode of ['light','dark']){
   await page.emulateMedia({colorScheme:mode});await page.setViewportSize({width:1200,height:900});
   await page.goto(base+'site-kit/catalog/');await page.evaluate(()=>document.fonts.ready);
   await page.locator('.kit-module').evaluateAll(nodes=>nodes.forEach(n=>n.open=true));
   const axe=await new AxeBuilder({page}).withTags(['wcag2a','wcag2aa','wcag21aa','wcag22aa']).analyze();
   const rings=await faintRings(page);if(rings.length)failures.push(`focus rings ${mode}: ${rings.join(', ')}`);
   const widths=[];
   for(const width of [320,390,600,900,1200]){
    await page.setViewportSize({width,height:900});
    widths.push({width,overflow:await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth)});
   }
   const variants=await page.locator('.kit-variant').count();
    results.push({mode,variants,violations:axe.violations.map(v=>({id:v.id,nodes:v.nodes.map(n=>n.target)})),widths});
    if(axe.violations.length||variants!==expectedVariants||widths.some(w=>w.overflow))failures.push('expanded '+mode);
  }
  await page.goto(base+'site-kit/style-guide/');
  const sgAxe=await new AxeBuilder({page}).withTags(['wcag2a','wcag2aa','wcag21aa','wcag22aa']).analyze();
  if(sgAxe.violations.length)failures.push('style guide a11y: '+sgAxe.violations.map(v=>v.id).join(','));
  for(const width of [320,390,600,900,1200]){
    await page.setViewportSize({width,height:900});
    if(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth))failures.push(`style guide overflow at ${width}px`);
  }
  await page.setViewportSize({width:1440,height:1000});await page.emulateMedia({colorScheme:'light'});
  await page.goto(base+'site-kit/catalog/');await page.screenshot({path:path.join(out,'workshop-desktop.png'),fullPage:true});
  const summary=page.locator('#catalog-faq > summary');await summary.focus();await page.keyboard.press('Enter');
  if(!await page.locator('#catalog-faq').evaluate(e=>e.open))failures.push('keyboard catalog');
  const question=page.locator('#example-faq-accordion summary').first();await question.focus();await page.keyboard.press('Enter');
  if(!await question.evaluate(e=>e.parentElement.open))failures.push('keyboard FAQ');
  await page.setViewportSize({width:390,height:844});await page.goto(base+'site-kit/catalog/');await page.screenshot({path:path.join(out,'workshop-mobile.png'),fullPage:true});
  for(const slug of ['agency','contractor','construction','consultant','local-service','clinic','restaurant','nonprofit']){
   await page.setViewportSize({width:1440,height:1000});await page.goto(base+'site-kit/'+slug+'/');
   await page.screenshot({path:path.join(out,slug+'-desktop.png'),fullPage:true});
   // Hero button labels and targets come from the preset, not from this script.
   const hero=JSON.parse(fs.readFileSync(path.join(ROOT,'data/presets/'+slug+'.json'),'utf8'));
   const lead=hero.sections[hero.pages.home.sections[0].content];
   const hero_buttons=page.locator('.fm--lead');
   await hero_buttons.getByRole('link',{name:lead.action.label,exact:false}).click();
   const actionTarget=lead.action.url.startsWith('/estimate/')?'#preview-brief':'#preview-contact';
   if(!page.url().endsWith(actionTarget))failures.push(slug+' '+actionTarget+' preview');
   await hero_buttons.getByRole('link',{name:lead.secondary.label,exact:false}).click();
   const target=lead.secondary.url.replaceAll('/','');
   if(!page.url().includes('/site-kit/'+slug+'/#'+target+'-') && !page.url().endsWith('/site-kit/'+slug+'/#'+target))failures.push(slug+' '+target+' preview');
   // A preview that asks for a font must actually load it. Comparing the computed family only
   // proves the variable is set; document.fonts proves the face arrived, so the preview and the
   // generated client site show the same typography instead of a silent fallback.
   const pairing=hero.font_pairing&&JSON.parse(fs.readFileSync(path.join(ROOT,'data/fonts.json'),'utf8'))[hero.font_pairing];
   if(pairing){
    const wanted=[pairing.body,pairing.heading||pairing.body].map(f=>f.family);
    // document.fonts.check() is no use here: an undeclared family falls back to a system font and
    // still reports true. Enumerating the face set shows which @font-face actually arrived.
    const loaded=await page.evaluate(async families=>{
     await document.fonts.ready;
     const arrived=new Set();
     document.fonts.forEach(face=>{if(face.status==='loaded')arrived.add(face.family.replace(/^['"]|['"]$/g,'').toLowerCase());});
     return families.filter(family=>arrived.has(family.toLowerCase()));
    },wanted);
    for(const family of wanted)if(!loaded.includes(family))failures.push(slug+' preview font '+family+' not loaded');
   }
  }
  const nojs=await browser.newContext({javaScriptEnabled:false,viewport:{width:390,height:844}});
  const p=await nojs.newPage();await p.goto(base+'site-kit/catalog/');
  await p.locator('#catalog-services > summary').click();
  if(!await p.locator('#example-services-cards h2').isVisible())failures.push('no-JS catalog');
  await p.goto(base+'contact/');
  if(!await p.locator('button[type=submit]').isDisabled())failures.push('disabled contact');
  await p.goto(base+'contact/received/');
  if(!await p.getByText('Message delivery is disabled', {exact:false}).isVisible())failures.push('honest receipt');
  if(errors.length)failures.push(...errors);
  fs.writeFileSync(path.join(out,'workshop-checks.json'),JSON.stringify({results,failures,keyboard:'native catalog and FAQ',noJavaScript:'catalog and contact',styleGuide:'zero a11y violations'},null,2));
  console.log(`${expectedVariants} expanded variants, living style guide, two themes, five widths, keyboard, no-JS and preview contact paths: ${failures.length?'FAILED '+failures.join(', '):'passed'}`);
  process.exitCode=failures.length?1:0;
 }finally{if(browser)await browser.close().catch(()=>{});if(site)await site.close().catch(()=>{})}
})().catch(e=>{console.error(e);process.exitCode=1});
