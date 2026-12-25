const {chromium} = require('playwright');
const {AxeBuilder} = require('@axe-core/playwright');
const fs = require('node:fs');
const path = require('node:path');
const {ROOT, paths, launchOptions, preview, watchCSP, faintRings} = require('./qa-paths.cjs');
function noindexExpected() {
  const hugoToml = fs.readFileSync(path.join(ROOT, 'hugo.toml'), 'utf8');
  const match = hugoToml.match(/^\s*noindex\s*=\s*(\w+)/m);
  const setting = process.env.HUGO_PARAMS_NOINDEX || (match ? match[1] : 'true');
  return !['false', '0', 'no'].includes(setting.trim().toLowerCase());
}

// 258 Web Co. day/night edition switch. Skipped for other presets; on this brand a missing toggle fails.
async function editionChecks(browser, base, failures) {
  const palette = JSON.parse(fs.readFileSync(path.join(ROOT, 'data/palettes.json'), 'utf8')).newsprint.colors;
  const rgb = hex => `rgb(${[1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16)).join(', ')})`;
  const home = new URL('', base).href;
  const fail = message => failures.push(`edition: ${message}`);
  const probe = await browser.newContext();
  const probePage = await probe.newPage();
  await probePage.goto(home);
  const isBrand = await probePage.locator('link[rel=stylesheet][href*="258webco"]').count() > 0;
  await probe.close();
  if (!isBrand) return;

  const open = async (options, init) => {
    const context = await browser.newContext(options);
    if (init) await context.addInitScript(init);
    const page = await context.newPage();
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    await page.goto(home);
    return {context, page, errors};
  };
  const edition = page => page.evaluate(() => document.documentElement.dataset.edition);

  {
    const {context, page} = await open({colorScheme: 'light'});
    const toggle = page.locator('.edition-toggle');
    const blocking = await page.locator('head > script[src*="edition"]').evaluateAll(n => n.map(e => e.defer || e.async));
    if (blocking.length !== 1 || blocking[0]) fail('edition script missing from head or has defer/async');
    if (await toggle.count() !== 1) fail('.edition-toggle missing on the home page');
    else {
      await toggle.click();
      if (await edition(page) !== 'night') fail('toggle did not set night');
      if (await toggle.getAttribute('aria-pressed') !== 'true') fail('aria-pressed not true after toggle');
      const themeColor = () => page.evaluate(() => [...document.querySelectorAll('meta[name="theme-color"]')]
        .filter(m => matchMedia(m.media || 'all').matches).map(m => m.content));
      if ((await themeColor()).join() !== palette.dark_paper) fail(`theme-color after toggle: ${await themeColor()}`);
      await page.reload();
      if (await edition(page) !== 'night') fail('night did not survive reload');
      if ((await themeColor()).join() !== palette.dark_paper) fail('theme-color lost after reload');
      await page.evaluate(() => document.fonts.ready);
      const axe = await new AxeBuilder({page}).withTags(['wcag2a', 'wcag2aa', 'wcag21aa', 'wcag22aa']).analyze();
      if (axe.violations.length) fail(`axe in night edition: ${axe.violations.map(v => v.id).join(', ')}`);
    }
    await context.close();
  }
  {
    const {context, page} = await open({colorScheme: 'dark'}, () => {
      localStorage.setItem('edition', 'day');
      document.addEventListener('DOMContentLoaded', () => { window.__edition = document.documentElement.dataset.edition; });
    });
    const seen = await page.evaluate(() => window.__edition);
    if (seen !== 'day') fail(`stored day under OS dark gave ${seen} on DOMContentLoaded`);
    const background = await page.evaluate(() => getComputedStyle(document.body).backgroundColor);
    if (background !== rgb(palette.paper)) fail(`day edition under OS dark: body background ${background}`);
    await context.close();
  }
  {
    const {context, page} = await open({javaScriptEnabled: false});
    if (await page.locator('.edition-toggle').isVisible()) fail('toggle visible without JavaScript');
    await context.close();
  }
  {
    const {context, page, errors} = await open({colorScheme: 'light'}, () => {
      const boom = () => { throw new Error('storage blocked'); };
      Object.defineProperty(window, 'localStorage', {value: {getItem: boom, setItem: boom}});
    });
    await page.locator('.edition-toggle').click();
    if (await edition(page) !== 'night') fail('toggle failed when storage throws');
    if (errors.length) fail(`page errors when storage throws: ${errors.join('; ')}`);
    await context.close();
  }
  // Hero sun/moon: a halftone sun by day; at night the mask's shadow moves across it, leaving a
  // glowing crescent. The change animates on toggle only when motion is allowed.
  const orbState = page => page.evaluate(() => {
    const orb = document.querySelector('.edition-art__orb');
    if (!orb) return null;
    const s = getComputedStyle(orb);
    return {duration: s.transitionDuration, mask: s.maskImage || s.webkitMaskImage,
      maskAt: s.maskPosition || s.webkitMaskPosition, background: s.backgroundImage,
      glow: getComputedStyle(orb.parentElement).filter, hidden: orb.closest('[aria-hidden="true"]') !== null};
  });
  const toggleAndCount = page => page.evaluate(() => {
    document.querySelector('.edition-toggle').click();
    const orb = document.querySelector('.edition-art__orb');
    const running = [orb, orb.parentElement].flatMap(el => el.getAnimations());
    return Promise.all(running.map(a => a.finished)).then(() => running.length);
  });
  for (const reducedMotion of ['no-preference', 'reduce']) {
    const {context, page} = await open({colorScheme: 'light', reducedMotion});
    const day = await orbState(page);
    if (!day) fail(`.edition-art__orb missing on the home page (${reducedMotion})`);
    else {
      const moving = day.duration.split(',').some(d => parseFloat(d) !== 0);
      if (reducedMotion === 'reduce' && moving) fail(`orb transitions under reduced motion: ${day.duration}`);
      if (!day.hidden) fail('.edition-art is not aria-hidden');
      if (!day.background.includes('radial-gradient')) fail(`day orb is not halftone: ${day.background}`);
      if (day.glow.includes('drop-shadow')) fail(`day orb glows: ${day.glow}`);
      const animations = await toggleAndCount(page);
      if (reducedMotion === 'no-preference' && !animations) fail('orb did not animate on toggle');
      if (reducedMotion === 'reduce' && animations) fail(`orb animated under reduced motion (${animations})`);
      const night = await orbState(page);
      if (!night.mask.includes('radial-gradient') || night.maskAt === day.maskAt) fail(`night orb has no crescent shadow: ${night.maskAt}`);
      if (!night.glow.includes('drop-shadow')) fail(`night orb has no glow: ${night.glow}`);
    }
    await context.close();
  }
}

