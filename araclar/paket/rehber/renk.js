// Rehber sayfasının renk izi (BK-105, D-197): seçilen adımlarda her adımın malzemelerinin o anki rengi.
//   THREE_DIR=<three@0.160.0 klasörü> node renk.js <rehber.html> <renk.json> "0;8;13"
// Çıktı: {adim: {parça adımı: {malzeme anahtarı: "#rrggbb"}}}; yalnız 1 … adim arasındaki parça adımları (sonrakiler sahnede görünmez).
const { chromium } = require('playwright');
const fs = require('fs');
(async () => {
  const [html, out, adimlar] = process.argv.slice(2), T = process.env.THREE_DIR;
  const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'], env: { ...process.env, TMPDIR: '/tmp' } });
  const p = await b.newPage({ viewport: { width: 1200, height: 800 } });
  await p.route('https://cdn.jsdelivr.net/npm/three@0.160.0/**', r => r.fulfill({ path: T + '/' + r.request().url().replace('https://cdn.jsdelivr.net/npm/three@0.160.0/', ''), contentType: 'application/javascript' }));
  await p.route('https://fonts.googleapis.com/**', r => r.fulfill({ body: '', contentType: 'text/css' }));
  const hatalar = [];
  p.on('pageerror', e => hatalar.push(String(e)));
  await p.goto('file://' + html);
  await p.waitForFunction(() => window.__montaj, null, { timeout: 60000 });
  const iz = { N: await p.evaluate(() => window.__montaj.N), adimlar: {}, hatalar };
  for (const a of adimlar.split(';')) {
    await p.evaluate(a => window.__montaj.goTo(+a, false), a);
    await p.waitForTimeout(1500);   // ışıma söner (0,9 sn), renkler döngüde yerleşir
    iz.adimlar[a] = await p.evaluate(a => {
      const o = {}, son = +a === 0 ? window.__montaj.N : +a;
      window.__montaj.parts.forEach(q => {
        if (q.step < 1 || q.step > son) return;
        q.obj.traverse(c => { if (c.isMesh && c.material && c.material.name) (o[q.step] = o[q.step] || {})[c.material.name] = '#' + c.material.color.getHexString(); });
      });
      return o;
    }, a);
  }
  fs.writeFileSync(out, JSON.stringify(iz));
  await b.close();
})();
