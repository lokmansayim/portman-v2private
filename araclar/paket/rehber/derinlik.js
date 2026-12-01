// Rehber sayfasının derinlik ölçümü (BK-107; kurallar/rehber/goruntu.json): bitmiş bina görünürken her adımın kamerasından bakar.
//   THREE_DIR=<three@0.160.0 klasörü> node derinlik.js <rehber.html> <derinlik.json> <görüntü klasörü> [en] [boy] [piksel oranı]
// Varsayılan ekran telefondur (390 × 844, piksel oranı 2). Çıktı: {N, ekran, kontrol: {en_yakin, en_uzak}, bakislar: [{adim, yakin, uzak,
// uzaklik, goruntu}], hatalar}. Genel bakışta (adım 0) bütün parçalar görünür ve canlı renktedir; kamera yalnız yer değiştirir (adımın
// kendi kamerası: `preset`). Görüntü 3B tuvalinin ekrandaki yeridir (<klasör>/bakis_NN.png); üstündeki başlık ve düğmeler de görünür.
// Sayfayı değiştirmez.
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');
(async () => {
  const [html, out, dir, en, boy, oran] = process.argv.slice(2), T = process.env.THREE_DIR;
  const ekran = { en: +(en || 390), boy: +(boy || 844), oran: +(oran || 2) };
  const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'], env: { ...process.env, TMPDIR: '/tmp' } });
  const ctx = await b.newContext({ viewport: { width: ekran.en, height: ekran.boy }, deviceScaleFactor: ekran.oran, isMobile: ekran.en < 600, hasTouch: ekran.en < 600 });
  const p = await ctx.newPage();
  await p.route('https://cdn.jsdelivr.net/npm/three@0.160.0/**', r => r.fulfill({ path: T + '/' + r.request().url().replace('https://cdn.jsdelivr.net/npm/three@0.160.0/', ''), contentType: 'application/javascript' }));
  await p.route('https://fonts.googleapis.com/**', r => r.fulfill({ body: '', contentType: 'text/css' }));
  const hatalar = [];
  p.on('pageerror', e => hatalar.push(String(e)));
  await p.goto('file://' + html);
  await p.waitForFunction(() => window.__montaj && window.__montaj.parts, null, { timeout: 60000 });
  fs.mkdirSync(dir, { recursive: true });
  await p.evaluate(() => window.__montaj.goTo(0, false));
  await p.waitForTimeout(2500);   // kamera genel bakışa yerleşir (1,1 sn), ışıma söner
  const iz = await p.evaluate(() => { const m = window.__montaj; return { N: m.N, kontrol: { en_yakin: m.controls.minDistance, en_uzak: m.controls.maxDistance }, bakislar: [] }; });
  for (let a = 0; a <= iz.N; a++) {
    await p.evaluate(a => { const m = window.__montaj, pr = m.preset(a); m.kamera(pr.pos.toArray(), pr.target.toArray()); }, a);
    await p.evaluate(() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))));   // iki kare: yakın düzlem döngüde yerleşir
    await p.waitForTimeout(200);
    const k = await p.evaluate(() => { const m = window.__montaj, c = m.camera; return { yakin: c.near, uzak: c.far, uzaklik: c.position.distanceTo(m.controls.target) }; });
    const goruntu = `bakis_${String(a).padStart(2, '0')}.png`;
    await p.locator('#viewport canvas').screenshot({ path: path.join(dir, goruntu) });
    iz.bakislar.push({ adim: a, ...k, goruntu });
  }
  fs.writeFileSync(out, JSON.stringify({ ...iz, ekran, hatalar }));
  await b.close();
})().catch(e => { console.error(e); process.exit(1); });
