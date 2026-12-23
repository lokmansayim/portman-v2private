// Fener deneme sayfasının izi (BK-161, D-271): sekme açılır, fener bakışlara ve ek noktalara konur, sekme kapanır.
//   THREE_DIR=<three@0.160.0 klasörü> node fener_iz.js <fener.html> <cikti klasörü> <olcu|kullanim>
// Çıktı klasörü (`olcu`): olcu.json {hatalar (sayfa ve ekran kartı programı hataları), once, acikken, sonra (sahnenin hâli), kopya (kopyanın parça sayısı),
//   noktalar: [{ad, isikta (ışığın değdiği piksel), pay (parça no → ışıkta kapladığı piksel, ekran kartının çizdiği), katman (aynısı, "no|doku" başına), liste (sayfanın yazdığı: no, ad, pay),
//   disFark (ışığın değmediği yerde parçası değişen piksel), dis (ışığın değmediği piksel), kesik (ışıkta parçası değişen piksel)}],
//   adlar (parça no → rehberdeki ad)}. FENER_RESIM=1 verilirse bakis_<n>.png de yazılır (göz için; test okumaz, resim yavaş makinede takılabilir)
// `kullanim`: kullanim.json {hatalar, dokunus (fare, düğme ve parmak adımlarından sonra fenerin, evin ve ayarların hâli)}
const { chromium } = require('playwright');
const fs = require('fs'), path = require('path');
(async () => {
  const [html, out, is] = process.argv.slice(2), T = process.env.THREE_DIR;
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
      p = await b.newPage({ viewport: { width: 1000, height: 700 } });
      await p.route('https://cdn.jsdelivr.net/npm/three@0.160.0/**', r => r.fulfill({ path: T + '/' + r.request().url().replace('https://cdn.jsdelivr.net/npm/three@0.160.0/', ''), contentType: 'application/javascript' }));
      await p.route('https://fonts.googleapis.com/**', r => r.fulfill({ body: '', contentType: 'text/css' }));
      hatalar.length = 0;
      p.on('pageerror', e => hatalar.push(String(e)));
      p.on('console', m => { if (m.type() === 'error') hatalar.push(m.text().slice(0, 400)); });   // three.js, derlenmeyen gölgelendiriciyi buraya yazar
      await p.goto('file://' + html);
      await p.waitForFunction(() => window.__montaj && window.__montaj.parts, null, { timeout: 60000 });
      acildi = await p.evaluate(() => !!window.__montaj.controls);          // çizim açıldı mı (WebGL)
      if (!acildi) nedenler.push({ ad: d.ad, neden: 'sayfa çizimi açamadı' });
    } catch (e) { nedenler.push({ ad: d.ad, neden: String(e).slice(0, 600) }); }
    if (!acildi && b) { await b.close().catch(() => {}); b = null; }
  }
  if (!acildi) { console.error('fener izi: hiçbir başlatma ayarıyla çizim açılamadı (WebGL)\n' + JSON.stringify(nedenler, null, 1)); process.exit(3); }
  p.setDefaultTimeout(180000);                                                               // yavaş makinede bir tıklama birkaç kare bekler; Playwright'ın 30 saniyesi yetmeyebilir
  fs.mkdirSync(out, { recursive: true });
  const iz = { hatalar };
  await p.waitForFunction(() => window.__fener.acik(), null, { timeout: 60000 });            // deneme sayfası Fener'le açılır
  // Sahne her karede yenilenir; yavaş makinede kare seyrektir. Bu yüzden süreyle birlikte en az `n` kare de beklenir.
  const sur = async (ms, n = 4) => { await p.waitForTimeout(ms); await p.evaluate(n => new Promise(r => { let i = 0; const f = () => (++i >= n ? r() : requestAnimationFrame(f)); requestAnimationFrame(f); }), n); };
  if (is === 'olcu') {
  // sahnenin hâli: ışık, sis, zemin, ön onay sayfası, kamera sınırı, tuval ölçüsü ve bütün parçaların yeri ile görünürlüğü
  const hal = () => p.evaluate(() => { const m = window.__montaj; let k = m.parts[0].obj; while (k.parent) k = k.parent; const isik = [], sayfa = [];
    k.traverse(o => { if (o.isLight) isik.push([+o.intensity.toFixed(4), o.color.getHexString(), o.groundColor ? o.groundColor.getHexString() : '']); if (o.name === 'Ön onay sayfası') sayfa.push([o.visible, o.material.color.getHexString()]); });
    let h = 0; const kat = v => { h = (Math.imul(h, 31) + Math.round(v * 1e5)) | 0; };
    m.parts.forEach(q => { q.obj.updateMatrixWorld(true); kat(q.obj.visible ? 1 : 0); for (const c of q.obj.userData.info.ad) kat(c.charCodeAt(0)); q.obj.traverse(o => { kat(o.visible ? 1 : 0); o.matrixWorld.elements.forEach(kat); }); });
    const c = document.querySelector('.app canvas') || document.querySelector('canvas');
    return { isik, sayfa, sis: [k.fog.near, k.fog.far, k.fog.color.getHexString()], zemin: k.background.getHexString(), enYakin: m.controls.minDistance, dokunma: [m.controls.touches.ONE, m.controls.touches.TWO, m.controls.mouseButtons.LEFT], cati: document.getElementById('roofTog').getAttribute('aria-pressed'), tuval: [c.width, c.height],
      parca: m.parts.length, parcalar: h, gruplar: [...new Set(m.parts.map(q => q.obj.parent))].map(g => g.visible), sahne: k.children.length, kopya: !!k.children.find(o => o.name === 'Fener'), pano: getComputedStyle(document.getElementById('fenPane')).display }; });
  await p.click('#tabAdim'); await p.evaluate(() => { window.__montaj.controls.enableDamping = false; window.__montaj.goTo(0, false); }); await sur(800);
  iz.once = await hal();
  await p.click('#tabFen'); await sur(500); iz.acikken = await hal();
  iz.adlar = await p.evaluate(() => window.__montaj.parts.map(q => q.obj.userData.info.ad));
  iz.kopya = await p.evaluate(() => new Set(window.__fener.M().kayit.map(r => r.p)).size);
  // bakışlar ve ek noktalar: [ad, kamera, hedef, fener, genişlik cm, çatı gizli]
  const EK = [['Köşe', [-7.0, 1.9, 5.0], [-3.8, 1.35, 3.7], [-3.82, 1.35, 3.95], 100, false], ['Veranda duvarı', [6.4, 1.9, -5.2], [2.6, 1.4, -1.2], [2.57, 1.45, -1.35], 110, false], ['Veranda ön duvarı', [4.4, 1.7, -3.4], [3.2, 1.4, 0.3], [3.2, 1.4, 0.25], 110, false], ['Kapı', [6.2, 1.7, -0.9], [2.5, 1.2, -0.4], [2.57, 1.2, -0.3], 180, false],
    ['Mahya', [1.5, 6.5, -5.5], [-0.5, 3.9, 0], [-0.4, 4.2, 0], 180, false], ['Pencere', [-2.2, 1.7, 8.0], [-2.2, 1.4, 4.2], [-1.9, 1.3, 4.18], 140, false], ['İç köşe', [2.0, 4.6, 0.4], [-0.6, 1.2, -1.6], [-0.63, 1.5, -1.4], 120, true], ['Yan bakış', [-1.2, 1.6, 6.2], [2.0, 1.3, 4.2], [2.5, 1.35, 4.18], 160, false]];
  iz.noktalar = [];
  const say = (await p.evaluate(() => JSON.parse(document.getElementById('pafta').textContent).fener.bakislar)).map(B => [B.ad, B.kamera, B.hedef, B.fener, B.genislik, !!B.cati_gizli]).concat(EK);
  for (const [i, [ad, kam, hed, fen, cap, cati]] of say.entries()) {
    iz.noktalar.push({ ad, cap, ...await p.evaluate(([kam, hed, fen, cap, cati]) => {
      const F = window.__fener, m = window.__montaj, W = 900, H = 600; F.birak(); F.cati(cati); m.camera.position.fromArray(kam); m.controls.target.fromArray(hed); m.controls.update(); m.camera.updateMatrixWorld(true); F.koy(fen, cap);
      const a = F.kimlik(W, H, true), k = F.kimlik(W, H, false), pay = {}, katman = {}; let isikta = 0, dis = 0, disFark = 0, kesik = 0;
      for (let q = 0; q < a.length; q += 4) { const na = a[q] + 256 * a[q + 1], nk = k[q] + 256 * k[q + 1]; if (nk && k[q + 2] > 127) { isikta++; if (na) { pay[na - 1] = (pay[na - 1] || 0) + 1; const d = a[q + 2] >> 1, x = (na - 1) + '|' + d; if (d) katman[x] = (katman[x] || 0) + 1; } if (na !== nk || a[q + 2] & 1) kesik++; } else { dis++; if (na !== nk || a[q + 2] & 1) disFark++; } }
      return { isikta, dis, disFark, kesik, pay, katman, yer: F.yer(), liste: F.gorunen().map(q => ({ p: q.p, ad: q.ad, pay: q.pay, katman: q.katman.map(x => [x.ad, x.pay]) })), isin: [F.sayim.top, F.sayim.n], yazi: [...document.querySelectorAll('#fnL span')].map(x => x.textContent), rozet: document.getElementById('badgeTitle').textContent, etiket: [...document.querySelectorAll('.fnet')].map(x => x.textContent) };
    }, [kam, hed, fen, cap, cati]) });
    if (i < 7 && process.env.FENER_RESIM) { await sur(250, 2); await p.screenshot({ path: path.join(out, `bakis_${i}.png`) }); }
  }
  await p.evaluate(() => { window.__fener.birak(); window.__fener.cati(true); });          // çatı gizliyken kapanır: rehberde çatı yerine gelmeli
  await p.click('#tabAdim'); await sur(500); await p.evaluate(() => window.__montaj.goTo(0, false)); await sur(800); iz.sonra = await hal();
  } else {
  // fare, düğmeler ve parmak: [fenerin yeri, asılı mı, kameranın yeri, ışığın genişliği, gece mi, çatı gizli mi]
  const oku = () => p.evaluate(() => { const F = window.__fener, m = window.__montaj; return { yer: F.yer().p, asili: F.ay.asili, kamera: m.camera.position.toArray(), cap: F.ay.cap, gece: F.ay.gece, cati: document.getElementById('fnCat').getAttribute('aria-pressed') === 'true' }; });
  const bekle = () => sur(1500, 8), D = iz.dokunus = {};          // fener hedefine karelerle yaklaşır
  // Ev bırakılınca dönüşü her karede yavaşlar (üç boyutlu sahnenin sönümü). Saniyede birkaç kare çizen makinede bu, sonraki adıma taşar;
  // "ev dönmez" ölçüsünden önce kalan dönüş bitirilir.
  const durdur = () => p.evaluate(() => { const c = window.__montaj.controls; c.enableDamping = false; c.update(); c.enableDamping = true; });
  // tıklama: basma ve bırakma art arda gönderilir (basmanın cevabı beklenmez, yoksa yavaş makinede tıklama uzun basmaya döner)
  const c = await p.context().newCDPSession(p), tikla = ([x, y]) => Promise.all(['mousePressed', 'mouseReleased'].map(type => c.send('Input.dispatchMouseEvent', { type, x, y, button: 'left', buttons: type === 'mousePressed' ? 1 : 0, clickCount: 1 })));
  await p.evaluate(() => { const F = window.__fener; F.birak(); F.cati(false); F.bak(0, 0); }); await bekle(); D.bakis = await oku();
  const k = await p.evaluate(() => { const r = document.querySelector('#viewport canvas').getBoundingClientRect(); return [r.x, r.y, r.width, r.height]; }), xy = (a, b) => [k[0] + k[2] * a, k[1] + k[3] * b];
  await p.mouse.move(...xy(0.30, 0.55)); await p.mouse.move(...xy(0.34, 0.56)); await bekle(); D.gezdi = await oku();
  await tikla(xy(0.34, 0.56)); await bekle(); D.asti = await oku();
  // fener asılıyken sahnedeki adlar da tıklanır (parçanın kartı açılır): sürükleme ve tıklama, üstünde ad olmayan bir noktadan yapılır
  const bos = async nok => { for (const [a, b] of nok) if (await p.evaluate(([x, y]) => document.elementFromPoint(x, y) === document.querySelector('#viewport canvas'), xy(a, b))) return [a, b]; throw new Error('üstünde ad olmayan nokta yok'); };
  const [sa, sb] = await bos([[0.60, 0.40], [0.62, 0.50], [0.64, 0.34], [0.66, 0.58]]);
  await p.mouse.move(...xy(sa, sb)); await bekle(); D.asiliyken = await oku();
  await p.mouse.down(); await p.mouse.move(...xy(sa - 0.08, sb + 0.02), { steps: 4 }); await p.mouse.move(...xy(sa - 0.15, sb + 0.02), { steps: 4 }); await p.mouse.up(); await bekle(); D.dondu = await oku();
  await tikla(xy(...await bos([[0.45, 0.42], [0.50, 0.50], [0.55, 0.45], [0.42, 0.52], [0.50, 0.36], [0.58, 0.55]]))); await bekle(); D.aldi = await oku();
  await p.click('#fnGun'); await p.click('#fnCat'); await p.focus('#fnCap'); await p.keyboard.press('ArrowRight'); await bekle(); D.dugme = await oku();
  await p.click('#fnGun'); await p.click('#fnCat'); await p.click('#fnAs'); await bekle(); D.dugme2 = await oku(); await p.click('#fnAs');
  // parmak: tek parmak feneri gezdirir, ev dönmez; iki parmak evi döndürür, fener yerinde kalır; kısa dokunuşta fener oraya gider
  const dokun = async (tip, n) => { await c.send('Input.dispatchTouchEvent', { type: tip, touchPoints: n.map(([x, y], id) => ({ x, y, id })) }); await p.waitForTimeout(60); };
  await durdur(); await p.evaluate(() => window.__fener.bak(0, 0)); await bekle(); D.parmak0 = await oku();
  await dokun('touchStart', [xy(0.25, 0.62)]); for (let i = 1; i <= 5; i++) await dokun('touchMove', [xy(0.25 + 0.02 * i, 0.62)]); await bekle(); D.parmak1 = await oku(); await dokun('touchEnd', []);
  await bekle(); D.parmak1b = await oku();
  await dokun('touchStart', [xy(0.4, 0.5), xy(0.6, 0.5)]); for (let i = 1; i <= 5; i++) await dokun('touchMove', [xy(0.4 + 0.02 * i, 0.5), xy(0.6 + 0.02 * i, 0.5)]); await dokun('touchEnd', []); await bekle(); D.parmak2 = await oku();
  await dokun('touchStart', [xy(0.2, 0.70)]); await dokun('touchEnd', []); await bekle(); D.parmak3 = await oku();
  // kalem parmak gibidir: asılı değilken feneri gezdirir, ev dönmez
  await durdur();
  D.kalem0 = await oku();
  const kalem = async (tip, [x, y]) => { await c.send('Input.dispatchMouseEvent', { type: tip, x, y, button: 'left', buttons: tip === 'mouseReleased' ? 0 : 1, clickCount: 1, pointerType: 'pen' }); await p.waitForTimeout(60); };
  await kalem('mousePressed', xy(0.25, 0.70)); for (let i = 1; i <= 5; i++) await kalem('mouseMoved', xy(0.25 + 0.03 * i, 0.70)); await bekle(); D.kalem = await oku(); await kalem('mouseReleased', xy(0.40, 0.70));
  // kimlik kartı: listeden açılır, kartın üstüne tıklayınca kapanmaz
  await p.click('#fnL button'); const kart = () => p.evaluate(() => !document.getElementById('info').hidden); iz.kart = [await kart()]; await p.click('#infoT'); iz.kart.push(await kart());
  }
  fs.writeFileSync(path.join(out, is + '.json'), JSON.stringify(iz));
  await b.close();
})();
