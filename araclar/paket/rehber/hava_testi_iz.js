// Hava testi sekmesinin izi (BK-158, D-268): sekme açılır, yağmur sayfanın kendi çözücüsüyle kısa süre koşar, sekme kapanır.
//   THREE_DIR=<three@0.160.0 klasörü> node hava_testi_iz.js <rehber.html> <cikti klasörü>
// Çıktı klasörü: iz.json {hatalar (sayfa ve ekran kartı programı hataları), sekme, once, acikken, sonra (sahnenin hâli), ayar, W, H, DT, alan, aralik,
//   acik, alan60 (yağış alanı 40 ve 60 km/saat rüzgârda), cizgi, inis, kubbe, say (başlangıç ayarı), sel (sağanak), delik, sacsiz (bir çatı sacı kaldırılmış ev), canli, yazi, delikYazi, sacsizYazi, surgu, agiz (inişlerin ağzından çıkan su: ilk düştüğü an, ağızdaki ve yerdeki yeri, yerdeki litre)},
//   harita.bin (hücre başına 4 × float32: kot, tür, işaret, yağış payı), durum.bin (sağanağın sonunda su derinliği, iki debi, biriken),
//   ic.bin (evin içi sayılan hücreler, uint8), su_var.png ve su_yok.png (sağanağın sonunda çatı, su görünürken ve gizliyken).
const { chromium } = require('playwright');
const fs = require('fs'), path = require('path');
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
      p = await b.newPage({ viewport: { width: 800, height: 600 } });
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
  if (!acildi) { console.error('hava testi izi: hiçbir başlatma ayarıyla çizim açılamadı (WebGL)\n' + JSON.stringify(nedenler, null, 1)); process.exit(3); }
  fs.mkdirSync(out, { recursive: true });
  const iz = { hatalar, sekme: await p.evaluate(() => !!document.getElementById('tabHav')) };
  // sahnenin hâli: ışık, sis, zemin, ön onay sayfası, gölge, kamera sınırı, tuval ölçüsü ve bütün parçaların yeri ile görünürlüğü
  const hal = () => p.evaluate(() => { const m = window.__montaj; let k = m.parts[0].obj; while (k.parent) k = k.parent; const isik = [], sayfa = [];
    k.traverse(o => { if (o.isLight) isik.push(+o.intensity.toFixed(4)); if (o.name === 'Ön onay sayfası') sayfa.push(o.visible); });
    let h = 0; const kat = v => { h = (Math.imul(h, 31) + Math.round(v * 1e5)) | 0; };
    m.parts.forEach(q => { q.obj.updateMatrixWorld(true); kat(q.obj.visible ? 1 : 0); q.obj.traverse(o => { kat(o.visible ? 1 : 0); o.matrixWorld.elements.forEach(kat); }); });
    const c = document.querySelector('.app canvas') || document.querySelector('canvas');
    return { isik, sayfa, sis: [k.fog.near, k.fog.far, k.fog.color.getHexString()], zemin: k.background.getHexString(), enYakin: m.controls.minDistance, tuval: [c.width, c.height], parca: m.parts.length, parcalar: h,
      hava: !!k.children.find(o => o.name === 'Hava testi' && o.visible), pano: document.getElementById('havPane') ? getComputedStyle(document.getElementById('havPane')).display : '' }; });
  // büyük diziler parça parça taşınır
  const yaz = async (ad, uret) => { const n = await p.evaluate(uret => { const f = (0, eval)(uret)(); window.__u8 = new Uint8Array(f.buffer, f.byteOffset, f.byteLength); return window.__u8.length; }, uret);
    const f = fs.openSync(path.join(out, ad), 'w');
    for (let i = 0; i < n; i += 3e6) fs.writeSync(f, Buffer.from(await p.evaluate(i => { let o = ''; const a = window.__u8.subarray(i, i + 3e6); for (let q = 0; q < a.length; q += 32766) o += btoa(String.fromCharCode(...a.subarray(q, q + 32766))); return o; }, i), 'base64'));
    fs.closeSync(f); };
  if (iz.sekme) {
    await p.evaluate(() => window.__montaj.goTo(0, false)); await p.waitForTimeout(1200);
    iz.once = await hal();
    await p.evaluate(() => { window.__hava.ay.elle = true; }); await p.click('#tabHav');   // `elle`: sayfanın kendi döngüsü su hesabını ilerletmez, burası ilerletir
    Object.assign(iz, await p.evaluate(() => { const H = window.__hava, m = H.cozucu(); return m ? { ayar: [H.ay.yagmur, H.ay.ruzgar, H.ay.yon], W: m.W, H: m.Hh, DT: m.DT, alan: m.alan(), aralik: m.say.aralik, acik: m.say.acik, alan60: (() => { const r = H.ay.ruzgar; H.ay.ruzgar = 40; m.yagisYaz(); const a = m.alan(); H.ay.ruzgar = 60; m.yagisYaz(); const b = m.alan(); H.ay.ruzgar = r; m.yagisYaz(); return [a, b]; })(), cizgi: m.say.cizgi, inis: m.inisler.map(q => q.hucre), kubbe: !!m.kubbe } : { cozucu: null }; }));
    iz.acikken = await hal();
    // su hesabı koşarken sayfa çizilmez (yazılım ekran kartında çizim, hesabın süresini üç katına çıkarır); sonra çizim döngüsü kaldığı yerden sürer
    await p.evaluate(() => { const f = window.requestAnimationFrame.bind(window), k = []; window.requestAnimationFrame = g => { k.push(g); return 0; }; window.__ciz = () => { window.requestAnimationFrame = f; k.splice(0).forEach(g => f(g)); }; });
    await yaz('harita.bin', '() => window.__hava.cozucu().T');
    await yaz('ic.bin', '() => { const m = window.__hava.cozucu(), f = new Uint8Array(m.W * m.Hh); for (let j = 0; j < m.Hh; j++) for (let i = 0; i < m.W; i++) f[j * m.W + i] = m.icBlok[Math.floor(j / m.BLK) * m.BW + Math.floor(i / m.BLK)]; return f; }');
    const say = () => p.evaluate(() => { const m = window.__hava.cozucu(), s = m.say; return { t: s.simT, beklenen: s.beklenen, yagan: s.yagan, fark: m.fark(), duran: s.duran, inis: s.inis, kubbe: s.kubbe, yer: s.yer, ic: s.ic }; });
    const kos = async sn => { let n = Math.round(sn / await p.evaluate(() => window.__hava.cozucu().DT)); while (n > 0) { const k = Math.min(20, n); await p.evaluate(k => window.__hava.cozucu().adim(k), k); n -= k; } await p.evaluate(() => { window.__hava.cozucu().sayim(); window.__hava.yaz(); }); };
    const bas = () => p.evaluate(() => [...document.querySelectorAll('#hvSon > *')].map(x => x.textContent));
    await kos(0.6); iz.say = await say(); iz.yazi = await bas();
    // sağanak (10.000 mm/saat): 1 saniyede çatıda 3 mm su birikir ve akar; ikinci çözücüyle kıyas akan suda yapılır
    await p.evaluate(() => { const H = window.__hava; H.cozucu().kurut(); window.__yag = H.ay.yagmur; H.ay.yagmur = 10000; }); await kos(1.02); iz.sel = await say();
    await yaz('durum.bin', '() => window.__hava.cozucu().oku()');
    // su görünüyor mu: aynı bakışta yalnız su yüzeyi açılıp kapanır
    await p.evaluate(() => { const H = window.__hava, m = H.cozucu(); window.__gor = m.kok.children.map(o => o.visible); m.kok.children.forEach(o => { o.visible = o === m.su; }); m.su.material.uniforms.S.value = null; H.bak(1, 0.001); H.ay.duraklat = true; m.ileri(0.001); H.ay.duraklat = false; window.__ciz(); });
    await p.waitForTimeout(1500);
    const tuval = async ad => { await p.waitForTimeout(400); const r = await p.evaluate(() => { const c = document.querySelector('.app canvas') || document.querySelector('canvas'), k = c.getBoundingClientRect(); return { x: k.x, y: k.y, width: k.width, height: k.height }; }); await p.screenshot({ path: path.join(out, ad), clip: r }); };
    await tuval('su_var.png'); await p.evaluate(() => { window.__hava.cozucu().su.visible = false; }); await tuval('su_yok.png');
    await p.evaluate(() => { const H = window.__hava, m = H.cozucu(); m.kok.children.forEach((o, i) => { o.visible = window.__gor[i]; }); H.ay.yagmur = window.__yag; m.kurut(); });
    // sayfanın kendi döngüsü: su ilerler, akıcılık ölçülür; sürgüde ok tuşu değeri değiştirir, sekme açık kalır
    await p.evaluate(() => { window.__hava.ay.elle = false; }); await p.waitForTimeout(4000); await p.focus('#hvYag'); await p.keyboard.press('ArrowRight'); await p.waitForTimeout(200);
    iz.canli = await p.evaluate(() => { const H = window.__hava, s = H.cozucu().say; H.ay.elle = true; return { t: s.simT, kareSn: s.kareSn, fark: H.cozucu().fark() }; });
    iz.surgu = await p.evaluate(() => ({ yagmur: window.__hava.ay.yagmur, acik: window.__hava.acik() }));
    // iniş ağzı: dört boruya 2 sn boyunca saniyede 0,25 L verilir (çatı hesabı durur); 5,5. saniyede suyun tamamı yerdedir
    iz.agiz = await p.evaluate(() => { const m = window.__hava.cozucu(), z = m.zemin, s = m.say, dt = 1 / 30, v3 = q => [q.x, q.y, q.z]; m.kurut();
      const r = m.inisler.map(i => ({ ust: v3(i.agiz), cikis: v3(i.cikis), eksen: v3(i.eksen), yon: v3(i.yon), en: i.en, kalin: i.kalin, ilk: null }));
      for (let n = 1; n <= 165; n++) { s.simT = n * dt; if (n % 3 === 0) m.inisler.forEach(i => { i.Lonce = i.L; i.L = 0.25 * Math.min(2, s.simT); z.giren(i, s.simT, 3 * dt); }); z.adim(dt);
        m.inisler.forEach((i, k) => { const q = r[k]; if (i.yerQ && q.ilk === null) q.ilk = s.simT; if (Math.abs(i.yerQ - 2.5e-4) < 1e-6) { const a = i.ak.geometry.attributes.position, o = [0, 0, 0]; for (let e = 0; e < 20; e++) { o[0] += a.getX(e) / 20; o[1] += a.getY(e) / 20; o[2] += a.getZ(e) / 20; } q.bas = o; q.vurus = v3(i.yerP); } }); }
      const f = z.oku(); m.inisler.forEach((i, k) => { let L = 0, evde = 0, uz = 0; for (let j = 0; j < z.ZN; j++) for (let e = 0; e < z.ZN; e++) { const n = 4 * ((i.ay + j) * z.ZW + i.ax + e), h = z.ZT[n + 1] === 2 ? f[n + 3] : f[n]; L += h; if (z.ZT[n + 1] === 0) evde += h;
          uz += h * ((i.ox + (e + 0.5) * z.ZC - i.cikis.x) * i.yon.x + (i.oz + (j + 0.5) * z.ZC - i.cikis.z) * i.yon.z); } Object.assign(r[k], { yerde: L * z.ZC * z.ZC * 1000, evde, uzak: uz / L, bitti: !i.yerQ }); });
      m.kurut(); return r; });
    await p.evaluate(() => { window.__hava.cozucu().kurut(); document.getElementById('hvDel').click(); }); await kos(0.6); iz.delik = await say(); iz.delikYazi = await bas();
    await p.evaluate(() => document.getElementById('hvDel').click());
    await p.click('#tabAdim'); await p.waitForTimeout(300); iz.sonra = await hal();
    // bir çatı sacı eksik ev: altındaki nem bariyeri, OSB ve tavan duruyor; su yine de içeri girmiş sayılmalı
    await p.reload(); await p.waitForFunction(() => window.__montaj && window.__montaj.parts, null, { timeout: 60000 });
    await p.evaluate(() => { const H = window.__hava, q = window.__montaj.parts.filter(q => /^Trapez sac L/.test((q.obj.userData.info || {}).ad || '') && /ana çatı/.test(q.obj.userData.info.ad)); q[Math.floor(q.length / 2)].obj.scale.setScalar(1e-4); H.ay.elle = true; H.ac(); window.requestAnimationFrame = () => 0; });
    iz.sacsiz = { acik: await p.evaluate(() => window.__hava.cozucu().say.acik) }; await kos(0.3); Object.assign(iz.sacsiz, await say()); iz.sacsizYazi = await bas();
  }
  fs.writeFileSync(path.join(out, 'iz.json'), JSON.stringify(iz));
  await b.close();
})();
