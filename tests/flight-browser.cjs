/* Run against the packaged site with BROWSER=webkit or BROWSER=chromium. */
const assert=require('node:assert/strict');
const browserType=require('playwright')[process.env.BROWSER||'webkit'];
const base=process.env.FLIGHT_URL||'http://127.0.0.1:4173/';
(async()=>{
  const browser=await browserType.launch({headless:true});
  try {
    const page=await browser.newPage({viewport:{width:390,height:844},deviceScaleFactor:3,isMobile:true,hasTouch:true});
    const errors=[],groups=[];
    page.on('pageerror',err=>errors.push(err.message));
    page.on('request',req=>{
      if (/flight\/(portrait|wide)\/\d/.test(req.url())) groups.push(req.url());
    });
    const quality=page.getByRole('combobox',{name:'Animation quality'});
    const frame=async n=>{
      await page.evaluate(n=>window.scrollTo({top:(document.querySelector('.round').offsetHeight-
        document.querySelector('.stage').offsetHeight)*n/299,behavior:'instant'}),n);
      await page.waitForFunction(n=>Math.abs(parseFloat(document.querySelector('.timeline').style.transform.slice(7))*299-n)<.15,n,{timeout:10000});
    };
    await page.goto(base);
    await quality.waitFor();
    assert.equal(groups.length,0);
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),390);
    await quality.selectOption('hd');
    await frame(15);
    assert.ok(groups.length>0 && groups.every(u=>u.includes('/portrait/')));
    await frame(0);
    await quality.selectOption('lite');
    await frame(20);
    assert.match(groups.at(-1),/\/\d\d\.webp$/);
    await quality.selectOption('off');
    await page.locator('.round:not(.scrub)').waitFor();
    assert.equal(await page.locator('.watch').isVisible(),false);
    await page.emulateMedia({reducedMotion:'reduce'});
    await quality.selectOption('auto');
    assert.equal(await page.locator('.round.scrub').count(),0);
    await page.emulateMedia({reducedMotion:'no-preference'});
    await page.locator('.round.scrub').waitFor();
    await page.setViewportSize({width:1280,height:720});
    await quality.selectOption('hd');
    await frame(10);
    assert.match(groups.at(-1),/\/wide\//);
    await frame(0);
    await quality.selectOption('auto');
    await page.route('**/flight/wide/*',route=>{
      if (/\.bin$|-hd\.webp$/.test(route.request().url())) return route.abort();
      return route.continue();
    });
    await frame(10);
    assert.match(groups.at(-1),/\/\d\d\.webp$/);
    if (!process.env.OPENING_ONLY) {
      for(const n of [112,175,225,299,225,175,112,20]) await frame(n);
      await page.getByRole('button',{name:'Skip'}).click();
      await page.waitForFunction(()=>document.activeElement.id==='your-game');
    }
    assert.deepEqual(errors,[]);
    console.log('Passed responsive playback, quality selection, fallback and reduced motion.');
  } finally {await browser.close()}
})().catch(err=>{console.error(err);process.exitCode=1});