(async () => {
  const routes = paths('CHECK_PATHS');
  const expectedNoindex = noindexExpected();
  let site;
  let browser;
  const results = [];
  const failures = [];
  const reportDir = path.join(ROOT, 'reports');
  fs.mkdirSync(reportDir, {recursive:true});
  fs.writeFileSync(path.join(reportDir,'browser-checks.json'), JSON.stringify({status:'running'}));
  try {
    site = await preview('public');
    const base = site.base;
    browser = await chromium.launch(launchOptions());
    const context = await browser.newContext();
    const page = await context.newPage();
    const csp = [];
    watchCSP(page, csp);
    for (const route of routes) {
      for (const mode of ['light', 'dark']) {
        await page.emulateMedia({colorScheme:mode});
        await page.setViewportSize({width:1200,height:900});
        const url = new URL(route.slice(1), base);
        const response = await page.goto(url.href);
        if (!response || response.status() !== 200) throw new Error(`${url}: expected HTTP 200`);
        await page.evaluate(() => document.fonts.ready);
        const axe = await new AxeBuilder({page}).withTags(['wcag2a','wcag2aa','wcag21aa','wcag22aa']).analyze();
        const rings = await faintRings(page);
        if (rings.length) failures.push(`${route} (${mode}) focus rings: ${rings.join(', ')}`);
        const h1 = await page.locator('h1').count();
        const noindex = await page.locator('meta[name="robots"]').evaluateAll(nodes => nodes[0]?.getAttribute('content') ?? null);
        const noindexOK = expectedNoindex ? (noindex === 'noindex') : (noindex !== 'noindex');
        const widths = [];
        for (const width of [320,600,900,1200]) {
          await page.setViewportSize({width,height:900});
          widths.push({width,overflow:await page.evaluate(() => document.documentElement.scrollWidth > innerWidth)});
        }
        const result = {route,mode,h1,noindex,violations:axe.violations.map(v=>({id:v.id,nodes:v.nodes.map(n=>n.target)})),widths};
        results.push(result);
        if (h1 !== 1 || !noindexOK || axe.violations.length || widths.some(w=>w.overflow)) failures.push(`${route} (${mode})`);
        if (csp.length) failures.push(`${route} (${mode}) ${csp.splice(0).join('; ')}`);
      }
    }
    await editionChecks(browser, base, failures);
    fs.writeFileSync(path.join(reportDir,'browser-checks.json'),JSON.stringify(results,null,2));
    console.log(`${routes.length} pages, two color modes, four widths: ${failures.length ? 'FAILED '+failures.join(', ') : 'passed'}. Report: reports/browser-checks.json`);
    process.exitCode = failures.length ? 1 : 0;
  } finally {
    if (browser) await browser.close().catch(() => {});
    if (site) await site.close().catch(() => {});
  }
})().catch(error => {
  fs.mkdirSync(path.join(ROOT,'reports'),{recursive:true});
  fs.writeFileSync(path.join(ROOT,'reports/browser-checks.json'),JSON.stringify({status:'failed',error:error.message},null,2));
  console.error(error.message); process.exitCode=1;
});
