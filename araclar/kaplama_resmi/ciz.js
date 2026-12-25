// İE-51 · kaplama resimleri: ciz.html'deki 3B numuneleri tarayıcıda çizer (1200 × 900 JPEG). Çağıran: python -m araclar.kaplama_resmi
//   THREE_DIR=<three@0.160.0> node araclar/kaplama_resmi/ciz.js <sayfa.html> <çıktı klasörü> <tür> [<tür> …]     (İE-52: secenek.html)
const { chromium } = require('playwright'), fs = require('fs'), path = require('path');
(async () => {
  const [sayfa, cikti, ...turler] = process.argv.slice(2), T = process.env.THREE_DIR;
  if (!T || !turler.length) throw new Error('THREE_DIR ve en az bir tür gerekli');
  const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
  const p = await b.newPage({ viewport: { width: 1200, height: 900 } });
  p.on('pageerror', (e) => { console.error('HATA', e.message); process.exitCode = 1; });
  await p.route('http://k/**', (r) => {                      // ağ yok: sayfa ve three.js diskten
    const u = new URL(r.request().url()).pathname;
    r.fulfill(u.endsWith('.js') ? { path: path.join(T, 'build', u), contentType: 'application/javascript' } : { path: path.join(__dirname, sayfa), contentType: 'text/html' });
  });
  await p.goto('http://k/'); await p.waitForFunction(() => window.hazir);
  for (const t of turler) fs.writeFileSync(path.join(cikti, `${t}.jpg`), Buffer.from((await p.evaluate((x) => window.ciz(x), t)).split(',')[1], 'base64'));
  await b.close();
})().catch((e) => { console.error(e.message); process.exit(1); });
