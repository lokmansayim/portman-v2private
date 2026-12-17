// Dış Renkler sekmesinin izi (BK-139, D-242): sekme açılır, renk seçilir, malzemelerin rengi okunur.
//   THREE_DIR=<three@0.160.0 klasörü> node dis_renk.js <rehber.html> <cikti.json> <renk sırası>
// Çıktı: {sekme, renk_sayisi, parca, rozet, once, secili, metalsiz, standart, dikkat, hatalar}; her renk kaydı {malzeme anahtarı: {boya: [renkler], oteki: [renkler]}}.
const { chromium } = require('playwright');
const fs = require('fs');
(async () => {
  const [html, out, sira] = process.argv.slice(2), T = process.env.THREE_DIR;
  const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'], env: { ...process.env, TMPDIR: '/tmp' } });
  const p = await b.newPage({ viewport: { width: 1200, height: 800 } });
  await p.route('https://cdn.jsdelivr.net/npm/three@0.160.0/**', r => r.fulfill({ path: T + '/' + r.request().url().replace('https://cdn.jsdelivr.net/npm/three@0.160.0/', ''), contentType: 'application/javascript' }));
  await p.route('https://fonts.googleapis.com/**', r => r.fulfill({ body: '', contentType: 'text/css' }));
  const hatalar = [];
  p.on('pageerror', e => hatalar.push(String(e)));
  await p.goto('file://' + html);
  await p.waitForFunction(() => window.__montaj, null, { timeout: 60000 });
  const iz = { sekme: await p.evaluate(() => !!document.getElementById('tabRenk')), hatalar };
  const oku = () => p.evaluate(() => {
    const o = {};
    window.__montaj.parts.forEach(q => q.obj.traverse(c => {
      if (!c.isMesh || !c.material || !c.material.name) return;
      const k = o[c.material.name] = o[c.material.name] || { boya: [], oteki: [] }, h = '#' + c.material.color.getHexString(), l = c.material.userData.boya ? k.boya : k.oteki;
      if (!l.includes(h)) l.push(h);
    }));
    return o;
  });
  if (iz.sekme) {
    await p.evaluate(() => window.__montaj.goTo(0, false)); await p.waitForTimeout(1500);
    iz.once = await oku();
    await p.click('#tabRenk'); await p.click(`#kartela button[data-k="${sira}"]`); await p.waitForTimeout(1500);
    iz.secili = await oku();
    iz.rozet = await p.evaluate(() => document.getElementById('badgeTitle').textContent);
    iz.yazi = await p.evaluate(() => [document.getElementById('rkAd').textContent, document.getElementById('rkKod').textContent]);
    iz.dikkat = await p.evaluate(() => document.querySelector('#renkPane .dikkat').textContent);
    iz.renk_sayisi = await p.evaluate(() => document.querySelectorAll('#kartela button').length);
    await p.uncheck('#rkMetal'); await p.waitForTimeout(1500);
    iz.metalsiz = await oku();
    await p.check('#rkMetal'); await p.click('#rkStd'); await p.waitForTimeout(1500);
    iz.standart = await oku();
    iz.pencere_sayisi = await p.evaluate(() => document.querySelectorAll('#pkartela button').length);
    const basili = () => p.evaluate(() => [...document.querySelectorAll('#pkartela button')].map(x => x.getAttribute('aria-pressed') === 'true'));
    iz.pencere_once = await basili(); iz.pencere = [];
    for (let k = 0; k < iz.pencere_sayisi; k++) { await p.click(`#pkartela button[data-k="${k}"]`); await p.waitForTimeout(800); iz.pencere.push({ renk: await oku(), basili: await basili() }); }
    await p.click('#rkStd'); await p.waitForTimeout(800);
    iz.pencere_standart = await oku();
    await p.click('#tabAdim');
    iz.adim_gorunur = await p.evaluate(() => document.getElementById('stepList').offsetParent !== null && document.getElementById('renkPane').offsetParent === null);
  }
  iz.parca = await p.evaluate(() => window.__montaj.parts.length);
  fs.writeFileSync(out, JSON.stringify(iz));
  await b.close();
})();
