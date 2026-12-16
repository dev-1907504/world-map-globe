const { chromium } = require('playwright');
(async () => {
  const browser = await chromium.launch({ headless: false, args: ['--use-gl=angle','--use-angle=gl','--ignore-gpu-blocklist','--enable-webgl','--no-sandbox'] });
  const ctx = await browser.newContext({ viewport: { width: 844, height: 390 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true, locale: 'zh-CN' });
  const page = await ctx.newPage();
  page.on('console', m => { if (m.type()==='error'||m.type()==='warning') console.log('CONSOLE',m.type(),m.text().slice(0,200)); });
  page.on('pageerror', e => console.log('PAGEERROR', e.message.slice(0,300)));
  await page.goto('file:///root/workspace/globe-preview/dist/index.html', { waitUntil: 'load', timeout: 240000 });
  await page.waitForFunction(() => window.__globeReady === true, { timeout: 240000 });
  const D=Math.PI/180;
  await page.evaluate(() => { window.__globe.setAutoRotate(false); window.__globe.reset(); });
  await page.waitForTimeout(500);

  // 1) Drag from mid-latitude all the way to the North Pole (previously stuck at ~64N).
  await page.evaluate((D) => window.__globe.setView({ yaw:-105*D, pitch:45*D, zoom:2 }), D);
  await page.waitForTimeout(400);
  let before = await page.evaluate(() => window.__globe.state());
  await page.mouse.move(422, 80);
  await page.mouse.down();
  for (let i=1;i<=12;i++) { await page.mouse.move(422, 80+i*24); await page.waitForTimeout(25); }
  await page.mouse.up();
  await page.waitForTimeout(500);
  let afterDrag = await page.evaluate(() => window.__globe.state());
  console.log('drag: pitch', before.pitch, '->', afterDrag.pitch, 'lat', (afterDrag.pitch/D).toFixed(1));

  // 2) Wheel zoom at the pole.
  await page.mouse.move(422, 195);
  await page.mouse.wheel(0, -700);
  await page.waitForTimeout(600);
  let afterZoom = await page.evaluate(() => window.__globe.state());
  console.log('pole zoom', before.zoom, '->', afterDrag.zoom, '->', afterZoom.zoom, 'lat', (afterZoom.pitch/D).toFixed(1));
  await page.waitForTimeout(300);
  await page.screenshot({ path: 'v08-pole-north.png' });

  // 3) Two-finger touch pinch at the north pole.
  const client = await ctx.newCDPSession(page);
  const touch = (type, pts) => client.send('Input.dispatchTouchEvent', { type, touchPoints: pts.map((p,i)=>({x:p[0],y:p[1],id:i+1,radiusX:4,radiusY:4,force:1})) });
  const z0 = (await page.evaluate(() => window.__globe.state())).zoom;
  await touch('touchStart', [[380,195],[464,195]]);
  await page.waitForTimeout(80);
  await touch('touchMove', [[340,195],[504,195]]);
  await page.waitForTimeout(80);
  await touch('touchMove', [[300,195],[544,195]]);
  await page.waitForTimeout(80);
  await touch('touchEnd', []);
  await page.waitForTimeout(500);
  const z1 = (await page.evaluate(() => window.__globe.state())).zoom;
  console.log('pole pinch zoom', z0, '->', z1);

  // 4) South Pole view.
  await page.evaluate((D) => window.__globe.setView({ yaw:-105*D, pitch:-1.56, zoom:2.5 }), D);
  await page.waitForTimeout(700);
  const south = await page.evaluate(() => window.__globe.state());
  console.log('south', south);
  await page.screenshot({ path: 'v08-pole-south.png' });
  console.log('err', await page.evaluate(() => document.getElementById('globe').getContext('webgl').getError()));
  await browser.close();
})();
