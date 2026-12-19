// Pencere düzeni sekmesinin izi (BK-149, D-256): sekme açılır, pencereye dokunulur, düzen seçilir; sahnedeki düzen ve kamera okunur.
//   THREE_DIR=<three@0.160.0 klasörü> node pencere_duzeni.js <rehber.html> <cikti.json>
// Çıktı: {sekme, pencereler, dugmeler, dikkat, on, hepsi, dokunus: [{ad, alt, kamera_once, kamera, kart}], duzen: [[takılı düzen, kanat sayısı, hareket]…],
//         kubbe_kapali, kubbe_acik, uzaktan, baska_pencere, kendi, adim_karti, adim_gorunur, tamami, parca, hatalar}.
const { chromium } = require('playwright');
const fs = require('fs');
(async () => {
  const [html, out] = process.argv.slice(2), T = process.env.THREE_DIR;
  // WebGL yazılım ekran kartıyla açılır; çalıştırıcıda ilk ayar çizimi açamazsa sıradaki denenir (derinlik.js'teki sıra).
  const SS = ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'];
  const BASLATMA = [
    { ad: 'başsız kabuk', args: SS },
    { ad: 'başsız kabuk, ekran kartı süreci tarayıcının içinde', args: [...SS, '--ignore-gpu-blocklist', '--in-process-gpu'] },
    { ad: 'başsız kabuk, ekran kartı süreci kum havuzsuz', args: [...SS, '--ignore-gpu-blocklist', '--disable-gpu-sandbox'] },
    { ad: 'Chromium, yeni başsız kip', channel: 'chromium', args: [...SS, '--ignore-gpu-blocklist'] },
  ];
  const hatalar = [], nedenler = [];
  let b = null, p = null, acildi = false;
  for (let i = 0; i < BASLATMA.length && !acildi; i++) {
    const d = BASLATMA[i];
    try {
      b = await chromium.launch({ args: d.args, channel: d.channel, env: { ...process.env, TMPDIR: '/tmp' } });
      p = await b.newPage({ viewport: { width: 1200, height: 800 } });
      await p.route('https://cdn.jsdelivr.net/npm/three@0.160.0/**', r => r.fulfill({ path: T + '/' + r.request().url().replace('https://cdn.jsdelivr.net/npm/three@0.160.0/', ''), contentType: 'application/javascript' }));
      await p.route('https://fonts.googleapis.com/**', r => r.fulfill({ body: '', contentType: 'text/css' }));
      hatalar.length = 0;
      p.on('pageerror', e => hatalar.push(String(e)));
      await p.goto('file://' + html);
      await p.waitForFunction(() => window.__montaj && window.__montaj.parts, null, { timeout: 60000 });
      acildi = await p.evaluate(() => !!window.__montaj.controls);          // çizim açıldı mı (WebGL)
      if (!acildi) nedenler.push({ ad: d.ad, neden: 'sayfa çizimi açamadı' });
    } catch (e) { nedenler.push({ ad: d.ad, neden: String(e).slice(0, 600) }); }
    if (!acildi && b) { await b.close().catch(() => {}); b = null; }
  }
  if (!acildi) { console.error('pencere düzeni izi: hiçbir başlatma ayarıyla çizim açılamadı (WebGL)\n' + JSON.stringify(nedenler, null, 1)); process.exit(3); }
  // PD_YAVAS=<kat>: işlemci o kat yavaşlatılır (yavaş çalıştırıcıyı yerelde denemek için; varsayılan kapalı)
  if (process.env.PD_YAVAS) { const c = await p.context().newCDPSession(p); await c.send('Emulation.setCPUThrottlingRate', { rate: +process.env.PD_YAVAS }); }
  const iz = { sekme: await p.evaluate(() => !!document.getElementById('tabPen')), hatalar };
  const kamera = () => p.evaluate(() => { const m = window.__montaj; return [...m.camera.position.toArray(), ...m.controls.target.toArray()].map(v => +v.toFixed(2)); });
  // kamera süzülerek durur; yavaş çalıştırıcıda bir kare 400 ms'den uzun sürebilir: iki okuma arasında en az 4 kare çizilir ve 300 ms geçer,
  // iki okuma aynı olana kadar beklenir (en çok 100 tur)
  const kare = () => p.evaluate(() => new Promise(r => { let n = 0; const f = () => { if (++n >= 4) r(); else requestAnimationFrame(f); }; requestAnimationFrame(f); }));
  const dursun = async () => { await kare(); let a = await kamera(); for (let t = 0; t < 100; t++) { await kare(); await p.waitForTimeout(300); const c = await kamera(); if (c.every((v, q) => v === a[q])) return; a = c; } };
  const yazi = () => p.evaluate(() => [document.getElementById('pdAd').textContent, document.getElementById('pdAlt').textContent]);
  const durum = () => p.evaluate(() => window.__penDuzen.PD.map(w => [w.V.findIndex(v => v.parent === w.g), w.V.filter(v => v.parent === w.g).length, w.hk.length, w.hk.map(h => h.tip).join()]));
  // pencerenin ekrandaki yeri: gövdelerinin merkezi kameradan görünen yüzde
  const ekran = i => p.evaluate(i => { const m = window.__montaj, T = m.THREE, w = window.__penDuzen.PD[i];
    const c = new T.Box3().setFromObject(w.g).getCenter(new T.Vector3()).project(m.camera), r = document.querySelector('canvas').getBoundingClientRect();
    return [r.left + (c.x + 1) / 2 * r.width, r.top + (1 - c.y) / 2 * r.height]; }, i);
  if (iz.sekme) {
    await p.evaluate(() => window.__montaj.goTo(0, false)); await p.waitForTimeout(1500); await dursun();
    await p.click('#tabPen'); await p.waitForTimeout(1200); await dursun();
    iz.pencereler = await p.evaluate(() => window.__penDuzen.PD.map(w => [w.oda, w.olcu, window.__penDuzen.CEPHE(w)]));
    iz.dugmeler = await p.evaluate(() => [...document.querySelectorAll('#pdsec button b')].map(x => x.textContent));
    iz.dikkat = await p.evaluate(() => document.querySelector('#penPane .dikkat').textContent);
    iz.bos = await yazi();
    await p.click('#pdOn'); iz.on = await yazi();
    await p.click('#pdHep'); iz.hepsi = await yazi();
    {   // bitmiş binanın bakışından son pencereye dokunulur: kamera o cepheye yaklaşır
      const son = iz.pencereler.length - 1, once = await kamera(), [x, y] = await ekran(son);
      await p.mouse.click(x, y); await p.waitForTimeout(300); await dursun();
      iz.uzaktan = { ad: (await yazi())[0], kamera_once: once, kamera: await kamera(), hedef: await p.evaluate(i => { const m = window.__montaj, c = new m.THREE.Box3().setFromObject(window.__penDuzen.PD[i].g).getCenter(new m.THREE.Vector3()); return c.toArray().map(v => +v.toFixed(2)); }, son) };
      await p.evaluate(() => window.__penDuzen.sec([]));
    }
    {   // kubbenin ön penceresi sahnede (binanın pencere kodunun kurduğu gövde): kapalı ve açık kutusu, plan ekseninde cm
      const kutu = () => p.evaluate(i => { const m = window.__montaj, k = new m.THREE.Box3().setFromObject(window.__penDuzen.PD[i].g); return [k.min.x, k.min.y, k.min.z, k.max.x, k.max.y, k.max.z].map(v => +(v * 100).toFixed(2)); }, iz.pencereler.length - 1);
      iz.kubbe_kapali = await kutu();
      await p.evaluate(i => window.__penDuzen.PD[i].hk.forEach(h => { h.el.rotation.y = (h.taban || 0) + h.max; h.el.updateMatrixWorld(true); }), iz.pencereler.length - 1);
      iz.kubbe_acik = await kutu();
      await p.evaluate(i => window.__penDuzen.PD[i].hk.forEach(h => { h.el.rotation.y = h.taban || 0; h.el.updateMatrixWorld(true); }), iz.pencereler.length - 1);
    }
    iz.dokunus = [];
    for (let i = 0; i < iz.pencereler.length; i++) {   // her pencereye önce yaklaşılır (görünür olsun), sonra ekrandaki yerine dokunulur
      await p.evaluate(i => window.__penDuzen.yaklas(i), i); await p.waitForTimeout(300); await dursun();
      await p.evaluate(() => window.__penDuzen.sec([]));
      const once = await kamera(), [x, y] = await ekran(i);
      await p.mouse.click(x, y); await p.waitForTimeout(300); await dursun();
      const [ad, alt] = await yazi();
      iz.dokunus.push({ ad, alt, kamera_once: once, kamera: await kamera(), kart: await p.evaluate(() => !document.getElementById('info').hidden) });
    }
    iz.duzen = [];
    const son = iz.pencereler.length - 1;
    await p.evaluate(i => window.__penDuzen.sec([i]), son);
    for (let k = 1; k <= iz.dugmeler.length; k++) { await p.click(`#pdsec button[data-k="${k}"]`); await p.waitForTimeout(300); iz.duzen.push((await durum())[son]); }
    iz.baska_pencere = (await durum()).slice(0, son);                  // seçili olmayan pencereler evin kendi düzeninde kalır
    await p.click('#pdHep'); await p.click('#pdsec button[data-k="2"]'); await p.waitForTimeout(300);
    iz.hepsi_iki = await durum();
    await p.click('#pdStd'); await p.waitForTimeout(300);
    iz.kendi = await durum();
    await p.click('#pdTam'); await p.waitForTimeout(300); await dursun(); iz.tamami = await kamera();
    await p.evaluate(() => window.__montaj.goTo(0, false)); await p.waitForTimeout(300); await dursun(); iz.bitmis = await kamera();
    await p.click('#tabAdim'); await p.waitForTimeout(300);
    iz.adim_gorunur = await p.evaluate(() => document.getElementById('stepList').offsetParent !== null && document.getElementById('penPane').offsetParent === null);
    await p.evaluate(() => { window.__montaj.goTo(0, false); window.__penDuzen.yaklas(0); }); await p.waitForTimeout(300); await dursun();
    const [x, y] = await ekran(0); await p.mouse.click(x, y); await p.waitForTimeout(400);
    iz.adim_karti = await p.evaluate(() => !document.getElementById('info').hidden && document.getElementById('infoT').textContent);
  }
  iz.parca = await p.evaluate(() => window.__montaj.parts.length);
  fs.writeFileSync(out, JSON.stringify(iz));
  await b.close();
})();
