// Rehber sayfasının derinlik ölçümü (BK-107; kurallar/rehber/goruntu.json): bitmiş bina görünürken her adımın kamerasından bakar.
//   THREE_DIR=<three@0.160.0 klasörü> node derinlik.js <rehber.html> <derinlik.json> <görüntü klasörü> [en] [boy] [piksel oranı]
// Varsayılan ekran telefondur (390 × 844, piksel oranı 2). Çıktı: {N, ekran, tarayici: {sira, ad, cizici, derinlik_biti}, kontrol:
// {en_yakin, en_uzak}, bakislar: [{adim, yakin, uzak, uzaklik, goruntu}], hatalar}. Genel bakışta (adım 0) bütün parçalar görünür ve
// canlı renktedir; kamera yalnız yer değiştirir (adımın kendi kamerası: `preset`). Görüntü 3B tuvalinin ekrandaki yeridir
// (<klasör>/bakis_NN.png); üstündeki başlık ve düğmeler de görünür. Sayfayı değiştirmez.
// Ölçüm gerçek çizim ister (WebGL). Sayfa çizimi açamazsa (CI'da ilk başlatma böyle düştü, 1 Aralık 2026) sıradaki başlatma ayarı denenir;
// hiçbiri açamazsa nedenleri stderr'e yazar, çıkış 3.
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');
const SS = ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'];   // iz.js'teki bayraklar (yazılım ekran kartı)
const BASLATMA = [
  { ad: 'başsız kabuk', args: SS },
  { ad: 'başsız kabuk, ekran kartı süreci tarayıcının içinde', args: [...SS, '--ignore-gpu-blocklist', '--in-process-gpu'] },
  { ad: 'başsız kabuk, ekran kartı süreci kum havuzsuz', args: [...SS, '--ignore-gpu-blocklist', '--disable-gpu-sandbox'] },
  { ad: 'Chromium, yeni başsız kip', channel: 'chromium', args: [...SS, '--ignore-gpu-blocklist'] },
];
(async () => {
  const [html, out, dir, en, boy, oran] = process.argv.slice(2), T = process.env.THREE_DIR;
  const ekran = { en: +(en || 390), boy: +(boy || 844), oran: +(oran || 2) };
  const hatalar = [], nedenler = [];
  let b = null, p = null, tarayici = null;
  for (let i = 0; i < BASLATMA.length && !tarayici; i++) {
    const d = BASLATMA[i], kayit = [];
    try {
      b = await chromium.launch({ args: d.args, channel: d.channel, env: { ...process.env, TMPDIR: '/tmp' } });
      const ctx = await b.newContext({ viewport: { width: ekran.en, height: ekran.boy }, deviceScaleFactor: ekran.oran, isMobile: ekran.en < 600, hasTouch: ekran.en < 600 });
      p = await ctx.newPage();
      await p.route('https://cdn.jsdelivr.net/npm/three@0.160.0/**', r => r.fulfill({ path: T + '/' + r.request().url().replace('https://cdn.jsdelivr.net/npm/three@0.160.0/', ''), contentType: 'application/javascript' }));
      await p.route('https://fonts.googleapis.com/**', r => r.fulfill({ body: '', contentType: 'text/css' }));
      hatalar.length = 0;
      p.on('pageerror', e => hatalar.push(String(e)));
      p.on('console', m => { if (m.type() === 'error' || m.type() === 'warning') kayit.push(m.text()); });
      await p.goto('file://' + html);
      await p.waitForFunction(() => window.__montaj && window.__montaj.parts, null, { timeout: 60000 });
      const gl = await p.evaluate(() => {
        if (!window.__montaj.controls) return null;          // sahne çizimi açamadı (WebGL yok)
        const c = document.querySelector('#viewport canvas'), g = c.getContext('webgl2') || c.getContext('webgl');
        const x = g.getExtension('WEBGL_debug_renderer_info');
        return { cizici: String(g.getParameter(x ? x.UNMASKED_RENDERER_WEBGL : g.RENDERER)), derinlik_biti: g.getParameter(g.DEPTH_BITS) };
      });
      if (gl) tarayici = { sira: i, ad: d.ad, ...gl };
      else nedenler.push({ ad: d.ad, neden: 'sayfa çizimi açamadı', konsol: [...new Set(kayit)].slice(0, 6) });
    } catch (e) { nedenler.push({ ad: d.ad, neden: String(e).slice(0, 600), konsol: [...new Set(kayit)].slice(0, 6) }); }
    if (!tarayici && b) { await b.close().catch(() => {}); b = null; }
  }
  if (!tarayici) { console.error('derinlik ölçümü: hiçbir başlatma ayarıyla çizim açılamadı (WebGL)\n' + JSON.stringify(nedenler, null, 1)); process.exit(3); }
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
  fs.writeFileSync(out, JSON.stringify({ ...iz, ekran, tarayici, onceki_denemeler: nedenler, hatalar }));
  await b.close();
})().catch(e => { console.error(e); process.exit(1); });
