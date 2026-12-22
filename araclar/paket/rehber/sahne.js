import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';

const D = JSON.parse(document.getElementById('pafta').textContent);
// BK-117 (D-212): Lokman'ın 6 Aralık 2026 düzeltmeleri şimdilik yalnız İş Emri'nde `rehber.surum: "D-212"` yazan evde (63 m²) açılır; öteki evler aynen kalır.
const D212 = !!D.d212;
// TASLAK (çelik kapıya derinlik; Lokman, 6 Aralık 2026 18:48:25 UTC): veride `kapi_derin` yokken kapalıdır (hiçbir evde yok; 63 m²'nin mühürlü izi aynı kalır).
// Lokman'ın onayından sonra yalnız 63 m² evin verisine yazılır (M-22 onun sözüyle açılır, iz D-02 ile yeniden alınır).
const KAPI_DERIN = D212;
// BK-148 (D-255): lambalı iç kapı yalnız İş Emri'nde `rehber.ic_kapi: "lambali"` yazan evde (63 m²); öteki evlerin kanadı aynen kalır.
const LAMBALI = !!D.ic_kapi_lamba;
const $ = id => document.getElementById(id);
const now = () => performance.now() / 1000;
const reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;
const fmt = (n, d = 1) => Number(n).toFixed(d).replace('.', ',');
const fmtc = n => (Math.round(n * 100) / 100).toString().replace('.', ',');

/* İE-18 · Prefabrik montaj rehberinin tek şablonu. Hedef örnek 62 m² rehberi (deneme/2026-10-25_rehber_62m2, Lokman'ın 25–26 Ekim
   düzeltmeleriyle); onun sahnesi aynen, yalnız eve ait sayılar, yerler ve yazılar veriden (`araclar/paket/rehber/veri.py`). 62 m²'nin
   verisiyle bu dosya 62 m² rehberini parça parça aynı verir (`testler/paket/test_rehber.py`).
   Pafta çerçevesi (cm): x sol dış yüzden sağa, y ön dış yüzden arkaya (veranda y < 0 ya da y > derinlik). Sahne (m): X sağa, Y yukarı, Z öne. */
const X = x => x / 100 - D.dis[0] / 200;
const Z = y => D.dis[1] / 200 - y / 100;
const H = D.h;
const HEEL = 10, CH = 4.5, TB = H + 0.25, SAC = 0.1;   // TB: makas tabanı = duvar üstü + omega + saçak sacı tırnağı
const M = D.metin;                                      // eve ait kart ve adım yazıları
const yaz = (s, o) => String(s).replace(/\{(\w+)\}/g, (_, k) => typeof o[k] === 'number' ? fmtc(o[k]) : o[k]);
/* Çatılar (D.R): her beşik kendi s ekseninde (makas boyunca) L…R, mahya M, eğim tan. 62 m²: AN ana beşik (y boyunca), CU cumba (x boyunca). */
const RF = D.R;
Object.values(RF).forEach(R => { R.th = Math.atan(R.tan); R.cos = Math.cos(R.th); R.sin = Math.sin(R.th); R.SL = (R.M - R.L) / R.cos; });
const ysR = (R, s) => TB + HEEL + (s <= R.M ? s - R.L : R.R - s) * R.tan;   // üst başlık dış çizgisi = aşık oturma yüzü (cm)
// Çatı katmanları, aşık oturma yüzünden eğime dik (cm): aşık 3, ters mahya, kaplama doğrudan aşıkta.
// OSB ve nem bariyeri yok (Lokman, 25.10.2026). Kaplamanın kesiti veriden (D.kaplama.profil; 62 m²: trapez 27/200-6, 100 cm kapatır, 0,5 mm).
const KP = D.kaplama.profil;
const RIBH = KP.hadve, RIB_UST = KP.tepe, RIB_TABAN = KP.taban, RIB_KENAR = KP.kenar;   // RIB_KENAR: kalkan kenarındaki hadvenin ekseni, levha kenarından
// Sandviç panel (D-40; Lokman, 1.11.2026): alt sac, yalıtım (verideki `yalitim`), üst sac ve hadveler; tek kat panelde (62 m²) yalıtım yok.
const YAL = KP.yalitim || 0;
// OSB + nem bariyeri (İş Emri'nin opsiyonu, D-74; 63 m²): OSB aşıkların üstünde, nem bariyeri onun üstünde; kaplama o kadar yukarıda
const OSB = D.kaplama.osb || null, OSBK = OSB ? OSB.kal + OSB.nem : 0;
// Aşığın kesiti kural tablosundan (`asik`; sac malzeme dosyası › Omega Aşık). AH: aşığın üstü + saçak sacının kıvrımı (1 sac).
const ASIK = D.sac.asik, ASIK_YUK = ASIK.yukseklik_mm / 10, ASIK_YAZI = `${ASIK.taban_mm} × ${ASIK.yukseklik_mm} mm, üst ${ASIK.ust_mm}, sac ${String(ASIK.sac_mm).replace('.', ',')} mm`;
const AH = ASIK_YUK + SAC, TM0 = AH + OSBK + (D212 && OSBK ? SAC : 0) + 0.02, TM1 = TM0 + 0.1, TR0 = TM1 + 0.02, TR1 = TR0 + 0.05;   // kaplama 0,5 mm
const TU1 = YAL ? TR1 + YAL + 0.05 : TR1, PTOP = TU1 + RIBH + 0.1;   // TU1: hadvelerin tabanı (sandviçte üst sacın üstü)
// Cephe fugası (62 m² paftası: fugalı duvar detayı): alttan 6 × 38 cm betopan + 2 cm fuga, üstte 10 cm bant; oluk 5 mm derin. Fugasız evde boş.
const FUGA = D.fuga ? D.fuga.bant : [], FUGA_H = 2, FUGA_D = 0.5;
const N = D.N, AD = D.S;   // adım sayısı ve adımların yeri (62 m²: Lokman'ın sırası, 26.10.2026)
// 100'lük omegalar (Lokman 25.10.2026): üst 10,5 cm; dış kanat dış duvarın (verandada kirişin) dış yüzüne tam yaslanır,
// içte kalan 5 mm aralığa silikonize mastik (modelde boşluk). Baş makas omegası: derinlik 3 cm, içte 3 cm açık yanak,
// dışta U (dıştan 14 mm, yanak 17 mm; kural tablosu `omega_uclari`, 4.12.2026'ya kadar 1 cm U yanak); 8 mm baş makas betopanı U'ya girer ve makasa dayanır.
// Pano: 8 mm betopan + 84 mm strafor (EPS) + 8 mm betopan = 100 mm. H sacı 1,2 mm; kanat uçlarında kıvrım ezildiği için kanat 2 mm (Lokman).
// 100'lük omega 10,5 cm = 2 + 100 + 2 mm H kanadı + 1 mm; dış kanadı H kanadına yaslanır, panonun yüzüyle arasında 2 mm kalır.
const OM_AYAK = D.sac.duvar_omegasi_100.ayak_mm / 10, OM_EZME = D.sac.duvar_omegasi_100.ezme_mm / 10;   // 100'lük duvar omegasının ayağı (kural tablosu `duvar_omegasi_100`; sac malzeme dosyası: 25 mm)
// Uç ezmeleri (BK-109; kural tablosu `cektirme_usu`, `alt_cerceve`, `omega_uclari`): sacın serbest ucu geri kıvrılır ve sacın üstüne yatar
const CEKU_KANAT = D.sac.cektirme_usu.kanat_mm / 10, CEKU_EZME = D.sac.cektirme_usu.ezme_mm / 10, ALT_EZME = D.sac.alt_cerceve.ezme_mm / 10;
// Kenar sacları (kural tablosu `bas_makas_zsi`, `alin_saci`, `c_kapama`, `sacak_saci`; sac malzeme dosyası; Lokman, 4.12.2026)
const ZS = D.sac.bas_makas_zsi, ALS = D.sac.alin_saci, SCS = D.sac.sacak_saci, C_KANAT = D.sac.c_kapama.kanat_mm / 10;
const ALIN_UST = ALS.ust_kanat_mm / 10, ALIN_UT = ALS.ust_tirnak_mm / 10, ALIN_UA = ALS.ust_tirnak_derece * Math.PI / 180, ALIN_UE = ALS.ust_tirnak_ezme_mm / 10;   // alın sacının üst kanadı, tırnağı, açısı ve tırnağın ucundaki ezme
const ALIN_ORTER = ALIN_UST - SAC - ALIN_UT * Math.cos(ALIN_UA) + 0.1;   // üst kanat ve tırnağın örttüğü şerit, alnın iç yüzünden içeri (cm)
const DUDAK_EZME = D.sac.omega_uclari.sacak_dudagi_ezme_mm / 10, YANAK_EZME = D.sac.omega_uclari.bas_makas_yanagi_ezme_mm / 10;
const OMG_AYAK = D.sac.omega_uclari.ayak_mm / 10;   // saçak, baş makas ve 60'lık duvar omegasının ayağı (sac malzeme dosyasındaki çizim: 20 mm)
// İç kapı kasası (kural tablosu `kapi_kasasi`; sac malzeme dosyası: 100'lük ve 60'lık Kapı Kasası). Kasanın eni = kademe − sac + alın; iki yüzü duvar ekseninden eşit uzakta.
const KK = D.sac.kapi_kasasi, KK_T = KK.sac_mm / 10;
const kkAlin = T => (T <= 6 ? KK.alin_60_mm : T <= 10 ? KK.alin_100_mm : T * 10 + 2 * KK.donus_mm - KK.kademe_mm + KK.sac_mm) / 10;
const kkYari = T => (KK.kademe_mm / 10 - KK_T + kkAlin(T)) / 2;   // kasanın dış yüzü duvar ekseninden (cm)
const dikCikar = (R, F) => {   // plan dikdörtgeni R − F ([a0, a1, d0, d1]); kesişmiyorsa R'nin kendisi
  const [a0, a1, d0, d1] = R, [f0, f1, g0, g1] = F, e = 1e-6;
  if (f1 <= a0 + e || f0 >= a1 - e || g1 <= d0 + e || g0 >= d1 - e) return [R];
  const b0 = Math.max(a0, f0), b1 = Math.min(a1, f1), out = [];
  if (f0 > a0 + e) out.push([a0, f0, d0, d1]);
  if (f1 < a1 - e) out.push([f1, a1, d0, d1]);
  if (g0 > d0 + e) out.push([b0, b1, d0, g0]);
  if (g1 < d1 - e) out.push([b0, b1, g1, d1]);
  return out;
};
const kapiKanadi = (p, o) => {   // bu kapı boşluğunun kanadı: menteşesi boşluğun bir ucunda, duvar ekseninde
  const cc = p.o === 'h' ? (p.rect[1] + p.rect[3]) / 2 : (p.rect[0] + p.rect[2]) / 2;
  return D.doors.find(d => { const [da, dc] = p.o === 'h' ? d.hinge : [d.hinge[1], d.hinge[0]]; return Math.abs(dc - cc) < 0.6 && (Math.abs(da - o.a0) < 0.6 || Math.abs(da - o.a1) < 0.6); });
};
// baş makas omegasının U'su (kural tablosu `omega_uclari`; sac malzeme dosyası: dıştan 14 mm, yanak dıştan 17 mm). BAS_U: U'nun içi; BAS_DUDAK: yanağın tabanın üstünden boyu
const HS = 0.2, OM100 = 10.5, BAS_KANAT = 3, BAS_U = D.sac.omega_uclari.bas_makas_u_mm / 10 - 2 * SAC, BAS_DUDAK = D.sac.omega_uclari.bas_makas_yanagi_mm / 10 - SAC, BET_T = 0.8;
const BAS_DIS = HS + SAC;   // makasın dış yüzü = omeganın dış kanadının dış yüzü (duvar dış yüzünün 3 mm dışında)

/* ---------- Sahne ---------- */
const vp = $('viewport');
let renderer = null;
try { renderer = new THREE.WebGLRenderer({ antialias: true }); renderer.localClippingEnabled = !!(D.sundurma || []).some(q => q.kes); }
catch (e) { vp.innerHTML = '<div class="nogl">Bu cihazda 3D görünüm açılamadı (WebGL kapalı). Adımlar ve adetler solda.</div>'; }
const scene = new THREE.Scene();
scene.fog = new THREE.Fog(0xd8dfe4, 34, 85);
const camera = new THREE.PerspectiveCamera(38, 1, 0.05, 200);
/* Derinlik ayrımı (BK-107; kurallar/rehber/goruntu.json): yakın düzlem kameranın hedefe uzaklığıyla büyür. Sabit 0,05 m'de telefonda (kamera
   43 m) 24 bit derinlik 2,2 mm ayırıyordu; trapez sacın 1,4 mm altındaki katman (63 m² evde nem bariyeri) sacın içinden görünüyordu. En
   yakın bakışta (2,5 m) değer eskisiyle aynıdır. Parçaların yeri ve kameranın yeri değişmez. */
const YAKIN = { en_az: 0.05, oran: 0.02 };
function yakinDuzlem() {
  const n = Math.max(YAKIN.en_az, camera.position.distanceTo(controls.target) * YAKIN.oran);
  if (Math.abs(n - camera.near) > 1e-4) { camera.near = n; camera.updateProjectionMatrix(); }
}
let controls = null;
if (renderer) {
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  vp.appendChild(renderer.domElement);
  controls = new OrbitControls(camera, renderer.domElement);
  Object.assign(controls, { enableDamping: true, dampingFactor: 0.08, maxPolarAngle: Math.PI * 0.495, minDistance: 2.5, maxDistance: 45, autoRotateSpeed: 0.7 });
}
scene.add(new THREE.HemisphereLight(0xffffff, 0x7f8a94, 1.05));
const sun = new THREE.DirectionalLight(0xffffff, 1.85);
sun.position.set(6, 13, 9);
sun.castShadow = true;
sun.shadow.mapSize.set(2048, 2048);
Object.assign(sun.shadow.camera, { left: -9, right: 9, top: 9, bottom: -9, near: 1, far: 40 });
sun.shadow.bias = -0.0004; sun.shadow.normalBias = 0.02;
scene.add(sun);
const groundMat = new THREE.MeshStandardMaterial({ color: 0xc4ccc6, roughness: 1 });
const ground = new THREE.Mesh(new THREE.PlaneGeometry(160, 160), groundMat);
ground.rotation.x = -Math.PI / 2; ground.position.y = -0.1; ground.receiveShadow = true;
scene.add(ground);
function applyTheme() {
  const cs = getComputedStyle(document.documentElement);
  const sc = cs.getPropertyValue('--scene').trim() || '#D8DFE4';
  scene.background = new THREE.Color(sc); scene.fog.color.set(sc);
  groundMat.color.set(cs.getPropertyValue('--ground').trim() || '#C4CCC6');
}
applyTheme();
matchMedia('(prefers-color-scheme: dark)').addEventListener?.('change', applyTheme);
new MutationObserver(applyTheme).observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });

/* ---------- Malzemeler (render betikleri malzemeyi bu renklerden tanır) ---------- */
const BASE = {
  concrete: { color: 0xb7babc, roughness: 0.95 },
  frame:    { color: 0x98a2aa, roughness: 0.45, metalness: 0.55 },
  pdis:     { color: 0xeceae3, roughness: 0.85 },
  pic:      { color: 0xe2ded6, roughness: 0.9 },
  eps:      { color: 0xf6f4ef, roughness: 0.95 },
  dubel:    { color: 0x7d878f, roughness: 0.45, metalness: 0.6 },
  steel:    { color: 0xa9b3bb, roughness: 0.42, metalness: 0.6 },
  post:     { color: 0x87929b, roughness: 0.45, metalness: 0.6 },
  box:      { color: 0x6f7a83, roughness: 0.45, metalness: 0.55 },
  kasa:     { color: 0xf4f3ef, roughness: 0.6 },
  door:     { color: 0xd6c6aa, roughness: 0.65 },
  pvc:      { color: 0x383e42, roughness: 0.4, metalness: 0.1 },      // antrasit gri PVC (RAL 7016; Lokman 26.10.2026)
  glass:    { color: 0x9cc3dc, roughness: 0.05, metalness: 0.1, transparent: true, opacity: 0.38 },
  cdoor:    { color: 0x3e464e, roughness: 0.45, metalness: 0.35 },
  ckapi_ahsap: { color: 0xb06a34, roughness: 0.6 },
  ckapi_cita:  { color: 0x8a4c22, roughness: 0.6 },                // TASLAK: çelik kapının MDF paneli ve pervazı (kesit resmindeki ahşap)
  ckapi_krom:  { color: 0xdfe3e6, roughness: 0.35, metalness: 0.3 },  // TASLAK: kol, rozet, eşik
  truss:    { color: 0xb3bcc3, roughness: 0.4, metalness: 0.6 },
  betopan:  { color: 0xc6c9c8, roughness: 0.9 },
  tomega:   { color: 0x9fb0bc, roughness: 0.4, metalness: 0.6 },
  asik:     { color: 0xbac3ca, roughness: 0.38, metalness: 0.65 },
  fuga:     { color: 0x7f8486, roughness: 0.95 },
  alcipan:  { color: 0xf2f1ec, roughness: 0.9 },
  alcipan_y:{ color: 0xc3d7bc, roughness: 0.9 },
  boardex:  { color: 0xd7d4cb, roughness: 0.92 },
  izocam:   { color: 0xe3c158, roughness: 1.0 },
  roof:    { color: 0x4b535b, roughness: 0.5, metalness: 0.4 },
  kopuk:    { color: 0xeccf6e, roughness: 0.95, polygonOffset: true, polygonOffsetFactor: 2, polygonOffsetUnits: 2 },   // poliüretan (sarı); üst sacın altında kalır (derinlik çakışması yok)
  ridge:    { color: 0x3f464d, roughness: 0.5, metalness: 0.45 },
  trim:     { color: 0x474f57, roughness: 0.55, metalness: 0.4 },
  gutter:   { color: 0x3f464e, roughness: 0.45, metalness: 0.4 },
  damla:    { color: 0xc8261e, roughness: 0.5, metalness: 0.3 },
  osb:      { color: 0xc9a46b, roughness: 0.95 },
  nem:      { color: 0x5b7fa6, roughness: 0.7 },
  bitum:    { color: 0x1b1b1d, roughness: 0.55 },   // kubbenin bitüm izolasyonu: siyah, fırçayla sürülür (BK-118)
  shingle:  { color: 0x4b535b, roughness: 0.95 },   // yaprak shingle (antrasit, mat); `golge`: yaprakların arasında ve gölge bandında görünen zemin (BK-109)
  golge:    { color: 0x1c2024, roughness: 0.95 },   // sundurmanın Z damlalığı kırmızı (Lokman, 20.11.2026 23:15: "evet kırmızı olarak görünsün")
};
Object.entries(D.palet || {}).forEach(([k, c]) => { if (BASE[k]) BASE[k] = { ...BASE[k], color: c, metalness: Math.min(BASE[k].metalness || 0, D.palet_metal ?? 0.15) }; });   // parça türü renk tablosu (kurallar/rehber/renkler.json; BK-105, D-197): bütün rehberlerde aynı
Object.entries(D.renk || {}).forEach(([k, c]) => { BASE[k] = { ...BASE[k], color: c }; });   // eve ait renk (ör. beyaz PVC)
const HL = new THREE.Color(0xf0a020);
const matCache = new Map();
const stepMats = Array.from({ length: N + 1 }, () => []);
function mat(key, step) {
  const id = key + '|' + step;
  if (!matCache.has(id)) {
    const m = new THREE.MeshStandardMaterial(BASE[key]); m.name = key;
    m.emissive = HL.clone(); m.emissiveIntensity = 0;
    m.userData.canli = m.color.clone(); m.userData.soluk = m.color.clone().lerp(new THREE.Color(0xffffff), D.soluk || 0);   // önceki adımların soluk rengi (BK-105)
    matCache.set(id, m); stepMats[step].push(m);
  }
  return matCache.get(id);
}
/* Dış Renkler sekmesi (BK-139, D-242; `kurallar/rehber/dis_renkler.json`): boyanan yüzeyin malzemesi ayrı bir kopyadır; adı, yeri ve
   rengi aynı kalır (iz değişmez), sekmede seçilen renk yalnız bu kopyalara işlenir. Sekme kapalıysa (`D.dis_renkler` yok) `mat` ile aynı. */
const DR = D.dis_renkler || null, boyaMats = [];
function matB(key, step) {
  if (!DR) return mat(key, step);
  const id = key + '|' + step + '|boya';
  if (!matCache.has(id)) {
    const m0 = mat(key, step), m = m0.clone();
    m.userData = { ...m0.userData, canli: m0.userData.canli.clone(), soluk: m0.userData.soluk.clone(), boya: key, std: m0.userData.canli.clone() };
    matCache.set(id, m); stepMats[step].push(m); boyaMats.push(m);
  }
  return matCache.get(id);
}
const odaIci = (x, y) => D.rooms.some(r => (r.rects || []).some(([a, b, c, d]) => x > a && x < c && y > b && y < d));   // nokta bir odanın içinde mi (değilse dışarısı ya da veranda)

/* ---------- Yardımcılar ---------- */
function mesh(geo, m, shadow = true) { const o = new THREE.Mesh(geo, m); o.castShadow = shadow; o.receiveShadow = true; return o; }
// Paftadaki dikdörtgen (cm) + yükseklik aralığı → kutu
function bp(x0, x1, y0, y1, h0, h1, m) {
  const o = mesh(new THREE.BoxGeometry((x1 - x0) / 100, (h1 - h0) / 100, (y1 - y0) / 100), m);
  o.position.set(X((x0 + x1) / 2), (h0 + h1) / 200, Z((y0 + y1) / 2));
  return o;
}
// Paftadaki çokgen (cm) + yükseklik aralığı → gövde (plana açılı duran parça: kubbenin alt çerçevesi)
function pp(P, h0, h1, m) {
  const sh = new THREE.Shape(); P.forEach(([x, y], i) => i ? sh.lineTo(X(x), -Z(y)) : sh.moveTo(X(x), -Z(y))); sh.closePath();
  const o = mesh(new THREE.ExtrudeGeometry(sh, { depth: (h1 - h0) / 100, bevelEnabled: false }), m);
  o.rotation.x = -Math.PI / 2; o.position.y = h0 / 100;
  return o;
}
// Yerel çerçeve: yerel x = u yönü (plan), yerel z = (u.y, −u.x) yönü, y yukarı; O plan noktası (cm)
function cerceve(r, ox, oy) { const g = new THREE.Group(); g.rotation.y = r; g.position.set(X(ox), 0, Z(oy)); return g; }
function lb(s0, s1, h0, h1, z0, z1, m) {   // yerel kutu (cm)
  const o = mesh(new THREE.BoxGeometry(Math.abs(s1 - s0) / 100, Math.abs(h1 - h0) / 100, Math.abs(z1 - z0) / 100), m);
  o.position.set((s0 + s1) / 200, (h0 + h1) / 200, (z0 + z1) / 200); return o;
}
// Gönye (BK-99, D-187): iki saçak hattı köşede buluşunca (köşe kırması) parça köşedeki ucunda 45° kesilir, öteki hattın parçasına değer.
// `o` hat çerçevesinin çocuğu; `zc` köşenin yerel z'si, `xA` alnın yerel x'i (m); `yon` +1: hat köşede +z ucunda biter. Alından dışarıdaki
// nokta o kadar uzar, içerideki o kadar kısalır.
function gonyele(o, zc, yon, xA) {
  o.updateMatrix();
  const p = o.geometry.attributes.position, v = new THREE.Vector3();
  for (let i = 0; i < p.count; i++) {
    v.fromBufferAttribute(p, i).applyMatrix4(o.matrix);
    if (Math.abs(v.z - zc) < 1e-5) p.setZ(i, p.getZ(i) + yon * (v.x - xA));
  }
  p.needsUpdate = true; o.geometry.computeVertexNormals(); o.geometry.computeBoundingBox(); o.geometry.computeBoundingSphere();
}
const MAKAS_KAL = 8;   // cm: makasın duvar boyunca kalınlığı (üretim çiziminde C kesit, sırt 80 mm); kulaklı H'nın U kulağının iç açıklığı da budur
function lc(s1, h1, s2, h2, m, d = CH, w = MAKAS_KAL) {   // yerel çubuk, s–h düzleminde (makas)
  const len = Math.hypot(s2 - s1, h2 - h1);
  const o = mesh(new THREE.BoxGeometry(len / 100, d / 100, w / 100), m);
  o.position.set((s1 + s2) / 200, (h1 + h2) / 200, 0); o.rotation.z = Math.atan2(h2 - h1, s2 - s1); return o;
}
// Makasın üst başlığı, uçları düşey kesik (D-212 anahtarlı ev; Lokman, 8.12.2026 07:20:51 UTC: "makaslar saçak sacının dışına çıkıyor gibi
// iç içe geçme olmamalı"): eğime dik kesik kutunun üst köşesi makasın ucundan dışarı taşıyordu (18,2°'de 0,7 cm), saçak sacının alnını
// delip geçiyordu. Başlık makasın ucunda düşey kesilir: s1 ve s2 düşey çizgileri arasında, merkez çizgisinin ± `d / 2 / cos` kadar üstü ve altı.
function lcDus(s1, h1, s2, h2, m, d = CH, w = MAKAS_KAL) {
  if (!D212) return lc(s1, h1, s2, h2, m, d, w);
  const v = d / 2 * Math.hypot(s2 - s1, h2 - h1) / Math.abs(s2 - s1), sh = new THREE.Shape();
  sh.moveTo(s1 / 100, (h1 - v) / 100); sh.lineTo(s2 / 100, (h2 - v) / 100); sh.lineTo(s2 / 100, (h2 + v) / 100); sh.lineTo(s1 / 100, (h1 + v) / 100); sh.closePath();
  const gm = new THREE.ExtrudeGeometry(sh, { depth: w / 100, bevelEnabled: false }); gm.translate(0, 0, -w / 200);
  return mesh(gm, m);
}
// Sac profil kesiti: orta çizgiden kalınlık verilir (cm). Ölçüler Lokman'ın el çizimi, sac 1 mm.
function thick(pts, t) {
  const n = pts.length, A = [], B = [];
  const nrm = (a, b) => { const dx = b[0] - a[0], dy = b[1] - a[1], l = Math.hypot(dx, dy); return [-dy / l, dx / l]; };
  for (let i = 0; i < n; i++) {
    let v;
    if (i === 0) v = nrm(pts[0], pts[1]); else if (i === n - 1) v = nrm(pts[n - 2], pts[n - 1]);
    else { const a = nrm(pts[i - 1], pts[i]), b = nrm(pts[i], pts[i + 1]); let mx = a[0] + b[0], my = a[1] + b[1]; const ml = Math.hypot(mx, my); mx /= ml; my /= ml; const k = 1 / (mx * a[0] + my * a[1]); v = [mx * k, my * k]; }
    A.push([pts[i][0] + v[0] * t / 2, pts[i][1] + v[1] * t / 2]); B.push([pts[i][0] - v[0] * t / 2, pts[i][1] - v[1] * t / 2]);
  }
  const sh = new THREE.Shape();
  A.concat(B.reverse()).forEach(([u, v], i) => i ? sh.lineTo(u / 100, v / 100) : sh.moveTo(u / 100, v / 100));
  sh.closePath(); return sh;
}
// Aşık: kesit kural tablosundan (`asik.kesit_mm`: dosyadaki çizimin dış çizgisi, mm). Sacın ekseni: y, 1 mm'lik sacın yarısı kadar içeride.
const ASIK_EKSEN = ASIK.kesit_mm.map(([x, y]) => [x / 10, SAC / 2 + y / 10 * (1 - SAC / ASIK_YUK)]);
const OMEGA_UP = thick(ASIK_EKSEN, SAC);
const ASIK_MODEL_YARI = 4.35, ASIK_KAY = ASIK.taban_mm / 20 - ASIK_MODEL_YARI;   // kimlik kartlı modelin aşığı 87 mm; fark kadar uç sıralar içeri alınır
// Tavan omegası: genişlik 110, üst 65, yükseklik 35 mm; kanatlar makas alt başlığına, şapka aşağı
const OMEGA_DN = thick([[-5.5, -0.05], [-3.25, -0.05], [-3.25, -3.45], [3.25, -3.45], [3.25, -0.05], [5.5, -0.05]], SAC);
function omegaGeo(len, down) { return new THREE.ExtrudeGeometry(down ? OMEGA_DN : OMEGA_UP, { depth: len / 100, bevelEnabled: false }); }
// Çokgen yardımcıları (çatı yüzü yerel s–t düzleminde)
const alan = P => P.reduce((a, p, i) => { const q = P[(i + 1) % P.length]; return a + p[0] * q[1] - q[0] * p[1]; }, 0) / 2;
function kirp(P, C) {   // P'yi dışbükey C ile kırp (C saat yönünün tersine)
  let out = P;
  for (let i = 0; i < C.length && out.length; i++) {
    const a = C[i], b = C[(i + 1) % C.length], inp = out; out = [];
    const f = p => (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0]);
    for (let j = 0; j < inp.length; j++) {
      const p = inp[j], q = inp[(j + 1) % inp.length], fp = f(p), fq = f(q);
      if (fp >= -1e-7) out.push(p);
      if ((fp >= -1e-7) !== (fq >= -1e-7)) { const k = fp / (fp - fq); out.push([p[0] + (q[0] - p[0]) * k, p[1] + (q[1] - p[1]) * k]); }
    }
  }
  return out.length >= 3 && Math.abs(alan(out)) > 1 ? out : null;
}
function aralik(P, i, v) {   // çokgenin i. koordinatı = v doğrusundaki öbür koordinat aralığı
  const o = 1 - i, xs = [];
  for (let j = 0; j < P.length; j++) {
    const p = P[j], q = P[(j + 1) % P.length];
    if (p[i] !== q[i] && (p[i] - v) * (q[i] - v) <= 0) xs.push(p[o] + (q[o] - p[o]) * (v - p[i]) / (q[i] - p[i]));
  }
  return xs.length >= 2 ? [Math.min(...xs), Math.max(...xs)] : null;
}
const dikd = (s0, s1, t0, t1) => [[s0, t0], [s1, t0], [s1, t1], [s0, t1]];
const ccw = P => alan(P) < 0 ? P.slice().reverse() : P;
function levha(P, n0, n1, m) {   // s–t çokgeni, eğime dik n0…n1 kalınlığında
  const sh = new THREE.Shape(); P.forEach(([s, t], i) => i ? sh.lineTo(s / 100, t / 100) : sh.moveTo(s / 100, t / 100)); sh.closePath();
  const o = mesh(new THREE.ExtrudeGeometry(sh, { depth: (n1 - n0) / 100, bevelEnabled: false }), m);
  o.rotation.x = Math.PI / 2; o.position.y = n1 / 100; return o;
}
// Çatı birleşimi (BK-100, D-189): vadi hattında iki yüzün katmanları birbirine girmesin diye yüzün s–t çokgeni, iki yüzün ters mahya altı
// (TM0) düzlemlerinin kesiştiği hattan geçen düşey düzlemde kesilir. Katman eğime dik kalınlaşır (n1'e kadar): üst kenarı düşey düzlemi
// geçmesin diye çokgen n1 · sin kadar geride kalır. `duvar`: hattın bittiği kalkan duvarının dış yüzünde de kesilir. Anahtarsız yüzde Q aynen döner.
function vadiKirp(Y, Q, n1, duvar) {
  if (!Q || !Y.vadi_komsu) return Q;
  const K = YUZ[Y.vadi_komsu], BIG = 1e4, yari = (A, m) => { const u = [-m[1], m[0]];
    return ccw([[A[0] - u[0] * BIG, A[1] - u[1] * BIG], [A[0] + u[0] * BIG, A[1] + u[1] * BIG], [A[0] + (u[0] + m[0]) * BIG, A[1] + (u[1] + m[1]) * BIG], [A[0] + (m[0] - u[0]) * BIG, A[1] + (m[1] - u[1]) * BIG]].map(Y.yerel)); };
  const pay = m => Math.max(0, n1 * Y.R.sin * (m[0] * Y.d[0] + m[1] * Y.d[1])) + 0.02;
  // g(x, y) = Y'nin TM0 düzlemi − komşunun TM0 düzlemi (yükseklik farkı); g ≥ 0 Y'nin yanı
  const gx = Y.d[0] * Y.R.tan - K.d[0] * K.R.tan, gy = Y.d[1] * Y.R.tan - K.d[1] * K.R.tan, gl = Math.hypot(gx, gy), m = [gx / gl, gy / gl];
  const g0 = -(Y.E[0] * Y.d[0] + Y.E[1] * Y.d[1]) * Y.R.tan + (K.E[0] * K.d[0] + K.E[1] * K.d[1]) * K.R.tan + TM0 * (1 / Y.R.cos - 1 / K.R.cos);
  const c = pay(m) - g0 / gl;
  Q = kirp(Q, yari([m[0] * c, m[1] * c], m));
  if (Q && duvar && Y.vadi_duvar) { const [xw, out] = Y.vadi_duvar, md = [out, 0]; Q = kirp(Q, yari([xw + out * pay(md), 0], md)); }
  return Q;
}
/* Sac parçaları (BK-109, D-200; Lokman, 2.12.2026): kesit ve yer sayıları kural kaydından (D.sac ← `kurallar/rehber/sac_parcalari.json`).
   Vadi kenarı: ters mahyanın her kenarında metal tahta durur; trapez sac tahtanın üstüne oturur ve vadiye taşar. */
const SACP = D.sac || null;
function yariKirp(P, f) {   // s–t çokgeninin f[0] · s + f[1] · t + f[2] ≥ 0 yanı
  if (!P) return null;
  const out = [], g = p => f[0] * p[0] + f[1] * p[1] + f[2];
  for (let j = 0; j < P.length; j++) {
    const p = P[j], q = P[(j + 1) % P.length], gp = g(p), gq = g(q);
    if (gp >= -1e-7) out.push(p);
    if ((gp >= -1e-7) !== (gq >= -1e-7)) { const k = gp / (gp - gq); out.push([p[0] + (q[0] - p[0]) * k, p[1] + (q[1] - p[1]) * k]); }
  }
  return out.length >= 3 && Math.abs(alan(out)) > 0.01 ? out : null;
}
const dogru = (f, s, t) => f[0] * s + f[1] * t + f[2];
// Yüzün vadi kenarı: d = vadi hattından yüzün içine uzaklık (cm, yüz düzleminde). W ters mahyanın kanadı; metal tahta dI…dO arasında;
// trapez sac dS'de biter (tahtadan vadiye `trapez_tasma_cm` taşar) ve dO'ya kadar tahtanın üstündedir (YUK kadar yukarıda), sonra dK'ya kadar
// aşıkların üstüne iner. Kalkan duvarının dibinde (damlalığın altında) ve alın sacının altında sac yükselmez; tahta ve kenar kıvrımı oradan önce biter (gösterim).
// BK-117 (D-212) (08:27 kart): vadinin yükselen sac şeridinde (vadi çizgisinden dK'ya kadar) üstteki sac parçası (damlalık, alın sacının üst kanadı) YUK kadar yukarıda durur.
// g: parçanın grubu; d0: şeridin başladığı uzaklık (alın sacında kesim çizgisi dS, damlalıkta 0); ek: ek kesme düzlemleri (asıl için kesişim, kopya için ayrı ayrı)
function vadiDuzlem(Y, d) { const [p, q] = Y.dere, el = Math.hypot(q[0] - p[0], q[1] - p[1]); let n = [-(q[1] - p[1]) / el, (q[0] - p[0]) / el];
  const cen = Y.poly.reduce((a, v) => [a[0] + v[0] / Y.poly.length, a[1] + v[1] / Y.poly.length], [0, 0]); if ((cen[0] - p[0]) * n[0] + (cen[1] - p[1]) * n[1] < 0) n = [-n[0], -n[1]];
  return new THREE.Plane(new THREE.Vector3(n[0], 0, -n[1]), (n[0] * D.dis[0] / 2 + n[1] * D.dis[1] / 2 - (p[0] * n[0] + p[1] * n[1] + d)) / 100); }   // vadiden d cm ve ötesi kalır
function matKopya(m) { const c = m.clone(); c.userData = { ...m.userData, canli: m.userData.canli.clone(), soluk: m.userData.soluk.clone() }; c.side = THREE.DoubleSide;
  const L = Object.values(stepMats).find(l => l.includes(m)); if (L) L.push(c); return c; }
// mod yok: parça şeritte bütünüyle yukarı (damlalık); 'ust': asıl dS'den sonra durur, üstüne yükselmiş kopya (alın sacı); 'kes': yalnız açılı kesim (C kapama)
function vadiBindir(Y, g, d0, mod) { const VK = vadiKenari(Y); if (!VK) return; if (renderer) renderer.localClippingEnabled = true;
  // şerit: vadi çizgisinden d0…dK uzakta ve vadi parçasının boyunca (uçlardan 40 cm taşar); düzlemler sonsuz olduğundan dört yandan sınırlanır
  const [p, q] = Y.dere, el = Math.hypot(q[0] - p[0], q[1] - p[1]), u = [(q[0] - p[0]) / el, (q[1] - p[1]) / el], SRT_UZ = 40;
  const boyu = (c, yon) => new THREE.Plane(new THREE.Vector3(yon * u[0], 0, -yon * u[1]), yon * (u[0] * D.dis[0] / 2 + u[1] * D.dis[1] / 2 - (p[0] * u[0] + p[1] * u[1] + c)) / 100);   // yon 1: c'den ötesi kalır
  const HDV = mod ? 0 : 8, dK = VK.dK + HDV, dO = VK.dO + HDV;   // damlalık hadvenin eni kadar erken yükselir: hadve eni boyunca en büyük yükselmeyle kalkar (`yukEn`)
  const ic = [vadiDuzlem(Y, dK).negate(), vadiDuzlem(Y, d0 === null ? -1 : d0), boyu(-SRT_UZ, 1), boyu(el + SRT_UZ, -1)];   // şeridin içi (kopya için)
  // üst kanat ve tırnak (`ustKanat`) şeritte bütünüyle yukarı alınır: yükselen sac asıl parçanın içine girmez (M-17: değer, girmez)
  const disOf = tam => [tam ? ic[0] : ic[1].clone().negate(), vadiDuzlem(Y, -60), ic[2], ic[3]].map(pl => pl.clone().negate()), dis = disOf(!mod), disK = disOf(true), ms = []; g.traverse(o => { if (o.isMesh && !o.userData.vadiDisi) ms.push(o); });   // asıl parça vadinin öte yanında 60 cm'ye kadar da kesilir; aşağı bükülen kapak (BK-116) vadiyle yükselmez
  // BK-157 (D-267; `D.alin_surekli`, yalnız 63 m²): alın sacı da damlalık gibi basamak yapmaz (Lokman, 20.12.2026 06:36:40 UTC: "alın sacı burada
  // kırılıyor"): yükselen bandın sonunda (dO…dK) sacla birlikte eğimle iner; üst kanadında açıklık kalmaz. Anahtarsız evde bant sonunda basamak.
  const rampa = !mod || (mod === 'ust' && D.alin_surekli);
  ms.forEach(o => { if (mod !== 'kes') { const c = o.clone(); c.material = matKopya(o.material); c.material.clippingPlanes = ic;
    const w = new THREE.Group(); w.userData.vadiKopya = true; w.position.copy(new THREE.Vector3(0, VK.YUK / Y.R.cos / 100, 0).applyQuaternion(o.parent.getWorldQuaternion(new THREE.Quaternion()).invert())); w.add(c); o.parent.add(w);
    if (rampa) {   // damlalık basamak yapmaz (Lokman 6.12.2026 15:55): sacın yükseldiği bantta (dO…dK) sacla birlikte eğimle çıkar; düz kopya dO'da biter
      c.material.clippingPlanes = [vadiDuzlem(Y, dO).negate(), ic[1], ic[2], ic[3]];
      const r = o.clone(); r.material = matKopya(o.material); r.material.clippingPlanes = [ic[0], vadiDuzlem(Y, dO), ic[2], ic[3]];
      const pl = vadiDuzlem(Y, 0), A = VK.YUK / Y.R.cos / 100 / (dK - dO), P = o.parent.matrixWorld;
      const S = new THREE.Matrix4().set(1, 0, 0, 0, -100 * A * pl.normal.x, 1, -100 * A * pl.normal.z, A * (dK - 100 * pl.constant), 0, 0, 1, 0, 0, 0, 0, 1);
      const wr = new THREE.Group(); wr.userData.vadiKopya = true; wr.matrixAutoUpdate = false; wr.matrix.copy(P.clone().invert().multiply(S).multiply(P)); wr.add(r); o.parent.add(wr); } }
    o.material = matKopya(o.material); o.material.clippingPlanes = (mod === 'ust' && o.userData.ustKanat) ? disK : dis; o.material.clipIntersection = true; });   // asıl: yalnız şeridin içi kesilir
}
// Ucu bir vadinin ucuna dayanan kalkan kenarı: o vadinin, kalkanla aynı çatıdaki yüzleri (K: rake; ot: kalkan kenarının o'su).
// Yalnız vadinin o ucu bir dereye dökülüyorsa (63 m² evde veranda deresi): iki kalkanın buluştuğu deresiz dış köşede alın sacı kesilmez.
function dereUcu(v) { return ((D.dere || {}).hatlar || []).some(h => { if (h.alt !== undefined) return false; const e = h.yon === 'x' ? 1 : 0;
    return Math.abs(v[e] - h.kenar) < 3 && v[1 - e] > Math.min(h.a0, h.a1) - 1 && v[1 - e] < Math.max(h.a0, h.a1) + 1; }); }
function kalkanVadisi(G, K, ot) { if (!D212) return []; const uc = [K.plan(-K.Ls / 2, ot), K.plan(K.Ls / 2, ot)], yk = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]), derede = dereUcu;
  return Object.values(YUZ).filter(Y => Y.dere && Y.R === G.R && vadiKenari(Y) && Y.dere.some(v => derede(v) && Math.min(yk(uc[0], v), yk(uc[1], v)) <= 5)); }
function vadiKenari(Y) {
  if (Y.vk !== undefined) return Y.vk;
  if (!Y.dere || !SACP) return (Y.vk = null);
  const TMK = SACP.ters_mahya, MT = SACP.metal_tahta, KV = SACP.kaplama_vadi;
  const p1 = Y.yerel(Y.dere[0]), p2 = Y.yerel(Y.dere[1]), e = [p2[0] - p1[0], p2[1] - p1[1]], el = Math.hypot(...e), u = [e[0] / el, e[1] / el];
  const cen = Y.P.reduce((a, p) => [a[0] + p[0] / Y.P.length, a[1] + p[1] / Y.P.length], [0, 0]);
  let nv = [-u[1], u[0]]; if ((cen[0] - p1[0]) * nv[0] + (cen[1] - p1[1]) * nv[1] < 0) nv = [-nv[0], -nv[1]];
  const dF = [nv[0], nv[1], -(nv[0] * p1[0] + nv[1] * p1[1])];
  const W = TMK.kanat_cm, dI = W - MT.icte_cm, dO = dI + MT.govde_cm, dS = dI - MT.trapez_tasma_cm, dK = dO + KV.yukselme_boyu_cm;
  const B = AH + OSBK, UST = B + (D212 && OSBK ? SAC : 0) + MT.kanat_cm, YUK = UST + 0.02 - TR0;   // OSB'li çatıda saçak sacının kıvrımı kadar yukarıda (BK-117): iç kanat kısalmaz
  // yükselme payları: her biri s–t'de doğrusal; ≥ 1 tam yükselme, ≤ 0 yükselme yok. İlki vadiden uzaklaştıkça iniş; sonrakiler sınırlar
  const F = [[-dF[0] / (dK - dO), -dF[1] / (dK - dO), (dK - dF[2]) / (dK - dO)]];
  if (Y.vadi_duvar) { const [xw, out] = Y.vadi_duvar, G = D212 ? 1 : KV.gecis_cm, BND = D212 ? 12.7 : KV.duvar_bandi_cm; F.push([out * Y.R.cos * Y.d[0] / G, out * Y.d[1] / G, (out * (Y.E[0] - xw) - BND) / G]); }   // BK-117 (D-212): sac damlalığın kolunun altında düz, hemen sonra tahtanın üstüne çıkar
  // Alın sacı takılan kalkanda (`Y.alin`) sac alın sacının altında yükselmez: üst kanadın ve tırnağın örttüğü şeridin sonuna (ALIN_ORTER; 4.12.2026'ya
  // kadar kenar hadvesinin iç tabanına) kadar düz kalır, sonra `gecis_cm`
  // içinde tahtanın üstüne çıkar; tahta ve kenar kıvrımı oradan önce biter (BK-109; M-17: kalkan kenarında parçalar değer, girmez).
  const nD = F.length;   // buraya kadarki sınırlar parçanın gerçek boyunu da kısaltır; alın sacı sınırı yalnız gösterimi (kart yazısındaki boy değişmez)
  // BK-117 (D-212): vadinin dereye dökülen ucu bu kalkanın ucundaysa alın sacı sacın üstüne biner (sınır yok); öteki kalkanlarda sınır durur (M-17)
  const FA = [];
  const KM = [];   // `rehber.vadi_tepesi`: tahtanın gösterim sınırları (mahya kanadı; alın sacının altında sacın yükselmediği şerit)
  (Y.alin || []).forEach(v => {
    const tA = w => Y.eksen === 'y' ? Y.tOf(Y.E[0], w) : Y.tOf(w, Y.E[1]), tk = tA(v), sg = Math.sign(tA((Y.serit.bas + Y.serit.son) / 2) - tk) || 1, G = D212 ? 1 : KV.gecis_cm;
    if (D212 && Y.dere.some(p => dereUcu(p) && Math.abs(Y.yerel(p)[1] - tk) <= 10)) return;
    (D212 ? FA : F).push([0, sg / G, (-sg * tk - Math.max(RIB_KENAR + RIB_TABAN / 2, ALIN_ORTER)) / G]);
  });
  if (D212) { F.length = 1; FA.forEach(f => { F.push(f); KM.push([f[0], f[1], f[2] - 1]); }); }   // BK-117 (D-212) (Lokman 6 Aralık 08:27 kart): sac her yerde tahtanın üstüne çıkar; damlalık ve alın sacı üstüne biner
  // `rehber.vadi_tepesi: "mahya_altinda"` (37 m²; Lokman, 16 Aralık 2026 19:07:26 UTC): vadi bu yüzün kendi mahyasında bitiyorsa sac mahyanın
  // kanadının altında yükselmez; tahta ve kenar kıvrımı kanattan 1 cm önce biter (mahyadan dışarı çıkmaz). Gösterim; kart yazısındaki boy aynı.
  let FM = null;
  if (D.vadi_tepesi === 'mahya_altinda') { const sR = Math.max(...Y.P.map(p => p[0]));
    if ([p1, p2].some(p => Math.abs(p[0] - sR) < 1)) { FM = [-1, 0, sR - D.kaplama.mahya_kanat - 1]; F.push(FM); KM.push([FM[0], FM[1], FM[2] - 1]); } }
  else KM.length = 0;
  const yuk = (s, t) => YUK * Math.min(1, Math.max(0, Math.min(...F.map(f => dogru(f, s, t)))));
  // kırım çizgileri: payın doğrusallığının bozulduğu yerler (her pay = 1, = 0; iki payın eşitliği)
  const kirim = [];
  F.forEach((f, i) => { kirim.push([f[0], f[1], f[2] - 1], f); F.slice(i + 1).forEach(g => kirim.push([f[0] - g[0], f[1] - g[1], f[2] - g[2]])); });
  const cizgi = kirim.filter(g => Math.hypot(g[0], g[1]) > 1e-9);
  // hadvenin eni boyunca (t: ta…tb) en büyük yükselme: hadveye koşut kırım çizgisinde hadvenin tabanı sacın altına inmesin, metal tahtaya girmesin
  const yukEn = (s, ta, tb) => Math.max(yuk(s, ta), yuk(s, tb), ...cizgi.filter(g => Math.abs(g[1]) > 1e-9).map(g => -(g[0] * s + g[2]) / g[1]).filter(v => v > ta && v < tb).map(v => yuk(s, v)));
  const bol = Q => cizgi.reduce((L, g) => L.flatMap(P => [yariKirp(P, g), yariKirp(P, [-g[0], -g[1], -g[2]])].filter(Boolean)), Q ? [Q] : []);
  const tam = (Q, n) => F.slice(1, n).reduce((P, f) => P && yariKirp(P, [f[0], f[1], f[2] - 1]), Q);   // sınırların dışı: tahtanın ve kenar kıvrımının durduğu yer (n: yalnız ilk n sınır)
  const bant = (d0, d1, n1, PV) => { const L = 60, uc = (q, sg, d_) => [q[0] + sg * u[0] * L + nv[0] * d_, q[1] + sg * u[1] * L + nv[1] * d_];
    return vadiKirp(Y, kirp(PV || Y.P, ccw([uc(p1, -1, d0), uc(p2, 1, d0), uc(p2, 1, d1), uc(p1, -1, d1)])), n1, true); };
  return (Y.vk = { dF, el, W, dI, dO, dS, dK, B, UST, YUK, yuk, yukEn, cizgi, bol, tam, bant, KM, nD: D212 ? 1 : nD, nDD: nD });
}
function kaldir(o, yuk) {   // yüz çerçevesindeki parçayı (x = s, z = t) noktasına göre eğime dik yükseltir; dönüşü geometriye işler
  o.updateMatrix(); o.geometry.applyMatrix4(o.matrix); o.position.set(0, 0, 0); o.rotation.set(0, 0, 0); o.updateMatrix();
  const p = o.geometry.attributes.position;
  for (let i = 0; i < p.count; i++) p.setY(i, p.getY(i) + yuk(p.getX(i) * 100, p.getZ(i) * 100) / 100);
  p.needsUpdate = true; o.geometry.computeVertexNormals(); o.geometry.computeBoundingBox(); o.geometry.computeBoundingSphere(); return o;
}
function supur(K, m) {   // kesit halkalarından (her biri aynı sayıda [x, y, z], m; dışbükey) kapalı katı; yüzler dışa bakar
  const V = [], n = K[0].length, uc = (a, b, c) => V.push(...a, ...b, ...c), son = K[K.length - 1];
  for (let k = 0; k + 1 < K.length; k++) for (let j = 0; j < n; j++) { const a = K[k][j], b = K[k][(j + 1) % n], c = K[k + 1][(j + 1) % n], d = K[k + 1][j]; uc(a, b, c); uc(a, c, d); }
  for (let j = 1; j + 1 < n; j++) { uc(K[0][0], K[0][j + 1], K[0][j]); uc(son[0], son[j], son[j + 1]); }
  let hacim = 0;
  for (let i = 0; i < V.length; i += 9) hacim += V[i] * (V[i + 4] * V[i + 8] - V[i + 5] * V[i + 7]) - V[i + 1] * (V[i + 3] * V[i + 8] - V[i + 5] * V[i + 6]) + V[i + 2] * (V[i + 3] * V[i + 7] - V[i + 4] * V[i + 6]);
  if (hacim < 0) for (let i = 0; i < V.length; i += 9) for (let q = 0; q < 3; q++) { const t = V[i + 3 + q]; V[i + 3 + q] = V[i + 6 + q]; V[i + 6 + q] = t; }
  const geo = new THREE.BufferGeometry(); geo.setAttribute('position', new THREE.Float32BufferAttribute(V, 3)); geo.computeVertexNormals(); return mesh(geo, m);
}

/* ---------- Parçalar ---------- */
const groups = [null];
for (let s = 1; s <= N; s++) { const g = new THREE.Group(); scene.add(g); groups.push(g); }
const parts = [];
function add(step, obj, order, info, anim) {
  obj.userData.info = info;
  groups[step].add(obj);
  parts.push({ obj, step, order, y: obj.position.y, anim });
}
const ROOM = Object.fromEntries(D.rooms.map(r => [r.id, r]));
// Adımı olan odalar (BK-97, D-181): `step` yazmayan oda (duvarları önceki odalarla kurulan hol) adı, alanı ve tavanıyla kalır; adımı yoktur.
const ODALAR = D.rooms.filter(r => r.step !== undefined);
const roomName = id => ROOM[id] ? ROOM[id].ad : '';
const kart = (kod, ad) => kod ? D.cards[kod].ad : ad;
// Kartı modelde olan parçalar (aşık, omega, sac, dere, betopan, kaplama): verideki `kart_bag` (rol → kart kodu); 62 m²'de yok, kod boş kalır
const KB = r => (D.kart_bag && D.kart_bag[r]) || null;
// İç duvar kalınlığının liste adı ("60'lık" / "100'lük"; liste üretecinin kuralıyla, veriden); 62 m²'nin verisinde yok, orada 60'lık
const IC_KAL = M.ic_kal || "60'lık";
const kartSat = kod => kod ? [['Kart ölçüsü', D.cards[kod].olcu], ['IFC', D.cards[kod].ifc ? `${D.cards[kod].ifc.sinif} · ${D.cards[kod].ifc.alt_tur}` : '—']] : [];

// Zemin (veranda dahil)
const plak = bp(D.zemin[0], D.zemin[1], D.zemin[2], D.zemin[3], -12, 0, mat('concrete', 0));
scene.add(plak);
/* İE-15 K6 · Ön onay sayfası evin altında (Lokman, 5 Kasım 2026 00:53, TK-01 rehberi): Motor'un A4 sayfası gerçek ölçekte, kat planı evin
   tam altına oturur; sayfa varken temel plak gizli. Görüntü ve yer `kagit.py`'den (`dxf_out.a4_cercevesi`); sayfasız rehberde null. */
const KAGIT = __KAGIT__;
if (KAGIT) {
  plak.visible = false;
  const img = new Image(), tex = new THREE.Texture(img);
  tex.colorSpace = THREE.SRGBColorSpace; tex.anisotropy = 16;
  img.onload = () => { tex.needsUpdate = true; };
  img.src = KAGIT.src;
  const [x0, x1] = KAGIT.x, [y0, y1] = KAGIT.y;
  const kagit = new THREE.Mesh(new THREE.PlaneGeometry((x1 - x0) / 100, (y1 - y0) / 100), new THREE.MeshStandardMaterial({ map: tex, roughness: 0.92 }));
  kagit.name = 'Ön onay sayfası'; kagit.rotation.x = -Math.PI / 2; kagit.position.set(X((x0 + x1) / 2), -0.002, Z((y0 + y1) / 2)); kagit.receiveShadow = true;
  scene.add(kagit);
}

/* 1 · Alt çerçeve */
// Eksenli alt çerçeve (`o: 'e'`; kubbenin duvarlarının altı, `ek.kubbe_alt_cercevesi`; kural tablosu `kubbe_alt_cercevesi`): eksenin
// yanında c0–c1 arası şerit (plan, cm). Uçları `kes` yarı düzlemleriyle kesilir: köşede açıortay (açılı kesim), düz duvarda açıklığın
// kenarı ve duvarın iç yüzü.
function altSerit(s, c0, c1) {
  const [[ax, ay], [bx, by]] = s.eksen, L = Math.hypot(bx - ax, by - ay), ux = (bx - ax) / L, uy = (by - ay) / L, nx = -uy, ny = ux, E = 4 * s.t;
  let P = [[ax - ux * E + nx * c0, ay - uy * E + ny * c0], [bx + ux * E + nx * c0, by + uy * E + ny * c0],
    [bx + ux * E + nx * c1, by + uy * E + ny * c1], [ax - ux * E + nx * c1, ay - uy * E + ny * c1]];
  s.kes.forEach(([kx, ky, kc]) => {
    const Q = [];
    P.forEach((p, j) => {
      const q = P[(j + 1) % P.length], dp = kx * p[0] + ky * p[1] - kc, dq = kx * q[0] + ky * q[1] - kc;
      if (dp >= 0) Q.push(p);
      if (dp * dq < 0) { const t = dp / (dp - dq); Q.push([p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t]); }
    });
    P = Q;
  });
  return P;
}
D.alt.forEach((s, i) => {
  const w = s.t + 0.6, a0 = s.a0 + 0.3, a1 = s.a1 - 0.3, m = mat('frame', AD.alt), o = new THREE.Group();
  const seg = (c0, c1, h0, h1) => o.add(s.o === 'e' ? pp(altSerit(s, c0, c1), h0, h1, m) : s.o === 'h' ? bp(a0, a1, c0, c1, h0, h1, m) : bp(c0, c1, a0, a1, h0, h1, m));
  seg(s.perp - w / 2, s.perp + w / 2, 0, 0.16);
  seg(s.perp - w / 2, s.perp - w / 2 + 0.16, 0, 2.7);
  seg(s.perp + w / 2 - 0.16, s.perp + w / 2, 0, 2.7);
  // iki kanadın ucunda içe ezme (sac malzeme dosyası › Alt Çerçeve; `alt_cerceve`)
  seg(s.perp - w / 2 + 0.16, s.perp - w / 2 + 0.16 + SAC, 2.7 - ALT_EZME, 2.7); seg(s.perp + w / 2 - 0.16 - SAC, s.perp + w / 2 - 0.16, 2.7 - ALT_EZME, 2.7);
  add(AD.alt, o, i, { kod: KB('alt_' + s.duvar), ad: s.duvar === 'dis' ? "100'lük alt çerçeve" : `${IC_KAL} alt çerçeve`, satir: [['Bu parça', `hat ${fmtc(s.a1 - s.a0)} cm` + (s.yer ? ` · ${s.yer}` : '')], ['Duvar', s.duvar === 'dis' ? 'dış' : 'iç'], ...(s.o === 'e' ? [['Kesim', 'uçları açılı kesilir (kubbenin köşeleri)']] : []), ['Liste', M.alt_liste[s.duvar]], ...kartSat(KB('alt_' + s.duvar))] });
});

/* Odalar: pano, H, köşe direği, çektirme U'su */
const PW = D.pencere;   // pencere ölçüsü → kart, ad, liste satırı, açılım (acilir | surgulu | vasistas | b180), karkas
const openTxt = op => !op ? null : op.kind === 'win' ? `Pencere ${op.size} · eşik ${op.s} cm` : op.kind === 'door_ext' ? `Dış kapı boşluğu ${Math.round(op.a1 - op.a0)} × ${op.top} · ${M.dis_kapi}` : M.ic_kapi_boslugu;
D.panels.forEach(p => {
  const [x0, y0, x1, y1] = p.rect, op = p.op, s = p.step, dvr = !!p.karkas || (!p.card && /DVR/.test(p.ad || ''));   // D-46: karkaslı kaplama duvar panosu
  const pm = mat(p.duvar === 'dis' ? 'pdis' : 'pic', s);
  const g = new THREE.Group();
  const along = p.o === 'h' ? [x0, x1] : [y0, y1];
  const em = mat(dvr ? 'frame' : 'eps', s), [c0, c1] = p.o === 'h' ? [y0, y1] : [x0, x1];
  // dış yüz: 0 → c0 tarafı, 1 → c1 tarafı (binanın ortasından uzak olan), -1 → iç duvar
  const disYuz = p.duvar !== 'dis' ? -1 : (p.o === 'h' ? (y0 + y1) / 2 < D.dis[1] / 2 : (x0 + x1) / 2 < D.dis[0] / 2) ? 0 : 1;
  const fgm = mat('fuga', s);
  const kat = (a0, a1, d0, d1, h0, h1, mm) => g.add(p.o === 'h' ? bp(a0, a1, d0, d1, h0, h1, mm) : bp(d0, d1, a0, a1, h0, h1, mm));
  const piece = (a0, a1, h0, h1, m) => {   // pres panel: 8 mm betopan + EPS + 8 mm betopan (DVR: betopan + çelik karkas + betopan)
    const aM = (along[0] + along[1]) / 2, boyali = c => DR && p.duvar === 'dis' && !(p.o === 'h' ? odaIci(aM, c) : odaIci(c, aM));   // betopanın önü oda değilse boyanır (dış yüz, verandaya bakan yüz)
    const L = m !== pm ? [[c0, c1, m]] : [[c0, c0 + 0.8, boyali(c0 - 20) ? matB('pdis', s) : pm, disYuz === 0], [c0 + 0.8, c1 - 0.8, em], [c1 - 0.8, c1, boyali(c1 + 20) ? matB('pdis', s) : pm, disYuz === 1]];
    L.forEach(([d0, d1, mm, fugali]) => {
      if (!fugali) { kat(a0, a1, d0, d1, h0, h1, mm); return; }
      let h = h0;   // dış betopan: fuga bantlarında 5 mm derin oluk, dibi koyu
      FUGA.forEach(f => {
        const f0 = Math.max(f, h0), f1 = Math.min(f + FUGA_H, h1); if (f1 <= f0) return;
        if (f0 > h) kat(a0, a1, d0, d1, h, f0, mm);
        const [g0, g1] = disYuz === 0 ? [d0 + FUGA_D, d1] : [d0, d1 - FUGA_D];
        kat(a0, a1, g0, g1, f0, f1, fgm); h = f1;
      });
      if (h1 > h) kat(a0, a1, d0, d1, h, h1, mm);
    });
  };
  // İç kapı kasası (`kapi_kasasi`; Lokman, 3.12.2026 20:44:03 UTC, eskize: "evet tam öyle"). Kasa pano ucunu sarar: pano ucu iki dudağın arasına girer,
  // kademenin arkasına dayanır; kademe kapının açıldığı taraftadır. İki dikme boydan boya, üst parça aralarında aynı kesitle.
  // u: pano ucundan kapı boşluğuna doğru (cm) · w: duvar ekseninden kademe tarafına doğru (cm)
  const kasaCiz = (o, m) => {
    const d = kapiKanadi(p, o), cc = (c0 + c1) / 2, yn = d ? Math.sign(p.o === 'h' ? d.open[1] : d.open[0]) || 1 : 1;
    const t = KK_T, T = p.t, yari = kkYari(T), kd = KK.kademe_mm / 10, bn = KK.bini_mm / 10, dd = KK.dudak_mm / 10, uR = t - KK.kol_kisa_mm / 10, ez = T > 6 ? KK.ezme_100_mm / 10 : 0;
    // Kasa alt çerçevelerin çevresinde kesilir (kanat boyuna kadar): dönüş kanadın çevresinde, dudak kanadın üstünden; komşu duvarın alt çerçevesi de aynı.
    const altK = 2.7, ALT_IZ = D.alt.filter(s => s.o !== 'e').map(s => { const g = s.t / 2 + 0.3; return s.o === p.o ? [s.a0 + 0.3, s.a1 - 0.3, s.perp - g, s.perp + g] : [s.perp - g, s.perp + g, s.a0 + 0.3, s.a1 - 0.3]; });
    // [u0, u1, w0, w1, tür] · tür 1: kapı boşluğunun içi (kademe, bini, alın) · 0: pano ucunun arkası (kollar, dönüş, dudak, ezme)
    const K = [[0, t, yari - kd, yari, 1], [0, bn, yari - kd, yari - kd + t, 1], [bn - t, bn, -yari, yari - kd + t, 1],
      [uR, t, yari - t, yari, 0], [uR, bn, -yari, -yari + t, 0],
      [uR, uR + t, T / 2, yari, 0], [uR, uR + t, -yari, -T / 2, 0],
      [uR, uR + dd, T / 2, T / 2 + t, 0], [uR, uR + dd, -T / 2 - t, -T / 2, 0],
      ...(ez ? [[uR + dd - ez, uR + dd, T / 2 + t, T / 2 + 2 * t, 0], [uR + dd - ez, uR + dd, -T / 2 - 2 * t, -T / 2 - t, 0]] : [])];
    const w = (w0, w1) => [cc + yn * w0, cc + yn * w1].sort((a, b) => a - b), ust = o.top - uR;
    K.forEach(([u0, u1, w0, w1, tur]) => {
      [[o.a0, 1], [o.a1, -1]].forEach(([e, yon]) => {   // iki dikme
        const a = [e + yon * u0, e + yon * u1].sort((x, y) => x - y), R = [a[0], a[1], ...w(w0, w1)], hU = tur === 1 ? o.top : ust;
        const altta = ALT_IZ.reduce((L, F) => L.flatMap(q => dikCikar(q, F)), [R]);
        if (altta.length === 1 && altta[0] === R) kat(...R, 0, hU, m);
        else { altta.forEach(q => kat(...q, 0, altK, m)); kat(...R, altK, hU, m); }
      });
      kat(o.a0 + u1, o.a1 - u1, ...w(w0, w1), o.top - u1, o.top - u0, m);   // üst parça: iki dikmenin arasında
    });
  };
  if (!op) piece(along[0], along[1], 0, H, pm);
  else if (p.ops && p.ops.length > 1) {   // D-46: birden çok açıklıklı karkaslı pano; açıklıkların arası tam boy, altı ve üstü dolu
    const fm = mat('steel', s), t = p.t + 1.2, f = 2.2;
    const across = p.o === 'h' ? [(y0 + y1) / 2 - t / 2, (y0 + y1) / 2 + t / 2] : [(x0 + x1) / 2 - t / 2, (x0 + x1) / 2 + t / 2];
    const fr = (b0, b1, h0, h1, m) => g.add(p.o === 'h' ? bp(b0, b1, across[0], across[1], h0, h1, m) : bp(across[0], across[1], b0, b1, h0, h1, m));
    let u = along[0];
    [...p.ops].sort((a, b) => a.a0 - b.a0).forEach(o => {
      if (o.a0 > u) piece(u, o.a0, 0, H, pm);
      if (o.s > 0) piece(o.a0, o.a1, 0, o.s, pm);
      piece(o.a0, o.a1, o.top, H, pm);
      if (o.kind === 'door') kasaCiz(o, mat('kasa', s));
      else {
        fr(o.a0, o.a1, o.top - f, o.top, fm); if (o.s > 0) fr(o.a0, o.a1, o.s, o.s + f, fm);
        fr(o.a0, o.a0 + f, o.s, o.top, fm); fr(o.a1 - f, o.a1, o.s, o.top, fm);
      }
      u = o.a1;
    });
    if (along[1] > u) piece(u, along[1], 0, H, pm);
  } else {
    const { a0, a1, s: sill, top } = op;
    const jm = (op.kind === 'win' && PW[op.size].karkas && !dvr) ? mat('steel', s) : pm;   // pencere karkası (X, Y); DVR'de pencere yanları da betopan kaplı ve fugalı (Lokman)
    if (sill > 0) piece(along[0], along[1], 0, sill, pm);
    piece(along[0], along[1], top, H, pm);
    piece(along[0], a0, sill, top, jm);
    piece(a1, along[1], sill, top, jm);
    const fm = op.kind === 'door' ? mat('kasa', s) : mat('steel', s);
    const t = p.t + 1.2, f = 2.2;
    const across = p.o === 'h' ? [(y0 + y1) / 2 - t / 2, (y0 + y1) / 2 + t / 2] : [(x0 + x1) / 2 - t / 2, (x0 + x1) / 2 + t / 2];
    const fr = (b0, b1, h0, h1) => g.add(p.o === 'h' ? bp(b0, b1, across[0], across[1], h0, h1, fm) : bp(across[0], across[1], b0, b1, h0, h1, fm));
    if (op.kind === 'door') kasaCiz(op, fm);
    else {
      fr(a0, a1, top - f, top);
      if (sill > 0) fr(a0, a1, sill, sill + f);
      fr(a0, a0 + f, sill, top); fr(a1 - f, a1, sill, top);
    }
  }
  const kasaSat = (p.ops && p.ops.length > 1 ? p.ops : op ? [op] : []).some(o => o.kind === 'door')
    ? [['Kapı kasası', `${p.t <= 6 ? "60'lık" : "100'lük"} kapı kasası: alın ${fmtc(kkAlin(p.t) * 10)} mm, kademe ${KK.kademe_mm} mm, bini ${KK.bini_mm} mm. Kasa pano ucunu sarar; kanat kademeye girer.`]] : [];
  const yapi = p.karkas ? [['Yapı', 'karkaslı kaplama duvar panosu: tek parça çelik karkas, iki yüzü betopan; içinde derz ve H yok, pencerenin üst ve alt panosu ve özel pencere karkası yok'], ['Kaynak', 'İş Emri, montaj paftasındaki yerinden (D-46)']]
    : dvr ? [['Yapı', 'çelik karkas (alt ve üst başlık, dikmeler, pencere üstünde kafes başlık), iki yüzü betopan'], ['Kaynak', M.dvr_kaynak]]
    : op && op.kind === 'win' && PW[op.size].karkas ? [['Yapı', PW[op.size].tip === 'b180' ? '' : `alt pano ${op.s} cm + üst pano ${H - op.top} cm, özel pencere karkası (100'lük çektirme U'su + H)`]] : [];
  add(s, g, p.order, { kod: p.card, ad: kart(p.card, p.ad), satir: [['Bu parça', `boy ${fmtc(p.boy)} cm · ${p.tur === 'STD' ? 'standart' : 'özel boy'}`], ['Oda', roomName(p.room)], ['Duvar', `${p.duvar === 'dis' ? 'dış' : 'iç'} · ${fmtc(p.t)} cm`], ...(p.ops && p.ops.length > 1 ? p.ops.map(o => ['Açıklık', openTxt(o)]) : op ? [['Açıklık', openTxt(op)]] : []), ...kasaSat, ...yapi, ...(disYuz >= 0 && D.fuga ? [['Cephe', D.fuga.metin]] : []), ...kartSat(p.card)] });
});
D.hs.forEach(h => {
  const s = h.step, g = new THREE.Group(), dis = h.t > 8;
  const m = matB('steel', s), a = h.o === 'h' ? h.xy[0] : h.xy[1], perp = h.o === 'h' ? h.xy[1] : h.xy[0];
  const fl = 2.5;                               // sırt genişliği toplam 5 cm (gövdenin iki yanına 2,5), 100'lük ve 60'lık H'da aynı (Lokman, 26.10.2026; çizimde 43,92 mm); kanat 2 mm (1,2 mm sac, uçta ezilmiş kıvrım)
  const plate = (a0, a1, c0, c1) => g.add(h.o === 'h' ? bp(a0, a1, c0, c1, 0, H, m) : bp(c0, c1, a0, a1, 0, H, m));
  const sgn = h.stub ? (h.o === 'h' ? h.stub[1] : h.stub[0]) : 0;
  // Kanat (BK-109; Lokman, 3.12.2026 08:42:38 UTC: "H'da içi doğru küçük bir kıvrım var abkantta ezme diyorlar … H tek parça sacın
  // bükümünden oluşuyor ona göre her tarafında o kıvrım yok"). Sac malzeme dosyası › H Direk: gövdenin bir yanında kanat çift kattır (sac
  // uçta 180° döner, ezme yok); öteki yanında tek kattır ve ucunda içe, panoya doğru ezme vardır. Dört uçtan ikisi ezmelidir.
  // `f`: duvarın yüzü, `side`: yüzden dışa yön; a0–a1: kanadın duvar boyunca parçası. Tek kat yanı ekin küçük koordinatlı yanıdır (çizim seçimi).
  const hg = D.sac.h_direk.govde_sac_cm, EZ = D.sac.h_direk.ezme_mm / 10;   // sac kalınlığı ve ezme kural tablosundan (`h_direk`)
  const kanat = (a0, a1, f, side) => {
    const c = (u0, u1) => side < 0 ? [f - u1, f - u0] : [f + u0, f + u1];
    if (a1 > a) plate(Math.max(a0, a), a1, ...c(0, HS));
    if (a0 < a) { plate(a0, Math.min(a1, a), ...c(HS - hg, HS)); plate(a0, Math.min(a0 + EZ, a1, a), ...c(0, HS - hg)); }
  };
  [[perp - h.t / 2, -1], [perp + h.t / 2, 1]].forEach(([f, side]) => kanat(a - fl, a + fl, f, side));   // kanat duvarın iki yüzünde (3'lü H'da da: standart H)
  const UB = D.sac.uclu_h.bosluk_cm;
  if (h.stub) {
    /* 3'lü H = standart H + çektirme U'su (kural tablosu `uclu_h`; Lokman, 4.12.2026 14:43:07 UTC: "3'lü H standart 100'lük H ile 60'lık çektirme
       U'sunun birleşiminden oluşuyor … H'ın tam orta noktasına kaynak yapılıyor"; 14:43:21 UTC: "şu sırta"). U üçüncü duvarın kalınlığındadır.
       Sırtı H'ın o duvara bakan sırtına, tam ortaya kaynaklıdır; kanatları üçüncü duvarın iki yüzündedir, ucunda içe ezme (`cektirme_usu`).
       U'nun boyu H'dan kısadır: altta ve üstte `bosluk_cm` (250 cm duvarda 244 cm). */
    const hw = h.stub_t / 2, b0 = perp + sgn * (h.t / 2 + HS), k1 = b0 + sgn * CEKU_KANAT;
    const up = (a0, a1, c0, c1) => { const [n0, n1] = [Math.min(c0, c1), Math.max(c0, c1)]; g.add(h.o === 'h' ? bp(a0, a1, n0, n1, UB, H - UB, m) : bp(n0, n1, a0, a1, UB, H - UB, m)); };
    up(a - hw - SAC, a + hw + SAC, b0, b0 + sgn * SAC);                                 // sırt: H'ın sırtında, tam ortada
    up(a - hw - SAC, a - hw, b0, k1); up(a + hw, a + hw + SAC, b0, k1);                 // kanatlar: üçüncü duvarın iki yüzünde
    up(a - hw, a - hw + SAC, k1 - sgn * CEKU_EZME, k1); up(a + hw - SAC, a + hw, k1 - sgn * CEKU_EZME, k1);   // kanat ucunda içe ezme
  }
  // gövde: iki panonun arasında, duvar kalınlığınca (sac malzeme dosyası › H Direk: 100'lükte 98, 60'lıkta 58 mm; Lokman, 3.12.2026: "H'lar mühendis çizimleri PDF'deki gibi değil")
  plate(a - hg / 2, a + hg / 2, perp - h.t / 2, perp + h.t / 2);
  const kulakli = /kulakli/.test(h.tur);
  if (kulakli) {
    // Makas kulağı (BK-109; Lokman, 3.12.2026 08:39:30 UTC: "U gibi bir parçanın H'a kaynatıldığını düşün tam arasına bizim çatı makasları
    // giriyor yani böyle çubuk gibi bir parça bizde yok"): H'nın üstüne kaynaklı U. İki kolun arası makasın kalınlığıdır (MAKAS_KAL);
    // makasın alt başlığı tabanın üstünde, iki kolun arasında durur. Kol boyu ve sac kural tablosundan (`makas_kulagi`; ölçüler varsayım).
    // Kulak makasın ekseninde durur: H'nın sırtı içinde (± fl) bu duvarı geçen makas varsa onun yerinde (baş makas duvar ekseninden kayıktır),
    // yoksa H'nın ekseninde.
    const KU = D.sac.makas_kulagi, ks = KU.sac_cm, ki = MAKAS_KAL / 2 + KU.bosluk_cm, c0 = perp - h.t / 2, c1 = perp + h.t / 2;
    const mk = D.makas.filter(k => k.aile !== 'ara' && (k.yon === 'y') === (h.o === 'h') && Math.abs(k.konum - a) <= fl && k.bas < perp && k.son > perp)
      .sort((p, q) => Math.abs(p.konum - a) - Math.abs(q.konum - a))[0];
    const ak = mk ? mk.konum : a;
    const kb = (a0, a1, h0, h1) => g.add(h.o === 'h' ? bp(a0, a1, c0, c1, h0, h1, m) : bp(c0, c1, a0, a1, h0, h1, m));
    kb(ak - ki - ks, ak + ki + ks, H, H + ks);
    kb(ak - ki - ks, ak - ki, H + ks, H + KU.kol_cm); kb(ak + ki, ak + ki + ks, H + ks, H + KU.kol_cm);
  }
  const out = h.o === 'v' ? (perp < D.dis[0] / 2 ? -1 : 1) : (perp > D.dis[1] / 2 ? 1 : -1);
  if (h.tur === 'ozel_c') {                     // C: veranda kirişinin bağlandığı bağlantı levhası, dış yüzde
    const c0 = perp + out * (h.t / 2 + HS), c1 = c0 + out * 0.6;
    g.add(bp(a - 7, a + 7, Math.min(c0, c1), Math.max(c0, c1), H - 16, H, m));
  }
  const yer = { dubelli_kulakli: 'dış duvar, makasa denk gelen ek', dubelli: 'dış duvar, makasa denk gelmeyen ek', standart: 'iç duvar eki', uclu_dubelli_kulakli: 'dış duvar T’si, makasa denk', uclu_dubelli: 'dış duvar T’si', uclu_standart: 'iç duvar T’si', ozel_c: 'ön duvar eki; veranda kirişi buna bağlanır (paftada C)' }[h.tur];
  add(s, g, h.order, { kod: h.card, ad: kart(h.card, h.ad), satir: [['Bu parça', yer], ...(kulakli ? [['Kulak', 'H’nın üstüne kaynaklı U; makas iki kolun tam arasına girer (Lokman, 3.12.2026)']] : []),
    ...(h.stub ? [['Yapı', `standart H ve sırtına, tam ortaya kaynaklı ${fmtc(h.stub_t)} cm’lik çektirme U’su; U ${fmtc(H - 2 * UB)} cm, üstte ve altta ${fmtc(UB)} cm boşluk (Lokman, 4.12.2026)`]] : []), ['Oda', roomName(h.room)], ...(h.card ? kartSat(h.card) : [['Liste', h.liste || M.ozel_h_liste]])] });
  if (dis) {   // çelik dübel: dübelli H'ların dibinde, dış yüzde
    const f0 = perp + out * h.t / 2, md = mat('dubel', s), d = new THREE.Group();
    const rng = (u0, u1) => [Math.min(perp + out * u0, perp + out * u1), Math.max(perp + out * u0, perp + out * u1)];
    const box = ([c0, c1], h0, h1) => d.add(h.o === 'h' ? bp(a - 2, a + 2, c0, c1, h0, h1, md) : bp(c0, c1, a - 2, a + 2, h0, h1, md));
    box(rng(h.t / 2 + HS + 0.35, h.t / 2 + HS + 0.65), 0, 7.3);
    box(rng(h.t / 2 + HS + 0.35, h.t / 2 + HS + 4.65), 0, 0.3);
    add(s, d, h.order + 0.2, { kod: null, ad: M.dubel_ad, satir: [['Bu parça', 'dübelli H’nın dibinde, dış yüzde'], ['Bağlantı', 'H’ya 1×M6 8.8 cıvata, zemine ankraj'], ['Liste', M.dubel_liste]] });
  }
});
/* Köşe profili (kural tablosu `kose_diregi`; sac malzeme dosyası › 100'lük ve 60'lık Köşe Direği; Lokman, 4.12.2026 05:09:45 UTC: "geriye kalan
   tümünü mühendis çizimine uy"). Üç sac, 1 mm: L dış köşeyi sarar, Z iki panonun arasında, U içeri giren panonun ucunda.
   Yerel eksen: a = biten duvar boyunca, b = içeri giren duvar boyunca; O dış köşe.
   İçeri giren duvar köşe kutusuna kadar uzanır (bu projenin paftasında 5 cm; 6'lıkta 3 cm), biten duvar onun iç yüzünde biter. */
D.posts.forEach(p => {
  const [x0, y0, x1, y1] = p.rect, k = p, m = matB('post', p.step);
  const obj = new THREE.Group();
  const w = Math.abs(k.db[0]) ? x1 - x0 : y1 - y0, dep = Math.abs(k.dt[0]) ? x1 - x0 : y1 - y0;
  const P = (a, b) => [k.O[0] + a * k.db[0] + b * k.dt[0], k.O[1] + a * k.db[1] + b * k.dt[1]];
  const r = (a0, a1, b0, b1, h0 = 0, h1 = H) => { const p1 = P(a0, b0), p2 = P(a1, b1); obj.add(bp(Math.min(p1[0], p2[0]), Math.max(p1[0], p2[0]), Math.min(p1[1], p2[1]), Math.max(p1[1], p2[1]), h0, h1, m)); };
  const ic = !!k.ic, KD = D.sac.kose_diregi, La = w + KD.l_uzun_payi_mm / 10, Lb = dep + KD.l_kisa_payi_mm / 10;
  const zu = KD.z_ust_kanat_mm / 10, za = KD.z_alt_kanat_mm / 10, uk = KD.u_kanat_mm / 10;
  r(-SAC, La, -SAC, 0); r(-SAC, 0, 0, Lb);                                     // L: uzun kol biten duvarın, kısa kol içeri giren duvarın dış yüzünde
  r(w, w + SAC, 0, dep); r(w, w + zu, dep, dep + SAC); r(w - za, w, 0, SAC);   // Z: gövde iki panonun arasında; üst kanat biten duvarın iç yüzünde; alt kanat kutunun içinde
  r(0, w, k.e, k.e + SAC); r(0, SAC, k.e - uk, k.e); r(w - SAC, w, k.e - uk, k.e);   // U: gövde içeri giren panonun ucunda; iki kanat kutunun içinde
  if (p.baglanti) r(-SAC - 0.6, -SAC, 0, 10, H - 16, H);   // A: veranda yan kirişinin bağlantı levhası (ön yüzde)
  // iç duvarı 100'lük evde iç köşe de 10'luk direktir (`ic_yer`; liste üreteci, PK-07): kesit dış köşeninki
  const kesit = `${ic ? "iç köşe (6'lık iç duvar)" : k.ic_yer ? "iç köşe (10'luk iç duvar)" : "dış köşe (10'luk dış duvar)"}: L ${fmtc(La)} × ${fmtc(Lb)} cm dış köşeyi sarar; `
    + `Z iki panonun arasında, üst kanat ${fmtc(zu)} cm, alt kanat ${fmtc(za)} cm; U içeri giren panonun ucunda, kanat ${fmtc(uk)} cm; kutu ${fmtc(w)} × ${fmtc(k.e)} cm; sac 1 mm (sac malzeme dosyası; Lokman, 4.12.2026)`;
  add(p.step, obj, p.order - 0.4, { kod: p.card, ad: kart(p.card, p.ad), satir: [['Oda', roomName(p.room)], ['Kesit', kesit], ...(p.baglanti ? [['Görev', p.baglanti.gorev], ['Liste', p.baglanti.liste]] : []), ...kartSat(p.card)] });
});
D.ceku.forEach(u => {   // çektirme U'su (iç duvarın kalınlığında): yeri listenin kaynağından (T panonun ortasında, dış köşe, serbest uç)
  const g = new THREE.Group(), m = mat('steel', u.step), [x, y] = u.xy, [ux, uy] = u.yon, hw = u.t / 2;
  const b = (a0, a1, b0, b1) => g.add(bp(Math.min(x + ux * a0 + uy * b0, x + ux * a1 + uy * b1), Math.max(x + ux * a0 + uy * b0, x + ux * a1 + uy * b1), Math.min(y + uy * a0 + ux * b0, y + uy * a1 + ux * b1), Math.max(y + uy * a0 + ux * b0, y + uy * a1 + ux * b1), 0, 244, m));
  b(0, SAC, -hw - SAC, hw + SAC);             // sırt: panonun ucunda (T'de ve köşede öteki duvarın yüzüne dayanır)
  b(0, CEKU_KANAT, -hw - SAC, -hw); b(0, CEKU_KANAT, hw, hw + SAC);   // kanatlar: iç duvarın iki yüzünde 2,5 cm (sac malzeme dosyası › Çektirme U'su; `cektirme_usu`)
  b(CEKU_KANAT - CEKU_EZME, CEKU_KANAT, -hw, -hw + SAC); b(CEKU_KANAT - CEKU_EZME, CEKU_KANAT, hw - SAC, hw);   // kanat ucunda içe ezme
  add(u.step, g, u.order, { kod: null, ad: `Çektirme U'su (${IC_KAL})`, satir: [['Bu parça', u.bu || 'iç duvarın dış duvara pano ortasında girdiği yer'], ['Oda', roomName(u.room)], ['Liste', M.ceku_liste]] });
});

/* Veranda kolon ve kirişleri (62 m²: kaynaklı detaylar, A köşe direği, B ön kiriş, C özel H). Kolon ve kirişin yazısı veriden. */
// BK-118 (D-213): içerideki kirişler (tavan kirişi, duvarsız sınırın kirişi), veranda kirişleriyle aynı adımda ve aynı kesitte
(D.ic_kirisler || []).forEach(k => { const [x0, y0, x1, y1] = k.rect; add(AD.veranda, bp(x0, x1, y0, y1, H - 10, H, mat('box', AD.veranda)), k.order, { kod: 'V-02', ad: kart('V-02'), satir: [['Bu parça', k.bu], ['Liste', k.liste], ...kartSat('V-02')] }); });
(D.verandalar || []).forEach(v => {
  const m = mat('box', AD.veranda);
  v.kolon.forEach(k => {
    const [x0, y0, x1, y1] = k.rect, g = new THREE.Group(); g.add(bp(x0, x1, y0, y1, 0.6, k.h1 || H - 10, m)); g.add(bp(x0 - 5, x1 + 5, y0 - 5, y1 + 5, 0, 0.6, m));
    add(AD.veranda, g, k.order, { kod: 'V-01', ad: kart('V-01'), satir: [['Bu parça', k.bu], ['Liste', k.liste], ...kartSat('V-01')] });
  });
  v.kiris.forEach(k => { const [x0, y0, x1, y1] = k.rect; add(AD.veranda, bp(x0, x1, y0, y1, k.h0 || H - 10, k.h1 || H, m), k.order, { kod: 'V-02', ad: kart('V-02'), satir: [['Bu parça', k.bu], ['Liste', k.liste], ...kartSat('V-02')] }); });
});

/* Sundurma paneli (teras panelli veranda; D-52, D-133): panel duvara ve dış kirişe oturur, dışarı eğimli; üstünde trapez sac; duvarla sacın
   birleşiminde Z damlalık (Lokman'ın kesiti, 20.11.2026: 10 / 40 / 125 / 25 mm, 130°, 90°, 135°), araya silikonize mastik; dış uçta özel büküm
   saçak sacı, iki yanda sundurma kapama. Kesitler y–h düzleminde, x boyunca uzatılır (profilX). */
const SU_SL = 0.25;   // sundurmada sacın panelden yüksekliği: arada saçak sacının iki kat tırnağı (bindirme)
// Z damlalığın kesiti (Lokman'ın kesiti, 20.11.2026: 10 / 40 / 125 / 25 mm, 130°, 90°, 135°; çizimi 22:59), orta çizgi [duvardan uzaklık, yükseklik] (cm):
// 25 mm üst kol duvara 45° yaslanır, vidayla sıkıştırılır; 125 mm kol duvara paralel; 40 mm kol sacın hadvelerinin üstüne biner; 10 mm uç 50°
// aşağı kıvrık, ucu hadvenin üstünde. DD: duvardan en az pay; T_: sac; hadve(d): hadve tepesinin yüksekliği; dudak(h): o yükseklikte duvardan
// taşan engel; k: bindirmede üstteki parça (alttakinin kalınlığı kadar dışarı ve yukarı). Sundurma ve çatı birleşimi (BK-100) aynı kesiti çizer.
const Z_C45 = Math.SQRT1_2, Z_C50 = Math.cos(50 * Math.PI / 180), Z_S50 = Math.sin(50 * Math.PI / 180);
function zDamlaKesit(DD, T_, hadve, dudak, k) {
  const c45 = Z_C45, c50 = Z_C50, s50 = Z_S50, e = k * (T_ + 0.03);
  let d0 = DD + 0.12 + 2.5 * c45, uc, hb;
  for (let n = 0; n < 3; n++) {
    uc = d0 + 4 + 1 * c50; hb = hadve(uc) + T_ / 2 + 0.02 + 1 * s50;
    d0 = Math.max(DD, dudak(hb + 12.5 + 2.5 * c45)) + 0.12 + 2.5 * c45;
  }
  d0 += e; uc = d0 + 4 + 1 * c50; hb += e;
  return [[d0 - 2.5 * c45, hb + 12.5 + 2.5 * c45], [d0, hb + 12.5], [d0, hb], [d0 + 4, hb], [uc, hb - 1 * s50]];
}
const Z_DAMLA = { kesit: '10 / 40 / 125 / 25 mm; açılar 130°, 90°, 135° (Lokman, 20.11.2026)', montaj: 'üst kol duvara yaslanır, damlalık vidayla sıkıştırılır; alt kol sacın üstüne biner',
  gorev: 'duvardan süzülen suyu sacın üstüne akıtır', mastik_bu: 'duvarla Z damlalık arasına sıkılır', mastik_kaynak: 'Lokman, 20.11.2026 12:53:18: araya mastik sıkılıyor' };
function profilX(pts, x0, x1, m) {   // pts: [[y, h], ...] (cm); x0…x1 boyunca
  const sh = new THREE.Shape(); pts.forEach(([y, h], i) => i ? sh.lineTo(-Z(y), h / 100) : sh.moveTo(-Z(y), h / 100)); sh.closePath();
  const o = mesh(new THREE.ExtrudeGeometry(sh, { depth: (x1 - x0) / 100, bevelEnabled: false }), m);
  o.rotation.y = Math.PI / 2; o.position.x = X(x0); return o;
}
// BK-116: köşe panelinin çapraz birleşimi. Düşey kesme düzlemi `kes.hat` çizgisinden geçer; `kes.ic` noktasının yanı kalır.
function kesDuzlemi(kes) {
  const [[xa, ya], [xb, yb]] = kes.hat, a = new THREE.Vector3(X(xa), 0, Z(ya)), b = new THREE.Vector3(X(xb), 0, Z(yb));
  const n = new THREE.Vector3(b.z - a.z, 0, a.x - b.x).normalize(), pl = new THREE.Plane().setFromNormalAndCoplanarPoint(n, a);
  if (pl.distanceToPoint(new THREE.Vector3(X(kes.ic[0]), 0, Z(kes.ic[1]))) < 0) pl.negate();
  return pl;
}
function matKes(key, step, pl, ad) {
  const id = key + '|' + step + '|kes|' + ad;
  if (!matCache.has(id)) {
    const m = new THREE.MeshStandardMaterial(BASE[key]); m.name = key; m.clippingPlanes = [pl]; m.clipShadows = true; m.side = THREE.DoubleSide;
    m.emissive = HL.clone(); m.emissiveIntensity = 0;
    m.userData.canli = m.color.clone(); m.userData.soluk = m.color.clone().lerp(new THREE.Color(0xffffff), D.soluk || 0);
    matCache.set(id, m); stepMats[step].push(m);
  }
  return matCache.get(id);
}
(D.sundurma || []).forEach(su => {
  // BK-116: köşeyi dönen veranda paneli. `su.don`: kol duvarı y boyunca; parçalar x boyunca kurulur, sonra düşey eksende döndürülür.
  // `su.kes`: köşedeki çapraz birleşim; kolun parçaları bu hatta kesilir (malzemenin kesme düzlemi). Anahtarsız panel aynen çizilir.
  const KES = su.kes ? kesDuzlemi(su.kes) : null, DON = su.don;
  const mt = (key, step) => KES ? matKes(key, step, KES, su.kes.ad) : mat(key, step);
  const ekle = (step, obj, order, info) => {
    if (!DON) return add(step, obj, order, info);
    const g = new THREE.Group(); g.add(obj); g.rotation.y = Math.PI / 2;
    g.position.set((DON.xw + DON.yw) / 100 - D.dis[0] / 200 - D.dis[1] / 200, 0, D.dis[1] / 200 - D.dis[0] / 200 - DON.yc / 100);
    return add(step, g, order, info);
  };
  // Hiçbir parça başka bir parçanın içine girmez (Lokman, 20.11.2026 22:59: "hiç bir zaman kesişme olmasın"): duvar tarafındaki her parça
  // duvar panosunun H kanadının (2 mm) dışından başlar; sac panelin ve saçak sacının tırnağının üstüne, bindirmeli parçalar alttakinin üstüne biner.
  const st = AD.sundurma, out = su.out, D_ = Math.abs(su.yw - su.yo), DD = 0.2, T_ = 0.1, SB = 0.06, SL = SU_SL;
  const yy = d => su.yw + out * d;                                  // duvarın aks yüzünden dışarı d cm
  const ust = d => su.ust - su.egim * d;                             // panelin üstü
  const sacUst = d => ust(d) + SL;                                   // sacın altı (saçak sacının tırnağı arada)
  const LS = su.liste;
  let o = 0;
  // yan kiriş (D-133 ek; Lokman, kart 20.11.2026 20:19:34 "Eğimli, panelin altında"): Motor'un planından; duvardan dış kirişin iç yüzüne,
  // üstü panelin altında. Duvar ucu H kanadının dışından başlar (kesişme yok).
  (su.yan || []).forEach((k, i) => {
    const ky = d => k.ust_duvar + (k.ust_dis - k.ust_duvar) * d / k.L;
    ekle(AD.veranda, profilX([[yy(DD), ky(DD)], [yy(k.L), ky(k.L)], [yy(k.L), ky(k.L) - 10], [yy(DD), ky(DD) - 10]], k.x0, k.x1, mt('box', AD.veranda)), (D.adimlar[AD.veranda] || {}).aralik ? 2 + i : 50 + i,   // adımın kendi aralığı varsa (BK-113): kolon, ön kiriş, yan kiriş tek tek
      { kod: 'V-02', ad: kart('V-02'), satir: [['Bu parça', k.bu], ['Liste', k.liste], ...kartSat('V-02')] });
  });
  // panel: 8 cm, C profil çerçeve (gösterim: dolu kesit)
  // `su.kiris_omega` (BK-113, `rehber.kiris_omegasi`; Lokman, 6 Aralık 2026 05:22:35 UTC): ön ve yan kirişin üstüne 100'lük saçak omegası,
  // omega adımında. Kesit duvar üstündeki saçak omegasının kesitidir (kural tablosu `omega_uclari`; D-183 madde 7: onaylı parçanın kesiti):
  // üst sırt, iki yanda 3 cm kanat, içte ayak, dışta eğik dudak, ayağın ve dudağın ucunda ezme. Kiriş 100 mm; omeganın içi `OM100`.
  if (su.kiris_omega) {
    const mo = mt('frame', AD.omega);   // köşe panelinde (BK-116) köşe çaprazında kesilir
    const kart_ = (yer, L) => ({ kod: KB('omega_sacak'), ad: '100’lük saçak omegası', satir: [['Bu parça', `${yer} · L ${fmtc(L)} cm`], ['Yer', 'kirişin üstünde; panel omeganın üstüne oturur'], ['Liste', M.omega_liste.sacak]] });
    const kesit = (g, H, z0, z1) => {   // yerel x dışa, yerel z kiriş boyunca; H kirişin üstü
      const uI = -OM100 / 2, uD = OM100 / 2, b = (u0, u1, h0, h1) => g.add(lb(u0, u1, h0, h1, z0, z1, mo)), cu = (o_) => { o_.position.z = (z0 + z1) / 200; g.add(o_); };
      b(uI - SAC, uD + SAC, H, H + SAC); b(uI - SAC, uI, H - 3, H); b(uI - OMG_AYAK, uI, H - 3 - SAC, H - 3); b(uD, uD + SAC, H - 3, H);
      const d0 = [uD + SAC / 2, H - 3], d1 = [uD + 0.515, H - 1.055];   // dudağın iki ucu: duvar üstündeki saçak omegasının sayıları
      cu(lc(d0[0], d0[1], d1[0], d1[1], mo, SAC, Math.abs(z1 - z0)));
      b(uI - OMG_AYAK, uI - OMG_AYAK + OM_EZME, H - 3, H - 3 + SAC);
      const dl = Math.hypot(d1[0] - d0[0], d1[1] - d0[1]), du = [(d1[0] - d0[0]) / dl, (d1[1] - d0[1]) / dl], dn = [-du[1] * SAC, du[0] * SAC];
      cu(lc(d1[0] - du[0] * DUDAK_EZME + dn[0], d1[1] - du[1] * DUDAK_EZME + dn[1], d1[0] + dn[0], d1[1] + dn[1], mo, SAC, Math.abs(z1 - z0)));
    };
    (D.verandalar || []).forEach(v => v.kiris.forEach(k => {
      const [kx0, ky0, kx1, ky1] = k.rect, S = serit('h', (ky0 + ky1) / 2, out), g = S.yeni(), [z0, z1] = [S.zOf(kx0), S.zOf(kx1)].sort((p, q) => p - q);
      kesit(g, k.h1, z0, z1);
      add(AD.omega, g, 60, kart_(`${su.ad} ön kirişi`, kx1 - kx0));
    }));
    (su.yan || []).forEach((k, i) => {
      // yan kiriş eğimlidir: kesit kirişin eğiminde yatık bir çerçevede kurulur (çerçevenin ortası kirişin üst çizgisinin ortasında)
      const ky = d => k.ust_duvar + (k.ust_dis - k.ust_duvar) * d / k.L, cx = (k.x0 + k.x1) / 2, ox = cx < (su.x0 + su.x1) / 2 ? -1 : 1;
      const S = serit('v', cx, ox), g = S.yeni(), gi = new THREE.Group();
      const zA = S.zOf(yy(DD)), zB = S.zOf(yy(k.L)), zm = (zA + zB) / 2, hm = (ky(DD) + ky(k.L)) / 2, Ls = Math.hypot(zB - zA, ky(k.L) - ky(DD));
      kesit(gi, 0, -Ls / 2, Ls / 2);
      gi.rotation.x = Math.atan(-(ky(DD) - hm) / (zA - zm)); gi.position.set(0, hm / 100, zm / 100); g.add(gi);
      ekle(AD.omega, g, 61 + i, kart_(`${su.ad} yan kirişi`, k.L));
    });
  }
  // `su.iskelet` (BK-113; Lokman, 5 Aralık 2026 22:03:06 UTC): panel çelik iskelet olarak makas adımında takılır. Çubuklar eğim yönünde,
  // eksenden eksene 60 cm; 120 cm'de bir yatay ara parça (Lokman, 1 Aralık 2026 20:41, 20:42 UTC); gösterim: 4 cm genişlikte dolu kesit.
  if (su.iskelet && su.cerceve_yok) { /* ön çerçevenin parçası (BK-116): ayrıca çizilmez */ }
  else if (su.iskelet && su.cerceve) {
    // BK-116 PROTOTİP: iskelet orijinal üretim çerçevesinin çubuklarıyla (panel düzleminde dört köşe, cm). Dış kenar `O`'dan `u` boyunca,
    // eğim yukarı `v` boyunca; çubuk 4,5 cm en, 8 cm kalınlık.
    const c = su.cerceve, f = 1 / Math.sqrt(1 + c.egim * c.egim), g = new THREE.Group(), mi = mat('truss', AD.makas);
    // Kalınlık panelin düzlemine dik (Lokman, 6 Aralık 2026 08:16:33 UTC: "sadece alt tarafları temas edecek üst tarafları ... açık kalıyor"):
    // çerçevenin köşeleri ALT yüzdedir; üst yüz düzleme dik `su.kal` kadar yukarıda, eğimin aşağısına doğru kayar.
    const W = ([px, py], t) => { const q = py * f - c.egim * t * f; return [X(c.O[0] + c.u[0] * px + c.v[0] * q), (c.z0 - su.kal + py * f * c.egim + t * f) / 100, Z(c.O[1] + c.u[1] * px + c.v[1] * q)]; };
    c.cubuklar.forEach(b => {
      const v = [...b.k.map(p => W(p, su.kal)), ...b.k.map(p => W(p, 0))].flat();
      const ix = [0, 1, 2, 0, 2, 3, 4, 6, 5, 4, 7, 6, 0, 4, 5, 0, 5, 1, 1, 5, 6, 1, 6, 2, 2, 6, 7, 2, 7, 3, 3, 7, 4, 3, 4, 0];
      let geo = new THREE.BufferGeometry(); geo.setAttribute('position', new THREE.Float32BufferAttribute(v, 3)); geo.setIndex(ix);
      geo = geo.toNonIndexed(); geo.computeVertexNormals();
      const o = mesh(geo, mi); o.material = mi; g.add(o);
    });
    g.traverse(o => { if (o.isMesh) o.material.side = THREE.DoubleSide; });
    // sıra makasların ve kubbe makaslarının hemen ardından: adımın parçaları 63 m² rehberindeki gibi tek tek düşer (Lokman, 6 Aralık 2026 10:11:34 UTC)
    add(AD.makas, g, D.makas.filter(q => !q.uretim).length + (D.ek || []).filter(q => q.adim === AD.makas && q.sirali).length + (su.don ? 1 : 0), { kod: null, ad: 'Veranda paneli iskeleti (8 cm C)', satir: [['Bu parça', `${su.kol || su.ad} · çerçeve ${c.ad} · ${fmtc(c.en)} × ${fmtc(c.boy)} cm · ${c.cubuklar.length} çubuk (C 80 × 45 × 10 × 1,0 mm)`], ['Oturma', `dış kenar kirişin dış kenarında; eğim %${fmt(c.egim * 100, 1)}`], ['Liste', LS.panel], ['Ne zaman', 'makaslarla birlikte gelir, makaslardan sonra takılır'], ['Kaynak', 'orijinal üretim çerçevesi (taslak)']] });
  } else if (su.iskelet) {
    const g = new THREE.Group(), mi = mt('truss', AD.makas), CW = 4, kes = (d0, d1) => [[yy(d0), ust(d0)], [yy(d1), ust(d1)], [yy(d1), ust(d1) - su.kal], [yy(d0), ust(d0) - su.kal]];
    const xs = []; for (let x = su.x0; x < su.x1 - CW - 1; x += 60) xs.push(x); xs.push(su.x1 - CW);
    xs.forEach(x => g.add(profilX(kes(DD, D_), x, x + CW, mi)));
    const ds = [DD]; for (let d = 120; d < D_ - CW - 1; d += 120) ds.push(d - CW / 2); ds.push(D_ - CW);
    ds.forEach(d => g.add(profilX(kes(d, d + CW), su.x0, su.x1, mi)));
    ekle(AD.makas, g, 900, { kod: null, ad: 'Veranda paneli iskeleti (8 cm C)', satir: [['Bu parça', `${su.ad} · ${fmtc(su.x1 - su.x0)} × ${fmtc(D_)} cm, 8 cm C profilden çelik iskelet`], ['Çubuklar', `eğim yönünde ${xs.length} çubuk, eksenden eksene 60 cm; ${ds.length - 2} yatay ara parça`], ['Oturma', `duvarda üstü ${fmtc(su.ust)} cm, dış kirişte ${fmtc(su.alt_uc)} cm; eğim %${fmt(su.egim * 100, 0)}`], ['Liste', LS.panel], ['Ne zaman', 'makaslarla birlikte gelir, makaslardan sonra takılır']] });
  } else
  ekle(st, profilX([[yy(DD), ust(DD)], [yy(D_), ust(D_)], [yy(D_), ust(D_) - su.kal], [yy(DD), ust(DD) - su.kal]], su.x0, su.x1, mt('frame', st)), o++,
    { kod: null, ad: 'Sundurma paneli (8 cm C)', satir: [['Bu parça', `${su.ad} · ${fmtc(su.x1 - su.x0)} × ${fmtc(D_)} cm, 8 cm C profilden panel`], ['Oturma', `duvarda üstü ${fmtc(su.ust)} cm, dış kirişte ${fmtc(su.alt_uc)} cm; eğim %${fmt(su.egim * 100, 0)}`], ['Liste', LS.panel], ['Kaynak', 'Lokman, 20.11.2026 07:54:25: panel sırt kalınlığı 8 cm, ana çatıdan 20 cm aşağıda, %5']] });
  // trapez sac: 100 cm kapatır; levha panelin ucundan 5 cm taşar; hadveler eğim boyunca (gösterim: 20 cm arayla)
  // `su.kaplama: "sandvic"` (BK-108; Lokman, 2 Aralık 2026 17:09:03 UTC: "trapez sacıda sandviç panel yap"): alt sac, yalıtım, üst sac; hadve 25 cm'de bir
  const ms = mt('roof', st), TS = D_ + 5, SV = su.kaplama === 'sandvic' ? SB + YAL : 0, sT = d => sacUst(d) + SV, ha = SV ? 25 : 20;
  su.sac.forEach(([a, b], i) => {
    const g = new THREE.Group();
    g.add(profilX([[yy(DD), sacUst(DD) + SB], [yy(TS), sacUst(TS) + SB], [yy(TS), sacUst(TS)], [yy(DD), sacUst(DD)]], a, b, ms));
    if (SV) {
      g.add(profilX([[yy(DD), sT(DD)], [yy(TS), sT(TS)], [yy(TS), sacUst(TS) + SB], [yy(DD), sacUst(DD) + SB]], a, b, mt('kopuk', st)));
      g.add(profilX([[yy(DD), sT(DD) + SB], [yy(TS), sT(TS) + SB], [yy(TS), sT(TS)], [yy(DD), sT(DD)]], a, b, ms));
    }
    for (let r = a + 2; r < b - 1; r += ha) g.add(profilX([[yy(DD), sT(DD) + RIBH], [yy(TS), sT(TS) + RIBH], [yy(TS), sT(TS) + SB + 0.01], [yy(DD), sT(DD) + SB + 0.01]], r - RIB_UST / 2, r + RIB_UST / 2, ms));
    ekle(st, g, o++ * 0.6, { kod: null, ad: SV ? 'Sandviç panel (veranda)' : 'Trapez sac (sundurma)', satir: [['Bu parça', `${i + 1 + (su.sac_no || 0)}. levha · ${fmtc(b - a)} cm${b - a < 99 ? ' (enine kesilir)' : ''} · L ${fmtc(su.sac_L)} cm`], ['Liste', LS.sac]] });
  });
  // Z damlalık (kesit `zDamlaKesit`). Üst kolun ucu H kanadının ve saçak omegasının dış kanadındaki eğik dudağın (duvardan 0,25 → 1,5 cm,
  // saçak altının 3 → 0,6 cm altı) dışında kalır.
  const hadve = d => sT(d) + RIBH;
  const dudak = h => 0.25 + Math.max(0, h - (H - 3)) * (1.25 / 2.4) + SAC;
  // `su.damla_bicim: "sacaga_kadar"` (BK-108; Lokman, 2 Aralık 2026 17:04:35 UTC: "damlalığın yönü yanlış kısa tarafını duvar tarafına al";
  // 17:08:23 UTC, eskize: "bu doğru yalnız saçağa kadar dayanması lazım"): 125 mm kol sacın hadvelerinin üstüne biner; duvardaki kol saçak
  // omegasının dudağının altına kadar çıkar, 25 mm üst kol duvara 45° yaslanır; 10 mm uç 50° aşağı kıvrık.
  const zUzun = k => {
    const e = k * (T_ + 0.03);
    let tepe = H - 3 - 0.1, d0, uc, hb, ha;
    for (let n = 0; n < 2; n++) {                                    // `su.damla_duvar` (BK-116; Lokman, 6.12.2026 06:38:38 UTC): duvardaki kol o boyda (40 mm), saçağa çıkmaz;
      d0 = Math.max(DD, dudak(tepe)) + 0.12 + 2.5 * Z_C45 + e; uc = d0 + 12.5 + 1 * Z_C50; hb = hadve(uc) + T_ / 2 + 0.02 + 1 * Z_S50 + e;
      ha = su.damla_duvar ? hadve(d0) + T_ / 2 + 0.02 + 1 * Z_S50 + e : hb;   // 125 mm kol sacın eğiminde, hadvelerin üstüne tam biner (07:20:43 UTC: "tam bir binme olsun")
      if (!su.damla_duvar) break;
      tepe = Math.min(H - 3 - 0.1, ha - e + su.damla_duvar + 2.5 * Z_C45);
    }
    return [[d0 - 2.5 * Z_C45, tepe + e], [d0, tepe + e - 2.5 * Z_C45], [d0, ha], [d0 + 12.5, hb], [uc, hb - 1 * Z_S50]];
  };
  const zKesit = k => zDamlaKesit(DD, T_, hadve, dudak, k);
  const uzun = su.damla_bicim === 'sacaga_kadar', zSec = k => uzun ? zUzun(k) : zKesit(k);
  const zYazi = uzun ? { kesit: `10 / 125 / ${fmt((zUzun(0)[1][1] - zUzun(0)[2][1]) * 10, 0)} / 25 mm: 125 mm kol sacın üstünde, ${su.damla_duvar ? 'kısa kol duvarda (Lokman, 6.12.2026)' : 'duvardaki kol saçağa kadar (Lokman, 2.12.2026)'}`,
    montaj: (su.damla_duvar ? 'kısa kol duvara yaslanır,' : 'üst kol saçağın altında duvara yaslanır,') + ' damlalık vidayla sıkıştırılır; 125 mm kol sacın üstüne biner' } : Z_DAMLA;
  const dk = zSec(0)[1][0];                                        // 125'lik kolun duvardan uzaklığı
  su.damla.forEach(([a, b], i) => {
    const zSh = thick(zSec(i % 2).map(([d, h]) => [-Z(yy(d)) * 100, h]), T_);
    const zG = new THREE.ExtrudeGeometry(zSh, { depth: (b - a) / 100, bevelEnabled: false });
    if (su.yan_damla && uzun) {                                      // iç köşede yan duvar damlalığıyla 45° gönye (Lokman, 2.12.2026 17:17:17 UTC)
      const P = zG.attributes.position, dz = (b - a) / 100;
      for (let q = 0; q < P.count; q++) {
        const d = out * (P.getX(q) * 100 + D.dis[1] / 2 - su.yw), z = P.getZ(q);
        if (su.duvar_yani[0] && i === 0 && z < 1e-6) P.setZ(q, (d - 0.5) / 100);
        if (su.duvar_yani[1] && i === su.damla.length - 1 && z > dz - 1e-6) P.setZ(q, dz - (d - 0.5) / 100);
      }
      zG.computeVertexNormals();
    }
    const m_ = mesh(zG, mt('damla', st));
    m_.rotation.y = Math.PI / 2; m_.position.x = X(su.x0 + a);
    ekle(st, m_, o++ * 0.6 + 6, { kod: null, ad: 'Z damlalık', satir: [['Bu parça', `${i + 1}. parça · ${fmtc(b - a)} cm, duvar boyunca${i ? '; öncekinin üstüne 20 cm biner' : ''}`], ['Kesit', zYazi.kesit], ['Montaj', zYazi.montaj], ['Görev', Z_DAMLA.gorev], ['Liste', LS.damla]] });
  });
  // Yan duvar damlalığı (BK-108; Lokman, 2 Aralık 2026 17:16:28 UTC: "verandanın solunada aynı aynı şekilde damlalık"): panelin duvara dayanan
  // yanında aynı kesit, panelin eğiminde; iç köşede arka damlalıkla 45° gönyeli birleşir (17:17:17 UTC), evin köşesine kadar. Kesit yan duvardan (x) ve hadve tepesinden.
  if (su.yan_damla && uzun && out < 0) su.duvar_yani.forEach((var_, i) => {
    if (!var_) return;
    const sx = i ? -1 : 1, xw = i ? su.x1 + 0.5 : su.x0 - 0.5, K = zUzun(0), kol = K[1][1] - K[2][1];   // yan duvarın yüzü; duvardaki kolun boyu
    const d0 = 0.37 + 2.5 * Z_C45, bas = 0, son = Math.abs(su.yw - (su.duvar_ucu !== undefined ? su.duvar_ucu : su.yo)) - 0.3;
    const kes = [[d0 - 2.5 * Z_C45, kol + 2.5 * Z_C45], [d0, kol], [d0, 0], [d0 + 12.5, 0], [d0 + 12.5 + Z_C50, -Z_S50]].map(([d, h]) => [sx * d, h]);
    const L = (son - bas) * Math.hypot(1, su.egim), yG = new THREE.ExtrudeGeometry(thick(kes, T_), { depth: L / 100, bevelEnabled: false });
    for (let q = 0, P = yG.attributes.position; q < P.count; q++)    // iç köşede arka damlalıkla 45° gönye: yan duvardan d uzaktaki nokta arka duvardan d'de başlar
      if (P.getZ(q) < 1e-6) P.setZ(q, Math.abs(P.getX(q)) * Math.hypot(1, su.egim));
    yG.computeVertexNormals();
    const m_ = mesh(yG, mt('damla', st));
    m_.rotation.x = Math.atan(su.egim); m_.position.set(X(xw), (hadve(bas) + T_ / 2 + 0.02) / 100, Z(yy(bas)));
    ekle(st, m_, o++ * 0.6 + 6.5, { kod: null, ad: 'Z damlalık', satir: [['Bu parça', `${i ? 'sağ' : 'sol'} yan duvar boyunca · ${fmtc(L)} cm, panelin eğiminde`], ['Kesit', zYazi.kesit], ['Montaj', 'üst kol yan duvara yaslanır, damlalık vidayla sıkıştırılır; 125 mm kol panelin üstüne biner'], ['Görev', Z_DAMLA.gorev], ['Liste', LS.damla]] });
  });
  // mastik: duvarla damlalığın 125'lik kolu arasında, üst kolun altında
  const zk = zSec(0), mh = zk[1][1] - 1.9;
  ekle(st, profilX([[yy(DD + 0.02), mh], [yy(dk - T_ / 2 - 0.02), mh], [yy(dk - T_ / 2 - 0.02), mh + 0.9], [yy(DD + 0.02), mh + 0.9]], su.x0, su.damla_x1 || su.x1, mt('dubel', st)), o++ * 0.6 + 7,
    { kod: null, ad: 'Silikonize mastik', satir: [['Bu parça', Z_DAMLA.mastik_bu], ['Liste', `${LS.mastik} (listedeki mastikten; ayrı satır yok)`], ['Kaynak', Z_DAMLA.mastik_kaynak]] });
  // özel büküm saçak sacı: dış uçta panelin alnını örter (gösterim: alın + üstte sacın altına 3 cm tırnak); bindirmede üstteki parça dışarıda
  su.sacak.forEach(([a, b], i) => {
    if (su.kenar) {   // BK-116: sundurma sıfır saçak, kesit malzeme çiziminden (Lokman, 8 Aralık 2026 09:48:37 ve 09:50:25 UTC): sacın bittiği, derenin konduğu kenarda
      // Panel sıfır saçak sacı (Lokman, 8 Aralık 2026 10:32:33 UTC, elle çizim; 10:58:15 UTC "tırnağı saçak omegasını değip kalmalı"): üst kanat panelin
      // üstünde (eğimde); alın düz (dere bu alna gelir); altta içe basamak, saçak omegasının üstünün 1 mm altında; tırnak omeganın dış kanadının
      // dış yüzünde aşağı iner, dudağın içinde kalır (63 m² evde saçak sacının tırnağı gibi, D-220). Omega dış kanadı kirişin dış yüzünden 0,2–0,3 cm.
      const [us, bs, dm] = su.kenar.sifir, k = i % 2, kk = k * (T_ + 0.03), xt = D_ + 0.32 + kk, e = xt + bs, t0 = 0.01 + k * (T_ + 0.02), g = new THREE.Group(), m_ = mt('trim', st);
      const ht = ust(e) + t0 + T_, ys = ust(D_) - su.kal - 0.1 - kk, x0_ = su.x0 + a, x1_ = su.x0 + b;
      g.add(profilX([[yy(e - us), ust(e - us) + t0], [yy(e), ust(e) + t0], [yy(e), ust(e) + t0 + T_], [yy(e - us), ust(e - us) + t0 + T_]], x0_, x1_, m_));
      g.add(profilX([[yy(e), ys - T_], [yy(e + T_), ys - T_], [yy(e + T_), ht], [yy(e), ht]], x0_, x1_, m_));
      g.add(profilX([[yy(xt), ys - T_], [yy(e), ys - T_], [yy(e), ys], [yy(xt), ys]], x0_, x1_, m_));
      if (!k) g.add(profilX([[yy(xt), ys - dm], [yy(xt + T_), ys - dm], [yy(xt + T_), ys - T_], [yy(xt), ys - T_]], x0_, x1_, m_));   // bindirmede üstteki parçanın tırnağı çizilmez (yuva tek sac alır)
      ekle(st, g, o++ * 0.6 + 8, { kod: null, ad: su.kenar.sifir_ad, satir: [['Bu parça', `${i + 1}. parça · ${fmtc(b - a)} cm, sacın bittiği, derenin konduğu kenarda${i ? '; öncekinin üstüne 20 cm biner' : ''}`], ['Kesit', `üst kanat ${fmt(us * 10)} mm · alın ${fmt(Math.round((ht - ys + T_) * 10))} mm, düz · içe basamak ${fmt(bs * 10)} mm · tırnak ${fmt(dm * 10)} mm aşağı`], ['Montaj', 'üst kanat panelin üstüne kıvrılır, eğimde durur; tırnak saçak omegasının dış kulağının içine iner, omegaya değer, içine geçmez; trapez sac üst kanadın üstüne biner; dere düz alna gelir'], ['Liste', LS.sacak]] });
      return;
    }
    const k = i % 2, e = D_ + 0.02 + k * (T_ + 0.03), t0 = 0.01 + k * (T_ + 0.02), g = new THREE.Group(), m_ = mt('trim', st);
    g.add(profilX([[yy(e), ust(D_) - su.kal - 1], [yy(e + T_), ust(D_) - su.kal - 1], [yy(e + T_), ust(e + T_) + t0 + T_], [yy(e), ust(e) + t0 + T_]], su.x0 + a, su.x0 + b, m_));
    g.add(profilX([[yy(D_ - 3), ust(D_ - 3) + t0], [yy(e), ust(e) + t0], [yy(e), ust(e) + t0 + T_], [yy(D_ - 3), ust(D_ - 3) + t0 + T_]], su.x0 + a, su.x0 + b, m_));
    ekle(st, g, o++ * 0.6 + 8, { kod: null, ad: 'Özel büküm saçak sacı (sundurma)', satir: [['Bu parça', `${i + 1}. parça · ${fmtc(b - a)} cm, dış uçta${i ? '; öncekinin üstüne 20 cm biner' : ''}`], ['Biçim', 'panelin alnını örter, tırnağı sacın altına girer; ölçü gösterim'], ['Liste', LS.sacak]] });
  });
  // sundurma kapama: iki yanda panelin yan yüzünü örter
  [su.x0 - 0.2, su.x1 + 0.1].forEach((x, i) => {
    if (su.kapama && !su.kapama[i]) return;
    if (su.kenar) {   // BK-116: sundurma yan kapama, kesit malzeme çiziminden (Lokman, 8 Aralık 2026 09:50:25 UTC): hadvenin geldiği yan kenarda
      const [us, al, bs, dm, tr] = su.kenar.yan, sg = i ? 1 : -1, xf = i ? su.x1 + 0.8 : su.x0 - 0.9,   /* alın, yan kirişin üstündeki saçak omegasının dudağının (0,7 cm) dışında */ g = new THREE.Group(), m_ = mt('trim', st);
      const dy = (su.duvar_yani || [])[i], ht = SL + SV + SB + 2.6, DU = D_ + 0.32 + su.kenar.sifir[1] + T_ + 0.15, yp = (x0, x1, h0, h1) => profilX([[yy(DD), ust(DD) + h1], [yy(DU), ust(DU) + h1], [yy(DU), ust(DU) + h0], [yy(DD), ust(DD) + h0]], Math.min(x0, x1), Math.max(x0, x1), m_);
      const xi = xf + (i ? 0 : 0.1);                       // alnın panele bakan yüzü
      g.add(yp(xf, xf + 0.1, ht - al, ht));                 // alın
      g.add(yp(xi, xi - sg * us, ht, ht + T_));             // üst kanat: hadvenin üstünde
      g.add(yp(xi - sg * us, xi - sg * us + sg * T_, ht - tr, ht));   // uçtaki kıvrım aşağı
      if (!dy && su.kenar.basamak) { g.add(yp(xi, xi - sg * bs, ht - al, ht - al + T_)); g.add(yp(xi - sg * bs, xi - sg * bs + sg * T_, ht - al - dm, ht - al)); }
      ekle(st, g, o++ * 0.6 + 9, { kod: null, ad: su.kenar.yan_ad, satir: [['Bu parça', `${i ? 'sağ' : 'sol'} yan · ${fmtc(D_)} cm, hadvenin geldiği kenarda`], ['Kesit', su.kenar.yan_kesit], ['Montaj', 'üst kanat sacın kenar hadvesinin üstüne biner; alın panelin yan yüzünü örter'], ['Liste', LS.kapama]] });
      return;
    }
    const ka = (su.duvar_yani || [])[i] ? 0 : 1;   // duvara dayanan yanda (BK-106) kapamanın alt dudağı yok: altında ön kiriş var
    ekle(st, profilX([[yy(DD), ust(DD) + 1 + SV], [yy(D_ + 0.2), ust(D_ + 0.2) + 1 + SV], [yy(D_ + 0.2), ust(D_) - su.kal - ka], [yy(DD), ust(DD) - su.kal - ka]], x, x + 0.1, mt('trim', st)), o++ * 0.6 + 9,
      { kod: null, ad: 'Sundurma kapama', satir: [['Bu parça', `${i ? 'sağ' : 'sol'} yan · ${fmtc(D_)} cm`], ['Biçim', 'panelin yan yüzünü örter; ölçü gösterim'], ['Liste', LS.kapama]] });
  });
});

/* Duvar üstü omegaları: saçak omegası, duvar omegası, baş makas omegası, iç duvar omegası */
function serit(o, perp, out) {   // hat çerçevesi: yerel x hattan dışa, yerel z hat boyunca
  const u = o === 'h' ? [0, out] : [out, 0], r = Math.atan2(u[1], u[0]);
  const zOf = a => o === 'h' ? a * u[1] : -a * u[0];
  return { yeni: () => cerceve(r, o === 'h' ? 0 : perp, o === 'h' ? perp : 0), zOf };
}
{
  let oo = 0;
  D.omega_duvar.forEach(sg => {
    const ic = sg.tur === 'ic', PL = ic && !sg.sirt ? 375 : 250;   // 60'lık omega L 3750; 100'lük duvar omegası (iç duvar üstünde de) L 2500
    const bas = sg.tur === 'bas', S = serit(sg.o, sg.perp, sg.out), n = Math.ceil((sg.a1 - sg.a0) / PL - 1e-6);
    const SR = ic ? (sg.sirt || 6.5) : OM100;   // iç duvar omegasının sırtı: 60'lıkta 6,5; 100'lük iç duvarda modelden (100'lük duvar omegası; Lokman 29 ve 30.10.2026: 10,5)
    const [uI, uD] = ic ? [-SR / 2, SR / 2] : [5 + HS - OM100, 5 + HS];   // iç ve dış kanadın iç yüzü (yerel x dışa); 100'lükte dış kanat H kanadının dış yüzünde
    for (let k = 0; k < n; k++) {
      const a0 = sg.a0 + k * PL, a1 = Math.min(sg.a1, a0 + PL), [z0, z1] = [S.zOf(a0 + 0.2), S.zOf(a1 - 0.2)].sort((p, q) => p - q);
      const g = S.yeni(), m = mat('frame', AD.omega), b = (u0, u1, h0, h1) => g.add(lb(u0, u1, h0, h1, z0, z1, m));
      b(uI - SAC, uD + SAC, H, H + SAC);
      if (sg.tur === 'sacak') {
        // içte 3 cm kanat + içe ayak (`OMG_AYAK`); dışta 3 cm kanat, ucunda yukarı ve dışa eğik dudak. Lokman çizimi (25.10.2026); ayak ve dudak
        // sac malzeme dosyasından (Lokman, 4.12.2026 05:09:45 UTC: "geriye kalan tümünü mühendis çizimine uy"): ayak 20 mm; dudak 20 mm, kanatla 13°
        // (kural tablosu `omega_uclari`: `sacak_dudagi_disa_mm` 4,65 ve `sacak_dudagi_yukari_mm` 19,45; alttaki satırın sayıları odur, test eşitliği denetler)
        b(uI - SAC, uI, H - 3, H); b(uI - OMG_AYAK, uI, H - 3 - SAC, H - 3); b(uD, uD + SAC, H - 3, H);
        const sl = lc(uD + SAC / 2, H - 3, uD + 0.515, H - 1.055, m, SAC, Math.abs(z1 - z0)); sl.position.z = (z0 + z1) / 200; g.add(sl);
        const d0 = [uD + SAC / 2, H - 3], d1 = [uD + 0.515, H - 1.055];   // dudağın iki ucu: üstteki satırın sayıları (saçak ve kubbe hakemleri o satırı okur)
        // ezmeler (`omega_uclari`): ayağın ucunda üstte; dudağın ucunda içte (uç içe ve geri kıvrılır, dudağın iç yüzüne yatar)
        b(uI - OMG_AYAK, uI - OMG_AYAK + OM_EZME, H - 3, H - 3 + SAC);
        const dl = Math.hypot(d1[0] - d0[0], d1[1] - d0[1]), du = [(d1[0] - d0[0]) / dl, (d1[1] - d0[1]) / dl], dn = [-du[1] * SAC, du[0] * SAC];
        const ez = lc(d1[0] - du[0] * DUDAK_EZME + dn[0], d1[1] - du[1] * DUDAK_EZME + dn[1], d1[0] + dn[0], d1[1] + dn[1], m, SAC, Math.abs(z1 - z0)); ez.position.z = (z0 + z1) / 200; g.add(ez);
      } else if (bas) {   // içte 3 cm açık yanak, ucunda içe ayak; dışta U yanak (baş makas betopanı bu U'ya girer)
        const K = BAS_KANAT, U0 = uD + SAC, U1 = U0 + BAS_U;
        // BMK (Lokman, 7.12.2026 15:36:14 UTC, "baş makas omegasının kulağını kes"): saçağa çıkan uçta (`kulaksiz`) iç kulak (yanak, ayak, ezme) kesilir; montajcı sahada keser.
        // Saçak sacı yerinde kalır (15:26:03 UTC: "saçak sacının yüksekliği ile oynama sadece kestiğin yer")
        const ku = (sg.kulaksiz || []).map(([p, q]) => [S.zOf(p), S.zOf(q)].sort((x, y) => x - y));
        const icZ = ku.reduce((ar, [k0, k1]) => ar.flatMap(([p, q]) => k1 <= p || k0 >= q ? [[p, q]] : [...(k0 > p ? [[p, k0]] : []), ...(k1 < q ? [[k1, q]] : [])]), [[z0, z1]]);
        const bi = (u0, u1, h0, h1) => icZ.forEach(([p, q]) => g.add(lb(u0, u1, h0, h1, p, q, m)));
        bi(uI - SAC, uI, H - K, H); bi(uI - OMG_AYAK, uI, H - K - SAC, H - K);
        b(uD, U0, H - K, H); b(uD, U1 + SAC, H - K - SAC, H - K); b(U1, U1 + SAC, H - K, H - K + BAS_DUDAK);
        // ezmeler (`omega_uclari`): ayağın ucunda üstte; U yanağının ucunda içte
        bi(uI - OMG_AYAK, uI - OMG_AYAK + OM_EZME, H - K, H - K + SAC); b(U1 - SAC, U1, H - K + BAS_DUDAK - YANAK_EZME, H - K + BAS_DUDAK);
      } else if (ic) {   // 6,5 cm açıklık (100'lük iç duvarda sırt 10,5), 3 cm derinlik, iki yanda kulak (`OMG_AYAK`)
        b(uI - SAC, uI, H - 3, H); b(uD, uD + SAC, H - 3, H); b(uI - OMG_AYAK, uI, H - 3 - SAC, H - 3); b(uD, uD + OMG_AYAK, H - 3 - SAC, H - 3);
        b(uI - OMG_AYAK, uI - OMG_AYAK + OM_EZME, H - 3, H - 3 + SAC); b(uD + OMG_AYAK - OM_EZME, uD + OMG_AYAK, H - 3, H - 3 + SAC);   // iki kulağın ucunda üstte ezme (`omega_uclari`)
      }
      else {   // 100'lük duvar omegası: derinlik 3 cm; kanatların ucunda dışa 2,5 cm ayak (sac malzeme dosyası › 100'lük Duvar Omegası: 105 / 30 / 25 mm; BK-109)
        b(uI - SAC, uI, H - 3, H); b(uD, uD + SAC, H - 3, H); b(uI - OM_AYAK, uI, H - 3 - SAC, H - 3); b(uD, uD + OM_AYAK, H - 3 - SAC, H - 3);
        // ayağın ucunda ezme: uç yukarı ve geri kıvrılır, ayağın üstüne yatar (Lokman, 3.12.2026 08:41:07 UTC: "kulak kısmı daha sağlam olsun
        // diye yarım santim bükülüyor"; sac malzeme dosyasında ezme iki ayağın ucunda)
        b(uI - OM_AYAK, uI - OM_AYAK + OM_EZME, H - 3, H - 3 + SAC); b(uD + OM_AYAK - OM_EZME, uD + OM_AYAK, H - 3, H - 3 + SAC);
      }
      const ad = ic && sg.sirt ? '100’lük duvar omegası (iç duvar üstü)'
        : { sacak: '100’lük saçak omegası', duvar: '100’lük duvar omegası', bas: 'Baş makas omegası', ic: '60’lık duvar omegası (iç duvar üstü)' }[sg.tur];
      const ls = sg.liste || M.omega_liste[sg.tur];
      const ezmeY = `ayağın ucunda ${fmt(OM_EZME * 10)} mm ezme`;
      const kesit = { sacak: `üst 10,5 cm (2 + 100 + 2 mm H kanatları), dış kanat dışarıda tam yaslanır; içte 3 cm kanat + içe ${fmt(OMG_AYAK)} cm ayak; dışta 3 cm kanat, ucunda yukarı ve dışa eğik 2 cm dudak (kanatla 13°); ${ezmeY}, dudağın ucunda ${fmt(DUDAK_EZME * 10)} mm ezme; içteki aralıklara silikonize mastik; sac 1 mm (Lokman çizimi, 25.10.2026; ayak ve dudak sac malzeme dosyasından)`, duvar: `üst 10,5 cm (2 + 100 + 2 mm H kanatları), dış kanat dışarıda tam yaslanır; iki yanda 3 cm kanat, kanatların ucunda dışa 2,5 cm ayak (sac malzeme dosyası); ayağın ucunda ${fmt(OM_EZME * 10)} mm ezme (Lokman, 3.12.2026); içteki aralıklara silikonize mastik; sac 1 mm`,
        bas: `üst 10,5 cm (2 + 100 + 2 mm H kanatları), dış kanat dışarıda tam yaslanır; derinlik ${BAS_KANAT} cm; içte 3 cm açık yanak, ucunda içe ${fmt(OMG_AYAK)} cm ayak; dışta U (dıştan ${fmt(D.sac.omega_uclari.bas_makas_u_mm)} mm, yanağı ${fmt(D.sac.omega_uclari.bas_makas_yanagi_mm)} mm): 8 mm baş makas betopanı bu U’ya girer, betopan makasa dayanır; makas dış kanatla aynı hizada; ${ezmeY}, U yanağının ucunda ${fmt(YANAK_EZME * 10)} mm ezme; içteki aralığa silikonize mastik; sac 1 mm (Lokman, 25.10.2026; ayak ve U sac malzeme dosyasından)`,
        ic: sg.sirt ? `sırt ${fmt(sg.sirt)} cm (2 + 100 + 2 mm H kanatları + 1 mm), derinlik 3 cm, iki yanda ${fmt(OMG_AYAK)} cm kulak, kulağın ucunda ${fmt(OM_EZME * 10)} mm ezme: öteki ölçüleri 60’lık omeganın; kapı üstlerinden ve H’lardan kesintisiz geçer; sac 1 mm (Lokman, 29.10.2026)`
          : `6,5 cm açıklık (6 cm pano + iki yanda H sacı 2 + 2 mm), derinlik 3 cm, iki yanda ${fmt(OMG_AYAK)} cm kulak, kulağın ucunda ${fmt(OM_EZME * 10)} mm ezme; kapı üstlerinden ve H’lardan kesintisiz geçer; sac 1 mm (Lokman, 25.10.2026)` }[sg.tur];
      const kod = sg.kart || KB('omega_' + sg.tur);   // iç duvar omegasının kartı modelden (OM-01; 100'lük iç duvarda OM-02, 100'lük duvar omegası)
      add(AD.omega, g, oo++ * 0.6, { kod, ad, satir: [['Bu parça', `${sg.yer} · L ${fmtc(a1 - a0)} cm`], ...(sg.hat ? [['Hat', sg.hat]] : []), ['Kesit', kesit], ['Liste', ls], ...(ic ? [['Kaynak', sg.sirt ? `Lokman, 30.10.2026: iç duvar üstü omegası 100’lük duvar omegasıdır; 29.10.2026: sırtı ${fmt(sg.sirt)} cm, öteki ölçüleri 60’lık omeganın` : 'Lokman, 25.10.2026: iç duvarların üstüne 60’lık omega']] : []), ...kartSat(kod)] });
    }
  });
}

/* Saçak sacı: tırnak 2 → saçak altı 30 → alın (çatıdan) → makasa doğru kıvrım 7, ucunda 1 cm ezme (kural tablosu `sacak_saci`; sac malzeme
   dosyası; Lokman, 4.12.2026: "saçak sacında çizime uy ama 30 cm olacak"). 4.12.2026'ya kadar tırnak 3, kıvrım 10 cm çizildi.
   Saçaklar veriden (D.sacak; R çatının anahtarı). */
/* Tırnak (Lokman, 28.11.2026; kayıt `kurallar/yerlesim/prefabrik.json › sacak_saci_yerlesimi.tirnak`): yatay değil, aşağı kıvrık (2 cm; 4.12.2026'ya kadar 3 cm);
   saçak omegasının dış kanadının dış yüzünde (duvar dış yüzünden 0,3 cm), dış kanadın ucundaki dudağın içine iner. Omeganın üstüne yatmaz.
   Saçak altı tırnağın üst ucundan başlar, alına kadar (tırnaktan alına ölçülür). Test: testler/paket/test_rehber_sacak_tirnagi.py. */
const SACAK_TIRNAK = SCS.tirnak_mm / 10, SACAK_KIVRIM = SCS.kivrim_mm / 10, SACAK_EZME = SCS.ezme_mm / 10, SACAK_TIRNAK_X = 5 + HS + SAC - 5;   // omega çerçevesinde dış kanat uD = 5 + HS, kalınlığı SAC; duvar dış yüzü eksenden 5 cm
const SACAK = D.sacak.map(e => ({ ...e, R: RF[e.R] }));
{
  let to = 0;
  // D-220 (Lokman, 7.12.2026 19:24:25 UTC: "mavi sacak omegasının 1 mm altına indir sarı sacak sacını"; kart 19:24:59 UTC): veride `soa`
  // varsa saçak altı ve tırnağı 3 mm iner (üst yüzü omeganın alt yüzünün 1 mm altında); alın o kadar uzar, üst ucu, kıvrım, aşık ve OSB aynı.
  const hs = TB - 0.05 - (D.soa ? 0.3 : 0);
  // Kıvrım son aşığın üstünde, kaplamanın altında kalır (Lokman, 11.11.2026: "saçak sacı son koyulan aşığın üzerine gelecek"; 15:59
  // eskiz kartı "Doğru, böyle yap"): kıvrımın alt yüzü aşık oturma yüzünden eğime dik AH - SAC (aşığın üstü) yukarıda; makasın ucu duvarın 30 cm dışında, alın
  // 30,2'de. Kalkan köşesinde kıvrımın son 2,2 cm'si C kapamanın üst kanadının üstüne biner (1 mm yukarıda; C kapama aşık adımında takılır).
  const KAL = D.kalkan.map(G => { const w = cerceve(G.r, ...G.O); w.updateMatrixWorld(); return { w, s0: Math.min(G.uc.A, G.uc.B) - 1, s1: Math.max(G.uc.A, G.uc.B) + 1 }; });
  const kalkanda = q => KAL.some(({ w, s0, s1 }) => { const v = w.worldToLocal(q.clone()); return Math.abs(v.z * 100 - 30.2) < 0.5 && v.x * 100 > s0 && v.x * 100 < s1; });
  SACAK.forEach(e => {
    const S = serit(e.o, e.face, e.out), n = Math.ceil((e.a1 - e.a0) / 250 - 1e-6);
    // `kay` (BK-99, D-187): çatısı üretim makaslarıyla saçağa kaymış köşe kırmasında da sac ana çatıdaki yerindedir (Lokman, 29.11.2026
    // 09:53 UTC: "birebir ana çatı sacak sacı ile aynı 30 cm"; 30.11.2026 20:20 UTC, tırnağın dudağın içinde olduğu kesite: "bu doğru").
    // Yüzün düzlemi `kay` kadar kayıktır; kıvrım yine son aşığın üstüne oturur, kotu o düzlemden alınır.
    const KAY = e.kay || 0, ht = TB + HEEL + (KAY - 0.2) * e.R.tan + (D212 && OSBK ? AH + OSBK + SAC : AH - SAC / 2) / e.R.cos, dk = SAC / e.R.cos, CK = 0.2 + C_KANAT;   // BK-117 (D-212) hata 6: OSB varsa kıvrım OSB'nin ve nem bariyerinin üstünde
    // `gonye`: hattın komşu saçakla köşede buluşan ucu; sacın bütün kesiti (tırnak, saçak altı, alın, kıvrım) orada 45° kesilir (Lokman,
    // 30.11.2026 07:03 UTC: "sağdaki saçak sacı ile veranda sacak sacı 45 derece zaviyeli kesilecek ve 90 derece olarak birleşecek").
    const AL = 30.2, zMax = Math.max(S.zOf(e.a0), S.zOf(e.a1)) / 100;
    const GZ = (e.gonye || []).map(u => S.zOf(e[u]) / 100).map(zc => [zc, Math.abs(zc - zMax) < 1e-6 ? 1 : -1]);
    const ucK = [e.f0, e.f1].map(a => { const g = S.yeni(); g.updateMatrixWorld(); return kalkanda(new THREE.Vector3(0.2, 0, S.zOf(a) / 100).applyMatrix4(g.matrixWorld)); });
    for (let k = 0; k < n; k++) {
      const a0 = e.a0 + k * 250, a1 = Math.min(e.a1, a0 + 250), [z0, z1] = [S.zOf(a0), S.zOf(a1)].sort((p, q) => p - q);
      const g = S.yeni(), m = mat('trim', AD.sacak);
      // D-220 (Lokman, 7.12.2026 19:25:43 UTC: "şimdi saçak sacını baş makas omegasının kesilen parçasının altına sok"): `soa` ile saçak altı
      // kalkan ucunda baş makas omegasının sırtının altından geçer, U'nun iç yanağına dayanır (betopan + sac kadar kısa)
      const KU = D.soa ? BET_T + SAC : 0, T0 = e.t0 > e.f0 + 0.5 ? e.t0 + KU : e.t0, T1 = e.t1 < e.f1 - 0.5 ? e.t1 - KU : e.t1;
      const t0 = Math.max(a0, T0), t1 = Math.min(a1, T1);         // saçak altı baş makasın betopanına dayanır, orada kesilir (Lokman, 26.10.2026)
      if (t1 > t0) {   // saçak altı + tırnak: Lokman çizimi (28.11.2026 18:38 İstanbul) ve kartı (16:05 UTC, "Doğru; uç alınla aynı hizada", eskiz r07)
        const [u0, u1] = [S.zOf(t0), S.zOf(t1)].sort((p, q) => p - q);
        const sa = lb(SACAK_TIRNAK_X, AL, hs - SAC, hs, u0, u1, m);                             // saçak altı: tırnağın üst ucundan alına
        const tr = lb(SACAK_TIRNAK_X, SACAK_TIRNAK_X + SAC, hs - SACAK_TIRNAK, hs - SAC, u0, u1, m);   // tırnak aşağı kıvrık (2 cm; kural tablosu `sacak_saci`), omeganın dudağının içinde
        g.add(sa); g.add(tr);
        GZ.forEach(([zc, yon]) => { gonyele(sa, zc, yon, AL / 100); gonyele(tr, zc, yon, AL / 100); });   // köşede sacın bütün kesiti 45° kesilir
      }
      const f0 = Math.max(a0, e.f0), f1 = Math.min(a1, e.f1);
      if (f1 > f0) {
        const kes = [f0, f1];
        if (ucK[0] && f0 < e.f0 + CK && f1 > e.f0 + CK) kes.splice(1, 0, e.f0 + CK);
        if (ucK[1] && f1 > e.f1 - CK && f0 < e.f1 - CK) kes.splice(kes.length - 1, 0, e.f1 - CK);
        for (let j = 0; j + 1 < kes.length; j++) {
          const b0 = kes[j], b1 = kes[j + 1], h = ht + ((ucK[0] && b1 <= e.f0 + CK + 1e-6) || (ucK[1] && b0 >= e.f1 - CK - 1e-6) ? dk : 0);
          const [y0, y1] = [S.zOf(b0), S.zOf(b1)].sort((p, q) => p - q);
          const al = lb(AL, AL + SAC, hs - SAC, h, y0, y1, m); g.add(al);   // alın: saçak altından son aşığın üstüne (35 mm'lik aşıkla 13,8 cm)
          // makasa doğru kıvrım: aşığın üstünde, kaplamanın altında. Kıvrım ve ucundaki ezme 0,5 mm çizilir (sacın kalınlığı): kıvrım üstte,
          // ezme (sac kendi altına katlanır) altta aşığa oturur; ikisi birlikte 1 mm tutar.
          const KV = SACAK_KIVRIM / 2, yer = o => { o.position.x = (AL - KV * e.R.cos) / 100; o.position.y = (h + KV * e.R.sin) / 100; o.rotation.z = -e.R.th; g.add(o); return o; };
          const fl = yer(lb(-KV, KV, 0, SAC / 2, y0, y1, m)), ez = yer(lb(-KV, -KV + SACAK_EZME, -SAC / 2, 0, y0, y1, m));
          GZ.forEach(([zc, yon]) => { [al, fl, ez].forEach(o => gonyele(o, zc, yon, AL / 100)); });
        }
      }
      add(AD.sacak, g, to++ * 0.5, { kod: KB('sacak'), ad: 'Saçak sacı', satir: [['Bu parça', `${e.ad} · L ${fmtc(a1 - a0)} cm`], ['Profil', `tırnak ${fmtc(SACAK_TIRNAK)} → saçak altı 30 → alın ${fmt(ht - hs + SAC)} → makasa doğru kıvrım ${fmtc(SACAK_KIVRIM)}; kıvrımın ucunda ${fmtc(SACAK_EZME)} cm ezme (sac kendi altına katlanır)`], ['Kesit', 'sac malzeme dosyasındaki kesit, saçak altı 30 cm (Lokman, 4.12.2026)'], ['Tırnak', 'aşağı kıvrık, saçak omegasının dış kanadındaki dudağın içine iner; omeganın üstüne yatmaz; saçak altı tırnaktan alına ölçülür (Lokman çizimi, 28.11.2026)'], ['Kıvrım', 'son aşığın üstünde, trapez sacın altında kalır; alt yüzü aşığın üst kanadı hizasında; kalkan köşesinde C kapamanın üstüne biner (Lokman, 11.11.2026)'], ['Sıra', 'aşıklardan sonra, dereden önce (Lokman, 26.10.2026)'], ['Uçta', 'saçak altı baş makasın (betopanının) hizasında kesilir; alın ve kıvrım köşeye, alın sacına kadar devam eder (Lokman, 26.10.2026)'], ...(e.not ? [['Bu çatıda', e.not]] : []), ['Liste', M.sacak_liste], ...kartSat(KB('sacak'))] });
    }
  });
}

/* Makaslar (62 m²: yerleri ve kesitleri SketchUp modelinden; iç çubuklar Alpha Mini düzeni: Warren). Her makasın çatısı (R), yönü
   (y: makas y boyunca, x: x boyunca), duvar hizasındaki dikmeleri (wl), göz sayısı (NB) ve ilk düğümü (T0) veriden. */
// dus: üst başlığın aşık oturma yüzünden aşağısı (cm). Baş makasta 1 mm: Z'nin üst kanadı makasla aşığın arasına girer (Lokman, 9.11.2026).
function makasKur(R, s0, s1, wl, NB, T0, m, dus = 0) {
  const g = new THREE.Group(), sm = R.M, off = CH / 2 / R.cos, yt = s => ysR(R, s) - dus / R.cos - off, yb = TB + CH / 2;
  g.add(lc(s0, yb, s1, yb, m));
  g.add(lcDus(s0, yt(s0), sm, yt(sm), m)); g.add(lcDus(s1, yt(s1), sm, yt(sm), m));
  // uç dikmeleri: üstü eğimin alçak kenarında biter, aşık oturma yüzünün üstüne taşmaz (Lokman, 9.11.2026: "çakışma olmasın tam değme olsun")
  [s0 + 2.25, s1 - 2.25].forEach(s => g.add(lc(s, TB, s, Math.min(ysR(R, s - 2.25), ysR(R, s + 2.25)) - dus / R.cos, m)));
  wl.forEach(s => g.add(lc(s, TB + CH, s, yt(s) - off, m)));
  const P = (s1 - s0 - 2 * T0) / NB, T = k => s0 + T0 + k * P, B = k => s0 + T0 + P / 2 + k * P;
  for (let k = 0; k < NB; k++) { g.add(lc(T(k) + 4, yt(T(k) + 4), B(k), yb, m)); g.add(lc(B(k), yb, T(k + 1) - 4, yt(T(k + 1) - 4), m)); }
  return { g, P };
}
function araMakas(R, s0, s1, zb, nps, m) {   // cumba ara makası: alt başlığı ana makasların üst başlığında, üstü cumba eğiminde
  const sm = R.M, g = new THREE.Group(), off = CH / 2 / R.cos, yt = s => ysR(R, s) - off, yb = zb + CH / 2;
  g.add(lc(s0, yb, s1, yb, m)); g.add(lc(s0, yt(s0), sm, yt(sm), m)); g.add(lc(s1, yt(s1), sm, yt(sm), m));
  [-1, 1].forEach(side => {
    const e = side < 0 ? s0 + 2.25 : s1 - 2.25, pts = Array.from({ length: nps + 1 }, (_, k) => e + (sm - e) * k / nps);
    pts.forEach((s, k) => { if (k < nps || side < 0) g.add(lc(s, zb + CH, s, yt(s) - off, m)); });
    for (let k = 0; k < nps; k++) g.add(lc(pts[k], yb, pts[k + 1], yt(pts[k + 1]) - off, m));
  });
  return g;
}
D.makas.forEach((mk, i) => {
  if (mk.uretim) return;   // makas orijinal üretim çiziminden (D.ek; `ek.py` › uretim_makaslari); yeri ve adı öteki parçalar için veride kalır
  const ara = mk.aile === 'ara', step = AD.makas, m = mat('truss', step), R = RF[mk.R];
  let g, P = 0;
  if (!ara) { const r = makasKur(R, mk.bas, mk.son, mk.wl, mk.NB, mk.T0, m, mk.rol === 'bas' ? SAC : 0); g = r.g; P = r.P; }
  else g = araMakas(R, mk.bas, mk.son, ysR(RF[mk.zR], mk.yuz), mk.nps, m);
  const w = mk.yon === 'y' ? cerceve(Math.PI / 2, mk.konum, 0) : cerceve(0, 0, mk.konum); w.add(g);
  const kod = mk.kod !== undefined ? mk.kod : ara ? null : mk.rol === 'bas' ? 'MA-01' : 'MA-02';   // İE-15 K6: çapraz cumbanın ara makası MA-05
  const yer = mk.yon === 'y' ? `x = ${fmtc(mk.konum)} cm (sol dış yüzden)` : mk.konum > D.dis[1] ? `y = ${fmtc(mk.konum)} cm (arka duvarın arkasında)` : `y = ${fmtc(mk.konum)} cm (ön duvarın ${mk.konum < 0 ? 'önünde' : 'arkasında'})`;
  const span = mk.son - mk.bas;
  add(step, w, i, { kod, ad: kart(kod, mk.kart_ad || M.ara_ad), satir: [
    ['Bu parça', `${mk.ad} · ${ara ? `L ${fmtc(span)} cm, ana makasların üst başlıklarına oturur` : `açıklık ${fmtc(span)} cm`}`], ['Yer', yer],
    ['Çatı', mk.cati],
    ...(ara ? [['Görev', M.ara_gorev]] : [['İç çubuklar', `Warren, ${2 * mk.NB} çapraz · göz ${fmt(P)} cm · 10 cm topuk, duvar hizasında dikme`]]),
    ['Profil', M.makas_profil], ['Kaynak', mk.kaynak || M.makas_kaynak], ...kartSat(kod)] });
});

// Cumbanın iç ucundaki tek C (BK-113, `rehber.cumba_ic_ucu`; Lokman, 6 Aralık 2026 05:10:46 UTC): ana çatının baş makasının önünde, cumba
// makasının üst başlığının çizgisinde; cumbanın aşıkları ona biner.
(D.asik_c || []).forEach(c => {
  const R = RF[c.R], m = mat('truss', AD.makas), g = new THREE.Group(), off = CH / 2 / R.cos, yt = s => ysR(R, s) - off;
  g.add(lcDus(c.bas, yt(c.bas), R.M, yt(R.M), m)); g.add(lcDus(c.son, yt(c.son), R.M, yt(R.M), m));
  const w = c.yon === 'y' ? cerceve(Math.PI / 2, c.konum, 0) : cerceve(0, 0, c.konum); w.add(g);
  add(AD.makas, w, 800, { kod: null, ad: c.ad, satir: [['Bu parça', c.bu], ['Görev', 'cumbanın aşıkları bu C\'ye biner'], ['Betopan', 'C\'nin önde durduğu yerde baş makas betopanı yoktur'], ['Profil', M.makas_profil]] });
});

/* Çatı yüzleri: yerel s (eğim boyunca, makas ucundan), t (saçak boyunca), n (aşık oturma yüzünden dik). Yüzler veriden (D.yuz):
   E saçak noktası, d eğim yönü (plan), R çatı, poly plan çokgeni (62 m²'de dere hattında kırpılmış), dere hattı (varsa).
   Kalkanlardan önce kurulur: baş makas Z'sinin ucu da yandaki yüze göre kesilir (rake, komsu 'z'). */
const YUZ = Object.fromEntries(Object.entries(D.yuz).map(([k, Y]) => [k, { ...Y, R: RF[Y.R] }]));
Object.values(YUZ).forEach(Y => {
  const [dx, dy] = Y.d, R = Y.R, c = R.cos, s = R.sin;
  const dS = new THREE.Vector3(dx * c, s, -dy * c), nS = new THREE.Vector3(-dx * s, c, dy * s), zS = new THREE.Vector3().crossVectors(dS, nS);
  Y.q = new THREE.Quaternion().setFromRotationMatrix(new THREE.Matrix4().makeBasis(dS, nS, zS));
  Y.yerel = ([x, y]) => { const px = x - Y.E[0], py = y - Y.E[1]; return [(px * dx + py * dy) / c, px * dy - py * dx]; };
  Y.tOf = (x, y) => Y.yerel([x, y])[1];
  Y.P = ccw(Y.poly.map(Y.yerel));
  Y.PA = Y.poly_asik ? ccw(Y.poly_asik.map(Y.yerel)) : Y.P;   // aşığın yüzü: Motor'un karkası (D-135; cumbanın altında da sürer)
  Y.grup = () => { const g = new THREE.Group(); g.quaternion.copy(Y.q); g.position.set(X(Y.E[0]), (TB + HEEL) / 100, Z(Y.E[1])); return g; };
});
// Saçakta trapez sac derenin içine girer (BK-109; Lokman, 3.12.2026 06:24:13 UTC: "saçın saçakta bittiği noktada sac 3-5 cm derenin içine
// girmeli"): deresi olan saçakta sacın ucu saçak sacının alnını `kaplama_sacak.dereye_tasma_cm` geçer. Y.PK kaplamanın çokgenidir: dere
// hattına oturan saçak kenarı dışarı alınır; komşu kenarlar (kalkan, kırma hattı, vadi) kendi doğrultularında uzar. Öteki katmanlar (aşık,
// OSB, nem bariyeri, saçak sacı) Y.P'de kalır. Panelin kendi kotundaki deresi (`alt`) çatı yüzünün deresi değildir.
const SACAK_TAS = SACP && SACP.kaplama_sacak && D.kaplama.mahya_hadveli ? SACP.kaplama_sacak.dereye_tasma_cm : 0;   // hadveli mahya = trapez sac
if (SACAK_TAS) Object.values(YUZ).forEach(Y => {
  const P = Y.poly, n = P.length, Q = P.map(p => p.slice()); let uzadi = false;
  ((D.dere || {}).hatlar || []).forEach(h => {
    // Sac yüzün düzleminden TR0 kadar yukarıdadır ve eğime dik kesilir: ucu planda TR0 × sin(eğim) kadar dışarıdadır. Çokgenin kenarı o kadar
    // içeride durur; sacın ucu derenin iç kenarını tam `dereye_tasma_cm` geçer (ölçüm: `kutular.js`, `test_bk109_sac_parcalari.py`).
    const e = h.yon === 'x' ? 1 : 0, b = 1 - e, l = Math.min(h.a0, h.a1), u = Math.max(h.a0, h.a1), hedef = h.kenar + h.out * (SACAK_TAS - TR0 * Y.R.sin);
    if (h.alt !== undefined || Y.d[e] * h.out > -0.5) return;   // derenin dışı yüzün eğim yönünün tersindedir
    const uzat = (K, V) => { const de = V[e] - K[e], k = Math.abs(de) < 1e-6 ? null : (hedef - K[e]) / de, N = V.slice();
      if (k === null) N[e] = hedef; else { N[0] = K[0] + (V[0] - K[0]) * k; N[1] = K[1] + (V[1] - K[1]) * k; } return N; };
    for (let j = 0; j < n; j++) {
      const A = P[j], B = P[(j + 1) % n];
      if (Math.abs(A[e] - B[e]) > 0.05 || Math.abs(A[e] - h.kenar) > 3 || (hedef - A[e]) * h.out <= 0) continue;
      if (Math.min(Math.max(A[b], B[b]), u) - Math.max(Math.min(A[b], B[b]), l) < 1) continue;
      Q[j] = uzat(P[(j + n - 1) % n], A); Q[(j + 1) % n] = uzat(P[(j + 2) % n], B); uzadi = true;
    }
  });
  if (uzadi) Y.PK = ccw(Q.map(Y.yerel));
});
/* Kalkanlar: baş makas betopanı (makas uçlarına artanı), baş makas Z'si (sonra C kapama ve alın sacı) */
// Kalkan çerçevesi: yerel x = s (makas boyunca), z = o (kalkan yüzünden dışa); oT makasın dış yüzü = baş makas omegasının dış kanadı
// (Lokman çizimi 25.10.2026: betopan makasa dayanır, alt ucu omeganın dış kanalına oturur), oTip alın sacının yüzü.
// Kalkanlar veriden (D.kalkan): r dönüş, O plan noktası, R çatı, p (s → plan: p · s), uçlar, duvarlar, betopan parçaları ve uç dolguları.
const KALKAN = D.kalkan.map(G => ({ ...G, R: RF[G.R], plan: s => G.p * s, oT: BAS_DIS }));
KALKAN.forEach(G => { G.h = s => ysR(G.R, G.plan(s)); G.oTip = 30.2; G.ob = G.oT + BET_T; });   // ob: 8 mm betopanın dış yüzü
// 4.12.2026 (Lokman: "geriye kalan tümünü mühendis çizimine uy"; alın sacına: "bunu 30 olacak şeklide çiz"): ölçüler kural tablosundan
// (`bas_makas_zsi`, `alin_saci`; sac malzeme dosyası): Z 40 / 70 / 20 mm, tırnak gövdeyle 49°; alın sacının tırnağı 20 mm. Yer ve değme kuralı
// aşağıdaki gibi kalır. 9.11.2026 çiziminde iki tırnak 3 cm, açı 30° idi.
// Baş makas Z'si ve alın sacının tırnağı (yer ve değme: Lokman, 9.11.2026; çizim ve "çakışma olmasın tam değme olsun"): Z'nin üst kanadı
// makasın ve betopanın üstünde, gövdesi betopanın dış yüzünde, tırnağı dışa ve yukarı. Alın sacının tırnağı Z'nin gövdesi boyunca iner;
// alt ucu Z'nin tırnağının iç yüzüne değer (kıvrımda daha aşağı inemez). Saçak altı tırnağın üst ucunda.
const Z_UST = ZS.ust_mm / 10, Z_GOVDE = ZS.govde_mm / 10, Z_TIRNAK = ZS.tirnak_mm / 10, Z_ACI = ZS.tirnak_govdeyle_derece * Math.PI / 180, ALIN_TIRNAK = ALS.tirnak_mm / 10, ZOB = BAS_DIS + BET_T;
const ZT0 = [ZOB + SAC / 2, -Z_GOVDE + SAC / 2], ZT1 = [ZT0[0] + Z_TIRNAK * Math.sin(Z_ACI), ZT0[1] + Z_TIRNAK * Math.cos(Z_ACI)];   // Z'nin tırnağının orta çizgisi
const TIRNAK_ALT = (ZT0[1] + SAC / 2 * Math.sin(Z_ACI)) + (ZOB + 2 * SAC - (ZT0[0] - SAC / 2 * Math.cos(Z_ACI))) / Math.tan(Z_ACI);   // değme noktası
const SACAK_ALTI = TIRNAK_ALT + ALIN_TIRNAK;   // alın sacının saçak altının üst yüzü (makas üstünden, eğime dik)
function rake(G, end, m, uzat = 0, komsu = false, ustDusey = false) {
  const sE = G.uc[end], dir = Math.sign(G.sm - sE), sT = sE - dir * (0.2 + uzat), sm = (sT + G.sm) / 2, Ls = Math.abs(G.sm - sT) / G.R.cos;
  const w = cerceve(G.r, ...G.O), g = new THREE.Group(); w.add(g);
  g.position.set(sm / 100, G.h(sm) / 100, 0); g.rotation.z = dir * G.R.th;
  // x0, x1: parçanın eğik kenar boyunca yeri (yerel x, ortadan; verilmezse kenarın tamamı). Mahya ucu düşey kesilir (mahya düzlemi:
  // x = dir · (Ls/2 + p · tan θ)); iki yüzün parçaları mahyada birbirine değer, içine girmez (Lokman, 9.11.2026: "çakışma olmasın tam değme olsun").
  // Dereyle bitmeyen saçak ucunda (altUc yok: yanındaki saçak aynı düzlemde sürer, 62 m²'de cumba) aşık oturma yüzünün üstündeki kısım
  // da düşey kesilir; yandaki saçağın sacına değer, üstüne binmez.
  // ustDusey (C kapama): dereyle biten uçta da üst kısım düşey kesilir; saçak sacının alnının iç yüzüne değer, alından dışarı taşmaz.
  const tn = Math.tan(G.R.th), dusey = !G.altUc[end], ustD = dusey || ustDusey;
  // komsu (alın sacı): dereyle bitmeyen uçta yandaki çatının (veranda) yüzü ana saçağın altından geçiyorsa alın sacı o yüzün sacının üstüne
  // oturur; sacın hadve tepelerinin düzleminin altında kalan kısmı kesilir, kesik hadvelere değer (Lokman, 10.11.2026: "önce trapez sac
  // ve mahya gelir sonra alın sacı üzerini örter"; TK-01 ve TK-02'nin arka veranda köşesi, önce/sonra eskizine 21:17 kartı "Doğru, böyle yap").
  // komsu 'z' (baş makas Z'si, kenarın saçak ucundaki parçası): Z de alın sacı gibi o sacın üstünde biter; kesik Z'nin bütün kesitinde, kesim
  // noktasının o yüzün içinde olup olmadığına betopanın 1 cm dışında bakılır (Z'nin üst kanadı ana makasın üstünde, gövdesi yüzün kenarında;
  // Lokman, 12.11.2026: önce/sonra eskizine kart "Doğru, böyle yap"; TK-01 ve TK-02'de Z veranda makasına ve aşığa giriyordu)
  let kv = null, kesildi = false;
  const uc0 = (x, p) => (Math.abs(x - dir * Ls / 2) < 1e-6 ? dir * (Ls / 2 + p * tn) : ustD && p > 0 && Math.abs(x + dir * Ls / 2) < 1e-6 ? dir * (-Ls / 2 + p * tn) : x);
  const uc = (x, p, o) => {
    const u = uc0(x, p);
    if (!kv || Math.abs(x + dir * Ls / 2) > 1e-6) return u;
    const v = kv(p, o), r = v === null ? u : dir > 0 ? Math.max(u, Math.min(v, Ls / 2)) : Math.min(u, Math.max(v, -Ls / 2));
    if (Math.abs(r - u) > 1e-6) kesildi = true;
    return r;
  };
  const parca = (kes, x0, x1) => {   // kes: kesitin dört köşesi [o, p] (sırayla); x0 < x1
    const c = [];
    [x0, x1].forEach(x => kes.forEach(([o, p]) => c.push([uc(x, p, o), p, o])));
    g.add(mesh(hex(c), m));
  };
  const lev = (o0, o1, p0, p1, x0 = -Ls / 2, x1 = Ls / 2) => parca([[o0, p0], [o1, p0], [o1, p1], [o0, p1]], x0, x1);
  const egik = (o0, p0, o1, p1, x0 = -Ls / 2, x1 = Ls / 2, t = SAC) => {   // orta çizgisi (o0, p0) → (o1, p1), kalınlığı t (yazılmazsa SAC)
    const l = Math.hypot(o1 - o0, p1 - p0), n = [-(p1 - p0) / l * t / 2, (o1 - o0) / l * t / 2];
    parca([[o0 - n[0], p0 - n[1]], [o1 - n[0], p1 - n[1]], [o1 + n[0], p1 + n[1]], [o0 + n[0], p0 + n[1]]], x0, x1);
  };
  // Çatının üstündeki kısım (C kapamanın üst kanadı, alın sacının kıvrımı) yalnız çatı yüzünün üstünde: saçak ucundan başlayarak (x, o)
  // noktası bu çatının bir yüzüne girene kadar kısalır (62 m²: sol kalkanın ön ucunda ana çatı yüzü dere hattıyla sivrilir, altı cumba).
  w.updateMatrixWorld();
  const plan = (x, o) => { const v = new THREE.Vector3((sm + x * G.R.cos) / 100, 0, o / 100).applyMatrix4(w.matrixWorld); return [(v.x + D.dis[0] / 200) * 100, (D.dis[1] / 200 - v.z) * 100]; };
  const yuzde = (x, o) => { const q = plan(x, o); return Object.values(YUZ).some(Y => Y.R === G.R && cokgende(Y.P, Y.yerel(q))); };
  const catida = (o, x0 = -Ls / 2, x1 = Ls / 2) => {
    const e = dir > 0 ? x0 : x1;
    for (let d = 0; d < 80; d += 0.25) if (yuzde(e + dir * d, o)) return d === 0 ? [x0, x1] : dir > 0 ? [e + d, x1] : [x0, e - d];
    return [x0, x1];
  };
  if (komsu && dusey) {
    // yandaki yüz: saçak ucunun 5 cm içinde, saçağın ortasında başka bir çatının yüzü. Kenar o yüzle köşe kırmasında bitiyorsa (63 m²: ana çatının
    // sağ kalkanı veranda çatısının üstünde; yüz kırma hattının berisinde başlar) uçtan 15 ve 30 cm içeride de bakılır.
    const yandaki = d => { const q = plan(-dir * Ls / 2 + dir * d, G.oTip / 2); return Object.values(YUZ).find(Y => Y.R !== G.R && cokgende(Y.P, Y.yerel(q))); };
    const Y = yandaki(5) || yandaki(15) || yandaki(30);
    if (Y) {
      const [dx, dy] = Y.d, c = Y.R.cos, s = Y.R.sin, nS = new THREE.Vector3(-dx * s, c, dy * s), O = new THREE.Vector3(X(Y.E[0]), (TB + HEEL) / 100, Z(Y.E[1]));
      g.updateMatrixWorld(true);
      const V = (x, p, o) => new THREE.Vector3(x / 100, p / 100, o / 100).applyMatrix4(g.matrixWorld);
      const n = (x, p, o) => V(x, p, o).sub(O).dot(nS) * 100;   // cm, yüzün aşık oturma düzleminden
      const HT = TU1 + RIBH;   // yandaki yüzün hadve tepeleri
      // kesik yalnız yandaki yüzün üstünde: kesim noktasının planı o yüzün içinde değilse (yüz orada yok) uç olduğu gibi kalır
      kv = (p, o) => {
        const n0 = n(0, p, o), a = n(1, p, o) - n0; if (Math.abs(a) < 1e-9) return null;
        const x = (HT - n0) / a, v = V(x, p, komsu === 'z' ? G.ob + 1 : o), q = [(v.x + D.dis[0] / 200) * 100, (D.dis[1] / 200 - v.z) * 100];
        return cokgende(Y.P, Y.yerel(q)) ? x : null;
      };
    }
  }
  const xOf = (s, p = 0) => (s - sm + p * dir * Math.sin(G.R.th)) / G.R.cos;   // kalkan boyundaki s noktasının yerel x'i (p yüksekliğinde)
  return { w, Ls, lev, egik, dir, catida, xOf, plan, get kesik() { return kesildi; } };   // kesik: uç yandaki çatının yüzünde kesildi
}
function cokgende(P, [x, y]) {   // nokta çokgenin içinde mi
  let c = false;
  for (let i = 0, j = P.length - 1; i < P.length; j = i++) { const [xi, yi] = P[i], [xj, yj] = P[j]; if ((yi > y) !== (yj > y) && x < (xj - xi) * (y - yi) / (yj - yi) + xi) c = !c; }
  return c;
}
// Altı yüzlü parça (cm): c[0..3] bir uçtaki kesit, c[4..7] öteki uçtaki aynı köşeler. Yüzler dışa bakar; userData.k8 köşeleri (m) tutar.
function hex(c) {
  const v = c.map(([x, y, z]) => new THREE.Vector3(x / 100, y / 100, z / 100)), mrk = v.reduce((a, p) => a.add(p), new THREE.Vector3()).multiplyScalar(1 / 8);
  const yuz = [[0, 1, 2, 3], [4, 7, 6, 5], [0, 4, 5, 1], [1, 5, 6, 2], [2, 6, 7, 3], [3, 7, 4, 0]], pos = [];
  yuz.forEach(f => {
    const [a, b, cc, d] = f.map(i => v[i]), nrm = new THREE.Vector3().subVectors(cc, a).cross(new THREE.Vector3().subVectors(d, b));
    const ym = new THREE.Vector3().add(a).add(b).add(cc).add(d).multiplyScalar(0.25).sub(mrk);
    const q = nrm.dot(ym) >= 0 ? [a, b, cc, a, cc, d] : [a, d, cc, a, cc, b];
    q.forEach(p => pos.push(p.x, p.y, p.z));
  });
  const geo = new THREE.BufferGeometry(); geo.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); geo.computeVertexNormals();
  geo.userData.k8 = v.map(p => p.toArray());
  return geo;
}
// Yarıklı betopan levhası (Soru 14, B: veranda makasları kalkan betopanından geçer). lo–hi: levhanın iki ucu (cm), alt: alt kot (m),
// yt(s): üst kot (m; lo–hi arasında doğrusal), yar: [[c0, c1, z (cm)]] sıralı, kesişmeyen. Yarık alttan açıktır, üstü makasın üst kotu;
// üst kot levhanın üstüne çıkıyorsa levha orada ikiye ayrılır. Dönen: çokgenler [[s (cm), y (m)], …].
function yarikliLevha(lo, hi, alt, yt, yar) {
  const EPS = 1e-4, cikan = [];
  const temiz = P => P.filter((p, i) => { const q = P[(i + P.length - 1) % P.length]; return Math.abs(p[0] - q[0]) > EPS || Math.abs(p[1] - q[1]) > 1e-6; });
  const ekle = P => { const T = temiz(P); if (T.length >= 3) cikan.push(T); };
  let bas = lo, cur = [[lo, alt]];
  const kapat = sag => { if (sag - bas > EPS) ekle([...cur, [sag, alt], [sag, yt(sag)], [bas, yt(bas)]]); };
  yar.forEach(([r0, r1, zc]) => {
    const c0 = Math.max(r0, lo), c1 = Math.min(r1, hi), z = zc / 100, y0 = yt(c0), y1 = yt(c1);
    if (z < y0 - 1e-6 && z < y1 - 1e-6) { cur.push([c0, alt], [c0, z], [c1, z], [c1, alt]); return; }   // çentik: üstte levha kalır
    if (z >= y0 - 1e-6 && z >= y1 - 1e-6) { kapat(c0); bas = c1; cur = [[c1, alt]]; return; }            // boydan boya kesik
    const sx = c0 + (c1 - c0) * (z - y0) / (y1 - y0);                                                     // üst kenar yarığın içinde z'yi keser
    if (y0 > z) { if (sx - bas > EPS) ekle([...cur, [c0, alt], [c0, z], [sx, z], [bas, yt(bas)]]); bas = c1; cur = [[c1, alt]]; }
    else { kapat(c0); bas = sx; cur = [[sx, z], [c1, z], [c1, alt]]; }
  });
  kapat(hi);
  return cikan;
}
// Önünde cumba makası duran kalkanın betopanı (kural tablosu `betopan_cumba_makasi`; Lokman, 4.12.2026 21:52:06 UTC: "ana makasın önüne
// gelen cumba makasının olduğu yerde betopan kaplama yapmıyoruz"). ond: [{ s: [s0, s1] (cm), tepe (cm), ust(s) (m) }]: makasın kalkan boyunca
// iki ucu, mahyası ve üst başlığının dış çizgisi. Makasın önde durduğu yerde levhanın alt kenarı bu çizgidir; çizgi levhanın üst kenarına
// ulaşıyorsa levha orada yoktur. Yarıklar `yarikliLevha`'daki gibi alttan açıktır. Dönen: çokgenler [[s (cm), y (m)], …].
function ondeLevha(lo, hi, alt, yt, yar, ond) {
  const EPS = 1e-4, D_ = 1e-6, kir = new Set([lo, hi]);
  const ic = (c0, c1, s) => s > c0 && s < c1;
  const L = s => Math.max(alt, ...yar.filter(([c0, c1]) => ic(c0, c1, s)).map(y => y[2] / 100), ...ond.filter(o => ic(o.s[0], o.s[1], s)).map(o => o.ust(s)));
  const ekle = c => { if (c > lo + EPS && c < hi - EPS) kir.add(c); };
  yar.forEach(([c0, c1]) => { ekle(c0); ekle(c1); });
  ond.forEach(o => { ekle(o.s[0]); ekle(o.s[1]); ekle(o.tepe); });
  const sirali = () => [...kir].sort((a, b) => a - b);
  const kesisim = f => {   // f her aralıkta doğrusaldır: işaret değiştirdiği yer kırık olur
    const K = sirali();
    for (let i = 0; i + 1 < K.length; i++) {
      const p = K[i] + D_, q = K[i + 1] - D_, fp = f(p), fq = f(q);
      if (fp * fq < 0) ekle(p + (q - p) * fp / (fp - fq));
    }
  };
  ond.forEach(o => [alt, ...yar.map(y => y[2] / 100)].forEach(c => kesisim(s => (ic(o.s[0], o.s[1], s) ? o.ust(s) - c : 0))));
  kesisim(s => yt(s) - L(s));
  const K = sirali(), cikan = [];
  let altK = [], ustK = [];
  const temiz = P => P.filter((p, i) => { const q = P[(i + P.length - 1) % P.length]; return Math.abs(p[0] - q[0]) > EPS || Math.abs(p[1] - q[1]) > 1e-6; });
  const duz = P => P.filter((p, i) => { const a = P[(i + P.length - 1) % P.length], b = P[(i + 1) % P.length];   // aynı doğrudaki ara nokta atılır
    return Math.abs((p[0] - a[0]) * (b[1] - p[1]) - (p[1] - a[1]) * (b[0] - p[0])) > 1e-7; });
  const kapat = () => { const P = duz(temiz([...altK, ...ustK.reverse()])); if (P.length >= 3) cikan.push(P); altK = []; ustK = []; };
  for (let i = 0; i + 1 < K.length; i++) {
    const p = K[i], q = K[i + 1], m = (p + q) / 2;
    if (yt(m) - L(m) <= 1e-6) { kapat(); continue; }   // makasın önde durduğu yer (ya da boydan boya yarık): levha yok
    altK.push([p, Math.min(L(p + D_), yt(p))], [q, Math.min(L(q - D_), yt(q))]);
    ustK.push([p, yt(p)], [q, yt(q)]);
  }
  kapat();
  return cikan;
}
{
  let bo = 0;
  KALKAN.forEach((G, gi) => {
    // BK-117 (D-212) (Lokman 6 Aralık 07:13): veranda makaslarının dayandığı yerde betopan makasların üstünde biter; tek tek yarık yerine boydan boya
    if (D212 && (G.yarik || []).length) {
      const uc = [...G.parca, ...G.dolgu].flat(), s0 = Math.min(...uc), s1 = Math.max(...uc);
      const lo = Math.min(...G.yarik.map(y => y[0])), hi = Math.max(...G.yarik.map(y => y[1])), z = Math.max(...G.yarik.map(y => y[2]));
      const adlar = [...new Set(G.yarik.flatMap(y => String(y[3] || '').split(' + ')).filter(Boolean))].sort().join(' + ');
      G.yarik = [s1 - hi < lo - s0 ? [lo, s1 + 1, z, adlar] : [s0 - 1, hi, z, adlar]];
    }
    [...G.parca.map(p => [p, false]), ...G.dolgu.map(p => [p, true])].forEach(([[a, b], dolgu]) => {
      const yt = s => (G.h(s) - 0.2) / 100;
      const alt = (H - BAS_KANAT) / 100;   // alt ucu baş makas omegasının dış kanalında
      const w = cerceve(G.r, ...G.O);
      const yar = (G.yarik || []).filter(([c0, c1]) => c1 > Math.min(a, b) + 0.01 && c0 < Math.max(a, b) - 0.01);
      const onde = (G.onde || []).concat(G.onde_c || []).filter(o => o.s[1] > Math.min(a, b) + 0.01 && o.s[0] < Math.max(a, b) - 0.01);   // önde duran cumba makası
      const sekiller = [];
      if (!yar.length && !onde.length) {
        const sh = new THREE.Shape();
        sh.moveTo(a / 100, alt); sh.lineTo(b / 100, alt); sh.lineTo(b / 100, yt(b)); sh.lineTo(a / 100, yt(a)); sh.closePath();
        sekiller.push(sh);
      } else (onde.length ? ondeLevha(Math.min(a, b), Math.max(a, b), alt, yt, yar, onde.map(o => ({ s: o.s, tepe: RF[o.R].M * G.p, ust: s => ysR(RF[o.R], G.plan(s)) / 100 })))
        : yarikliLevha(Math.min(a, b), Math.max(a, b), alt, yt, yar)).forEach(P => {
        const sh = new THREE.Shape();
        P.forEach(([s, y], i) => i ? sh.lineTo(s / 100, y) : sh.moveTo(s / 100, y)); sh.closePath();
        sekiller.push(sh);
      });
      sekiller.forEach(sh => {
        const o = mesh(new THREE.ExtrudeGeometry(sh, { depth: BET_T / 100, bevelEnabled: false }), matB('betopan', AD.kalkan));
        o.position.z = G.oT / 100;
        w.add(o);
      });
      if (!sekiller.length) return;   // levhanın tamamı cumba makasının arkasında kalır: parça yok (`betopan_cumba_makasi`)
      const ondeSat = onde.length ? [D.asik_c ? ['Cumba aşık C\'si', 'bu kalkanın önünde cumbanın aşık C\'si durur; C\'nin önde durduğu yerde betopan yoktur, levha C boyunca kesilir'] : ['Cumba makası', 'bu kalkanın önünde cumbanın iç uçtaki makası durur; makasın önde durduğu yerde betopan yoktur, levha makasın üst başlığı boyunca kesilir']] : [];
      const yarSat = yar.length ? [['Kesim', yar.map(([c0, c1, z, ad]) => `${fmtc(Math.max(c0, Math.min(a, b)))}–${fmtc(Math.min(c1, Math.max(a, b)))} cm arası alttan ${fmtc(z - (H - BAS_KANAT))} cm (${ad})`).join('; ') + ': veranda makasının geçtiği yer']] : [];
      add(AD.kalkan, w, bo++ * 0.5, { kod: dolgu ? KB('betopan_dolgu') : KB('betopan'), ad: dolgu ? 'Baş makas betopanı · makas ucu' : 'Baş makas betopanı', satir: dolgu ? [['Bu parça', `${fmtc(Math.abs(b - a))} cm · ${G.ad}, ${M.betopan.dolgu}`], ['Malzeme', '125 × 250 betopanların eğimle kesilen artanından'], ['Oturma', 'alt ucu baş makas omegasının dış U yanağında; 8 mm'], ...ondeSat, ['Kaynak', 'Lokman, 25.10.2026: makas uçlarına artan betopan döşenir'], ...kartSat(KB('betopan_dolgu'))] : [['Bu parça', `${M.betopan.levha} · ${G.ad}`], ['Pafta', M.betopan.pafta], ['Oturma', 'makasa dayanır, alt ucu baş makas omegasının dış U yanağına girer; aralığa silikon mastik (Lokman, 25.10.2026)'], ['Not', 'fabrikada hazırlanır; eğimle kesilen artanı makas uçlarına döşenir'], ...ondeSat, ...yarSat, ...kartSat(KB('betopan'))] });
    });
    // Makasın duvar dışında kalan ucu (saçak tarafı, ~30 cm): saçak altından makasın üstüne artan betopan (Lokman, 26.10.2026:
    // "baş makasların uçlarında hâlâ kaplanmamış alan var; saçak sacı ile alın sacının birleştiği yerin boş kalmasının sebebi o")
    ['A', 'B'].forEach(end => {
      if (G.ucKapali && G.ucKapali[end]) return;   // uç veranda çatısının altında kalır (yüz ana çatının devamı)
      if (Math.abs(G.uc[end] - G.duvar[end]) < 0.5) return;   // İE-15 K6: makas duvarın üstünde başlar (cumbanın baş makasının arkasında), dışarıda ucu yok
      // alt ucu duvar üstündeki parçalar gibi baş makas omegasının dış U yanağında: omega saçak ucundan saçak ucuna (D-32); önce saçak sacının
      // saçak altındaydı, omeganın 3 cm üstünde kalıyordu (Lokman, 31.10.2026: "baş makas omegasının tam arasına girmeli, uçlarda yukarıda kalmış")
      const sE = G.uc[end], dir = Math.sign(G.sm - sE), a = G.duvar[end], b = sE + dir * 0.2, yt = s => (G.h(s) - 0.2) / 100, alt = (H - BAS_KANAT) / 100;
      const sh = new THREE.Shape(); sh.moveTo(a / 100, alt); sh.lineTo(b / 100, alt); sh.lineTo(b / 100, yt(b)); sh.lineTo(a / 100, yt(a)); sh.closePath();
      const o = mesh(new THREE.ExtrudeGeometry(sh, { depth: BET_T / 100, bevelEnabled: false }), matB('betopan', AD.kalkan));
      o.position.z = G.oT / 100;
      const w = cerceve(G.r, ...G.O); w.add(o);
      add(AD.kalkan, w, bo++ * 0.5, { kod: KB('betopan_uc'), ad: 'Baş makas betopanı · saçak ucu', satir: [['Bu parça', `${fmtc(Math.abs(b - a))} cm · ${G.ad}, ${end === 'A' ? 'ön/sol' : 'arka/sağ'} uç: makasın duvar dışında kalan ucu`], ['Oturma', 'alt ucu baş makas omegasının dış U yanağında (omega saçak ucuna kadar), üstü makasın üst başlığında; dışında baş makas Z’si ve alın sacı (Lokman, 31.10.2026)'], ['Malzeme', '125 × 250 betopanların artanından; 8 mm'], ['Görev', 'saçak sacı ile alın sacının birleştiği köşeyi kapatır'], ['Kaynak', 'Lokman, 26.10.2026'], ...kartSat(KB('betopan_uc'))] });
    });
    ['A', 'B'].forEach(end => {   // Baş makas Z'si: üst kanat makasın ve betopanın üstünde, gövde betopanın dış yüzünde iner, tırnak dışa ve yukarı (ölçüler kural tablosu `bas_makas_zsi`)
      const zl = (K, x0, x1) => { K.lev(G.ob + SAC - Z_UST, G.ob + SAC, -SAC, 0, x0, x1); K.lev(G.ob, G.ob + SAC, -Z_GOVDE, 0, x0, x1); K.egik(...ZT0, ...ZT1, x0, x1); };
      const satir = (bu, ek = []) => [['Bu parça', bu], ...ek, ['Kesit', `üst kanat ${Z_UST} cm, makasın ve betopanın üstünde · gövde ${Z_GOVDE} cm · tırnak ${Z_TIRNAK} cm, gövdeyle ${ZS.tirnak_govdeyle_derece}°; sac ${String(ZS.sac_mm).replace('.', ',')} mm`], ['Alın sacı', `tırnağı (${ALIN_TIRNAK} cm) Z'nin gövdesi boyunca iner, Z'nin tırnağına oturur`], ['Liste', M.z_liste], ['Kaynak', 'sac malzeme dosyasındaki kesit (Lokman, 4.12.2026); yeri Lokman çizimi (9.11.2026)'], ...kartSat(KB('z'))];
      const yz = `${G.ad} · ${end === 'A' ? 'ön/sol' : 'arka/sağ'} yüz`;
      const zu = G.altUc[end] ? 0 : -0.2;   // dereyle bitmeyen uçta Z makasın ucunda biter (62 m²: cumbanın makasına değer)
      if (!G.z_parca) {   // 62 m²: kenar başına tek parça
        const K = rake(G, end, mat('frame', AD.kalkan), zu); zl(K);
        add(AD.kalkan, K.w, 20 + bo++ * 0.5, { kod: KB('z'), ad: "Baş makas Z'si", satir: satir(`${yz} · L ${Math.round(K.Ls)} cm`) });
        return;
      }
      // kenarın parça sayısı kart modelinden (o kenardaki Z, ⌈eğik ÷ parça boyu⌉; liste de böyle sayar, D-39): saçak ucundan mahyaya, son parça kalan
      const n = G.z_n[end];
      for (let k = 0; k < n; k++) {
        const K = rake(G, end, mat('frame', AD.kalkan), zu, k === 0 && 'z'), uc = -K.dir * K.Ls / 2, a = k * G.z_parca, b = k === n - 1 ? K.Ls : (k + 1) * G.z_parca;
        const [x0, x1] = [uc + K.dir * (a + (k ? 0.1 : 0)), uc + K.dir * (b - (k < n - 1 ? 0.1 : 0))].sort((p, q) => p - q);
        zl(K, x0, x1);
        add(AD.kalkan, K.w, 20 + bo++ * 0.5, { kod: KB('z'), ad: "Baş makas Z'si", satir: satir(`${yz} · ${k + 1}/${n}. parça · L ${Math.round(b - a)} cm`, [['Kenar', `L ${Math.round(K.Ls)} cm · ${n} parça (kart modelinde bu kenarın Z’si ${fmtc(G.z_kart[end])} cm: ⌈${fmtc(G.z_kart[end])} ÷ ${fmtc(G.z_parca)}⌉ = ${n}; liste de böyle sayar)`], ...(K.kesik ? [['Uçta', 'saçak ucu yandaki çatının sacının üstünde biter; ucu o sacın eğiminde kesilir, alın sacı gibi (Lokman, 12.11.2026)']] : [])]) });
      }
    });
  });
}

/* Tavan omegaları: ters tavanda makas alt başlıklarının altında (62 m²: odalarda makaslara dik, verandada cumba makaslarına dik);
   asma dizme tavanda odaların içindeki omega hatları (iç duvarların üstündekiler duvar omegası olarak duvar adımında) */
D.omega.forEach((o, i) => {
  const m = mat('tomega', AD.tomega), len = o.son - o.bas, obj = mesh(omegaGeo(len, true), m);
  if (o.yon === 'y') obj.position.set(X(o.konum), TB / 100, Z(o.son));
  else { obj.rotation.y = Math.PI / 2; obj.position.set(X(o.bas), TB / 100, Z(o.konum)); }
  add(AD.tomega, obj, i * 0.5, { kod: KB('tomega'), ad: M.tomega.ad, satir: [['Bu parça', `L ${fmtc(len)} cm · ${o.oda === 'veranda' ? 'veranda' : roomName(o.oda)}`], ['Kesit', '110 × 35 mm, üst 65, sac 1 mm'], ['Pafta', M.tomega.pafta], ['Liste', M.tomega.liste], ...kartSat(KB('tomega'))] });
});

const TAVAN_ALT = TB - 3.5;   // tavan omegası şapkasının altı
if (D.tavan.tip === 'ters') {
/* Ters tavan kaplaması: odalarda 12,5 mm alçıpan (ıslak hacimde yeşil), verandada boardex; tavan omegalarının altına vidalanır (Lokman: omegalardan sonra) */
  let ao = 0;
  const koy = (x0, x1, y0, y1, key, info) => add(AD.alcipan, bp(x0 + 0.15, x1 - 0.15, y0 + 0.15, y1 - 0.15, TAVAN_ALT - 1.25, TAVAN_ALT, mat(key, AD.alcipan)), ao++ * 0.3, info);
  D.rooms.forEach(r => r.rects.forEach(([x0, y0, x1, y1]) => {
    const yesil = !!r.yesil;
    for (let xa = x0; x1 - xa > 2; xa += 120) for (let ya = y0; y1 - ya > 2; ya += 250) {   // 120 × 250, uzun kenarı omegalara dik (y boyunca)
      const xb = Math.min(xa + 120, x1), yb = Math.min(ya + 250, y1), tam = xb - xa > 119.9 && yb - ya > 249.9;
      koy(xa, xb, ya, yb, yesil ? 'alcipan_y' : 'alcipan', { kod: KB(yesil ? 'alcipan_y' : 'alcipan'), ad: yesil ? 'Ters tavan alçıpanı · yeşil' : 'Ters tavan alçıpanı · beyaz', satir: [
        ['Bu parça', `${r.ad} · ${tam ? 'tam levha 120 × 250' : `kesilmiş ${fmtc(xb - xa)} × ${fmtc(yb - ya)} cm`}`],
        ['Malzeme', `12,5 mm ${yesil ? 'yeşil (ıslak hacim) ' : ''}alçıpan; uzun kenarı tavan omegalarına dik, alçıpan vidasıyla (3,5 × 35)`],
        ['Sıra', 'tavan omegalarından sonra (Lokman, 25.10.2026)'],
        ['Liste', yesil ? M.alcipan_liste.yesil : M.alcipan_liste.beyaz], ...kartSat(KB(yesil ? 'alcipan_y' : 'alcipan'))] });
    }
  }));
  // Veranda tavanı: boardex 120 × 240, uzun kenarı veranda omegalarına dik (x boyunca), kirişlerin arasında
  (D.tavan.boardex || []).forEach(([x0, x1, y0, y1]) => {
    for (let xa = x0; x1 - xa > 2; xa += 240) for (let ya = y0; y1 - ya > 2; ya += 120) {
      const xb = Math.min(xa + 240, x1), yb = Math.min(ya + 120, y1);
      koy(xa, xb, ya, yb, 'boardex', { kod: null, ad: 'Veranda tavanı · boardex', satir: [['Bu parça', `${fmtc(xb - xa)} × ${fmtc(yb - ya)} cm · kirişlerin arasında`], ['Malzeme', '12,5 mm boardex (çimento esaslı levha), veranda omegalarının altına'], ['Liste', M.boardex_liste]] });
    }
  });
} else {
/* Asma dizme tavan: omega hatlarının arasına tavan H'ı (kuralın aralığıyla), gözlere 12,5 mm alçıpan (ıslak hacimde yeşil). Hat ve gözler veriden. */
  const T = D.tavan, mh = mat('steel', AD.tomega);
  T.h.forEach((h, i) => add(AD.tomega, h.o === 'h' ? bp(h.a0, h.a1, h.perp - 2.5, h.perp + 2.5, TAVAN_ALT, TAVAN_ALT + 2, mh) : bp(h.perp - 2.5, h.perp + 2.5, h.a0, h.a1, TAVAN_ALT, TAVAN_ALT + 2, mh),
    100 + i * 0.12, { kod: null, ad: "Tavan H'ı (asma dizme tavan)", satir: [['Bu parça', `${fmtc(h.a1 - h.a0)} cm · ${roomName(h.oda)}`], ['Görev', 'iki omega hattı arasında; alçıpan gözlerinin kenarını taşır'], ['Aralık', T.h_aralik], ['Liste', M.tavan_h_liste]] }));
  T.goz.forEach(([x0, y0, x1, y1, yesil, oda], i) => add(AD.alcipan, bp(x0, x1, y0, y1, TAVAN_ALT - 1.25, TAVAN_ALT, mat(yesil ? 'alcipan_y' : 'alcipan', AD.alcipan)), i * 0.3,
    { kod: null, ad: yesil ? 'Asma tavan alçıpanı · yeşil' : 'Asma tavan alçıpanı · beyaz', satir: [['Bu parça', `${roomName(oda)} · göz ${fmtc(x1 - x0)} × ${fmtc(y1 - y0)} cm`],
      ['Malzeme', `12,5 mm ${yesil ? 'yeşil (ıslak hacim) ' : ''}alçıpan, 120 × 250 levhadan kesilir; omega ve tavan H'ı gözüne oturur`], ['Sıra', "tavan omegaları ve tavan H'larından sonra"],
      ['Liste', yesil ? M.alcipan_liste.yesil : M.alcipan_liste.beyaz]] }));
}
/* Açık mahalin tavanı (gömme veranda, balkon, niş): ters tavan, 12,5 mm yeşil alçıpan; tavan omegalarının altına, kolon ve kirişlerin arasında.
   Odaların tavanı asma da olsa burada ters tavan (Lokman, 31.10.2026). Alan ve omega yönü veriden; levha 120 × 250, uzun kenarı omegalara dik. */
let acO = parts.filter(p => p.step === AD.alcipan).reduce((a, p) => Math.max(a, p.order), -0.3);   // odaların levhalarından sonra
(D.tavan.acik || []).forEach(a => a.rects.forEach(([x0, y0, x1, y1]) => {
  const ux = a.yon === 'y', ex = ux ? 250 : 120, ey = ux ? 120 : 250;   // y yönündeki omegalara dik: uzun kenar x boyunca
  for (let xa = x0; x1 - xa > 2; xa += ex) for (let ya = y0; y1 - ya > 2; ya += ey) {
    const xb = Math.min(xa + ex, x1), yb = Math.min(ya + ey, y1), tam = xb - xa > ex - 0.1 && yb - ya > ey - 0.1;
    add(AD.alcipan, bp(xa + 0.15, xb - 0.15, ya + 0.15, yb - 0.15, TAVAN_ALT - 1.25, TAVAN_ALT, mat('alcipan_y', AD.alcipan)), acO += 0.3, {
      kod: KB('alcipan_y'), ad: `${a.ad} tavanı · yeşil alçıpan (ters tavan)`, satir: [
        ['Bu parça', `${a.ad} · ${tam ? `tam levha ${fmtc(ex)} × ${fmtc(ey)}` : `kesilmiş ${fmtc(xb - xa)} × ${fmtc(yb - ya)} cm`}`],
        ['Malzeme', '12,5 mm yeşil alçıpan; tavan omegalarının altına, uzun kenarı omegalara dik, alçıpan vidasıyla (3,5 × 35)'],
        ['Kural', `${a.ad.toLocaleLowerCase('tr')} tavanı ters tavan, yeşil alçıpan (Lokman, 31.10.2026)`],
        ['Liste', M.alcipan_liste.yesil], ...kartSat(KB('alcipan_y'))] });
  }
}));

/* Omega aşıklar + C kapama */
{
  const A = D.asik.yuzler;   // her yüzün sıraları (saçaktan eğim boyunca), paftadaki parça boyları ve ilk parçanın başladığı uç
  const rows = Object.fromEntries(Object.entries(A).map(([k, a]) => [k, a.sira])), paf = Object.fromEntries(Object.entries(A).map(([k, a]) => [k, a.pafta]));
  const bas = Object.fromEntries(Object.entries(A).map(([k, a]) => [k, a.bas]));
  let ao = 0;
  // Aşığın kalkan ucu C kapamanın gövdesine değer: alın sacının iç yüzünün 2 mm içinde biter (Lokman, 9.11.2026: "çakışma olmasın tam değme olsun")
  const KC = KALKAN.map(G => { const w = cerceve(G.r, ...G.O); w.updateMatrixWorld(); return { G, w, s0: Math.min(G.uc.A, G.uc.B) - 1, s1: Math.max(G.uc.A, G.uc.B) + 1 }; });
  const kalkanda = (Y, s, t) => {
    const [dx, dy] = Y.d, c = Y.R.cos, q = new THREE.Vector3(X(Y.E[0] + s * c * dx + t * dy), 0, Z(Y.E[1] + s * c * dy - t * dx));
    return KC.some(({ G, w, s0, s1 }) => { const v = w.worldToLocal(q.clone()); return Math.abs(v.z * 100 - G.oTip) < 0.05 && v.x * 100 > s0 && v.x * 100 < s1; });
  };
  Object.entries(YUZ).forEach(([k, Y]) => {
    let pr = 0;
    rows[k].forEach((sr0, r) => {
      // Sıranın yeri kimlik kartlı modelden gelir; model aşığı 87 mm tabanla yerleştirir (yarısı ASIK_MODEL_YARI). Kural tablosundaki kesit
      // daha genişse saçaktaki ve yüzün üst kenarındaki (mahya) sıra farkın yarısı kadar içeri alınır: aşığın dış ayağı yerinde kalır,
      // makasın ucunu ve mahyayı geçmez (Lokman, 9.11.2026: "çakışma olmasın tam değme olsun").
      const ustte = q => { const v = aralik(Y.PA, 0, q); return !v || v[1] - v[0] < 20; };
      const sr = ASIK_KAY <= 0 ? sr0 : sr0 - ASIK_MODEL_YARI - (Y.hiza || 0) < 0.5 ? sr0 + ASIK_KAY : ustte(sr0 + ASIK_MODEL_YARI + 0.5) ? sr0 - ASIK_KAY : sr0;
      const iv = aralik(Y.PA, 0, sr); if (!iv || iv[1] - iv[0] < 20) return;
      const VADI_TAM = D212 && ((D.birlesim && D.birlesim.vadi) || []).some(v => v.yuz[0] === k);   // BK-117 (D-212) hata 5: cumbanın aşığı vadide kesilmez, karşı cumba makasına kadar gider
      if (VADI_TAM) { iv[0] = Math.min(...Y.PA.map(q => q[1])); iv[1] = Math.max(...Y.PA.map(q => q[1])); }
      // BK-117 (D-212) hata 5b: vadinin öteki yüzünün (veranda) aşığı vadide bitmez, cumbanın ilk aşığının altına kadar uzar
      const VD = null; let VUZ = null;   // 5b Lokman 6.12.2026 06:27:15 "bu yanlış": kapalı
      if (VD) { const C = YUZ[VD.yuz[0]], cy = rows[VD.yuz[0]].map(s => C.E[1] + s * C.R.cos * C.d[1]);
        const py = t => Y.E[1] + sr * Y.R.cos * Y.d[1] - t * Y.d[0], ya = py(iv[0]), yb = py(iv[1]);
        const uc = Math.abs(ya - C.E[1]) < Math.abs(yb - C.E[1]) ? 0 : 1, yu = uc ? yb : ya, yon = Math.sign((uc ? ya : yb) - yu);   // yon: vadi ucundan yüzün içine
        const hedef = cy.filter(y => (yu - y) * yon > 3).sort((a, b) => Math.abs(a - yu) - Math.abs(b - yu))[0];
        if (hedef !== undefined && Math.abs(hedef - yu) < 80) { const dt = (Math.abs(hedef - yu) + 5) * (uc ? 1 : -1); iv[uc] += dt; VUZ = uc; } }
      const kp = [kalkanda(Y, sr, iv[0]) ? 0.2 : 0, kalkanda(Y, sr, iv[1]) ? 0.2 : 0];
      iv[0] += kp[0]; iv[1] -= kp[1];
      // Uçlar yüzün kenarına göre kesilir: dere hattında (eğik kenar) aşığın her noktası kendi yerindeki kenarda biter, öbür yüzün altına
      // girmez (Lokman, 9.11.2026: "çakışma olmasın tam değme olsun"). Dik kenarda (kalkan, saçak) kesim aynı kalır.
      const ucKes = (geo, t0, len, ilk, son) => {
        const P = geo.attributes.position;
        for (let i = 0; i < P.count; i++) {
          const z = P.getZ(i) * 100, bas0 = Math.abs(z) < 1e-4, son0 = Math.abs(z - len) < 1e-4;
          if (!(bas0 && ilk) && !(son0 && son)) continue;
          const q = aralik(Y.PA, 0, sr + P.getX(i) * 100 - P.getY(i) * 100 * Y.R.tan); if (!q) continue;
          if (bas0) P.setZ(i, (Math.min(q[0] + kp[0], t0 + len - 1) - t0) / 100); else P.setZ(i, (Math.max(q[1] - kp[1], t0 + 1) - t0) / 100);
        }
        P.needsUpdate = true; geo.computeVertexNormals(); return geo;
      };
      const pf = paf[k][pr++] || [iv[1] - iv[0]], L = iv[1] - iv[0];
      const cuts = []; let acc = 0;
      pf.forEach((p, j) => { const l = j === pf.length - 1 ? L - acc : Math.min(p, L - acc); if (l > 1) cuts.push([acc, acc + l, p]); acc += l; });
      cuts.forEach(([u0, u1, p]) => {
        const t0 = bas[k] === 'max' ? iv[1] - u1 : iv[0] + u0, len = u1 - u0;
        const g = Y.grup(), o = mesh(ucKes(omegaGeo(len, false), t0, len, !VADI_TAM && VUZ !== 0 && Math.abs(t0 - iv[0]) < 1e-6, !VADI_TAM && VUZ !== 1 && Math.abs(t0 + len - iv[1]) < 1e-6), mat('asik', AD.asik)); o.position.set(sr / 100, 0, t0 / 100); g.add(o);
        add(AD.asik, g, ao++ * 0.18, { kod: KB('asik'), ad: 'Aşık (omega)', satir: [['Bu parça', `${Y.ad}, ${r + 1}. sıra · paftada L ${fmtc(p)} cm`], ['Kesit', ASIK_YAZI], ['Sıra yeri', `saçaktan eğim boyunca ${fmtc(sr - (Y.hiza || 0))} cm`], ['Liste', M.asik_liste], ...kartSat(KB('asik'))] });
      });
    });
  });
  // C kapama: kalkan saçağında aşık uçlarını kapatır
  KALKAN.forEach(G => ['A', 'B'].forEach(end => {
    const K = rake(G, end, mat('asik', AD.asik), 0, true, true);   // yandaki çatının sacının üstünde biter (alın sacı gibi); saçak ucunda üstü düşey
    // gövde aşık uçlarının önünde (aşık 2 mm önünde biter), üst kanadı aşıkların üstünde, alt kanadı saçak altının üstünde (Lokman, 9.11.2026)
    // Üst kanat yalnız çatı yüzünün üstünde (`catida`); yüz saçak ucunda vadi hattıyla sivriliyorsa kanat hattan 4 cm içeride başlar: öteki
    // yüzün ters mahyası hattı 2 cm geçer, kanat ona girmez (Lokman, 9.11.2026: "çakışma olmasın tam değme olsun").
    const ck = K.catida(G.oTip - 0.2 - C_KANAT);
    if (K.dir > 0 && ck[0] > -K.Ls / 2 + 1e-6) ck[0] += 4; else if (K.dir < 0 && ck[1] < K.Ls / 2 - 1e-6) ck[1] -= 4;
    K.lev(G.oTip - 0.2, G.oTip - 0.2 + SAC, SACAK_ALTI, AH); K.lev(G.oTip - 0.2 - C_KANAT, G.oTip - 0.2, AH - SAC, AH, ...ck); K.lev(G.oTip - 0.2 - C_KANAT, G.oTip - 0.2, SACAK_ALTI, SACAK_ALTI + SAC);
    kalkanVadisi(G, K, G.oTip).forEach(Y => { scene.updateMatrixWorld(true); vadiBindir(Y, K.w, vadiKenari(Y).dS, 'kes'); });   // alın sacıyla aynı açılı kesim
    add(AD.asik, K.w, 200 + ao++ * 0.18, { kod: KB('ckapama'), ad: 'C kapama', satir: [['Bu parça', `${G.ad} · L ${Math.round(K.Ls)} cm`], ['Görev', 'aşık uçlarını kapatır; alın sacı bunun önüne gelir'], ['Kesit', `gövde ${fmt((AH - SACAK_ALTI) * 10, 0)} mm (sac malzeme dosyasında ${D.sac.c_kapama.govde_mm}), kanat ${fmt(C_KANAT * 10, 0)} mm; sac 0,8 mm`], ['Kaynak', 'sac malzeme dosyası › Aşık Kapama U’su (Lokman, 4.12.2026); yeri Lokman çizimi (24.10.2026, PK-01 kalkan kesiti)'], ...kartSat(KB('ckapama'))] });
  }));
}

/* Çatı izolasyonu: 10 cm rulo cam yünü (Izocam), çatı kapanmadan makas aralarına serilir (Lokman, 25.10.2026).
   Her makas aralığına bir şerit; rulo bir duvardan karşı duvara açılır (rehberde serilirken gösterilir). Yön, boy ve ek şeritler veriden (D.izo). */
const ROLL_R0 = 22, ROLL_R1 = 9;   // rulo yarıçapı: başta ve sonda (cm)
if (AD.izo) {
  const T = 10, h0 = TB + 0.1, m = mat('izocam', AD.izo), I = D.izo;
  // şerit: başlangıç noktası (plan), serilme yönü ('y' ön → arka, 'x' sol → sağ), en, boy
  const serit = (px, py, yon, w, L, sira, ad, satir, icte) => {
    const g = new THREE.Group(); g.position.set(X(px), h0 / 100, Z(py)); if (yon === 'x') g.rotation.y = -Math.PI / 2;   // yerel −z serilme yönü
    const sr = mesh(new THREE.BoxGeometry(w / 100, T / 100, L / 100), m); sr.position.set(0, T / 200, -L / 200); g.add(sr);
    const rp = new THREE.Group(); rp.visible = false; rp.userData.gecici = true; g.add(rp);   // rulo (yalnız serilirken)
    const rc = mesh(new THREE.CylinderGeometry(ROLL_R0 / 100, ROLL_R0 / 100, (w - 1) / 100, 28), m); rc.rotation.z = Math.PI / 2; rp.add(rc);
    add(AD.izo, g, sira, { kod: KB('izo'), ad, satir: [...satir, ['Kaynak', 'Lokman, 25.10.2026'], ['Liste', M.izo_liste], ...kartSat(KB('izo'))] }, { serme: { sr, rp, rc, L, ...(icte ? { icte: true } : {}) } });
  };
  // ana çatı: her makas aralığına bir şerit, bir duvardan karşı duvara
  const AM = D.makas.filter(m => m.aile === 'ana').sort((a, b) => a.konum - b.konum), ANA = AM.map(m => m.konum);
  for (let i = 0; i < ANA.length - 1; i++) {
    const x0 = ANA[i] + 4.2, x1 = ANA[i + 1] - 4.2, w = x1 - x0;
    const cu = I.ana.cumba && (x0 + x1) / 2 > I.ana.cumba.x0 && (x0 + x1) / 2 < I.ana.cumba.x1 ? I.ana.cumba : null, B_ = cu ? cu.bas : I.ana.bas, L_ = cu ? cu.L : I.ana.L;   // `rehber.cumba_izolasyonu`: cumba hizasındaki şerit cumbanın baş makasının arkasından
    serit(I.ana.yon === 'y' ? (x0 + x1) / 2 : B_, I.ana.yon === 'y' ? B_ : (x0 + x1) / 2, I.ana.yon, w, L_, i, I.ana.ad, [
      ['Bu parça', `makas aralığı ${i + 1} (${AM[i].ad}–${AM[i + 1].ad}) · ${fmtc(w)} × ${fmtc(L_)} cm`],
      ['Serme', I.ana.serme]], cu && cu.rulo_icte);
  }
  // ek şeritler (62 m²: cumbanın altı, makas yönünde yatay, veranda tavanının üstüne; Lokman)
  (I.ek || []).forEach((e, j) => {
    const w = e.yon === 'y' ? e.x1 - e.x0 : e.y1 - e.y0;   // İE-24: cumbada şerit y yönünde (makas aralığı x0…x1, ön duvardan)
    if (e.yon === 'y') serit((e.x0 + e.x1) / 2, e.y, 'y', w, e.L, ANA.length - 1 + j, e.ad, [['Bu parça', yaz(e.bu, { w, L: e.L })], ['Serme', e.serme]]);
    else serit(e.x, (e.y0 + e.y1) / 2, 'x', w, e.L, ANA.length - 1 + j, e.ad, [['Bu parça', yaz(e.bu, { w, L: e.L })], ['Serme', e.serme]]);
  });
}
function ackapaAyarla(L, a) {   // a: 0 kapalı → 1 açık
  L.forEach(m => {
    if (m.tip === 'don') m.el.rotation.y = (m.taban || 0) + m.max * a;
    else if (m.tip === 'devir') m.el.rotation[m.ax] = m.max * a;
    else m.el.position[m.ax] = m.p0 + m.max * a;
  });
}
const SURME_SN = (SACP && SACP.kubbe_bitum && SACP.kubbe_bitum.surme_sn) || 2.4;   // bir yüzün sürülme süresi (sn; kural tablosu `kubbe_bitum`)
function surmeAyarla(S, e) {   // e: 0 → 1 sürülen oran; fırça saçaktan (E0–E1) tepeye (T) N sırada sağa sola gider
  S.ms.forEach(o => { o.material.transparent = e < 0.999; o.material.opacity = Math.min(1, 0.25 + 0.75 * e); });
  S.f.visible = e > 0 && e < 0.999;
  const u = Math.min(S.N - 1e-6, e * S.N), j = Math.floor(u), q = u - j, a = j % 2 ? 1 - q : q, h = (j + 0.5) / (S.N + 0.5);
  S.f.position.copy(S.E0).lerp(S.E1, a).lerp(S.T, h); S.f.position.y += 0.01;
}
function sermeAyarla(S, e) {   // e: 0 → 1 serilen oran
  S.sr.scale.z = Math.max(0.002, e); S.sr.position.z = -S.L * e / 200;
  const ROLL_R0 = S.R0 || 22, ROLL_R1 = S.R1 || 9;   // rulo yarıçapı: başta ve sonda (cm); nem bariyeri rulosu kendi ölçüsüyle (BK-118)
  const R = ROLL_R0 + (ROLL_R1 - ROLL_R0) * e;
  S.rp.visible = e < 0.999; S.rp.position.set(0, R / 100, -Math.max(S.L * e, S.icte ? R : 0) / 100);   // `icte` (37 m²): rulo başlangıçtaki makasın dışına taşmaz
  S.rc.scale.set(R / ROLL_R0, 1, R / ROLL_R0); S.rp.rotation.x = -(S.L * e) / R;
}

/* Ters mahya, kaplama ve mahya (kaplama doğrudan aşıkların üstünde; 62 m²: trapez sac) */
const RIB = (() => { const s = new THREE.Shape(), a = RIB_TABAN / 200, u = RIB_UST / 200; s.moveTo(-a, 0); s.lineTo(a, 0); s.lineTo(u, RIBH / 100); s.lineTo(-u, RIBH / 100); s.closePath(); return s; })();
// Sandviç panelde hadvenin içi poliüretan dolu (Lokman, 1.11.2026 10:46, görsel): üst sac hadvenin üstünde 0,5 mm'lik kabuk (RIB_SAC), içi sarı (RIB_IC)
const [RIB_SAC, RIB_IC] = (() => {
  const a = RIB_TABAN / 200, u = RIB_UST / 200, h = RIBH / 100, k = 0.0005, d = k * Math.hypot(a - u, h) / h;   // d: yan kenarda 0,5 mm'lik yatay pay
  const dis = [[-a, 0], [-u, h], [u, h], [a, 0]], ic = [[a - d, 0], [u - d * u / a, h - k], [-u + d * u / a, h - k], [-a + d, 0]];
  const sekil = P => { const s = new THREE.Shape(); P.forEach(([x, y], i) => i ? s.lineTo(x, y) : s.moveTo(x, y)); s.closePath(); return s; };
  return [sekil([...dis, ...ic]), sekil([...ic].reverse())];
})();
// Düz mahya (trapez sac dışındaki kaplamalar) hadvelerin tepesine oturur: trapez mahya gibi 0,6 mm üstünde, 0,5 mm (DM0 → DM1). Ucu kalkandaysa
// alın sacının iç yüzüne kadar uzanır; alın sacı en son takılır, üst kıvrımı mahyanın ucunu örter (Lokman, 10.11.2026 20:16: "önce trapez sac ve
// mahya gelir sonra alın sacı üzerini örter"; 21:01: "mahya ne olursa olsun alın sacının altına girecek yoksa bina yağmurlarda su alır").
// MAHYA_KALKAN: ucunda düz mahya biten kalkanlar (alın sacı orada mahyanın üstüne yatar).
const DM0 = TU1 + RIBH + 0.06, DM1 = DM0 + 0.05, MAHYA_KALKAN = new Set();
// Kalkan tepesinde alın sacının üst kanadı mahyanın üstüne yatar: MAHYA_UST mahyanın üstü, MAHYA_BOY kanadın eğim boyunca boyu, MAHYA_ZEMIN(o)
// üst tırnağın altındaki yüzey (düz mahyada mahyanın üstü; trapez sac mahyasında hadveli yüzey, aşağıda yazılır).
let MAHYA_UST = DM1, MAHYA_BOY = D.kaplama.mahya_kanat - 1, MAHYA_ZEMIN = () => () => DM1, MAHYA_KES = 0;   // MAHYA_KES: trapez sac mahyasının alından içeride başladığı yer
// Trapez sac mahyasının kanatları (BK-109; aşağıda kurulur). Mahyanın yuvarlak tepesi iki yüzün düz çizgilerinin kesiştiği köşenin altından
// geçer: altındaki katman (trapez sac, OSB, nem bariyeri) mahya hattına varmadan biter. `mahyaAlti`: s–t çokgenlerinden, mahyanın durduğu
// aralıkta (tm0…tm1) büküm yerinden `pay(kanat)` cm sonrasını çıkarır; mahyanın olmadığı yerde (kalkan ucu) katman mahya hattına kadar sürer.
const KANAT = [];
// `oteYan` (D-220, yalnız `D.okt`): mahya hattının ötesinde yüz sürüyorsa (cumbanın mahyası ana çatının ön yüzüne değer; yüz kalkana kadar
// mahyanın üstünden geçer) o kısım kalır: katman yalnız mahyanın altında, mahya hattına kadar kesilir.
const mahyaAlti = (Y, PL, pay, t0 = -1e9, t1 = 1e9, oteYan = false) => KANAT.filter(q => q.Y === Y).reduce((L, q) => {
  const a = Math.max(t0, q.tm0), b = Math.min(t1, q.tm1), sK = q.sY + pay(q); if (b - a < 0.05) return L;
  return L.flatMap(P => { const ust = yariKirp(P, [1, 0, -sK]), ote = oteYan && ust && q.sM + 0.5 > sK ? yariKirp(ust, [1, 0, -(q.sM + 0.5)]) : null;
    return [yariKirp(P, [-1, 0, sK]), ust && yariKirp(ust, [0, -1, a]), ust && yariKirp(ust, [0, 1, -b]), ote && yariKirp(yariKirp(ote, [0, 1, -a]), [0, -1, b])].filter(Boolean); });
}, PL);
{
  let ro = 0;
  // Ters mahya (dere hattı sacı): dere (vadi) hatlarında, her iki yüzde `ters_mahya.kanat_cm`, aşıkların üstünde, kaplamanın altında
  // BK-109, D-200 (Lokman, 2.12.2026): ters mahya vadi hattında tek parçadır (iki kanat); her kanadın dış kenarında kıvrım (yukarı, sonra içe).
  // Her kenara bir metal tahta gelir (U kesit, ağzı aşağı): kıvrımı örter, dışa kayık durur, aşıkların üstüne oturur. Ölçüler D.sac'tan.
  const vadiler = new Map();
  Object.entries(YUZ).forEach(([k, Y]) => {
    if (!Y.dere) return;
    const ad = Y.vadi_komsu ? [k, Y.vadi_komsu].sort().join('|') : Y.dere.map(p => p.map(v => Math.round(v / 5)).join(',')).sort().join('|');
    if (!vadiler.has(ad)) vadiler.set(ad, []);
    vadiler.get(ad).push(Y);
  });
  // BK-117 (D-212) hata 8b (Lokman 6 Aralık 07:36): vadi derenin içine akar; ters mahya ve metal tahta saçakta trapez sac kadar dereye girer
  const PVof = Y => { if (Y.PK) return Y.PK; if (!SACAK_TAS) return Y.P; let ch = false;
    const Q = Y.poly.map(p => { for (const h of ((D.dere || {}).hatlar || [])) { if (h.alt !== undefined) continue; const e = h.yon === 'x' ? 1 : 0, b = 1 - e, l = Math.min(h.a0, h.a1), u_ = Math.max(h.a0, h.a1);
      if (Math.abs(p[e] - h.kenar) < 3 && p[b] > l - 1 && p[b] < u_ + 1) { const N = p.slice(); N[e] = h.kenar + h.out * SACAK_TAS; ch = true; return N; } } return p; });
    return ch ? ccw(Q.map(Y.yerel)) : Y.P; };
  vadiler.forEach(yuzler => {
    const parca = new THREE.Group(), tahta = [], mt = mat('ridge', AD.tersmahya); let boy = 0;
    yuzler.forEach(Y => {
      const p1 = Y.yerel(Y.dere[0]), p2 = Y.yerel(Y.dere[1]), e = [p2[0] - p1[0], p2[1] - p1[1]], el = Math.hypot(...e), u = [e[0] / el, e[1] / el];
      const cen = Y.P.reduce((a, p) => [a[0] + p[0] / Y.P.length, a[1] + p[1] / Y.P.length], [0, 0]);
      let nv = [-u[1], u[0]]; if ((cen[0] - p1[0]) * nv[0] + (cen[1] - p1[1]) * nv[1] < 0) nv = [-nv[0], -nv[1]];
      const VK = vadiKenari(Y), L = 60, W = VK ? VK.W : 22, a = [p1[0] - u[0] * L - nv[0] * 2, p1[1] - u[1] * L - nv[1] * 2], b = [p2[0] + u[0] * L - nv[0] * 2, p2[1] + u[1] * L - nv[1] * 2];
      const PV = !D212 || (Y.alin && Y.alin.length) ? Y.P : PVof(Y); const Q = vadiKirp(Y, kirp(PV, ccw([a, b, [b[0] + nv[0] * (W + 2), b[1] + nv[1] * (W + 2)], [a[0] + nv[0] * (W + 2), a[1] + nv[1] * (W + 2)]])), TM1, true);
      if (!Q) return;
      // `rehber.vadi_tepesi` (37 m²; Lokman, 16 Aralık 2026 19:09:50 UTC): vadi bu yüzün mahyasında bitiyorsa kanat mahya hattında karşı yüzün
      // kanadına kadar uzar (alt yüzler değer, girmez); iki kanadın arasından cam yünü görünmez
      const sRv = Math.max(...Y.P.map(p => p[0])), Qg = D.vadi_tepesi === 'mahya_altinda' && [p1, p2].some(p => Math.abs(p[0] - sRv) < 1) ? Q.map(p => Math.abs(p[0] - sRv) < 0.01 && (p[0] - p1[0]) * nv[0] + (p[1] - p1[1]) * nv[1] < W - 0.5 ? [sRv + TM0 * Math.tan(Y.R.th), p[1]] : p) : Q;   // dış köşe yerinde: kanat 22 cm kalır (hakem `ters_mahya`)
      const g = Y.grup(); g.add(levha(Qg, TM0, TM1, mt)); parca.add(g); boy = Math.max(boy, el);
      if (!VK) return;
      const TMK = SACP.ters_mahya, KY = TMK.kivrim_yukari_cm, KI = TMK.kivrim_ice_cm, ST = 0.1;
      const kat = (gr, d0, d1, n0, n1, m) => { const P = VK.tam(VK.bant(d0, d1, n1, PV)); if (P) gr.add(levha(P, n0, n1, m)); return P; };
      kat(g, W - ST, W, TM1, TM1 + KY, mt); kat(g, W - KI, W, TM1 + KY - ST, TM1 + KY, mt);               // kenar kıvrımı: yukarı, sonra içe
      const gt = Y.grup(), ms = mat('steel', AD.tersmahya);
      const katT = !D212 ? kat : (gr, d0, d1, n0, n1, m) => { const P = VK.bant(d0, d1, n1, PV); const Pm = VK.KM.reduce((Q_, f) => Q_ && yariKirp(Q_, f), P); if (Pm) gr.add(levha(Pm, n0, n1, m)); return P; };   // BK-117 (D-212) (duvarda damlalığın kolunun kenarında biter): tahta vadinin bütün boyunca
      const Pg = katT(gt, VK.dI, VK.dO, VK.UST - ST, VK.UST, ms);                                           // gövde (üstte)
      katT(gt, VK.dI, VK.dI + ST, TM1, VK.UST - ST, ms); katT(gt, VK.dO - ST, VK.dO, VK.B + 0.02, VK.UST - ST, ms);   // iç kanat ters mahyanın, dış kanat aşıkların üstünde
      const Pb = D212 ? Pg : Pg && VK.tam(VK.bant(VK.dI, VK.dO, VK.UST), VK.nD);   // kart yazısındaki boy: alın sacının altındaki gösterim kısalması sayılmaz
      if (Pg) tahta.push([gt, Y, Math.abs(alan(Pb || Pg)) / (VK.dO - VK.dI)]);
    });
    if (!parca.children.length) return;
    const Y = yuzler[0], MT = M.tersmahya;
    add(AD.tersmahya, parca, ro++ * 0.3, { kod: null, ad: MT.ad, satir: [['Bu parça', Y.dere_yazi ? yaz(Y.dere_yazi, { L: Math.round(boy) }) : `${Y.ad}, ${Y.dere_yan} dere hattı · ${Math.round(boy)} cm`],
      ...(MT.kesit ? [['Kesit', MT.kesit]] : []), ['Görev', MT.gorev], ['Liste', MT.liste]] });
    tahta.forEach(([gt, Yt, Lt]) => add(AD.tersmahya, gt, ro++ * 0.3, { kod: null, ad: MT.tahta_ad || 'Metal tahta', satir: [['Bu parça', `${Yt.ad} · ters mahyanın kenarı · ${Math.round(Lt)} cm`],
      ['Kesit', MT.tahta_kesit], ['Yer', MT.tahta_yer], ['Montaj', MT.tahta_montaj], ['Görev', MT.tahta_gorev], ['Liste', MT.tahta_liste]].filter(r => r[1]) }));
  });
  const KM = D.kaplama.metin, KW = KP.kapatir;
  // `faz` (BK-109; Lokman, 3.12.2026 05:04:22 UTC: "çatı saclarının hadveleri birbirlerini karşılamıyor"): mahyada buluşan yüzün levha çizgileri
  // öteki yüzünkilerdir (faz + k × KW); yüzün ucu çizgide değilse ilk levha enine kesilir (`veri._mahyada_hizala`).
  const dizi = (bas, son, yon, faz) => {
    const out = [];
    if (faz === undefined) { for (let v = bas; yon * (son - v) > 0.5; v += yon * KW) out.push(yon > 0 ? [v, Math.min(son, v + KW)] : [Math.max(son, v - KW), v]); return out; }
    const lo = Math.min(bas, son), hi = Math.max(bas, son);
    for (let c = faz + Math.floor((lo - faz) / KW) * KW; c < hi - 0.5; c += KW) { const a = Math.max(lo, c), b = Math.min(hi, c + KW); if (b - a > 0.5) out.push([a, b]); }
    return yon > 0 ? out : out.reverse();
  };
  // Mahya: her beşiğin mahyası, hadve tepelerinin üstünde; yüksekliği verideki çatının (topR) mahyasından
  // kanat her yanda D.kaplama.mahya_kanat cm (trapez sac mahyası 35, metal kiremit mahyası 26; kart modelinin gösterim kesiti), mahyayı 1 cm aşar
  const KN = D.kaplama.mahya_kanat, KO = KN / 2 - 1;
  const planda = (w, sx, hy, z) => { const v = new THREE.Vector3(sx / 100, hy / 100, z / 100).applyMatrix4(w.matrixWorld); return [(v.x + D.dis[0] / 200) * 100, (D.dis[1] / 200 - v.z) * 100]; };
  // Trapez sac mahyası sacla aynı biçimde (27/200) preslidir: iki kanadı mahyanın iki yanında KN cm, her hadvesi sacın hadvesinin üstüne oturur;
  // boyu levhanın kapattığı kadar, her levhanın üstünde bir mahya, bindirme yok (Lokman, 10.11.2026 04:45: bağlantıdaki "Trapez Mahya",
  // "Trapez mahya L:100 ve 35x35"; 17:01: "mahya düz").
  // BK-109, D-200 (Lokman, 2.12.2026 17:26:26, 20:06:17 iki ürün fotoğrafı, 21:21:16 kesit eskizine "doğru yapmışsın"): mahya tek parçadır; iki
  // kanat tepede yuvarlak bükülür (keskin kırım yok), hadveler tepeden geçer, büküm yerinde pres kıvrımları var. Her kanat teğet noktasına (sY)
  // kadar düz, oradan mahyanın düşey düzlemine kadar yay: iki kanadın yayı düşey düzlemde yatay teğetle birleşir. Kanatlar önce kurulur (KANAT):
  // trapez sac mahyanın büküm yerinde biter (yayın altında sac yok). Mahyanın boyları ilk yüzün levhalarından; mahyaya değen öteki yüz
  // (aynı düzlemdeki başka çatının yüzü) de kanat alır.
  const MK = 0.06, MHY = D.kaplama.mahya_hadveli ? SACP.trapez_mahya : null;   // mahya sacın üstünde 0,6 mm
  const mh0 = TR1 + MK, mh1 = mh0 + 0.05, mhh = TU1 + MK;
  if (MHY) {
    // Kalkan ucunda mahya alnın yüzünden kenar hadvesinin iç tabanına kadar (RIB_KENAR + RIB_TABAN / 2) yok: C kapamanın ve kenar hadvesinin
    // üstüne binmez (Lokman, 9.11.2026: "çakışma olmasın tam değme olsun"; M-17). 4.12.2026'dan beri alın sacının üst kanadı 12,5 cm'dir (sac
    // malzeme dosyası): mahyanın ucu üst kanadın ve tırnağın altında kalır (Lokman, 10.11.2026 21:01: "mahya ne olursa olsun alın sacının altına
    // girecek yoksa bina yağmurlarda su alır"). Üst kanadın altına mahyanın bir hadvesi geliyorsa (dizilimin ortasında biten kalkan) üst kanat
    // kalkan tepesinde mahyanın hadvesinin ve pres kıvrımlarının üstüne oturur (MAHYA_UST), değer, girmez.
    const KK = KALKAN.map(G => { const w = cerceve(G.r, ...G.O); w.updateMatrixWorld(); return { G, w, s0: Math.min(G.uc.A, G.uc.B) - 1, s1: Math.max(G.uc.A, G.uc.B) + 1 }; });
    const kalkanUcu = ([x, y]) => { for (const { G, w, s0, s1 } of KK) { const v = w.worldToLocal(new THREE.Vector3(X(x), 0, Z(y)));
      if (Math.abs(v.z * 100 - G.oTip) < 1.5 && v.x * 100 > s0 && v.x * 100 < s1) return { G, tepede: Math.abs(v.x * 100 - G.sm) < 2 }; } return null; };
    const KES = RIB_KENAR + RIB_TABAN / 2 + 0.1, PKC = MHY.pres_kivrimi_cikinti_cm;
    MAHYA_UST = mhh + RIBH + PKC; MAHYA_BOY = KN; MAHYA_KES = KES;
    MAHYA_ZEMIN = hadve => o => mhh + Math.max(0.05, ...hadve.map(r => (RIBH + PKC) * Math.min(1, (RIB_TABAN / 2 + PKC - Math.abs(o - r)) / (RIB_TABAN / 2 - RIB_UST / 2 + 0.4 * PKC))));
    D.kaplama.mahya.forEach(e => {
      const R = RF[e.R], w = cerceve(e.r, ...e.O); w.updateMatrixWorld();
      const uc = e.z.map(z => planda(w, e.s0, 0, z)), ucK = uc.map(kalkanUcu);
      ucK.forEach(q => { if (q && q.tepede) MAHYA_KALKAN.add(q.G); });
      const degen = Y => { const q = uc.map(Y.yerel); if (Math.abs(q[0][0] - q[1][0]) > 0.5) return false;   // yüzün bir kenarı mahya hattında
        const sR = q[0][0], [ta, tb] = [q[0][1], q[1][1]].sort((a, b) => a - b);
        return Y.P.some((p, j) => { const r = Y.P[(j + 1) % Y.P.length]; return Math.abs(p[0] - sR) < 0.5 && Math.abs(r[0] - sR) < 0.5 && Math.min(Math.max(p[1], r[1]), tb) - Math.max(Math.min(p[1], r[1]), ta) > 1; }); };
      // değen yüz mahyayla aynı yükseklikte olmalı: planda mahya hattına gelen ama başka kotta duran yüz (ana çatının veranda çatısını örten
      // saçağı) bu mahyanın yüzü değildir
      const kendi = Object.values(YUZ).filter(Y => Y.serit && Y.R === R), hR = Math.max(...kendi.map(Y => Math.max(...Y.P.map(p => p[0])) * Y.R.sin));
      const yuzler = kendi.concat(Object.values(YUZ).filter(Y => Y.serit && Y.R !== R && degen(Y) && (!kendi.length || Math.abs(Y.yerel(uc[0])[0] * Y.R.sin - hR) < 1)));
      if (!yuzler.length) return;
      // Mahyanın boyları mahyanın bütün boyunca, en uzun dizilimli yüzün levha çizgilerinden: mahyadaki yüzler tek dizilimdir (`veri._mahyada_hizala`);
      // yüzlerden biri mahyanın yalnız bir kısmındaysa (cumbanın böldüğü ön yüz) mahya orada kesilmez
      const ref = yuzler.reduce((a, Y) => Math.abs(Y.serit.son - Y.serit.bas) > Math.abs(a.serit.son - a.serit.bas) + 0.5 ? Y : a);
      const boylar = dizi(Math.min(...yuzler.map(Y => Math.min(Y.serit.bas, Y.serit.son))), Math.max(...yuzler.map(Y => Math.max(Y.serit.bas, Y.serit.son))), ref.serit.yon,
        ref.serit.faz !== undefined ? ref.serit.faz : ref.serit.bas);
      yuzler.forEach(Y => {
        const enine = Y.eksen === 'y', tAt = v => enine ? Y.tOf(Y.E[0], v) : Y.tOf(v, Y.E[1]);
        const sM = Y.R === R ? Math.max(...Y.P.map(p => p[0])) : Y.yerel(uc[0])[0], th = Y.R.th, tn = Math.tan(th);
        const tu = uc.map(p => Y.tOf(...p));
        const [tm0, tm1] = tu.map((t, k) => ucK[k] ? t + Math.sign(tu[1 - k] - t) * (ucK[k].tepede || !D212 ? KES : -6.3) : t).sort((a, b) => a - b);
        const ribs = D.kaplama.hadve[Y.hadve].map(tAt);
        const levhalar = boylar.map(([v0, v1]) => [tAt(v0), tAt(v1)].sort((a, b) => a - b)).map(([t0, t1]) => [Math.max(t0, tm0), Math.min(t1, tm1)]);
        // mahyanın ucunda hadvesiz kalan parça (en çok RIB_KENAR) ayrı parça olmaz: komşu mahya vadi birleşimine kadar uzar (BK-109)
        // BK-117 (D-212): alın sacının altına giren 6,3 cm de ayrı parça olmaz (90 m² evde arka veranda mahyası); komşu parça o kadar uzar
        levhalar.forEach((q, i) => { const n = levhalar[i + 1] && levhalar[i + 1][1] - levhalar[i + 1][0] > 1 ? levhalar[i + 1] : levhalar[i - 1];
          if (q[1] - q[0] > 0 && q[1] - q[0] <= (D212 ? Math.max(RIB_KENAR, 6.35) : RIB_KENAR) && n && n[1] - n[0] > 1) { n[0] = Math.min(n[0], q[0]); n[1] = Math.max(n[1], q[1]); q[1] = q[0]; } });
        const r0 = MHY.bukum_boyu_cm / th;
        KANAT.push({ e, Y, sM, th, ribs, levhalar, tm0, tm1, r0, alt: mh0, sY: sM + (mh0 - r0) * tn });
      });
    });
  }
  // Kaplama (62 m²: trapez sac 27/200-6, 100 cm kapatır, 0,5 mm; Lokman). Levhalar her yüzün verideki başından (D.yuz.*.serit) dizilir;
  // son levha enine kesilir, dere ve mahya hattında açıyla kesilir. Hadveler plan ekseni boyunca verideki yerlerde (D.kaplama.hadve).
  // BK-109: trapez sac mahyasının altında sac büküm yerinde biter. Vadi kenarında sac metal tahtanın üstüne oturur, tahtadan vadiye taşar
  // (`trapez_tasma_cm`) ve tahtanın yüksekliği kadar yükselir (`vadiKenari`); yükselme her noktada doğrusal olsun diye levha kırım çizgilerinde bölünür.
  // BK-117 (D-212) hata 10: kırma hattında buluşan yüzlerin sacı hattın uzantısında da kesilir (kalkan saçağının altındaki veranda sacı ana çatı sacının üstüne çıkmaz)
  (D212 && (D.birlesim && D.birlesim.kirma) || []).forEach(kr => kr.yuz.forEach(k => { const Y = YUZ[k]; if (!Y) return; const a = Y.yerel(kr.p), b0 = Y.yerel(kr.q), sU = Math.max(...Y.P.map(q => q[0])); if (sU - a[0] < 5) return;
    const kU = (sU - a[0]) / (a[0] - b0[0]), tU = a[1] + (a[1] - b0[1]) * kU, b = [sU, tU + Math.sign(Y.P.reduce((t, q) => t + q[1] / Y.P.length, 0) - tU) * 20];
    let f = [-(b[1] - a[1]), b[0] - a[0], 0]; f[2] = -(f[0] * a[0] + f[1] * a[1]); const c = Y.P.reduce((t, q) => [t[0] + q[0] / Y.P.length, t[1] + q[1] / Y.P.length], [0, 0]);
    if (f[0] * c[0] + f[1] * c[1] + f[2] < 0) f = f.map(v => -v);
    const alan = P => P ? Math.abs(P.reduce((t, q, i) => { const r = P[(i + 1) % P.length]; return t + q[0] * r[1] - r[0] * q[1]; }, 0)) / 2 : 0;
    if (alan(yariKirp(Y.P, f.map(v => -v))) < 0.05 * alan(Y.P)) Y.kirmaKes = f; }));   // yalnız hattın ötesinde küçük bir ucu kalan yüz (kalkan saçağının altına giren veranda yüzü)
  let so = 0;
  Object.entries(YUZ).forEach(([k, Y]) => {
    const S = Y.serit, enine = Y.eksen === 'y';
    const tAt = v => enine ? Y.tOf(Y.E[0], v) : Y.tOf(v, Y.E[1]);
    const ribs = D.kaplama.hadve[Y.hadve].map(tAt);
    const VK = vadiKenari(Y);
    // Son levhadan çıkan parça (BK-109; Lokman, 3.12.2026 05:19:28 UTC): dizilim alın sacı takılan kalkanda bitiyorsa son levha kesilir, çıkan
    // parça son levhanın üstüne konur ve hadvesi alın sacının altında kalır (`S.uc_hadve`: o hadvenin ekseni). Parçanın yalnız hadvesi çizilir
    // (levha gibi kırpılır; düz kanatları son levhayla aynı yerde olurdu): hadve baştaki kenar hadvesi gibi son levhanın üstüne oturur, alın
    // sacı onu aynı biçimde kavrar (M-17: değer, girmez).
    const uH = S.uc_hadve === undefined ? null : tAt(S.uc_hadve);
    const PK = Y.PK || Y.P, S0 = -1.35 - (Y.PK ? (SACAK_TAS - TR0 * Y.R.sin) / Y.R.cos : 0);   // saçakta derenin içine giren uç (Y.PK; kenarı TR0 × sin içeride)
    const seritler = dizi(S.bas, S.son, S.yon, S.faz);
    if (uH !== null) seritler.push(S.yon > 0 ? [S.uc_hadve - RIB_KENAR, S.son, true] : [S.son, S.uc_hadve + RIB_KENAR, true]);
    seritler.forEach(([v0, v1, cikan]) => {
      const [t0, t1] = [tAt(v0), tAt(v1)].sort((a, b) => a - b);
      let Q = vadiKirp(Y, Y.icbukey ? kirp(PK, dikd(S0, Y.R.SL + 2, t0, t1)) : kirp(dikd(S0, Y.R.SL + 2, t0, t1), PK), TU1 + RIBH); if (Q && Y.kirmaKes) Q = yariKirp(Q, Y.kirmaKes); if (!Q) return;   // içbükey yüz şeritle kırpılır (İE-24); vadi hattında düşey kesim (BK-100)
      let PL = mahyaAlti(Y, [Q], () => 0, t0, t1);   // sac mahyanın büküm yerinde biter
      const vadide = !!VK && Q.some(p => dogru(VK.dF, p[0], p[1]) < VK.dK);
      if (vadide) PL = PL.map(P => yariKirp(P, [VK.dF[0], VK.dF[1], VK.dF[2] - VK.dS])).filter(Boolean).flatMap(VK.bol);
      if (!PL.length) return;
      const g = Y.grup(), m = mat('roof', AD.kaplama);
      const kat = (n0, n1, mm) => { if (!cikan) PL.forEach(P => { const o = levha(P, n0, n1, mm); g.add(vadide ? kaldir(o, VK.yuk) : o); }); };
      kat(TR0, TR1, m);
      if (YAL) { kat(TR1, TR1 + YAL, mat('kopuk', AD.kaplama)); kat(TR1 + YAL, TU1, m); }   // sandviç: yalıtım ve üst sac
      ribs.forEach(tc => {
        if (tc < t0 - 0.01 || tc >= t1 - 0.01) return;   // levha sınırındaki hadve tek levhaya
        if (uH !== null && (Math.abs(tc - uH) < 0.01) !== !!cikan) return;   // çıkan parçanın hadvesi yalnız o parçada
        const kis = t => Math.min(Math.max(t, t0 + 0.05), t1 - 0.05), tcc = kis(tc);
        let IV = PL.map(P => [aralik(P, 1, tcc), P]).filter(q => q[0] && q[0][1] - q[0][0] > 1e-4).sort((a, b) => a[0][0] - b[0][0]);
        if (!vadide) IV = IV.reduce((L, q) => { const son = L[L.length - 1]; if (son && Math.abs(son[0][1] - q[0][0]) < 1e-6) son[0] = [son[0][0], q[0][1]]; else L.push([q[0].slice(), null]); return L; }, []);
        if (IV.reduce((a, q) => a + q[0][1] - q[0][0], 0) < 4) return;
        const hadveKoy = (sekil, mm) => IV.forEach(([iv, P]) => {
          const rb = mesh(new THREE.ExtrudeGeometry(sekil, { depth: (iv[1] - iv[0]) / 100, bevelEnabled: false }), mm);
          rb.rotation.y = Math.PI / 2; rb.position.set(iv[0] / 100, TU1 / 100, tc / 100); g.add(rb);
          if (!vadide) return;
          // vadi kenarında hadvenin uçları parçanın kenarını (kırım çizgisi ya da kesim) noktası noktasına izler; her nokta kendi yerinde yükselir
          rb.updateMatrix(); rb.geometry.applyMatrix4(rb.matrix); rb.position.set(0, 0, 0); rb.rotation.set(0, 0, 0); rb.updateMatrix();
          // yükselmenin bittiği çizginin ötesindeki parça düz kalır (hadvenin eni boyunca en büyük pay oraya taşmaz; alın sacının üst kanadına girmez, M-17)
          const p = rb.geometry.attributes.position, orta = (iv[0] + iv[1]) / 2, duz = D212 && P.every(q => VK.yuk(q[0], q[1]) < 1e-6);
          for (let i = 0; i < p.count; i++) {
            const t = p.getZ(i) * 100, uc = aralik(P, 1, kis(t)) || iv, s = p.getX(i) * 100 < orta ? uc[0] : uc[1];
            p.setX(i, s / 100); p.setY(i, p.getY(i) + (duz ? 0 : VK.yukEn(s, tc - RIB_TABAN / 2, tc + RIB_TABAN / 2)) / 100);
          }
          p.needsUpdate = true; rb.geometry.computeVertexNormals(); rb.geometry.computeBoundingBox(); rb.geometry.computeBoundingSphere();
        });
        if (YAL) { hadveKoy(RIB_SAC, m); hadveKoy(RIB_IC, mat('kopuk', AD.kaplama)); } else hadveKoy(RIB, m);   // sandviç: sac kabuk + sarı dolgu
      });
      const en = Math.abs(v1 - v0), kes = kirp(dikd(S0, Y.R.SL + 2, t0, t1), [[-1e4, -1e4], [1e4, -1e4], [1e4, 1e4], [-1e4, 1e4]]);
      const acili = Math.abs(Math.abs(alan(Q)) - Math.abs(alan(kes))) > 450, oran = Math.abs(alan(Q)) / (KW * (Y.R.SL + 2 - S0));
      const durum = !acili && en > KW - 0.5 ? 'tam levha' : [en < KW - 0.5 ? `enine kesilmiş (${fmtc(en)} cm)` : '', acili ? 'dere ya da mahya hattında açıyla kesilir' : ''].filter(Boolean).join(', ');
      if (cikan) { add(AD.kaplama, g, so++ * 0.22, { kod: KB('kaplama'), ad: KM.cikan, satir: [['Bu parça', `${Y.ad} · son levhadan kesilen parçanın hadvesi; kalkan kenarında`],
        ['Montaj', KM.cikan_montaj], ['Liste', KM.liste], ...kartSat(KB('kaplama'))] }); return; }
      add(AD.kaplama, g, so++ * 0.22, { kod: KB('kaplama'), ad: oran < 0.45 ? KM.kesim : yaz(KM.ad, { ad: S.ad }), satir: [
        ['Bu parça', `${Y.ad} · ${durum}`], ['Profil', KM.profil], ['Dizilim', KM.dizilim], ['Renk', KM.renk], ['Liste', KM.liste], ...kartSat(KB('kaplama'))] });
    });
  });
  if (MHY) {
    let mo = 0;
    D.kaplama.mahya.forEach(e => {
      const kanat = KANAT.filter(q => q.e === e);
      const sayi = Math.max(0, ...kanat.map(q => q.levhalar.length));
      for (let i = 0; i < sayi; i++) {
        const parca = new THREE.Group(); let boy = 0;
        kanat.forEach(({ Y, sM, th, ribs, levhalar, r0, sY }) => {
          const [t0, t1] = levhalar[i]; if (t1 - t0 <= 1) return;
          const g = Y.grup(), m = mat('ridge', AD.kaplama), sA = sM - KN, cn = mh0 - r0;   // cn: yayın merkezi (s = sY, n = cn)
          const C = dikd(sA, sY, t0, t1), Q = Y.icbukey ? kirp(Y.P, C) : kirp(C, Y.P); if (!Q) return;
          boy = Math.max(boy, t1 - t0);
          const nok = (f, t, n) => [(sY + (n - cn) * Math.sin(f)) / 100, (cn + (n - cn) * Math.cos(f)) / 100, t / 100];
          const yay = (prof, f0, f1, K) => supur(Array.from({ length: K + 1 }, (_, j) => prof.map(([t, n]) => nok(f0 + (f1 - f0) * j / K, t, n))), m);
          g.add(levha(Q, mh0, mh1, m));
          const tI = aralik(Q, 0, sY - 0.01);
          if (tI && tI[1] - tI[0] > 1) g.add(yay([[tI[0], mh0], [tI[1], mh0], [tI[1], mh1], [tI[0], mh1]], 0, th, 6));
          const a_ = RIB_TABAN / 2, u_ = RIB_UST / 2, PK = MHY.pres_kivrimi_cikinti_cm, yan = (MHY.pres_kivrimi_adet - 1) / 2, dF = 0.4 / (mhh + RIBH - cn);
          ribs.forEach(tc => {
            if (tc < t0 - 0.01 || tc >= t1 - 0.01) return;
            const iv = aralik(Q, 1, Math.min(Math.max(tc, t0 + 0.05), t1 - 0.05)); if (!iv || iv[1] - iv[0] < 4) return;
            const rb = mesh(new THREE.ExtrudeGeometry(RIB, { depth: (iv[1] - iv[0]) / 100, bevelEnabled: false }), m);
            rb.rotation.y = Math.PI / 2; rb.position.set(iv[0] / 100, mhh / 100, tc / 100); g.add(rb);
            if (Math.abs(iv[1] - sY) > 0.01) return;   // büküm yerine varmayan hadve (açıyla kesilen uç)
            g.add(yay([[tc - a_, mhh], [tc + a_, mhh], [tc + u_, mhh + RIBH], [tc - u_, mhh + RIBH]], 0, th, 6));
            // pres kıvrımları: büküm yerinde hadvenin tepesinde ve yanaklarında PK cm çıkıntılı dar bantlar; tepedeki bant iki kanadın ortağı
            const pp = [[tc - a_ - PK, mhh], [tc + a_ + PK, mhh], [tc + u_ + PK * 0.6, mhh + RIBH + PK], [tc - u_ - PK * 0.6, mhh + RIBH + PK]];
            for (let q = 1; q <= yan; q++) { const f = th * (1 - q / (yan + 0.5)); g.add(yay(pp, Math.max(0, f - dF), f + dF, 1)); }
            g.add(yay(pp, th - dF, th, 1));
          });
          parca.add(g);
        });
        if (!parca.children.length) continue;
        add(AD.kaplama, parca, 9 + mo++ * 0.3, { kod: KB('mahya'), ad: KM.mahya_ad, satir: [['Bu parça', `${e.ad} · ${fmtc(boy)} cm`], ['Biçim', KM.mahya_bicim],
          ['Liste', KM.mahya_liste], ...kartSat(KB('mahya'))] });
      }
    });
  } else {
    // Düz mahya: iki kanat, her biri kendi yüzünde hadvelerin tepesinde (DM0 → DM1, eğime dik); kanat iki düzlemin kesiştiği tepeden 1 cm öteden KN − 1 cm'ye.
    // Ucu kalkandaysa (alın sacının yüzünde) o kalkan MAHYA_KALKAN'a girer; mahya alın sacının iç yüzüne kadar, alın sacı üstünden örter.
    const KC = KALKAN.map(G => { const w = cerceve(G.r, ...G.O); w.updateMatrixWorld(); return { G, w, s0: Math.min(G.uc.A, G.uc.B) - 1, s1: Math.max(G.uc.A, G.uc.B) + 1 }; });
    const kalkanBul = ([x, y]) => (KC.find(({ G, w, s0, s1 }) => { const v = w.worldToLocal(new THREE.Vector3(X(x), 0, Z(y))); return Math.abs(v.z * 100 - G.oTip) < 0.05 && v.x * 100 > s0 && v.x * 100 < s1; }) || {}).G;
    D.kaplama.mahya.forEach((e, j) => {
      const R = RF[e.R], T = RF[e.topR], tepe = ysR(T, T.M), [z0, z1] = e.z, p = (DM0 + DM1) / 2;
      const wp = cerceve(e.r, ...e.O); wp.updateMatrixWorld();
      e.z.forEach(z => { const G = kalkanBul(planda(wp, e.s0, 0, z)); if (G) MAHYA_KALKAN.add(G); });
      [1, -1].forEach((side, i) => {
        const w = cerceve(e.r, ...e.O), o = lb(-KN / 2, KN / 2, -(DM1 - DM0) / 2, (DM1 - DM0) / 2, z0, z1, mat('ridge', AD.kaplama));
        // kanat yüzün hadve tepesi düzleminde; iki yüzün düzlemi mahyanın üstünde (aşık oturma çizgisinin tepesinden p / cos yukarıda) kesişir
        o.position.x = (e.s0 - side * R.cos * KO) / 100; o.position.y = (tepe + p / R.cos - R.sin * KO) / 100; o.rotation.z = side * R.th; w.add(o);
        add(AD.kaplama, w, 9 + (j * 2 + i) * 0.3, { kod: KB('mahya'), ad: KM.mahya_ad, satir: [['Bu parça', `${e.ad} · ${fmtc(z1 - z0)} cm`], ['Liste', KM.mahya_liste], ...kartSat(KB('mahya'))] });
      });
    });
  }
}

// Kırma hattındaki düz mahya (BK-109 kesiti; `K`: kanat, kulak, ezme). İki yüzün normali ve hattın iki ucu verilir; köşe panelinin çaprazı da
// bunu kullanır (Lokman, 6 Aralık 2026 09:04:25 UTC: "mahyayı 63 m² den al açılı çatılarda hep aynı kapama mahyayı kullanıyoruz").
function kirmaMahyasi(K, nA, nB, p0, q0, ustK, altK, st, d212p) {
    const MT = DM1 - DM0;
    const e3 = new THREE.Vector3().crossVectors(nA, nB).normalize(); if (e3.dot(q0.clone().sub(p0)) < 0) e3.negate();   // hat boyunca, saçağa doğru
    const e1 = new THREE.Vector3(e3.z, 0, -e3.x).normalize(), e2 = new THREE.Vector3().crossVectors(e3, e1);                 // kesit düzlemi: e1 yatay, e2 yukarı
    const k2 = v => [v.dot(e1), v.dot(e2)];
    const yan = n => { const w = new THREE.Vector3().crossVectors(n, e3).normalize(); if (w.dot(e2) > 0) w.negate(); return k2(w); };   // yüz boyunca, hattan uzağa
    const aA = yan(nA), aB = yan(nB), mA = k2(nA), mB = k2(nB), det = mA[0] * mB[1] - mA[1] * mB[0];
    const tepe = c => [(c * mB[1] - mA[1] * c) / det, (mA[0] * c - c * mB[0]) / det];   // iki yüzden de c cm yukarıdaki (eğime dik) nokta
    // BK-109, D-200 (Lokman'ın sac açılımı "Metal Kiremit Mahyası"; 2.12.2026 20:34:44, 21:09:26 "evet doğru"): kanat K.kanat cm (210 mm), ucunda
    // kulak K.kulak[0] cm aşağı, K.kulak[1] cm dışarı; kulağın ucu K.ezme cm geri katlanır (ezme)
    const nf = (DM0 + DM1) / 2, [KA, KD] = K.kulak, WL = K.kanat, EZ = K.ezme || 0, T0 = tepe(nf + KA);
    const kanat = (a, m) => { const u = [T0[0] + a[0] * WL, T0[1] + a[1] * WL], d = [u[0] - m[0] * KA, u[1] - m[1] * KA], uc = [d[0] + a[0] * KD, d[1] + a[1] * KD];
      return [...(EZ ? [[uc[0] - a[0] * EZ + m[0] * 0.3, uc[1] - a[1] * EZ + m[1] * 0.3]] : []), uc, d, u]; };
    const orta = [...kanat(aA, mA), T0, ...kanat(aB, mB).reverse()];                      // (ezme ucu,) kulak ucu, kulak dibi, kanat ucu, tepe, …
    const L0 = q0.clone().sub(p0).dot(e3);
    const geo = new THREE.ExtrudeGeometry(thick(orta, MT), { depth: L0, bevelEnabled: false });
    // uç kesimleri: her köşe, plandaki kenarın düşey düzlemine kadar (üstte en büyük, altta en küçük); üst uç alın sacının 3 mm dışında
    const duzlem = ([a, b], pay) => { const m = new THREE.Vector3(-(Z(b[1]) - Z(a[1])), 0, X(b[0]) - X(a[0])).normalize(); const Q = new THREE.Vector3(X(a[0]), 0, Z(a[1])); if (pay) Q.addScaledVector(m, Math.sign(q0.clone().sub(Q).dot(m)) * pay / 100); return { m, Q }; };
    // BK-117 (D-212; `d212p` = hattın başı, yalnız `rehber.surum` yazan evin kırma hattında): alt uç trapez sacın dereye giren ucunun hizasında
    const ust = ustK.map(k => duzlem(k, SAC + 0.2)), alt = altK.map(k => { const D_ = duzlem(k, 0); if (d212p) D_.Q.addScaledVector(D_.m, -Math.sign(p0.clone().sub(D_.Q).dot(D_.m)) * (SACAK_TAS + 1.35) / 100); return D_; });
    // BK-117 (D-212): üst uç kalkan köşesinin hizasında da kesilir
    if (d212p) ustK.slice(0, 1).forEach(([a_, b_]) => { const m = new THREE.Vector3(X(b_[0]) - X(a_[0]), 0, Z(b_[1]) - Z(a_[1])).normalize(); if (q0.clone().sub(p0).dot(m) < 0) m.negate(); ust.push({ m, Q: new THREE.Vector3(X(d212p[0]), 0, Z(d212p[1])) }); });
    const boyda = (u, v, D_) => D_.Q.clone().sub(p0).addScaledVector(e1, -u).addScaledVector(e2, -v).dot(D_.m) / e3.dot(D_.m);
    const pos = geo.attributes.position;
    for (let i = 0; i < pos.count; i++) {
      const u = pos.getX(i), v = pos.getY(i), bas = pos.getZ(i) < L0 / 2;
      pos.setZ(i, bas ? Math.max(...ust.map(D_ => boyda(u, v, D_))) : Math.min(...alt.map(D_ => boyda(u, v, D_))));
    }
    pos.needsUpdate = true; geo.computeVertexNormals(); geo.computeBoundingBox(); geo.computeBoundingSphere();
    const o = mesh(geo, mat('ridge', st));
    o.quaternion.setFromRotationMatrix(new THREE.Matrix4().makeBasis(e1, e2, e3)); o.position.copy(p0);
    const boy = (Math.min(...alt.map(D_ => boyda(T0[0] / 100, T0[1] / 100, D_))) - Math.max(...ust.map(D_ => boyda(T0[0] / 100, T0[1] / 100, D_)))) * 100;
    return { o, boy };
}
// BK-116: köşeyi dönen veranda panelinin çaprazında düz mahya (63 m² evin kırma mahyası; `su.mahya` veriden)
(D.sundurma || []).filter(su => su.mahya).forEach(su => {
  const M_ = su.mahya, n = ([dx, dy], e) => { const c = 1 / Math.sqrt(1 + e * e); return new THREE.Vector3(-dx * e * c, c, dy * e * c); };
  const nA = n(M_.d[0], M_.egim[0]), nB = n(M_.d[1], M_.egim[1]), cB = nB.y;
  const P = ([x, y], h) => new THREE.Vector3(X(x), (h + SU_SL - TU1 / cB) / 100, Z(y));
  const { o, boy } = kirmaMahyasi(M_, nA, nB, P(M_.p, M_.hp), P(M_.q, M_.hq), M_.ust, M_.alt, AD.sundurma);
  add(AD.sundurma, o, 950, { kod: null, ad: M_.ad, satir: [['Bu parça', `${su.ad} paneli, köşe çaprazı · ${fmtc(Math.round(boy))} cm`], ['Kesit', M_.kesit], ['Görev', 'iki panelin köşede birleştiği çapraz hattı örter'], ['Liste', M_.liste]] });
});
/* Çatı birleşimleri (BK-100, D-189; Lokman, 1.12.2026 10:08:16, 10:09:20, 11:43–11:44 UTC): köşe kırmasının (veranda çatısı) ana çatı ve
   cumbayla birleştiği yerlerin parçaları. Yerler veriden (D.birlesim; `girinti._birlesimler`, çatı tanımından); ölçüler kural kaydından
   (`kurallar/yerlesim/prefabrik.json › kose_kirmasi_birlesimi`). Vadi hattının ters mahyası yukarıda, yüzün `dere` anahtarıyla (62 m²'nin kodu).
   Anahtarı yazmayan evde (D.birlesim yok) hiçbir şey çizilmez. */
if (D.birlesim) {
  const B = D.birlesim, BM = B.metin, st = AD.kaplama;
  const V3 = (x, y, h) => new THREE.Vector3(X(x), h / 100, Z(y));                       // plan (cm) ve yükseklik (cm) → sahne (m)
  // yüzün düzlemi: plan noktasında, aşık oturma yüzünden eğime dik n cm yukarıdaki düzlemin yüksekliği (cm); normali (sahne)
  const yuzH = (Y, x, y, n) => TB + HEEL + ((x - Y.E[0]) * Y.d[0] + (y - Y.E[1]) * Y.d[1]) * Y.R.tan + n / Y.R.cos;
  const yuzN = Y => new THREE.Vector3(-Y.d[0] * Y.R.sin, Y.R.cos, Y.d[1] * Y.R.sin);
  const ikiye = (f, a, b) => { for (let i = 0; i < 60; i++) { const m = (a + b) / 2; if (f(m) >= 0) a = m; else b = m; } return a; };   // f(a) ≥ 0 > f(b): son f ≥ 0
  let bo = 13;
  /* Düz mahya (kırma hattı): iki kanat, her biri kendi yüzüne paralel; kanadın ucunda kulak (Lokman, 1.12.2026 11:43:28: "düz mahyada kulak
     var 3 cm aşağıya 3 cm dışlara doğru"): kanat ucundan B.kulak[0] cm aşağı (yüze dik), sonra B.kulak[1] cm dışarı; dışarı dönen kısım sacın
     hadve tepelerine oturur (DM0 → DM1, beşiğin düz mahyası gibi). Ölçüler kural kaydından (B.kanat, B.kulak, B.ezme; BK-109'dan beri Lokman'ın
     sac açılımındaki sayılar). Kesit kırma hattına dik düzlemde kurulur, hat boyunca uzatılır; uçlar veriden gelen kenarlarda düşey
     kesilir: üstte ana çatının kalkan saçağı (alın sacının yüzü), altta iki saçak. */
  B.kirma.forEach(kr => {
    const [YA, YB] = kr.yuz.map(k => YUZ[k]), nA = yuzN(YA), nB = yuzN(YB);
    const p0 = V3(kr.p[0], kr.p[1], yuzH(YB, kr.p[0], kr.p[1], 0)), q0 = V3(kr.q[0], kr.q[1], yuzH(YB, kr.q[0], kr.q[1], 0));
    const { o, boy } = kirmaMahyasi(B, nA, nB, p0, q0, kr.ust, kr.alt, st, D212 ? kr.p : null);
    add(st, o, bo++, { kod: null, ad: BM.mahya_ad, satir: [['Bu parça', `${kr.ad} · ${fmtc(Math.round(boy))} cm`], ['Kesit', BM.mahya_kesit], ['Montaj', BM.mahya_montaj],
      ['Görev', BM.mahya_gorev], ['Liste', BM.mahya_liste]] });
  });
  /* Z damlalık (ana çatının kalkan duvarı; Lokman, 1.12.2026 10:09:20: "… montaj rehberinde yayımladığımız kırmızı olan damlalık geliyor"):
     sundurmadaki onaylı kesit (`zDamlaKesit`), duvar burada kalkan betopanının dış yüzü. Yüzün eğimi duvardan dışarıysa (veranda çatısı) parça
     duvar boyunca yataydır; eğim duvar boyuncaysa (cumba) parça eğim boyunca uzar, kesiti eğime diktir. Üst uç ana çatının baş makas Z'sinin
     gövdesinin B.damla.bosluk cm altında kalır: ana çatının saçağı alçaldıkça 125 mm'lik kol kısalır (sahada açıyla kesilir, 25 mm'lik üst kol
     orada yok); kol B.damla.kisa cm'den kısa kalacaksa parça orada biter. Mastik tam kesitli kısımda, duvarla 125 mm'lik kolun arasında. */
  B.duvar.forEach(dv => {
    const Y = YUZ[dv.yuz], RU = RF[dv.ust], out = dv.out, xw = dv.x, T_ = 0.1, DP = B.damla, e1_ = T_ + 0.03;
    const sinir = y => ysR(RU, y) - (Z_GOVDE + DP.bosluk) / RU.cos;                     // üst ucun çıkabileceği yükseklik (cm), duvar boyunca
    // YW: duvar y = sabit (71 m²; aynalı çatıda kalkan duvarı, `eksen.cevir_cikti`); yalnız eğimi duvar boyunca olan yüz (cumba) kurulur
    const YW = dv.eksen === 'y', egik = Math.abs(Y.d[YW ? 1 : 0]) < 1e-9, c = Y.R.cos, sn = Y.R.sin, tn = sn / c, md = mat('damla', st), mm = mat('dubel', st);
    if (YW && !egik) return;
    const tk = YW ? -out * Y.d[0] : out * Y.d[1];                                         // duvardan dışarı 1 cm → yüzün t'si
    // konum ekseni: yatay parçada y; eğik parçada yüzün s'i (eğim boyunca). kesit yüksekliği: yatayda sahne yüksekliği, eğikte yüzün n'i
    const sOf = YW ? x => (x - Y.E[0]) * Y.d[0] / c : y => (y - Y.E[1]) * Y.d[1] / c, tw = egik ? (YW ? Y.tOf(Y.E[0], xw) : Y.tOf(xw, Y.E[1])) : 0;
    // alt kolun altındaki sac (d: duvardan uzaklık). Yatay parçada hadveler duvara dik: kol hadve tepelerine oturur, tepeler duvara doğru
    // yükselir. Eğik parçada hadveler duvara paralel: kol sacın düz yüzünde, 10 mm'lik ucu ilk hadvenin yanağına dayanır. Kolun hiçbir noktası
    // sacın içine girmesin diye kesite (`zDamlaKesit`) kolun ve ucun altındaki en yüksek nokta verilir.
    const ribD = egik ? D.kaplama.hadve[Y.hadve].map(r => out * (r - xw)) : [], kirik = ribD.flatMap(r => [r - RIB_TABAN / 2, r - RIB_UST / 2, r + RIB_UST / 2, r + RIB_TABAN / 2]);
    const sac = egik ? d => TU1 + Math.max(0, ...ribD.map(r => RIBH * Math.min(1, (RIB_TABAN / 2 - Math.abs(d - r)) / (RIB_TABAN / 2 - RIB_UST / 2))))
      : d => yuzH(Y, xw + out * d, Y.E[1], TU1 + RIBH);
    const hadve = uc => { const a = uc - 4 - Z_C50, t50 = Z_S50 / Z_C50;
      return Math.max(...[a, uc - Z_C50, uc, ...kirik.filter(d => d > a && d < uc)].map(d => sac(d) + Math.max(0, d - (uc - Z_C50)) * t50)) - Z_S50; };
    const kes = k => zDamlaKesit(0, T_, hadve, () => 0, k), K0 = kes(0), hb = K0[2][1], d0 = K0[1][0], ustPay = 2.5 * Z_C45 + T_ / 2;
    // yer(v, h): konum v'de kesitin h yüksekliğindeki noktasının üstündeki boşluk (≥ 0: sığar)
    const bosluk = egik ? (v, h) => sinir(YW ? Y.E[0] + Y.d[0] * (v * c - h * sn) : Y.E[1] + Y.d[1] * (v * c - h * sn)) - (TB + HEEL + v * sn + h * c) : (v, h) => sinir(v) - h;
    const [v0, v1] = egik ? dv.a.map(sOf) : dv.a, tam = v => bosluk(v, hb + 12.5 + ustPay + e1_), kisa = v => bosluk(v, hb + DP.kisa + ustPay + e1_);
    const bas = tam(v0) >= tam(v1) ? v0 : v1, son = bas === v0 ? v1 : v0, yon = Math.sign(son - bas);
    if (tam(bas) < 0) return;                                                           // hiçbir yerde tam kesit sığmıyor: parça yok
    const pay0 = egik ? 0.2 : 0, b0 = bas + yon * pay0;                                 // eğik parça vadi köşesinde yatay parçaya değmez
    const vTam = tam(son) >= 0 ? son : ikiye(tam, b0, son), vKes = kisa(son) >= 0 ? son : ikiye(kisa, b0, son);
    const Lt = Math.abs(vKes - b0), Lf = Math.abs(vTam - b0), adim = DP.parca - DP.bindirme, parcalar = [];
    for (let a = 0; a < Lt - 0.5; a += adim) { parcalar.push([a, Math.min(Lt, a + DP.parca)]); if (a + DP.parca >= Lt) break; }   // son parça uca vardıysa yeni parça yok
    // kesit → şekil: yatayda sahnenin X–Y düzlemi (Z boyunca uzar); eğikte yüz çerçevesinde t–n düzlemi (s boyunca uzar)
    const sekil = pts => thick(pts.map(([d, h]) => egik ? [-tk * d, h] : [xw + out * d - D.dis[0] / 2, h]), T_);
    const uzat = (sh, a, b) => {   // b0'dan a…b (cm) arası; dönen: mesh ve uzatma ekseninde 0'ın a mı b mi olduğu
      const u0 = b0 + yon * a, u1 = b0 + yon * b, lo = Math.min(u0, u1), hi = Math.max(u0, u1);
      const o = mesh(new THREE.ExtrudeGeometry(sh, { depth: (hi - lo) / 100, bevelEnabled: false }), md);
      if (egik) { o.rotation.y = Math.PI / 2; o.position.set(lo / 100, 0, tw / 100); return { o, w: v => (v - lo) / 100 }; }
      o.position.z = Z(hi); return { o, w: v => (hi - v) / 100 };
    };
    const kopru = (geo, w, f) => { const p = geo.attributes.position; for (let i = 0; i < p.count; i++) if (Math.abs(p.getZ(i) - w) < 1e-6) f(p, i); p.needsUpdate = true; geo.computeVertexNormals(); geo.computeBoundingBox(); geo.computeBoundingSphere(); };
    parcalar.forEach(([a, b], i) => {
      const k = i % 2, K = kes(k), e = k * e1_, g = egik ? Y.grup() : new THREE.Group();
      const af = Math.min(b, Lf);
      if (af - a > 0.5) {
        const { o, w } = uzat(sekil(K), a, af);
        if (egik && a === 0) kopru(o.geometry, w(b0), (p, j) => p.setZ(j, p.getZ(j) + p.getY(j) * tn));   // vadi köşesindeki uç düşey kesilir
        g.add(o);
      }
      if (b - Math.max(a, Lf) > 0.5) {                                                   // kısalan kol: 125 mm'lik kolun üstü boşluğa göre iner
        const a2 = Math.max(a, Lf), ust0 = hb + e + 12.5 - (a2 - Lf) / Math.max(1e-6, Lt - Lf) * (12.5 - DP.kisa), ust1 = hb + e + 12.5 - (b - Lf) / Math.max(1e-6, Lt - Lf) * (12.5 - DP.kisa);
        const { o, w } = uzat(sekil([[K[1][0], ust0], K[2], K[3], K[4]]), a2, b), wb = w(b0 + yon * b);
        kopru(o.geometry, wb, (p, j) => { if (Math.abs(p.getY(j) * 100 - ust0) < 1e-3) p.setY(j, ust1 / 100); });
        g.add(o);
      }
      const kesik = Math.max(0, b - Math.max(a, Lf));
      if (D212 && Y.dere) { scene.updateMatrixWorld(true); vadiBindir(Y, g, null); }   // BK-117 (D-212)
      add(st, g, bo++, { kod: KB('zdamla'), ad: 'Z damlalık', satir: [['Bu parça', `${Y.ad} · ${i + 1}. parça · ${fmtc(Math.round(b - a))} cm, ${dv.ad}nın duvarı boyunca${i ? `; öncekinin üstüne ${fmtc(DP.bindirme)} cm biner` : ''}`],
        ['Kesit', Z_DAMLA.kesit], ['Montaj', Z_DAMLA.montaj], ['Görev', Z_DAMLA.gorev], ...(kesik > 0.5 ? [['Kesim', `${BM.damla_kesim} (son ${fmtc(Math.round(kesik))} cm)`]] : []), ['Liste', BM.damla_liste], ...kartSat(KB('zdamla'))] });
    });
    // mastik: duvarla damlalığın 125'lik kolu arasında, üst kolun altında (tam kesitli kısım boyunca)
    if (Lf > 1) {
      const mh = K0[1][1] - 1.9, dA = 0.02, dB = d0 - T_ / 2 - 0.02, ua = b0 + (egik ? yon * (mh + 0.9) * tn * (yon > 0 ? 1 : 0) : 0), ub = b0 + yon * Lf;
      let o;
      if (egik) { o = Y.grup(); o.add(lb(Math.min(ua, ub), Math.max(ua, ub), mh, mh + 0.9, tw + tk * dA, tw + tk * dB, mm)); }
      else o = bp(Math.min(xw + out * dA, xw + out * dB), Math.max(xw + out * dA, xw + out * dB), Math.min(ua, ub), Math.max(ua, ub), mh, mh + 0.9, mm);
      add(st, o, bo++, { kod: null, ad: 'Silikonize mastik', satir: [['Bu parça', `${Z_DAMLA.mastik_bu} (${Y.ad})`], ['Liste', `${BM.mastik_liste} (listedeki mastikten; ayrı satır yok)`], ['Kaynak', Z_DAMLA.mastik_kaynak]] });
    }
  });
}
/* Alın sacı (kalkanlar), dere ve iniş */
let to = 0;
// Alın sacı abkantta tek biçimde bükülür, 250 ve 280 boyda aynı; köşede derenin ucunu örter (4.12.2026'ya kadar kenar boyunca saçak altının 6 cm altına iniyordu);
// ayrı alt uç parçası yok (Lokman, 26.10.2026; 9.11.2026 19:57: "alın sacı çizdiğin şekilde abkantta bükülüyor yani 280 veya 250 boyunda aynı formda")
const ALIN_ALT = SACAK_ALTI - SAC;   // 4.12.2026 (kural tablosu `alin_saci`; sac malzeme dosyası): alın saçak altından başlar. Önce 6 cm aşağı iniyordu.
const MA = M.alin, ALIN_H = fmt(PTOP - ALIN_ALT, 0);
// Dere: galvaniz eksiz oluk, K kesit (38'lik açınım), boyalı; sırtı saçak sacının alnına asılır
const DERE_K = [[0, 11.4], [0, 0], [9, 0], [10, 0.8], [10.6, 2.6], [12, 3.6], [13, 5.6], [13.4, 8.6], [14.6, 10.2], [15, 11.4], [14, 11.4]];
const DERE_ALT = TB - 0.05 + 10 + ASIK_YUK - 0.4 - 11.4;   // üstü alının 4 mm altında (alın 10 + aşığın yüksekliği: 30 mm'lik aşıkla 13, 35 mm'lik aşıkla 13,5)
const DERE_SIRT = SAC + 0.03;                   // derenin sırtı saçak sacının alnından (dere ve iniş çizimiyle aynı)
// Dereyle biten saçak ucunda alının yüzü kalkan çerçevesinde (s yatay, y yükseklik; cm): kenar boyunca tek biçim, saçak sacının alnında düşey
// biter; alnın dışında levha derenin ucunu örter ve derenin biçiminde kesilir: altı derenin sırtı, tabanı ve K kıvrımı, dışı derenin dış ağzı,
// üstü alının üst çizgisi (Lokman, 9.11.2026 19:57: "alın sacını dereyi kapattığı yeri derenin deseninde kes"; "bir montajcı sanatkar ise
// sahada alın sacının bittiği yeri derenin şekli formunda kesiyor"). 5 cm aşağı bükülen saçak altı (sıradan montajcının yolu) çizilmez.
function alinYuzu(G, end, K, ot) {
  const dir = Math.sign(G.sm - G.uc[end]), sA = G.uc[end] - dir * 0.2, m = mat('trim', AD.alin);
  const ust = s => G.h(s) + PTOP / G.R.cos, alt = s => G.h(s) + ALIN_ALT / G.R.cos, S = u => sA - dir * u;   // u: saçak sacının alnından dışa
  const plaka = q => { const c = []; [ot, ot + SAC].forEach(o => q.forEach(([s, y]) => c.push([s, y, o]))); K.w.add(mesh(hex(c), m)); };
  plaka([[sA, alt(sA)], [G.sm, alt(G.sm)], [G.sm, ust(G.sm)], [sA, ust(sA)]]);   // kenar boyunca: alnın hizasından mahyaya
  // derenin dış çizgisi (u, yükseklik): sırtın altı, taban, K kıvrımı, dış ağız; levha bunun üstünde ve alının iki çizgisinin arasında
  const cz = [[0, DERE_ALT], ...DERE_K.slice(1, 10).map(([u, v]) => [u + DERE_SIRT, DERE_ALT + v])];
  const kes = (f, g, a, b) => { const fa = f(a) - g(a), fb = f(b) - g(b); return fa * fb < 0 ? a + (b - a) * fa / (fa - fb) : null; };
  for (let i = 0; i + 1 < cz.length; i++) {
    const [ua, ya] = cz[i], [ub, yb] = cz[i + 1], c = u => ya + (yb - ya) * (u - ua) / (ub - ua), U = u => ust(S(u)), A = u => alt(S(u));
    const lo = u => Math.max(c(u), A(u));
    const br = [ua, ub, kes(c, A, ua, ub), kes(U, c, ua, ub), kes(U, A, ua, ub)].filter(u => u !== null).sort((p, q) => p - q);
    for (let j = 0; j + 1 < br.length; j++) {
      const [p, q] = [br[j], br[j + 1]]; if (q - p < 1e-6) continue;
      const mid = (p + q) / 2; if (U(mid) - lo(mid) <= 1e-6) continue;
      plaka([[S(p), lo(p)], [S(q), lo(q)], [S(q), Math.max(U(q), lo(q))], [S(p), Math.max(U(p), lo(p))]]);
    }
  }
}
// Cumbanın kısa yan saçağı ana çatının kalkanının devamında sürüyorsa (kampanyalı ev, TK-04 r08 ön/sol) kalkanın alt ucu bir dere hattının
// kenarındadır ve hat kalkanla aynı yöndedir. Bu uçta alın derenin biçiminde kesilmez; derenin ucu açık kalır (Lokman, 10.11.2026 21:26 UTC:
// "montajcılar binanın ana makaslarının alın sacını alttan uzun bırakıyor ki saçak sacını kapatsın derenin o kısmı açıkta kalıyor orayı
// kapatmıyoruz"). Cumbanın öteki ucunda cumbanın alın sacı derenin biçiminde kesilir (alinYuzu, M-17).
function ucPlan(G, end) {   // kalkan ucunun alın noktası, planda (cm)
  const w = cerceve(G.r, ...G.O); w.updateMatrixWorld();
  const v = new THREE.Vector3(G.uc[end] / 100, 0, G.oTip / 100).applyMatrix4(w.matrixWorld);
  return { P: [(v.x + D.dis[0] / 200) * 100, (D.dis[1] / 200 - v.z) * 100], boyY: Math.abs(Math.sin(G.r)) > 0.5 };
}
function hizaliDere(G, end) {
  if (G.ucMakas && G.ucMakas[end] != null) return true;   // BK-116: uç cumbanın iç makasında, cumbanın saçağı kalkanın devamında
  const { P, boyY } = ucPlan(G, end);
  return D.dere.hatlar.some(h => (h.yon === 'y') === boyY && Math.abs(h.kenar - (boyY ? P[0] : P[1])) < 0.5 && ['a0', 'a1'].some(u => Math.abs(h[u] - ((h.vadi_uzama || {})[u] || 0) - (boyY ? P[1] : P[0])) < 0.6));
}
function basOmegaUcu(G, end) {   // kalkanın bu ucuna dik gelen baş makas omegası: kesitinin s aralığı (iç ayaktan dış U'ya) ve altı
  if (G.ucMakas && G.ucMakas[end] != null) return { s: [G.ucMakas[end] - 4, G.ucMakas[end] + 4], alt: H - 0.3 };   // omega yok: kapak makasın arka yüzünde, makasın altına kadar
  // BK-157 (D-267): dere hattı kalkanın devamında sürüyorsa (`hizaliSacak`) kapak, o hattın çatısının uçtaki makasının arka yüzünde, makasın altına
  // kadar iner (BK-116'daki gibi). Makasın yüzü kalkan betopanlarındaki makas yarığının kalkanın ucundaki kenarıdır (`yarik`; yan yana yarıklar
  // birleşik gelir); makas 8 cm (C sırtı 80 mm), yarığın içine doğru.
  if (hizaliSacak(G, end)) {
    const { P, boyY } = ucPlan(G, end), q = boyY ? P[1] : P[0];
    for (const K2 of KALKAN) for (const y of (K2.yarik || [])) {
      const a = [y[0] * K2.p, y[1] * K2.p].sort((u, v) => u - v), i = [0, 1].find(k => Math.abs(a[k] - q) < 1);
      if (i !== undefined) { const f = a[i], m = i === 0 ? [f, f + 8] : [f - 8, f]; return { s: m.map(v => v / G.p).sort((u, v) => u - v), alt: H - 0.3 }; }
    }
    return null;
  }
  const { P, boyY } = ucPlan(G, end);
  const sg = D.omega_duvar.find(o => o.tur === 'bas' && (o.o === 'h') === boyY && [o.a0, o.a1].some(a => Math.abs(a - (boyY ? P[0] : P[1])) < 0.6));
  if (!sg) return null;
  const uI = 5 + HS - OM100, uD = 5 + HS;   // omega bloğundaki gibi: iç ve dış kanadın iç yüzü; iç ayak OMG_AYAK, dış U BAS_U
  const s = [uI - OMG_AYAK, uD + 2 * SAC + BAS_U].map(x => (sg.perp + sg.out * x) / G.p).sort((a, b) => a - b);
  // omega kalkanın bu ucunda değilse (çıkıntılı cumbanın öteki ucundaki baş makas omegası) kapak çizilmez: saçak altı oraya kadar uzamaz
  if (Math.min(...s.map(v => Math.abs(v - G.uc[end]))) > 60) return null;
  return { s, alt: H - BAS_KANAT - SAC };
}
function hizaliSacak(G, end) {   // BK-157 (D-267): dere hattı kalkanın devamında sürüyorsa o hattın saçağı (yalnız `D.alin_surekli`)
  if (!D.alin_surekli || (G.ucMakas && G.ucMakas[end] != null)) return null;
  const { P, boyY } = ucPlan(G, end);
  return SACAK.find(e => (e.o === 'v') === boyY && e.R !== G.R && [e.a0, e.a1].some(a => Math.abs(a - (boyY ? P[1] : P[0])) < 4.2)) || null;
}
function alinUzun(G, end, K, ot) {   // alın: kalkanın ucunda düz biter; dere biçiminde kesilmez, derenin ucu açık kalır
  const dir = Math.sign(G.sm - G.uc[end]), sA = G.uc[end] - dir * 0.2, m = mat('trim', AD.alin);
  const ust = s => G.h(s) + PTOP / G.R.cos, alt = s => G.h(s) + ALIN_ALT / G.R.cos, c = [];
  [ot, ot + SAC].forEach(o => [[sA, alt(sA)], [G.sm, alt(G.sm)], [G.sm, ust(G.sm)], [sA, ust(sA)]].forEach(([s, y]) => c.push([s, y, o])));
  K.w.add(mesh(hex(c), m));
  // BK-116 (Lokman, 8.12.2026 07:41:07 UTC: "alın sacının alnını uzatacaksın üstü dereye geliyorsa keseceksin ... alın sacının alnı saçak sacının
  // alnını kapatacak"): uç cumbanın iç makasındaysa alın uçtan öteye, cumbanın saçak sacının alnının önünde sürer; üstü kalkanın eğimiyle iner,
  // saçak sacının alnının üstüne (derenin üstü) gelince biter. Montajcı sahada spiralle keser.
  // BK-157 (D-267; `rehber.alin_kosesi: "surekli"`, yalnız 63 m²): kalkanın ucu cumbanın iç makasında değil ama dere hattı kalkanın
  // devamında sürüyorsa (63 m²: sağ cumbanın sağ kalkanı veranda çatısının saçağıyla) alın aynı biçimde uzar; saçak bu hattın saçağıdır.
  const um = G.ucMakas && G.ucMakas[end];
  {
    const e = um != null ? SACAK.find(e => [e.a0, e.a1].some(a => Math.abs(a - Math.abs(um)) < 4.2)) : hizaliSacak(G, end);
    if (e) {
      const ht = TB + HEEL - 0.2 * e.R.tan + (AH - SAC / 2) / e.R.cos + SAC;
      let sX = sA; for (let d = 0; d < 80 && ust(sX) > ht; d += 0.25) sX = sA - dir * d;
      if (Math.abs(sX - sA) > 1) { const lo = Math.max(alt(sA), ht), o1 = [ot + SAC + 0.02, ot + 0.6];
        const sU = sA + dir * 40;
        const ekle = (os, q) => { const c2 = []; os.forEach(o => q.forEach(([s, y]) => c2.push([s, y, o]))); const o_ = mesh(hex(c2), m); o_.userData.vadiDisi = true; K.w.add(o_); };
        ekle([ot, ot + SAC], [[sU, alt(sU)], [sA, alt(sA)], [sA, ust(sA)], [sU, ust(sU)]]);
        ekle(o1, [[sA, alt(sA)], [sX, alt(sX)], [sX, ht], [sA, ht]]);
        // BK-157 (D-267): dere hattı kalkanın devamındaysa öteki çatının vadisi (63 m²: veranda çatısının ters mahyası) uzantının üstünde
        // saçak kıvrımının düzleminde yatar. Uzantının üstü o düzlemin 1 mm altında düz kesilir; kalkanın eğimi oradan aşağısında sürer.
        const kes = um != null ? Infinity : TB + HEEL + ((e.kay || 0) - 0.2 - (o1[1] - ot)) * e.R.tan + (D212 && OSBK ? AH + OSBK + SAC : AH - SAC / 2) / e.R.cos - 0.1;
        if (ust(sA) > kes && kes > lo) {
          const t = (ust(sA) - kes) / (ust(sA) - ht - 0.01), sC = sA + (sX - sA) * t, lC = lo + (ht - lo) * t;
          ekle(o1, [[sA, lo], [sC, lC], [sC, kes], [sA, kes]]);
          ekle(o1, [[sC, lC], [sX, ht], [sX, ht + 0.01], [sC, kes]]);
        } else ekle(o1, [[sA, lo], [sX, ht], [sX, ht + 0.01], [sA, ust(sA)]]); }
    }
  }
}
// Aynı uçta arkadan bakınca baş makas omegası ve cumba makası görünmesin diye alın sacının saçak altı (tırnağıyla) omeganın arka yüzünde
// biter ve oradan dik aşağı bükülür: omeganın altına iner, dışı alına değer; Z'nin ve kalkanın duvar omegasının çevresinde kesilir. Ek parça yok.
// Lokman, 11.11.2026 UTC: 06:29 "dik uzanacak yani montajcı alın sacının üst tarafını kesiyor alt tarafını aşağı doğru büküyor"; 08:52 "alın
// sacı tek formda ... alın sacının altındaki parçayı aşağı doğru uzatacaksın yani tam arkadan bakınca baş makas omegası ve cumba makası
// görünmeyecek"; 10:06 eskiz kartı "Doğru, böyle yap".

function alinKapak(G, end) {
  const OM = basOmegaUcu(G, end); if (!OM) return null;
  const dir = Math.sign(G.sm - G.uc[end]), g = 0.025, sF = (dir < 0 ? OM.s[0] : OM.s[1]) + dir * g, sB = sF + dir * SAC;
  const y = (s, p) => G.h(s) + p / G.R.cos, k = 1 / Math.tan(Z_ACI);
  const ustZ = o => ZT0[1] + SAC / 2 * Math.sin(Z_ACI) + (o - (ZT0[0] - SAC / 2 * Math.cos(Z_ACI))) * k;   // Z tırnağının üst yüzü (p)
  const altZ = o => ZT0[1] - SAC / 2 * Math.sin(Z_ACI) + (o - (ZT0[0] + SAC / 2 * Math.cos(Z_ACI))) * k;   // alt yüzü
  const oI = G.ob + SAC, oU = ZT1[0] + SAC, oL = G.oT + BAS_U + SAC;   // saçak altının iç kenarı, Z tırnağının ucunun dışı, duvar omegasının U yanağının dışı
  const ciz = K => {
    const m = mat('trim', AD.alin), vd = !!(G.ucMakas && G.ucMakas[end] != null) || !!hizaliSacak(G, end), plaka = q => { const c = []; [sB, sF].forEach(s => q(s).forEach(([o, yy]) => c.push([s, yy, o]))); const o_ = mesh(hex(c), m); if (vd) o_.userData.vadiDisi = true; K.w.add(o_); };
    const kolon = (o0, o1, alt, ust) => plaka(s => [[o0, alt(s, o0)], [o1, alt(s, o1)], [o1, ust(s, o1)], [o0, ust(s, o0)]]);   // o0..o1 arası, alttan üste
    const sabit = v => () => v, sacak = s => y(s, SACAK_ALTI), zUstu = (s, o) => y(s, ustZ(o)) + g, zAlti = (s, o) => y(s, altZ(o)) - g;
    kolon(oU, G.oTip, sabit(OM.alt), sacak);                                         // dış: omeganın altından saçak altına, dışı alına değer
    kolon(oI, oU, zUstu, sacak);                                                     // Z tırnağının üstü
    kolon(oL, oU, sabit(OM.alt), zAlti);                                             // Z tırnağının altı
    kolon(oL - SAC, oL, sabit(H - BAS_KANAT + BAS_DUDAK), zAlti);                    // duvar omegasının U yanağının üstü
    // U'nun içi, Z tırnağının altı. Yanağın ucundaki ezme (`omega_uclari`) yanağın iç yüzünde 1 sac kalınlığı yer tutar: plaka onun çevresinde kesilir.
    const eI = oL - SAC - (YANAK_EZME > 0 ? SAC : 0), eU = H - BAS_KANAT + BAS_DUDAK, eA = eU - YANAK_EZME;
    if (eI - (G.ob + SAC) > 1e-6) kolon(G.ob + SAC, eI, sabit(H - BAS_KANAT), zAlti);
    if (YANAK_EZME > 0) { kolon(eI, oL - SAC, sabit(H - BAS_KANAT), sabit(eA)); kolon(eI, oL - SAC, sabit(eU), zAlti); }
    kolon(G.ob, G.ob + SAC, sabit(H - BAS_KANAT), s => y(s, -Z_GOVDE) - g);          // U'nun içi, Z gövdesinin altı; betopana değer
  };
  return { sB, sF, ciz, boy: y(sB, SACAK_ALTI) - OM.alt };
}
// D-220 Karar 5 (yalnız `D.auc`; Lokman, 7.12.2026 20:21:28 UTC: "alın sacını biraz daha uzat ve çatı sıcına uyumlu bir şekilde kes zaten
// montajcıda öyle yapıyor"; önce/sonra resmine kart 20:34:28 "Doğru, koda al ve mührü aç"): ucu bir mahyaya dayanan kalkanda (63 m²: ana çatının
// sağ kalkanı cumbanın mahyasında) alın sacı mahya düzleminde kesilmez. Son AUC_Z cm'de alın yüzünün altı altındaki çatının (sac, mahya)
// üstünde biter, üst kanat mahyanın üstüne kalkar; alın uçtan AUC cm uzar. Önce uçta mahyanın üstünde nem bariyeri ve OSB görünüyordu.
const AUC = D.auc ? 5 : null, AUC_Z = 40;
const aucAna = (KU, kose) => (AUC === null || kose || !KU.auc) ? [-KU.Ls / 2, KU.Ls / 2] : KU.dir > 0 ? [-KU.Ls / 2 + AUC_Z, KU.Ls / 2] : [-KU.Ls / 2, KU.Ls / 2 - AUC_Z];
function alinUcBolgesi(G, end, KU, ot, tirnak, zemin, sadeceBak) {
  const g = KU.w.children[0], m = mat('trim', AD.alin), ui = ot + SAC - ALIN_UST; KU.w.updateMatrixWorld(true);
  const hedef = []; parts.forEach(q => { if (q.step < AD.alin) { q.obj.updateWorldMatrix(true, true); q.obj.traverse(o => { if (o.isMesh) hedef.push(o); }); } });
  const rc = new THREE.Raycaster(), dn = new THREE.Vector3(0, -1, 0).applyQuaternion(g.getWorldQuaternion(new THREE.Quaternion()));
  const cati = (x, o) => { rc.set(g.localToWorld(new THREE.Vector3(x / 100, (PTOP + 25) / 100, o / 100)), dn); const h = rc.intersectObjects(hedef, false)[0]; return h ? g.worldToLocal(h.point.clone()).y * 100 : -1e9; };
  const adOf = o => { for (let a = o; a; a = a.parent) if (a.userData && a.userData.info) return a.userData.info.ad || ''; return ''; };
  const d0 = KU.dir, xe0 = -d0 * KU.Ls / 2; rc.set(g.localToWorld(new THREE.Vector3((xe0 - d0 * 1) / 100, (PTOP + 25) / 100, (ot + SAC + 0.05) / 100)), dn);
  if (!rc.intersectObjects(hedef, false).slice(0, 1).some(h => adOf(h.object).startsWith('Trapez sac mahyası'))) return false;   // yalnız ucu bir mahyaya dayanan kalkan
  if (sadeceBak) return true;
  const d = KU.dir, xe = -d * KU.Ls / 2, xs = xe + d * AUC_Z, xf = xe - d * AUC, N = Math.ceil((AUC_Z + AUC) / 0.5), X = i => xs + (xf - xs) * i / N;
  const oK = []; for (let o = ui; o < ot - 1e-6; o += 1) oK.push(o); oK.push(ot - 0.02);
  const sm = []; for (let i = 0; i <= N; i++) { const x = X(i), bF = Math.max(ALIN_ALT, cati(x, ot + SAC + 0.05) + 0.03), kb = Math.max(PTOP - SAC, ...oK.map(o => cati(x, o) + 0.03)); sm.push([x, bF, kb]); }
  const hx = (x0, x1, q0, q1) => { const c = []; [[x0, q0], [x1, q1]].forEach(([x, q]) => q.forEach(([o, pp]) => c.push([x, pp, o]))); g.add(mesh(hex(c), m)); };
  let i = 0;
  while (i < N) {
    const duz = k => Math.abs(sm[k][1] - ALIN_ALT) < 1e-6 && Math.abs(sm[k][2] - (PTOP - SAC)) < 1e-6;
    if (duz(i) && duz(i + 1)) { let j = i + 1; while (j < N && duz(j + 1)) j++;
      const [x0, x1] = [sm[i][0], sm[j][0]].sort((a, b) => a - b);
      KU.lev(ot, ot + SAC, ALIN_ALT, PTOP, x0, x1); KU.lev(ui, ot + SAC, PTOP - SAC, PTOP, x0, x1); tirnak(PTOP, zemin, x0, x1); i = j; continue; }
    const [xa, bFa, kba] = sm[i], [xb, bFb, kbb] = sm[i + 1];
    const yuz = (bF, kb) => [[ot, bF], [ot + SAC, bF], [ot + SAC, kb + SAC], [ot, kb + SAC]], kan = kb => [[ui, kb], [ot, kb], [ot, kb + SAC], [ui, kb + SAC]];
    if (kba + SAC - bFa > 0.02 || kbb + SAC - bFb > 0.02) hx(xa, xb, yuz(Math.min(bFa, kba + SAC), kba), yuz(Math.min(bFb, kbb + SAC), kbb));
    hx(xa, xb, kan(kba), kan(kbb));
    if (Math.abs(kba - (PTOP - SAC)) < 1e-6 && Math.abs(kbb - (PTOP - SAC)) < 1e-6) tirnak(PTOP, zemin, Math.min(xa, xb), Math.max(xa, xb));
    i++;
  }
  return true;
}
KALKAN.forEach(G => ['A', 'B'].forEach(end => {
  const K = rake(G, end, mat('trim', AD.alin), 0, true), ot = G.oTip, kose = G.altUc[end], hiz = kose && hizaliDere(G, end), kap = hiz ? alinKapak(G, end) : null;
  const xk = !kap ? [] : K.dir < 0 ? [-K.Ls / 2, K.xOf(kap.sB, SACAK_ALTI - SAC / 2)] : [K.xOf(kap.sB, SACAK_ALTI - SAC / 2), K.Ls / 2];   // köşede bükülen yerde biter
  K.lev(G.ob + SAC, G.ob + 2 * SAC, TIRNAK_ALT, SACAK_ALTI, ...xk); // tırnak: Z'nin gövdesi boyunca, alt ucu Z'nin tırnağına değer (Lokman, 9.11.2026)
  const es0 = new Set(); K.w.traverse(o => es0.add(o));
  K.lev(G.ob + SAC, ot, SACAK_ALTI - SAC, SACAK_ALTI, ...xk);       // saçak altı: tırnağın üst ucundan alına
  // BK-157 (D-267): dere hattı kalkanın devamında sürüyorsa saçak altı vadi şeridinde hiç kesilmez (alttan bakınca açıklık kalmaz); tek şerit,
  // 101 m²'deki gibi 40 cm'lik ikinci şerit çizilmez.
  if (kap && !(G.ucMakas && G.ucMakas[end] != null) && hizaliSacak(G, end)) K.w.traverse(o => { if (!es0.has(o)) o.userData.vadiDisi = true; });
  if (kap) kap.ciz(K);                                              // köşede saçak altı dik aşağı bükülür
  if (kap && G.ucMakas && G.ucMakas[end] != null) {   // BK-116: uçtaki 40 cm'de saçak altı vadi şeridinde kesilmez (alın uçtan öteye sürer; Lokman, 8.12.2026 07:41:07 UTC)
    const es = new Set(); K.w.traverse(o => es.add(o)); const xe = K.xOf(kap.sB, SACAK_ALTI - SAC / 2), x2 = xe + (K.dir < 0 ? -40 : 40);
    K.lev(G.ob + SAC, ot, SACAK_ALTI - SAC, SACAK_ALTI, Math.min(xe, x2), Math.max(xe, x2));
    K.w.traverse(o => { if (!es.has(o)) o.userData.vadiDisi = true; }); }
  const KU = rake(G, end, mat('trim', AD.alin), 0, true);
  if (hiz) alinUzun(G, end, KU, ot);                          // alın: köşede düz biter, derenin ucu açık
  else if (kose) alinYuzu(G, end, KU, ot);                        // alın: tek biçim; köşede derenin ucunu örter, ucu derenin biçiminde
  else { if (AUC !== null && !kose) KU.auc = alinUcBolgesi(G, end, KU, ot, null, null, true); KU.lev(ot, ot + SAC, ALIN_ALT, PTOP, ...aucAna(KU, kose)); }                 // alın: tek biçim, saçak altından kenar hadvesinin üstüne
  KU.w.traverse(o => { if (o.isMesh) o.userData.alinYuzu = true; });
  // Üst kanat ve tırnak (kural tablosu `alin_saci`; sac malzeme dosyası; Lokman, 4.12.2026): üst kanat alnın dışından 12,5 cm içeri döner, kenar
  // hadvesinin üstünden geçer; ucunda 3 cm tırnak 135° ile içeri ve aşağı iner, kaplamaya değmez. 4.12.2026'ya kadar kıvrım kenar
  // hadvesinde bitiyor, hadveyi kavrıyordu (Lokman, 9.11.2026).
  const ui = ot + SAC - ALIN_UST, ua = Math.PI - ALIN_UA, ut = [ui - ALIN_UT * Math.cos(ua), PTOP - 0.05 - ALIN_UT * Math.sin(ua)];   // üst kanadın iç ucu; tırnağın ucu
  let [kx0, kx1] = KU.catida(ut[0]); { const [b0, b1] = aucAna(KU, kose); kx0 = Math.max(kx0, b0); kx1 = Math.min(kx1, b1); }
  // Tırnağın altına hadve geliyorsa (dizilimin ortasında biten kalkan; hadvenin yeri levha dizilimindendir) tırnak hadveye yatar: dosyadaki açıdan
  // başlar, altındaki yüzeye değene kadar açılır (hadvenin tepesindeyse düz). Değer, girmez (Lokman, 9.11.2026: "çakışma olmasın tam değme olsun").
  const hadveO = x => { const q = KU.plan(x, ui), Y = Object.values(YUZ).find(Y => Y.R === G.R && Y.serit && cokgende(Y.P, Y.yerel(q))); if (!Y) return [];
    const e = Y.eksen === 'y' ? 1 : 0, c0 = KU.plan(x, 0)[e], yon = KU.plan(x, 1)[e] - c0; return (D.kaplama.hadve[Y.hadve] || []).map(r => (r - c0) / yon); };
  const sacZemin = hadve => o => TU1 + Math.max(0, ...hadve.map(r => RIBH * Math.min(1, (RIB_TABAN / 2 - Math.abs(o - r)) / (RIB_TABAN / 2 - RIB_UST / 2))));
  const tirnak = (ust, zemin, x0, x1) => {   // ust: üst kanadın üst yüzü
    const p0 = ust - SAC / 2, sigar = a => { const c = Math.cos(a), s = Math.sin(a);
      for (let j = 0; j <= 60; j++) { const l = ALIN_UT * j / 60, k = l >= ALIN_UT - ALIN_UE - 1e-9 ? SAC : SAC / 2;   // ucunda ezme: altı yarım sac daha kalın
        if (p0 - l * s - k * c < zemin(ui - l * c + k * s) + (a > 1e-6 ? 0.02 : -1e-6)) return false; } return true; };
    let a = ua; while (a > 1e-6 && !sigar(a)) a = Math.max(0, a - Math.PI / 360);
    // Tırnak düz yatıyorsa (hadvenin ya da mahyanın tepesinde) ucundaki ezme altındaki yüzeye girer: tırnak ezme yüzeye değene kadar yukarı
    // açılır (en çok 3°; ezme yarım sac, 22 mm'de 1,5°). Değer, girmez (M-17; `test_62_kalkan_kenari_cakismasiz`).
    if (a <= 1e-6 && !sigar(0)) { let b = 0; while (b > -Math.PI / 60 + 1e-9 && !sigar(b)) b -= Math.PI / 720; if (sigar(b)) a = b; }
    KU.egik(ui, p0, ui - ALIN_UT * Math.cos(a), p0 - ALIN_UT * Math.sin(a), x0, x1);
    // Tırnağın ucunda ezme (kural tablosu `alin_saci.ust_tirnak_ezme_mm`; sac malzeme dosyası; Lokman, 4.12.2026 12:15): sac tırnağın altına
    // katlanır (alından yana, aşağı). Yarım sac kalınlığında çizilir, tırnağın alt yüzüne yapışık.
    const c = Math.cos(a), s = Math.sin(a), e = 3 * SAC / 4, l0 = ALIN_UT - ALIN_UE;
    KU.egik(ui - l0 * c + e * s, p0 - l0 * s - e * c, ui - ALIN_UT * c + e * s, p0 - ALIN_UT * s - e * c, x0, x1, SAC / 2);
  };
  // Düz mahya bu kalkanda bitiyorsa mahyanın kanadı boyunca (tepeden KN − 1 cm) üst kıvrım mahyanın üstüne yatar, alın o kadar uzar;
  // hadveyi kavrayan iç kıvrım orada kesilir (mahya hadvenin üstünden alına kadar geçer). Alın sacının biçimi aynı (Lokman, 10.11.2026 21:01;
  // kesit eskizi, 21:20: "montajcı ... Sandviç panel hadvelerine bindirdiği kıvrımı tam tepede Düz mahyaya bastırarak vidalıyor ... önerin doğru sayılır").
  // trapez sac mahyası: üst kanadın ve tırnağın altına mahyanın hadvesi geliyorsa (hadve mahyanın başladığı yerden içeride, üst kanadın ucundan dışarıda)
  const mBoy = MAHYA_KALKAN.has(G) ? Math.min(MAHYA_BOY, KU.Ls) : 0;
  const mUst = mBoy && (!MAHYA_KES || hadveO(KU.dir * (KU.Ls - mBoy) / 2).some(r => r <= ot - MAHYA_KES + 0.01 && r + RIB_TABAN / 2 + 0.3 > ui - ALIN_UT));
  const zm = mUst ? mBoy : 0, xz = KU.dir * (KU.Ls / 2 - zm);
  const [[a0, a1], [m0, m1]] = KU.dir > 0 ? [[kx0, Math.min(kx1, xz)], [Math.max(kx0, xz), kx1]] : [[Math.max(kx0, xz), kx1], [kx0, Math.min(kx1, xz)]];
  if (a1 - a0 > 0.01) {
    KU.lev(ui, ot + SAC, PTOP - SAC, PTOP, a0, a1);    // üst kanat: kenar hadvesinin tepesinin üstünden içeri
    tirnak(PTOP, sacZemin(hadveO((a0 + a1) / 2)), a0, a1);   // tırnak: üst kanadın ucundan içeri ve aşağı
  }
  if (KU.auc) alinUcBolgesi(G, end, KU, ot, tirnak, sacZemin(hadveO(KU.dir * (-KU.Ls / 2 + AUC_Z / 2))));   // D-220 Karar 5
  if (zm && m1 - m0 > 0.01) {
    KU.lev(ui, ot + SAC, MAHYA_UST, MAHYA_UST + SAC, m0, m1);   // üst kanat mahyanın üstünde
    KU.lev(ot, ot + SAC, PTOP, MAHYA_UST + SAC, m0, m1);        // alın mahyanın kalınlığı kadar uzar
    tirnak(MAHYA_UST + SAC, MAHYA_ZEMIN(hadveO((m0 + m1) / 2)), m0, m1);   // tırnak mahyanın üstünde
  }
  // BK-117 (D-212) (Lokman 6 Aralık 07:55, 08:27): alın sacının üst kanadı vadi boyunca trapez sacın kesim hizasında açılı kesilir; yükselen sacın üstünde YUK yukarıda durur
  kalkanVadisi(G, KU, ot).forEach(Y => { KU.w.updateMatrixWorld(true); KU.w.traverse(o => { if (o.isMesh && !o.userData.alinYuzu) o.userData.ustKanat = true; }); [KU.w, K.w].forEach(w => vadiBindir(Y, w, vadiKenari(Y).dS, 'ust')); });
  const nm = `${G.ad} · ${end === 'A' ? 'ön/sol' : 'arka/sağ'} yüz`;
  add(AD.alin, KU.w, to++ * 0.5, { kod: KB('alin'), ad: MA.ad, satir: [['Bu parça', `${nm} · alın ve üst kıvrımlar${hiz ? (hizaliSacak(G, end) ? '; köşede alttan uzun kalır, saçak sacının alnını örter; üstü ters mahyanın altında düz kesilir, sonra kalkanın eğimiyle iner, derenin üstünde biter' : '; köşede düz biter, derenin ucu açık kalır') : kose ? '; köşede derenin ucunu örter, ucu derenin biçiminde kesilir' : ''}`], ['Alın', yaz(MA.alin, { h: ALIN_H })], ['Kaynak', MA.kaynak], ...kartSat(KB('alin'))] });
  add(AD.alin, K.w, to++ * 0.5, { kod: KB('alin'), ad: MA.ad, satir: [['Bu parça', `${nm} · L ${Math.round(K.Ls)} cm`], ['Profil', MA.profil], ['Uçta', MA.uc], ...(kap ? [['Köşede', `saçak altı baş makas omegasının arka yüzünde dik aşağı bükülür, omeganın altına iner (${fmt(kap.boy, 1)} cm); arkadan bakınca omega ve cumba makası görünmez (Lokman, 11.11.2026)`]] : []), ['Bu proje', yaz(MA.proje, { h: ALIN_H })], ['Liste', MA.liste], ...kartSat(KB('alin'))] });
  // Ayrı alt uç parçası yok (Lokman, 26.10.2026): alın sacının kendisi dereyi de örter
}));
const HAT = Object.fromEntries(D.dere.hatlar.map(h => [h.ad, h]));
const dereSerit = h => serit(h.yon === 'x' ? 'h' : 'v', h.kenar, h.out);   // yerel x dışa: 0 = saçak sacının alnı
// BK-116 (`rehber.kose_deresi: "alin_onunde"`): kalkanın ucu cumbanın iç makasındaysa alın sacı alttan uzun kalır, saçak sacının alnını örter
// (Lokman, 10.11.2026 21:26 UTC; 8.12.2026 07:41:07 UTC). Bu hattın deresi alın sacının önüne asılır: arka duvarı alın sacına değer (5 mm dışarı).
// BK-157 (D-267; `D.alin_surekli`, 63 m²): dere hattı kalkanın devamında sürüyorsa da (alın uzar, `hizaliSacak`) dere alın sacının önüne asılır.
const dereAlinOnu = h => !D.dere_alin_onu && !D.alin_surekli ? 0 : KALKAN.some(G => ['A', 'B'].some(end => {
  const um = G.ucMakas && G.ucMakas[end] != null;
  if (!(D.dere_alin_onu && um) && !(!um && G.altUc[end] && hizaliDere(G, end) && hizaliSacak(G, end))) return false;
  const { P, boyY } = ucPlan(G, end);   // hattın bir ucu kalkanın ucunda (vadi uzaması ve kapak payıyla 20 cm içinde)
  return (h.yon === 'y') === boyY && Math.abs(h.kenar - (boyY ? P[0] : P[1])) < 0.5 && ['a0', 'a1'].some(u => Math.abs(h[u] - (boyY ? P[1] : P[0])) < 20);
})) ? 0.5 : 0;
const MD = M.dere, MI = M.inis;
D.dere.hatlar.forEach((h, i) => {
  const S = dereSerit(h), g = S.yeni(), m = mat('gutter', AD.dere), [z0, z1] = [S.zOf(h.a0), S.zOf(h.a1)].sort((p, q) => p - q), L = (z1 - z0) / 100;
  const dx = dereAlinOnu(h), sh = thick(DERE_K.map(([u, v]) => [u + SAC + 0.03 + dx, v]), 0.05);
  const DA = h.alt !== undefined ? h.alt : DERE_ALT, da = h.adim ? AD[h.adim] : AD.dere;   // verandanın panelindeki dere (BK-108): kendi kotunda, panelin adımında
  const k = mesh(new THREE.ExtrudeGeometry(sh, { depth: L, bevelEnabled: false }), m); k.position.set(0, DA / 100, z0 / 100); g.add(k);
  // `gonye` (BK-99, D-187; Lokman, 29.11.2026: "dere sürekli olmalı"): komşu dereyle köşede buluşan uç 45° kesilir, kapak takılmaz; dere köşeyi döner
  const GZ = (h.gonye || []).map(u => S.zOf(h[u]) / 100);
  GZ.forEach(zc => gonyele(k, zc, Math.abs(zc - z1 / 100) < 1e-6 ? 1 : -1, 0));
  // `gonye_ic`: iç köşede buluşan uç (Lokman, 5.12.2026 21:30:54 UTC): dıştaki nokta o kadar kısalır, iki dere köşegende birleşir
  const GI = (h.gonye_ic || []).map(u => S.zOf(h[u]) / 100);
  GI.forEach(zc => gonyele(k, zc, Math.abs(zc - z1 / 100) < 1e-6 ? -1 : 1, 0));
  GZ.push(...GI);
  const kap = new THREE.Shape(); DERE_K.slice(0, 10).forEach(([u, v], j) => j ? kap.lineTo((u + SAC + 0.03 + dx) / 100, v / 100) : kap.moveTo((u + SAC + 0.03 + dx) / 100, v / 100)); kap.closePath();
  // kapaklar derenin içinde: dışı alın sacına değer (Lokman, 9.11.2026: "çakışma olmasın tam değme olsun")
  [z0 / 100, z1 / 100 - 0.001].filter(zz => !GZ.some(zc => Math.abs(zz - zc) < 0.002)).forEach(zz => { const c = mesh(new THREE.ExtrudeGeometry(kap, { depth: 0.001, bevelEnabled: false }), m); c.position.set(0, DA / 100, zz); g.add(c); });
  add(da, g, h.adim ? 40 + i : i, { kod: KB('dere'), ad: MD.ad, satir: [['Bu parça', `${h.ad} hat · ${fmtc(h.a1 - h.a0)} cm (paftada ${fmtc(h.pafta)}) · ${GZ.length ? (GZ.length > 1 ? 'iki ucu köşede gönyeli; dere köşeyi döner' : 'bir ucu köşede gönyeli (dere köşeyi döner), öteki ucunda kapak') : 'iki ucunda kapak'}`], ['Kesit', MD.kesit], ['Pafta', MD.pafta], ['Liste', MD.liste], ...kartSat(KB('dere'))] });
});
D.dere.inisler.forEach((p, i) => {
  // Lokman'ın fotoğrafları (25–26.10.2026): köşede iniş aparatı derenin uç kısmında, borunun tam hizasında; kaz boynu (2 açık dirsek)
  // duvara (verandada kolona) dik döner; boru köşe direği kaplamasının (13 cm) hemen yanından 2 kelepçeyle iner, altta kapalı dirsek.
  const h = HAT[p.hat], S = dereSerit(h), w = S.yeni(), ia = h.adim ? AD[h.adim] : AD.dere, m = mat('gutter', ia), ust = h.alt !== undefined ? h.alt : DERE_ALT;   // cm
  const kolon = p.sw !== undefined;   // verandada boru kolonun yerinde (p.sw)
  const yuzU = (p.yuz - h.kenar) * h.out;   // duvar yüzünün yerel x'i (dışa pozitif)
  const sw = p.boru !== undefined ? p.boru : kolon ? p.sw : Math.min(D.dis[p.dis] - 17, Math.max(17, p.s));   // boru: köşe direği kaplamasının yanında
  // ya da kolonda; veri yerini verdiyse orada (İE-15 K6: cumbanın kısa yan saçağında evin köşesinde, ağzı tam hizasında; Lokman, 5 Kasım 2026)
  const so = p.agiz !== undefined ? p.agiz : Math.min(Math.max(h.a0, h.a1) - 6, Math.max(Math.min(h.a0, h.a1) + 6, sw));    // ağız: borunun hizasında
  const zo = S.zOf(so), zw = S.zOf(sw), gx = SAC + 0.03 + 7.5 + dereAlinOnu(h), wx = yuzU + 4;
  const V = (x, y, z) => new THREE.Vector3(x / 100, y / 100, z / 100);
  const boru = (a, b) => { const d = new THREE.Vector3().subVectors(b, a), c = mesh(new THREE.BoxGeometry(0.06, d.length(), 0.08), m);
    c.position.copy(a).add(b).multiplyScalar(0.5); c.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), d.clone().normalize()); w.add(c); };
  const dirsek = v => { const d = mesh(new THREE.BoxGeometry(0.064, 0.064, 0.084), m); d.position.copy(v); w.add(d); };
  const ap = mesh(new THREE.BoxGeometry(0.07, 0.05, 0.09), m); ap.position.copy(V(gx, ust - 2.5, zo)); w.add(ap);
  const yatay = Math.hypot(gx - wx, zo - zw), dus = Math.max(26, yatay);   // kaz boynu ~45°
  const A = V(gx, ust - 5, zo), B = V(gx, ust - 14, zo), C = V(wx, ust - 14 - dus, zw), Dd = V(wx, 16, zw);
  // sundurmanın üstündeki saçakta boru dereden düz iner, sacın üstünde kapalı dirsekle biter (Lokman, 20.11.2026 19:45: "dere iniş borularını
  // bu panel sundurma modelinde sundurmanın üstünde bitir")
  // gömme verandanın paneli (BK-106): panelin üstünden geçen dik saçağın (ana çatının yan saçağı) inişi de sacın üstünde biter
  const SU = (D.sundurma || []).find(q => h.yon === 'x' ? Math.abs(p.yuz - q.yw) < 1 && sw >= q.x0 - 20 && sw <= q.x1 + 20
    : q.gomme && p.yuz >= q.x0 - 1 && p.yuz <= q.x1 + 1 && so >= Math.min(q.yw, q.yo) && so <= Math.max(q.yw, q.yo));
  if (SU) {
    const d = h.yon === 'x' ? gx - yuzU : Math.abs(SU.yw - so), ust_ = SU.ust - SU.egim * d + SU_SL + RIBH + 0.1 + (SU.kaplama === 'sandvic' ? 0.06 + YAL : 0), E = V(gx, ust_ + 7, zo);
    boru(A, B); dirsek(B); boru(B, E); dirsek(E);
    if (h.yon === 'x') boru(E, V(gx + 10, ust_ + 3, zo));
    else { const sg = Math.sign(SU.yo - SU.yw); boru(E, V(gx, ust_ - SU.egim * 10 + 4.5, S.zOf(so + 10 * sg))); }   // ağız panelin eğimi yönünde
    add(AD.dere, w, 4 + i * 0.5, { kod: KB('inis'), ad: MI.ad, satir: [['Bu parça', `${h.ad} hattı · dereden düz iner, sundurmanın sacının üstünde biter`], ['Bitiş', `kapalı dirsekle sacın üstüne boşalır (${fmtc(ust_)} cm)`], ['Kaynak', 'Lokman, 20.11.2026: iniş sundurmanın üstünde biter'], ['Kesit', MI.kesit], ['Liste', MI.liste], ...kartSat(KB('inis'))] });
    return;
  }
  boru(A, B); dirsek(B); boru(B, C); dirsek(C); boru(C, Dd); dirsek(Dd); boru(Dd, V(wx + 12, 6, zw));
  [80, 180].forEach(hh => {
    const k = mesh(new THREE.BoxGeometry(0.066, 0.02, 0.088), m); k.position.copy(V(wx, hh, zw)); w.add(k);
    w.add(lb(yuzU, wx - 3, hh - 1, hh + 1, zw - 1, zw + 1, m));
  });
  add(ia, w, (h.adim ? 44 : 4) + i * 0.5, { kod: KB('inis'), ad: MI.ad, satir: [['Bu parça', `${h.ad} hattı · ${p.duvar} boyunca`], ['Ağız', kolon ? MI.agiz_kolon : p.direk && MI.agiz_direk ? MI.agiz_direk : (p.kose !== undefined ? p.kose : p.s < 17 || p.s > D.dis[p.dis] - 17) ? MI.agiz_kose : MI.agiz], ['Kesit', MI.kesit], ['Takım', MI.takim], ['Pafta', MI.pafta], ['Liste', MI.liste], ...kartSat(KB('inis'))] });
});

/* İç kapılar (kanat yeri ve açılışı paftadan) */
D.doors.forEach((d, i) => {
  const g = new THREE.Group(); let kok = g;
  // Kanat kasanın kademesine girer ve bine dayanır (`kapi_kasasi`). Menteşe ekseni kanadın dış yüzündedir; kanat eksenden içeri doğru durur.
  const kp = D.panels.find(p => (p.ops && p.ops.length > 1 ? p.ops : p.op ? [p.op] : []).some(o => o.kind === 'door' && kapiKanadi(p, o) === d));
  const kal = kp ? KK.kanat_kalinligi_mm / 10 : 4, kay = kp ? kkYari(kp.t) - KK.kademe_mm / 10 + KK_T + kal : 0;   // cm
  const zy = kp ? -(d.open[0] * d.closed[1] - d.open[1] * d.closed[0]) * kal / 200 : 0;
  g.position.set(X(d.hinge[0] + d.open[0] * kay), 0, Z(d.hinge[1] + d.open[1] * kay));
  const A = LAMBALI && kp ? (kp.ops && kp.ops.length > 1 ? kp.ops : [kp.op]).find(o => o.kind === 'door' && kapiKanadi(kp, o) === d) : null;
  if (A) {
    // Lambalı iç kapı (`ic_kapi_kanadi`; BK-148, D-255; Lokman, 19.12.2026 05:43:37 UTC, eskize: "bunu onaylıyorum"). Gövde kademeye girer; lamba iki yanda ve üstte
    // kasanın yüzünü örter; altta parke boşluğu, lamba yok. Gövde ile kasa, gövde ile bini, lamba ile kasa yüzü arasında aynı boşluk. Menteşe ekseni lambanın dış yüzünde, kenarında.
    const L = D.sac.ic_kapi_kanadi, kl = L.kanat_kalinligi_mm / 10, lc = L.lamba_cikinti_mm / 10, lk = L.lamba_kalinligi_mm / 10, bs = L.kasa_boslugu_mm / 10, alt = L.alt_bosluk_mm / 10;
    const zb = -(d.open[0] * d.closed[1] - d.open[1] * d.closed[0]) / 100;   // cm başına: dış yüzden duvar eksenine doğru
    const gen = A.a1 - A.a0 - 2 * (KK_T + bs), ust = A.top - KK_T - bs, w = kkYari(kp.t) + bs + lk, u = KK_T + bs - lc;   // gövdenin eni, üstü; dış yüzün eksenden uzaklığı; lambanın kenarı (pano ucundan)
    g.position.set(X(d.hinge[0] + d.open[0] * w + d.closed[0] * u), 0, Z(d.hinge[1] + d.open[1] * w + d.closed[1] * u));
    const dm = mat('door', AD.dograma);
    const govde = mesh(new THREE.BoxGeometry(gen / 100, (ust - alt) / 100, (kl - lk) / 100), dm); govde.position.set((lc + gen / 2) / 100, (ust + alt) / 200, zb * (lk + (kl - lk) / 2)); g.add(govde);
    const lamba = mesh(new THREE.BoxGeometry((gen + 2 * lc) / 100, (ust + lc - alt) / 100, lk / 100), dm); lamba.position.set((lc + gen / 2) / 100, (ust + lc + alt) / 200, zb * lk / 2); g.add(lamba);
    if (L.kol_aynasi_en_mm) {   // D-257: aynalı kol iki yüzde, gömme kilit gövdenin kilit kenarında (Lokman'ın fotoğrafları, 19.12.2026 06:24:40 UTC; kart 06:30:33 UTC)
      const [ae, ab, ak] = [L.kol_aynasi_en_mm, L.kol_aynasi_boy_mm, L.kol_aynasi_kalinlik_mm].map(v => v / 10), kb = L.kol_boyu_mm / 10, ky = L.kol_yuksekligi_mm / 10, kx = lc + gen - L.kol_kenardan_mm / 10, sm = mat('steel', AD.dograma);
      const kut = (w, h, t, x, y, z, m) => { const q = mesh(new THREE.BoxGeometry(w / 100, h / 100, t / 100), m || sm); q.position.set(x / 100, y / 100, zb * z / 100); g.add(q); return q; };
      [[-1, 0], [1, kl]].forEach(([yn, z0]) => {   // yn: yüzden dışarı
        kut(ae, ab, ak, kx, ky - ab / 2 + 7, z0 + yn * ak / 2);                                    // ayna
        const by = mesh(new THREE.CylinderGeometry(0.009, 0.009, 0.035, 16), sm); by.rotation.x = Math.PI / 2; by.position.set(kx / 100, ky / 100, zb * (z0 + yn * (ak + 1.75)) / 100); g.add(by);   // boyun
        kut(kb, 1.8, 1.2, kx - kb / 2 + 0.9, ky, z0 + yn * (ak + 3.5 + 0.6));                      // kol: menteşe yanına doğru
        kut(0.7, 1.8, 0.1, kx, ky - 9, z0 + yn * (ak + 0.05), dm);                                 // anahtar deliği
      });
      const [le, lb] = [L.kilit_aynasi_en_mm, L.kilit_aynasi_boy_mm].map(v => v / 10), zo = lk + (kl - lk) / 2;
      kut(0.1, lb, le, lc + gen + 0.05, ky - 4, zo);                                               // kilit aynası
      kut(0.1, 3, 1.4, lc + gen + 0.15, ky, zo);                                                   // dil
      kut(0.1, 4, 1.0, lc + gen + 0.12, ky - 9, zo, dm);                                           // kilit dilinin yuvası
    } else { const kn = mesh(new THREE.BoxGeometry(0.025, 0.12, (kl + 5) / 100), mat('steel', AD.dograma)); kn.position.set((lc + gen - 9) / 100, 1.02, zb * kl / 2); g.add(kn); }
    if (L.mentese_adet) {   // D-257: menteşe kasanın yüzünde, lambanın kenarında durur; kanatla dönmez (kök grupta)
      kok = new THREE.Group(); kok.position.copy(g.position); g.position.set(0, 0, 0); kok.add(g);
      const mb = L.mentese_boyu_mm / 10, mr = L.mentese_capi_mm / 20, mu = L.mentese_uctan_mm / 10, sm = mat('steel', AD.dograma), yz = lk + bs;   // yz: kasanın yüzü, lambanın dış yüzünden
      [ust + lc - mu - mb / 2, alt + mu + mb / 2].slice(0, L.mentese_adet).forEach(h => {
        const pl = mesh(new THREE.BoxGeometry(2 * mr / 100, (mb + 3) / 100, 0.002), sm); pl.position.set(-(mr + 0.05) / 100, h / 100, zb * (yz - 0.1)); kok.add(pl);
        [-1, 0, 1].forEach(k => { const c = mesh(new THREE.CylinderGeometry(mr / 100, mr / 100, (mb / 3 - 0.2) / 100, 16), sm); c.position.set(-(mr + 0.05) / 100, (h + k * mb / 3) / 100, zb * (yz - 0.2 - mr)); kok.add(c); });
      });
    }
  } else {
    const leaf = mesh(new THREE.BoxGeometry(0.80, 1.96, kal / 100), mat('door', AD.dograma));
    leaf.position.set(0.41, 0.98, zy); g.add(leaf);
    const kn = mesh(new THREE.BoxGeometry(0.025, 0.12, 0.08), mat('steel', AD.dograma)); kn.position.set(0.72, 1.02, zy); g.add(kn);
  }
  const a0 = Math.atan2(d.closed[1], d.closed[0]);
  let da = Math.atan2(d.open[1], d.open[0]) - a0; da = Math.atan2(Math.sin(da), Math.cos(da));
  kok.rotation.y = a0;
  add(AD.dograma, kok, i, { kod: M.ic_kapi.kod, ad: kart(M.ic_kapi.kod), satir: [['Oda', roomName(d.room)], ['Bu proje', M.ic_kapi.not], ...(A ? [['Kanat', (L => `lambalı · kalınlık ${fmtc(L.kanat_kalinligi_mm / 10)} cm · lamba ${fmtc(L.lamba_cikinti_mm / 10)} × ${fmtc(L.lamba_kalinligi_mm / 10)} cm, iki yanda ve üstte · kasayla arası ${fmtc(L.kasa_boslugu_mm)} mm · altta ${fmtc(L.alt_bosluk_mm / 10)} cm parke boşluğu${L.mentese_adet ? ` · ${L.mentese_adet} menteşe` : ''}${L.kol_aynasi_en_mm ? ' · aynalı kol, gömme kilit' : ''}`)(D.sac.ic_kapi_kanadi)]] : []), ...kartSat(M.ic_kapi.kod)] }, { ackapa: [{ el: g, tip: 'don', taban: kok === g ? a0 : 0, max: da * 0.9 }] });
});
/* Pencereler ve dış kapı (doğrama adımında kanatlar ve kapılar sırayla açılıp kapanır, Lokman 26.10.2026). Pencere tipleri veriden (D.pencere):
   b180 = Lokman'ın 180/180 çizimi (4 bölme), acilir = ilk kanat içe döner, surgulu = ikinci kanat kayar, vasistas = alttan devrilir. */
/* Pencere düzeni sekmesi (BK-149, D-256; `kurallar/rehber/pencere_duzeni.json`): `PDZ` yalnız kural dosyasının `evler` listesindeki evde
   vardır. O evde düzeni seçilebilen her pencere üç düzeniyle birlikte kurulur ve `PD` listesine yazılır; sahnede evin kendi düzeni durur. */
const PDZ = D.pencere_duzeni || null, PD = [];
let pencereKur = null;
{
  const MK = M.dis_kapi_kanat;
  let wo = 3;
  // Bir açıklığı (pencere ya da dış kapı) kurar; `ekle(grup, kimlik, hareket)` parçayı rehbere yazar. Binanın açıklıkları aşağıdaki döngüden,
  // kubbenin ön penceresi ek parçalardan (`e.bina_penceresi`; BK-149, D-256) aynı kodla gelir.
  const acikliKur = (p, op, ekle) => {
    const [x0, y0, x1, y1] = p.rect, g = new THREE.Group(), c = p.o === 'h' ? (y0 + y1) / 2 : (x0 + x1) / 2;
    const out = p.out || (p.o === 'h' ? (c > D.dis[1] / 2 ? 1 : -1) : (c > D.dis[0] / 2 ? 1 : -1)), ic = -out;   // ic: odanın içine doğru (plan)
    const kutu = (hedef, a0, a1, d0, d1, h0, h1, m, sh = true) => {
      const o = p.o === 'h' ? bp(a0, a1, d0, d1, h0, h1, m) : bp(d0, d1, a0, a1, h0, h1, m); o.castShadow = sh;
      if (hedef !== g) o.position.sub(hedef.position);
      hedef.add(o);
    };
    const box = (...a) => kutu(g, ...a);
    const mentese = (al, ac, h) => { const v = new THREE.Group(); const [px, py] = p.o === 'h' ? [al, ac] : [ac, al]; v.position.set(X(px), h / 100, Z(py)); g.add(v); return v; };
    // hareket: don = düşey menteşede içe döner, devir = alttan içe devrilir (vasistas), kay = duvar boyunca kayar
    const don = (v, yon, max = 1.25) => ({ el: v, tip: 'don', max: max * (p.o === 'h' ? yon * ic : -ic * yon) });
    const devir = (v, max = 0.3) => ({ el: v, tip: 'devir', ax: p.o === 'h' ? 'x' : 'z', max: max * -ic });
    const kay = (v, d) => ({ el: v, tip: 'kay', ax: p.o === 'h' ? 'x' : 'z', p0: v.position[p.o === 'h' ? 'x' : 'z'], max: (p.o === 'h' ? 1 : -1) * d / 100 });
    const { a0, a1, s: sill, top } = op, f = 5, dpt = 3.5;
    const fm = mat(op.kind === 'win' ? 'pvc' : 'cdoor', AD.dograma), gm = mat('glass', AD.dograma);
    const kanatKur = (v, b0, b1, d, i0, i1, kf) => {   // kanat çerçevesi (köşelerde üst üste binmeden) + cam
      kutu(v, b0, b0 + kf, d - 3.25, d + 3.25, i0, i1, fm); kutu(v, b1 - kf, b1, d - 3.25, d + 3.25, i0, i1, fm);
      kutu(v, b0 + kf, b1 - kf, d - 3.25, d + 3.25, i1 - kf, i1, fm); kutu(v, b0 + kf, b1 - kf, d - 3.25, d + 3.25, i0, i0 + kf, fm);
      kutu(v, b0 + kf, b1 - kf, d - 0.3, d + 0.3, i0 + kf, i1 - kf, gm, false);
    };
    const W = op.kind === 'win' ? (op.W || PW[op.size]) : null;
    // Pencere düzeni seçenekleri (BK-149): evin kendi düzeni (`n0`'dan sonra kurulan gövdeler) bir alt gruba alınır; üç düzen ayrı alt
    // gruplarda kurulur ve sahneye takılmaz. Sekme seçilen alt grubu takar. `hk` parçanın açılıp kapanan kanatlarıdır; seçimle değişir.
    const PDkur = (n0, hk) => {
      if (!(PDZ && W && W.tip !== 'vasistas' && a1 - a0 > PDZ.en[0] && a1 - a0 < PDZ.en[1])) return;
      const V0 = new THREE.Group(); g.children.slice(n0).forEach(o => V0.add(o)); g.add(V0);
      const i0 = sill + f, i1 = top - f, am = (a0 + a1) / 2;
      const yap = (kayit, fn) => { const V = new THREE.Group(), L = [];
        const bx = (...a) => kutu(V, ...a), mt = (al, ac, h) => { const v = mentese(al, ac, h); V.add(v); return v; };
        if (kayit) bx(am - 3, am + 3, c - dpt + 0.5, c + dpt - 0.5, i0, i1, fm);
        fn(bx, mt, L); return { V, L }; };
      const P = [[a0 + f, am - 3], [am + 3, a1 - f]];
      const KUR = {
        tek_kanat: () => yap(true, (bx, mt, L) => { const v = mt(P[0][0], c + ic * 3.85, 0); kanatKur(v, P[0][0], P[0][1], c + ic * 0.6, i0, i1, 4); L.push(don(v, 1, 1.2));
          bx(P[1][0], P[1][1], c - 0.3, c + 0.3, i0, i1, gm, false); }),
        iki_kanat_ortadan: () => yap(false, (bx, mt, L) => { [[a0 + f, am], [am, a1 - f]].forEach(([b0, b1], j) => { const v = mt(j ? b1 : b0, c + ic * 3.85, 0);
          kanatKur(v, b0, b1, c + ic * 0.6, i0, i1, 4); L.push(don(v, j ? -1 : 1, 1.2)); }); }),
        surgulu: () => yap(true, (bx, mt, L) => { bx(P[0][0], P[0][1], c - 0.3, c + 0.3, i0, i1, gm, false);
          const v = mt(0, 0, 0); kanatKur(v, P[1][0], P[1][1], c + ic * 4.2, i0, i1, 3.5); L.push(kay(v, -(P[1][1] - P[1][0]) * 0.8)); }),
      };
      const SEC = PDZ.duzenler.map(q => KUR[q.anahtar]());
      PD.push({ g, hk, V: [V0, ...SEC.map(q => q.V)], L: [hk.slice(), ...SEC.map(q => q.L)], sec: 0, oda: op.etiket || roomName(p.room), olcu: op.size, o: p.o, out });
    };
    if (W && W.tip === 'b180') {   // Lokman çizimi (26.10.2026): 178 × 178 (iki yanda 1'er cm pervaz payı), 4 bölme: iki yanda sabit, ortada iki açılır kanat
      const dis = c + out * p.t / 2;
      const W0 = a0 + 1, W1 = a1 - 1, H0 = sill + 1, H1 = top - 1, ff = 5, mw = 8, bw = (W1 - W0 - 2 * ff - 2 * mw) / 4, kf = 4.5;
      box(W0, W0 + ff, c - dpt, c + dpt, H0, H1, fm); box(W1 - ff, W1, c - dpt, c + dpt, H0, H1, fm);
      box(W0 + ff, W1 - ff, c - dpt, c + dpt, H1 - ff, H1, fm); box(W0 + ff, W1 - ff, c - dpt, c + dpt, H0, H0 + ff, fm);
      const bay = k => W0 + ff + k * bw + (k >= 1 ? mw : 0) + (k >= 3 ? mw : 0), i0 = H0 + ff, i1 = H1 - ff, d = c + ic * 0.6;
      [1, 3].forEach(k => box(bay(k) - mw, bay(k), c - dpt, c + dpt, i0, i1, fm));   // sabit bölmelerle kanatlar arasındaki kayıtlar; ortada kayıt yok, kanatlar birbirine kapanır
      const hk = [];
      [0, 1, 2, 3].forEach(k => {
        const b0 = bay(k), b1 = b0 + bw;
        if (k === 1 || k === 2) {   // açılır kanatlar: ortada buluşur, menteşeler dış kayıtlarda, içe açılır (Lokman'ın gönderdiği görsel)
          const hinge = k === 1 ? b0 : b1, v = mentese(hinge, d + ic * 3.25, 0);
          kanatKur(v, b0, b1, d, i0, i1, kf); hk.push(don(v, k === 1 ? 1 : -1, 1.2));
        } else box(b0, b1, c - 0.3, c + 0.3, i0, i1, gm, false);   // sabit cam
      });
      const pv = 5, pt = 0.6, e0 = Math.min(dis, dis + out * pt), e1 = Math.max(dis, dis + out * pt);   // dış pervaz: 1 cm payın ve kasanın 1 cm'sinin üstüne biner
      box(a0 - 3, a0 + 2, e0, e1, sill - 3, top + 3, fm); box(a1 - 2, a1 + 3, e0, e1, sill - 3, top + 3, fm);
      box(a0 + 2, a1 - 2, e0, e1, top - 2, top + 3, fm); box(a0 + 2, a1 - 2, e0, e1, sill - 3, sill + 2, fm);
      ekle(g, { kod: W.kod || null, ad: kart(W.kod || null, W.ad), satir: [['Bu parça', `boşluk 180 × 180 · pencere 178 × 178 (iki yanda 1’er cm pervaz payı) · eşik ${op.s} cm`], ['Bölme', '4 bölme: iki yanda sabit cam, ortada iki açılır kanat (çift açılım)'], ['Renk', M.pvc_renk], ['Pervaz', 'orta kayıttan, dıştan biner; içte pervaz matik'], ['Not', 'verilen ölçüler iç ölçüdür'], ['Oda', roomName(p.room)], ['Liste', W.liste], ['Kaynak', 'Lokman çizimi 180/180 (26.10.2026)']] }, { ackapa: hk });
      return;
    }
    const DERIN = KAPI_DERIN && op.kind === 'door_ext';
    if (!DERIN) {
    box(a0, a0 + f, c - dpt, c + dpt, sill, top, fm); box(a1 - f, a1, c - dpt, c + dpt, sill, top, fm);
    box(a0 + f, a1 - f, c - dpt, c + dpt, top - f, top, fm);
    }
    if (op.kind === 'win') {
      box(a0 + f, a1 - f, c - dpt, c + dpt, sill, sill + f, fm);
      {   // Pencere kasası H dikmelerinin 2,5 cm yanağına dıştan biner (BK-109; Lokman, 2 Aralık 2026 17:33:13 UTC: "orta kayıttan dıştan binili
        // pencere yada doğrama yani H'ların yanakları 2,5 cm buralara Pencere kasası biniyor"); üstte ve altta aynı binme oturumun okuması
        const BN = D.sac.pencere_kasasi.h_yanagi_cm, IC = BN, PT = 0.6, yz = c + out * p.t / 2, sr = (u, v) => [Math.min(u, v), Math.max(u, v)];   // H yanağı kural tablosundan (`pencere_kasasi`)
        const ky = sr(yz + out * HS, yz + out * (HS + PT)), kp = sr(yz, yz + out * (HS + PT));        // kanat: H yanağının / panonun yüzünde
        const gy = sr(c + out * dpt, yz + out * HS), gp = sr(c + out * dpt, yz);                      // gövde: kasadan kanada, boşluğun içinde
        box(a0 - BN, a0 + IC, ...ky, sill - BN, top + BN, fm); box(a1 - IC, a1 + BN, ...ky, sill - BN, top + BN, fm);
        box(a0 + IC, a1 - IC, ...kp, top - IC, top + BN, fm); box(a0 + IC, a1 - IC, ...kp, sill - BN, sill + IC, fm);
        box(a0, a0 + IC, ...gy, sill, top, fm); box(a1 - IC, a1, ...gy, sill, top, fm);               // kör kasayı örter
        box(a0 + IC, a1 - IC, ...gp, top - IC, top, fm); box(a0 + IC, a1 - IC, ...gp, sill, sill + IC, fm);
      }
      const pd0 = g.children.length;
      if (op.bolmeler) {   // açıklığın kendi bölmeleri (İş Emri; ön onay çizimindeki gibi, dışarıdan bakınca soldan sağa): kanat, sabit, sürgülü, vasistas
        const i0 = sill + f, i1 = top - f, hk = [], ters = p.o === 'h' ? out > 0 : out < 0, kay_ = 3, BL = ters ? [...op.bolmeler].reverse() : op.bolmeler;
        const olc = (a1 - a0) / BL.reduce((t, q) => t + q.en_cm, 0); let u = a0;
        BL.forEach((q, j) => {
          const e0 = u, e1 = u + q.en_cm * olc; u = e1;
          const b0 = j === 0 ? a0 + f : e0 + kay_, b1 = j === BL.length - 1 ? a1 - f : e1 - kay_;
          if (j) box(e0 - kay_, e0 + kay_, c - dpt + 0.5, c + dpt - 0.5, i0, i1, fm);   // bölmeler arasında kayıt
          if (q.tur === 'kanat') {   // menteşe yazılan yanda (dışarıdan bakınca), içe döner
            const solda = (q.mentese === 'sag') === ters, v = mentese(solda ? b0 : b1, c + ic * 3.85, 0);
            kanatKur(v, b0, b1, c + ic * 0.6, i0, i1, 4); hk.push(don(v, solda ? 1 : -1, 1.2));
          } else if (q.tur === 'vasistas') {
            const v = mentese((b0 + b1) / 2, c + ic * 3.25, i0); kanatKur(v, b0, b1, c + ic * 0.6, i0, i1, 4); hk.push(devir(v, 0.3));
          } else if (q.tur === 'surgulu') {
            const v = mentese(0, 0, 0); kanatKur(v, b0, b1, c + ic * 4.2, i0, i1, 3.5); hk.push(kay(v, ((q.yon === 'sag') === ters ? -1 : 1) * (b1 - b0) * 0.8));
          } else box(b0, b1, c - 0.3, c + 0.3, i0, i1, gm, false);
        });
        const kod = W.kod || null, say = t => BL.filter(q => q.tur === t).length;
        const bolme = [['kanat', 'açılır kanat'], ['sabit', 'sabit cam'], ['surgulu', 'sürgülü kanat'], ['vasistas', 'vasistas']].filter(([t]) => say(t)).map(([t, a_]) => `${say(t)} ${a_}`).join(', ');
        PDkur(pd0, hk);
        ekle(g, { kod, ad: kart(kod, W.ad), satir: [['Bu parça', `${op.size} · eşik ${op.s} cm · ${M.pvc_renk_kisa}, pervaz matik`], ['Bölme', `${BL.length} bölme: ${bolme}`], ['Oda', roomName(p.room)], ['Liste', W.liste], ...kartSat(kod)] }, hk.length ? { ackapa: hk } : undefined);
        return;
      }
      const wide = a1 - a0 > 100, am = (a0 + a1) / 2, i0 = sill + f, i1 = top - f, hk = [];
      if (wide) box(am - 3, am + 3, c - dpt + 0.5, c + dpt - 0.5, i0, i1, fm);
      const panes = wide ? [[a0 + f, am - 3], [am + 3, a1 - f]] : [[a0 + f, a1 - f]];
      panes.forEach(([b0, b1], j) => {
        if (W.tip === 'vasistas') {   // vasistas: alttan içe devrilir
          const v = mentese((b0 + b1) / 2, c + ic * 3.25, i0); kanatKur(v, b0, b1, c + ic * 0.6, i0, i1, 4); hk.push(devir(v, 0.3));
        } else if (W.tip === 'surgulu' && j === 1) {   // sürgülü: ikinci kanat içten öbürünün önüne kayar
          const v = mentese(0, 0, 0); kanatKur(v, b0, b1, c + ic * 4.2, i0, i1, 3.5); hk.push(kay(v, -(b1 - b0) * 0.8));
        } else if (W.tip === 'acilir' && j === 0) {   // çift açılım: dış kayıttaki menteşede içe döner
          const v = mentese(b0, c + ic * 3.85, 0); kanatKur(v, b0, b1, c + ic * 0.6, i0, i1, 4); hk.push(don(v, 1, 1.2));
        } else box(b0, b1, c - 0.3, c + 0.3, i0, i1, gm, false);
      });
      const kod = W.kod || null;
      PDkur(pd0, hk);
      ekle(g, { kod, ad: kart(kod, W.ad), satir: [['Bu parça', `${op.size} · eşik ${op.s} cm · ${M.pvc_renk_kisa}, pervaz matik`], ['Oda', roomName(p.room)], ['Liste', W.liste], ...kartSat(kod)] }, hk.length ? { ackapa: hk } : undefined);
    } else if (DERIN) {
      // TASLAK: derinlikli çelik kapı. Kasa duvar kalınlığınca; dış yanda bini; kanat 7 cm (çelik gövde + iki yüzde MDF panel, kabartmalı);
      // iki yüzde pervaz; eşik, kol, rozet, dürbün, 3 menteşe. Ölçüler kesit resminin oranından ve marka sayfasından; kural satırı değil.
      const CK = { kasa: 6, bini: 1.5, bini_d: 2, kanat: 7, mdf: 0.8, pervaz: 7, pervaz_t: 1.2, esik: 2, pay: 0.3 };
      const sr = (u, v) => [Math.min(u, v), Math.max(u, v)], sol = op.mentese === 'sol';
      const yo = c + out * p.t / 2, yi = c + ic * p.t / 2, km = mat('cdoor', AD.dograma), am = mat('ckapi_ahsap', AD.dograma), sm = mat('ckapi_krom', AD.dograma), cm = mat('ckapi_cita', AD.dograma);
      const dv = sr(yo, yi), bd = sr(yo, yo + ic * CK.bini_d), K0 = a0 + CK.kasa, K1 = a1 - CK.kasa, KT = top - CK.kasa;
      box(a0, K0, ...dv, 0, top, km); box(K1, a1, ...dv, 0, top, km); box(K0, K1, ...dv, KT, top, km);                                   // kasa
      box(K0, K0 + CK.bini, ...bd, CK.esik, KT, km); box(K1 - CK.bini, K1, ...bd, CK.esik, KT, km); box(K0 + CK.bini, K1 - CK.bini, ...bd, KT - CK.bini, KT, km);   // bini
      box(K0, K1, ...dv, 0, CK.esik, sm);                                                                                                  // eşik
      [[yo, out], [yi, ic]].forEach(([y, yon]) => {                                                                                        // pervaz: iki yüzde
        const e = sr(y, y + yon * CK.pervaz_t), w = CK.pervaz - 2;
        box(a0 - w, a0 + 2, ...e, 0, top + w, am); box(a1 - 2, a1 + w, ...e, 0, top + w, am); box(a0 + 2, a1 - 2, ...e, top - 2, top + w, am);
      });
      const silindir = (hedef, al, d0, d1, h, r, m) => {   // ekseni duvara dik silindir (kol boynu, tokmak, barel, rozet, dürbün)
        const o = mesh(new THREE.CylinderGeometry(r / 100, r / 100, Math.abs(d1 - d0) / 100, 28), m), dc = (d0 + d1) / 2, [px, py] = p.o === 'h' ? [al, dc] : [dc, al];
        if (p.o === 'h') o.rotation.x = Math.PI / 2; else o.rotation.z = Math.PI / 2;
        o.position.set(X(px), h / 100, Z(py)); o.castShadow = true;
        if (hedef !== g) o.position.sub(hedef.position);
        hedef.add(o);
      };
      const L0 = K0 + CK.pay, L1 = K1 - CK.pay, H0 = CK.esik + CK.pay, H1 = KT - CK.pay, k0 = yo + ic * CK.bini_d, k1 = k0 + ic * CK.kanat;
      const v = mentese(sol ? L0 : L1, k1, 0);
      kutu(v, L0, L1, ...sr(k0 + ic * CK.mdf, k1 - ic * CK.mdf), H0, H1, km);                                                             // çelik gövde
      [[k0, out], [k1, ic]].forEach(([y, yon]) => {
        kutu(v, L0, L1, ...sr(y, y - yon * CK.mdf), H0, H1, am);                                                                           // MDF panel
        [[H0 + 16, H0 + 78], [H0 + 96, H1 - 14]].forEach(([p0, p1]) => {                                                                   // iki kabartma
          const q0 = L0 + 13, q1 = L1 - 13, cw = 4.5, c1 = sr(y, y + yon * 1.8), c2 = sr(y, y + yon * 0.9);
          kutu(v, q0, q0 + cw, ...c1, p0, p1, cm); kutu(v, q1 - cw, q1, ...c1, p0, p1, cm);
          kutu(v, q0 + cw, q1 - cw, ...c1, p1 - cw, p1, cm); kutu(v, q0 + cw, q1 - cw, ...c1, p0, p0 + cw, cm);
          kutu(v, q0 + cw + 4, q1 - cw - 4, ...c2, p0 + cw + 4, p1 - cw - 4, am);
        });
        const hx = sol ? L1 - 7.5 : L0 + 7.5, yn = sol ? -1 : 1, dis = yon === out;                                                        // kilit yanı: menteşenin karşısı
        kutu(v, hx - 2.6, hx + 2.6, ...sr(y, y + yon * 0.6), 86, 118, sm);                                                                 // ana kilidin aynası
        if (dis) {                                                                                                                         // dışta sabit tokmak
          silindir(v, hx, y + yon * 0.6, y + yon * 4.2, 108, 1.2, sm); silindir(v, hx, y + yon * 4.2, y + yon * 6.6, 108, 3.3, sm);
        } else {                                                                                                                           // içte kol
          silindir(v, hx, y + yon * 0.6, y + yon * 5, 108, 1.1, sm);
          kutu(v, ...sr(hx - yn * 1.1, hx + yn * 13), ...sr(y + yon * 3.6, y + yon * 5.2), 106.9, 109.1, sm);
        }
        [[93, 0.6], [138, 0]].forEach(([h, taban]) => {                                                                                    // çift kilit: ana kilit ve üst kilit
          if (!taban) silindir(v, hx, y, y + yon * 0.8, h, 3.2, sm);                                                                       // üst kilidin rozeti
          silindir(v, hx, y + yon * taban, y + yon * 1.5, h, 1.5, km);                                                                     // silindir (barel)
          if (!dis) kutu(v, hx - 0.5, hx + 0.5, ...sr(y + yon * 1.5, y + yon * 3.2), h - 2.2, h + 2.2, sm);                                // içte mandal
        });
        if (dis) { const dx = (L0 + L1) / 2; silindir(v, dx, y + yon * 0.9, y + yon * 2.7, 152, 2.1, sm); silindir(v, dx, y + yon * 2.7, y + yon * 2.9, 152, 1.3, km); }   // dürbün (kabartmanın üstünde)
        else { const dx = (L0 + L1) / 2; silindir(v, dx, y + yon * 0.9, y + yon * 2.4, 152, 1.6, sm); }
      });
      {                                                                                                                                    // kanadın kilit kenarı: kilit aynası ve dil yuvaları
        const ex = sol ? L1 : L0, e = sr(ex, ex + (sol ? 1 : -1) * 0.2), kc = (k0 + k1) / 2;
        kutu(v, ...e, kc - 1.4, kc + 1.4, 60, 160, sm);
        [70, 93, 108, 138, 150].forEach(h => kutu(v, ...sr(ex, ex + (sol ? 1 : -1) * 0.25), kc - 0.8, kc + 0.8, h - 1.6, h + 1.6, km));
      }
      const mx = sol ? L0 : L1;
      [22, 100, 176].forEach(h => kutu(v, mx - 1.1, mx + 1.1, ...sr(k1, k1 + ic * 2.2), h, h + 12, sm));                                   // menteşe
      ekle(g, { kod: MK.kod, ad: kart(MK.kod), satir: [['Bu parça', `boşluk ${Math.round(a1 - a0)} × ${top} cm · ${MK.kanat}`], ['Oda', roomName(p.room)], ['Liste', MK.liste], ...kartSat(MK.kod)] }, { ackapa: [don(v, sol ? 1 : -1, 1.35)] });
    } else {   // çelik dış kapı: içe açılır; menteşe verideki yanda (op.mentese; 62 m²: sağ), kol öbür yanda
      const sol = op.mentese === 'sol', v = mentese(sol ? a0 + f : a1 - f, c + ic * 2.25, 0);
      kutu(v, a0 + f, a1 - f, c - 2.25, c + 2.25, 0, top - f, mat('cdoor', AD.dograma));
      const hx = sol ? a1 - f - 8.5 : a0 + f + 6; kutu(v, hx, hx + 2.5, c - 4.5, c + 4.5, 98, 112, mat('steel', AD.dograma));
      ekle(g, { kod: MK.kod, ad: kart(MK.kod), satir: [['Bu parça', `boşluk ${Math.round(a1 - a0)} × ${top} cm · ${MK.kanat}`], ['Oda', roomName(p.room)], ['Liste', MK.liste], ...kartSat(MK.kod)] }, { ackapa: [don(v, sol ? 1 : -1, 1.35)] });
    }
  };
  D.panels.flatMap(p => (p.ops || (p.op ? [p.op] : [])).map(op => [p, op])).filter(([p, op]) => op.kind === 'win' || op.kind === 'door_ext')   // D-46: karkaslı panoda her açıklık
    .forEach(([p, op]) => acikliKur(p, op, (g, kim, anim) => add(AD.dograma, g, wo++, kim, anim)));
  pencereKur = acikliKur;
}

/* Oda zemin vurgusu */
const roomPatch = {};
const patchMat = new THREE.MeshBasicMaterial({ color: 0xf0a020, transparent: true, opacity: 0.26, depthWrite: false });
ODALAR.forEach(r => {
  const g = new THREE.Group();
  r.rects.forEach(([x0, y0, x1, y1]) => { const o = new THREE.Mesh(new THREE.BoxGeometry((x1 - x0) / 100, 0.004, (y1 - y0) / 100), patchMat); o.position.set(X((x0 + x1) / 2), 0.003, Z((y0 + y1) / 2)); g.add(o); });
  g.visible = false; scene.add(g); roomPatch[r.step] = g;
});

/* ---------- Adım verisi ---------- */
const ODA0 = 2, ODA1 = 1 + ODALAR.length;   // oda adımları 2–6
const byStep = Array.from({ length: N + 1 }, () => []);
parts.forEach(p => byStep[p.step].push(p));
const zamanla = (list, s) => {
  const maxO = list.reduce((a, p) => Math.max(a, p.order), 0), oda = s >= ODA0 && s <= ODA1;
  const ar = D.adimlar[s] && D.adimlar[s].aralik;   // adımın kendi aralığı (sn; BK-97, D-181): parçalar tek tek, her biri öncekinden `aralik` sonra
  if (ar) return { stagger: ar, dur: 0.6, total: maxO * ar + 0.6 };
  const per = oda ? 0.34 : 0.14;
  if (list.some(p => p.anim && p.anim.serme)) return { stagger: 1.1, dur: 2.6, total: maxO * 1.1 + 2.6 };   // rulo serme: yavaş, sırayla
  if (list.some(p => p.anim && p.anim.serme2)) return { stagger: 22 / maxO, dur: 1.6, total: 22 + 1.6 };   // BK-118: levhalar sırayla, sonra nem bariyeri serilir
  if (list.some(p => p.anim && p.anim.ackapa)) return { stagger: 0.75, dur: 3.2, total: maxO * 0.75 + 3.2 };   // kanatlar ve kapılar: sırayla açılıp kapanır
  const stagger = maxO > 0 ? Math.min(per, (oda ? 4.6 : 2.6) / maxO) : 0;
  return { stagger, dur: 0.6, total: maxO * stagger + 0.6 };
};
const timing = byStep.map(zamanla);
/* OSB ve nem bariyeri (63 m²): her çatı yüzünde aşıkların üstünde tek levha; D-212 evinde 122 × 244 levhalar ve 150 cm nem bariyeri şeritleri (BK-118) */
if (OSB && AD.osb) {
  let oo = 0;
  const OSBY = [];
  Object.values(YUZ).forEach(Y => {
    // mahyanın yuvarlak tepesinin altında OSB ve nem bariyeri, yayın katmana değdiği yerden 3 mm önce biter (BK-109)
    let YP = mahyaAlti(Y, [Y.P], q => { const h = q.alt - (AH + OSBK); return h >= q.r0 ? 1e9 : Math.sqrt(q.r0 * q.r0 - (q.r0 - h) * (q.r0 - h)) - 0.3; }, -1e9, 1e9, !!D.okt);   // D-220 (Lokman, 7.12.2026 20:07:31 UTC, resimde iğne: "tam şu nokta"; 20:07:56 "tam bu nokta boşta"): OSB kalkana kadar
    if (D212) { const sA = Math.min(...Y.P.map(q => q[0])) + 2.75 / Y.R.cos; YP = YP.map(P => yariKirp(P, [1, 0, -sA])).filter(Boolean); }   // BK-117 (D-212) hata 6: OSB saçakta alın sacının içinde biter
    if (D212) { OSBY.push([Y, YP]); return; }   // BK-118 (D-213): levha levha OSB ve serilen nem bariyeri aşağıda
    const g = Y.grup(); YP.forEach(P => g.add(levha(P, AH, AH + OSB.kal, mat('osb', AD.osb))));
    add(AD.osb, g, oo++ * 0.3, { kod: null, ad: 'OSB 11 mm', satir: [['Bu parça', `${Y.ad} · 11 mm OSB`], ['Oturma', 'aşıkların üstüne vidalanır'], ['Liste', M.osb_liste || '—']] });
    const h = Y.grup(); YP.forEach(P => h.add(levha(P, AH + OSB.kal, AH + OSBK, mat('nem', AD.osb))));
    add(AD.osb, h, 50 + oo * 0.3, { kod: null, ad: 'Nem bariyeri', satir: [['Bu parça', `${Y.ad} · OSB'nin üstünde`], ['Liste', M.nem_liste || '—']] });
  });
  /* BK-118 (D-213; Lokman, 6.12.2026 18:57:28 UTC: "OSB leride kubbe OSB leri gibi 122 *244 cm ölçekli sıra sıra koyar mısın ayrıca nem
     bariyerinide çatı izolasyonu gibi serer misin"): OSB 122 × 244 cm levhalarla, uzun kenarı aşıklara dik (eğim boyunca), sıralar yarım
     levha şaşırtmalı; nem bariyeri saçaktan mahyaya şerit şerit, saçağa paralel serilir. Ölçüler kural tablosundan (D.sac.osb_dizilimi). */
  if (OSBY.length) {
    const K = (SACP && SACP.osb_dizilimi) || {}, EN = K.levha_en_cm, BOY = K.levha_boy_cm, RULO = K.nem_rulo_en_cm, ALAN = K.en_kucuk_parca_cm2;
    const band = (P, a, b, c, d) => yariKirp(yariKirp(yariKirp(yariKirp(P, [1, 0, -a]), [-1, 0, b]), [0, 1, -c]), [0, -1, d]);
    const alan = P => Math.abs(P.reduce((u, q, i) => u + q[0] * P[(i + 1) % P.length][1] - P[(i + 1) % P.length][0] * q[1], 0)) / 2;
    // levhalar derinlikte 0,5 mm üstündeki nem bariyerinin arkasında kalır (uzaktan bakışta derinlik çakışması olmasın; BK-107'deki leke gibi)
    const mOsb = matKopya(mat('osb', AD.osb)); mOsb.side = THREE.FrontSide; mOsb.polygonOffset = true; mOsb.polygonOffsetFactor = 0; mOsb.polygonOffsetUnits = 24;
    const L = [], N = [];
    OSBY.forEach(([Y, YP]) => {
      const S = YP.flat(), s0 = Math.min(...S.map(q => q[0])), s1 = Math.max(...S.map(q => q[0])), t0 = Math.min(...S.map(q => q[1])), t1 = Math.max(...S.map(q => q[1]));
      let sut = 0;
      for (let c = t0; c < t1 - 0.01; c += EN, sut++) {
        let sira = 0;
        for (let a = s0 - (sut % 2 ? BOY / 2 : 0); a < s1 - 0.01; a += BOY) {
          const Q = YP.map(P => band(P, a, a + BOY, c, c + EN)).filter(q => q && q.length > 2 && alan(q) > ALAN);
          if (!Q.length) continue;
          sira++;
          const tam = Q.length === 1 && Math.abs(alan(Q[0]) - EN * BOY) < 1;
          const g = Y.grup(); Q.forEach(q => g.add(levha(q, AH, AH + OSB.kal, mOsb)));
          L.push([g, { kod: null, ad: 'OSB 11 mm', satir: [['Bu parça', `${Y.ad} · ${sut + 1}. sütun ${sira}. levha · ${tam ? `tam levha ${fmtc(EN)} × ${fmtc(BOY)} cm` : `${fmtc(EN)} × ${fmtc(BOY)} cm levhadan kesilir`}`], ['Oturma', 'uzun kenarı aşıklara dik; aşıkların üstüne vidalanır'], ['Liste', M.osb_liste || '—']] }]);
        }
      }
      let k = 0;
      for (let a = s0; a < s1 - 0.01; a += RULO, k++) {
        const Q = YP.map(P => band(P, a, a + RULO, t0 - 1, t1 + 1)).filter(q => q && q.length > 2 && alan(q) > ALAN);
        if (!Q.length) continue;
        const T = Q.flat(), u0 = Math.min(...T.map(q => q[1])), u1 = Math.max(...T.map(q => q[1])), Lk = u1 - u0, sc = (Math.min(...T.map(q => q[0])) + Math.max(...T.map(q => q[0]))) / 2, w = Math.max(...T.map(q => q[0])) - Math.min(...T.map(q => q[0]));
        // serme yerel −z yönünde açılır (`sermeAyarla`): şerit düzlemde 180° çevrilmiş çerçevede kurulur (s → −s, t → Lk / 2 + u0 − t)
        const g = Y.grup(), pp = new THREE.Group(); pp.rotation.y = Math.PI; pp.position.set(0, (AH + OSBK) / 100, u0 / 100); g.add(pp);
        const sr = new THREE.Group(); Q.forEach(q => sr.add(levha(q.map(([x, t]) => [-x, Lk / 2 + u0 - t]).reverse(), -OSB.nem, 0, mat('nem', AD.osb)))); pp.add(sr);
        const rp = new THREE.Group(); rp.visible = false; rp.userData.gecici = true; pp.add(rp);
        const rc = mesh(new THREE.CylinderGeometry(K.rulo_r0_cm / 100, K.rulo_r0_cm / 100, Math.max(1, w - 1) / 100, 20), mat('nem', AD.osb)); rc.rotation.z = Math.PI / 2; rc.position.x = -sc / 100; rp.add(rc);
        N.push([g, { kod: null, ad: 'Nem bariyeri', satir: [['Bu parça', `${Y.ad} · saçaktan ${k + 1}. şerit · ${fmtc(w)} × ${fmtc(Lk)} cm, OSB'nin üstünde`], ['Serme', 'rulo saçağa paralel açılır; ilk şerit saçakta, sonraki şerit öncekinin üstüne biner'], ['Liste', M.nem_liste || '—']] }, { serme2: { sr, rp, rc, L: Lk, R0: K.rulo_r0_cm, R1: K.rulo_r1_cm } }]);
      }
    });
    const n0 = parts.length;
    L.forEach(([g, info], i) => add(AD.osb, g, 100 * i / L.length, info));
    N.forEach(([g, info, anim], i) => add(AD.osb, g, 110 + 150 * i / N.length, info, anim));
    byStep[AD.osb].push(...parts.slice(n0)); timing[AD.osb] = zamanla(byStep[AD.osb], AD.osb);   // adım adım gelsin: parçalar adımın sırasına girer
  }
}
/* Ek parçalar (D.ek; `ek.py`): köşe kırmasının mahal çatısı kart modelinin üçgenleriyle, kubbe orijinal üretim çizimleriyle.
   mesh: {v: [x, y, z] cm plan, f: üçgenler}; cubuk: [x0, y0, z0, x1, y1, z1, en, derinlik, nx, ny, nz] (derinlik n yönünde);
   üretim makasının çubuğunda ayrıca [ağız yönü, sac, sırttan eksene uzaklık, dudak]: dudaklı C kesit. */
function ekMesh(M_, m) {
  const v = M_.v, pos = [];
  for (let i = 0; i < M_.f.length; i++) { const k = M_.f[i] * 3; pos.push(X(v[k]), v[k + 2] / 100, Z(v[k + 1])); }
  const geo = new THREE.BufferGeometry(); geo.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); geo.computeVertexNormals();
  return mesh(geo, m);
}
function ekCubuk(c, m) {
  const [x0, y0, z0, x1, y1, z1, en, der, nx, ny, nz] = c;
  const p = new THREE.Vector3(X(x0), z0 / 100, Z(y0)), q = new THREE.Vector3(X(x1), z1 / 100, Z(y1));
  const d = new THREE.Vector3().subVectors(q, p), L = d.length(); d.normalize();
  const n = new THREE.Vector3(nx, nz, -ny); n.sub(d.clone().multiplyScalar(n.dot(d))).normalize();
  const w = new THREE.Vector3().crossVectors(n, d);
  if (c[11]) {   // üretim makasının çubuğu: dudaklı C. Sırt `der` düzleme dik, iki kanat `en` düzlemde; ağız w boyunca c[11] yönünde; sac c[12];
    // eksen (vida hattı) sırttan c[13]; dudak c[14], kanat ucundan içe (cm). Sırt eksenin ağzın tersindeki yanında.
    const s = c[11], et = c[12], h = (der - et) / 2, b = -s * (c[13] - et / 2), a = s * (en - c[13] - et / 2), l = c[14] - et / 2;
    const orta = [[a, -h], [b, -h], [b, h], [a, h]];
    if (l > 0) { orta.unshift([a, -h + l]); orta.push([a, h - l]); }
    const k = mesh(new THREE.ExtrudeGeometry(thick(orta, et), { depth: L, bevelEnabled: false }), m);
    k.quaternion.setFromRotationMatrix(new THREE.Matrix4().makeBasis(w, n, d)); k.position.copy(p); return k;
  }
  const o = mesh(new THREE.BoxGeometry(L, en / 100, der / 100), m);
  o.quaternion.setFromRotationMatrix(new THREE.Matrix4().makeBasis(d, w, n));
  o.position.copy(p).add(q).multiplyScalar(0.5); return o;
}
(D.ek || []).forEach(e => {
  const g = new THREE.Group(), m = mat(e.mat, e.adim);
  let anim;
  if (e.bina_penceresi) {   // BK-149, D-256 (Lokman, 19.12.2026 06:03:36 UTC: "farklı bir koddan üretme aynı koddan üretilsin"): kubbenin ön
    // penceresi binanın pencere koduyla kurulur; karşıdaki pano bir duvar panosu, pencere bir açıklık gibi verilir (`ek.py › _bina_penceresi`).
    const B = e.bina_penceresi;
    pencereKur(B.pano, { ...B.aciklik, W: { kod: null, ad: e.ad, liste: null, tip: 'acilir', karkas: false }, etiket: PDZ ? PDZ.kubbe : '' }, (pg, _kim, an) => { g.add(pg); anim = an; });
  }
  if (e.kanat) {   // açılır kanat (kubbe penceresi): çerçevenin ve camın kanada ait gövdeleri menteşede içe döner, binanın pencereleri gibi
    // (Lokman, 4.12.2026 21:57:18 UTC: "kubbenin öndeki pencere … diğer pencereler gibi açılıp kapanmıyor"). Bir gövde 36 köşe sırasıdır
    // (`ek.py › _prizma`); açı binanın açılır kanadınınki (› pencereler: don(v, 1, 1.2)).
    const bol = (M_, [k0, k1]) => [{ v: M_.v, f: [...M_.f.slice(0, k0 * 36), ...M_.f.slice(k1 * 36)] }, { v: M_.v, f: M_.f.slice(k0 * 36, k1 * 36) }];
    const [ms, mk] = bol(e.mesh, e.kanat.mesh), [cs, ck] = bol(e.cam, e.kanat.cam);
    const v = new THREE.Group(); v.position.set(X(e.kanat.mentese[0]), 0, Z(e.kanat.mentese[1])); g.add(v);
    const ko = ekMesh(mk, m), kc = ekMesh(ck, mat('glass', e.adim)); kc.castShadow = false;
    [ko, kc].forEach(o => { o.position.sub(v.position); v.add(o); });
    anim = { ackapa: [{ el: v, tip: 'don', max: 1.2 * e.kanat.yon }] };
    e = { ...e, mesh: ms, cam: cs.f.length ? cs : null };
  }
  if (e.mesh) g.add(ekMesh(e.mesh, m));
  if (e.kap) g.add(ekMesh(e.kap, mat('pdis', e.adim)));   // karkaslı panonun kaplaması: iki yüzde 8 mm fibercement, dış duvar panosunun rengi (BK-89)
  if (e.kap && DR) g.children[g.children.length - 1].material = matB('pdis', e.adim);   // Dış Renkler (D-242): kaplama boya malzemesine geçer; üstteki satırı kubbe testi kaynak metninde arar
  if (e.cam) { const c = ekMesh(e.cam, mat('glass', e.adim)); c.castShadow = false; g.add(c); }   // karkaslı kubbenin penceresinin camı (BK-95)
  if (e.zemin) g.add(ekMesh(e.zemin, mat(e.zemin_mat, e.adim)));   // yaprak shingle'ın yaprakların arasında görünen zemini (BK-109)
  (e.cubuk || []).forEach(c => g.add(ekCubuk(c, m)));
  // BK-117 (D-212): kert. Kubbenin örtüsü ve damlalığı baş makas omegasının çıkıntısına geldiği yerde kertilir (Lokman, 6.12.2026 11:18:12 UTC:
  // "tam makasa geldiği yeri kert spirel ile kesiliyormuş gibi düşün"): duvarın dış yüzünden e.kert.d cm'ye kadar ve e.kert.z kotundan yukarısı çizilmez.
  if (e.kert) { if (renderer) renderer.localClippingEnabled = true;
    const n = new THREE.Vector3(e.kert.o[0], 0, -e.kert.o[1]), p0 = new THREE.Vector3(X(e.kert.p[0]), 0, Z(e.kert.p[1]));
    const kd = [new THREE.Plane(n, -n.dot(p0) - e.kert.d / 100), new THREE.Plane(new THREE.Vector3(0, -1, 0), e.kert.z / 100)];
    g.traverse(o => { if (o.isMesh) { o.material = matKopya(o.material); o.material.clippingPlanes = kd; o.material.clipIntersection = true; } }); }
  if (e.osb && OSB && AD.osb) {   // mahalin çatısında OSB ve nem bariyeri, kaplama yüzünün altında
    const o = ekMesh(e.mesh, mat('osb', AD.osb)); o.position.y = -(OSBK + 0.1) / 100;
    add(AD.osb, o, 90, { kod: null, ad: 'OSB 11 mm ve nem bariyeri', satir: [['Bu parça', e.satir[0][1]], ['Liste', M.osb_liste || '—']] });
    g.position.y = 0;
  }
  // BK-118 (D-213; Lokman, 6.12.2026 19:22:09 UTC: "fırça ile siyaha boya … bitüm izolasyon sürüyoruz deriz"): `surme` parça yerine düşmez;
  // fırça saçaktan tepeye sağa sola gider, yüzey o sırada siyaha döner. Fırça `gecici`: parça değildir, sürme bitince kaybolur.
  if (e.surme) { const ms = []; g.traverse(o => { if (o.isMesh) ms.push(o); });
    ms.forEach(o => { if (!e.kert) o.material = matKopya(o.material); o.material.userData.parlamaz = true; });   // sürülen yüzey adımın parlak rengini almaz: siyah görünür
    const V = [], gor = new Set(); ms.forEach(o => { const P = o.geometry.attributes.position; for (let i = 0; i < P.count; i++) { const k = [P.getX(i), P.getY(i), P.getZ(i)].map(v => v.toFixed(4)).join(); if (!gor.has(k)) { gor.add(k); V.push(new THREE.Vector3(P.getX(i), P.getY(i), P.getZ(i))); } } });
    const ymin = Math.min(...V.map(v => v.y)), ymax = Math.max(...V.map(v => v.y)), alt = V.filter(v => v.y < ymin + 0.02), ust = V.filter(v => v.y > ymax - 0.02);
    let E0 = alt[0], E1 = alt[0]; alt.forEach(a => alt.forEach(b => { if (a.distanceTo(b) > E0.distanceTo(E1)) { E0 = a; E1 = b; } }));
    const T = ust.reduce((a, v) => a.add(v), new THREE.Vector3()).multiplyScalar(1 / ust.length);
    const f = new THREE.Group(); f.visible = false; f.userData.gecici = true; f.userData.firca = true; g.add(f);
    const kil = mesh(new THREE.BoxGeometry(0.22, 0.05, 0.06), mat('bitum', e.adim)), sap = mesh(new THREE.CylinderGeometry(0.012, 0.012, 0.9, 10), mat('osb', e.adim));
    kil.position.y = 0.025; sap.position.set(0, 0.36, 0.3); sap.rotation.x = -0.75; f.add(kil, sap);
    anim = { ...(anim || {}), surme: { ms, f, E0, E1, T, N: (SACP && SACP.kubbe_bitum && SACP.kubbe_bitum.firca_sirasi) || 6 } }; }
  // `sirali` ek parça adımın sıralı oynatmasına girer: sırası gelince düşer (BK-95, D-176; Lokman, 28.11.2026 10:44:41 UTC: "kubbenin 4
  // panosunuda aynı panel duvarlarını koyduğun gibi sıra sıra koyacaksın"); 'sonda' ise adımın sıralı oynatılan son parçasından sonra (kubbe penceresi,
  // kubbe çatısı); adımda sıralı oynatılan parça yoksa (ana çatının OSB'si böyledir) baştan, kendi aralarında sırayla.
  // `sirali` yazmayan ek parça eskisi gibi adımın başında görünür.
  const sira = e.sirali === 'sonda' ? byStep[e.adim].reduce((a, p) => Math.max(a, p.order), -1) + 1 : e.sira;
  // BK-116: ön cephedeki kubbe sanal eksende (düzlemde (x, y) → (−y, x)) kurulur; parça düşey eksende geri döner (`ek.py › _kubbe_saga`)
  const gd = e.don ? new THREE.Group() : g;
  if (e.don) { gd.add(g); gd.rotation.y = -Math.PI / 2; gd.position.set(D.dis[1] / 200 - D.dis[0] / 200, 0, D.dis[1] / 200 + D.dis[0] / 200); }
  add(e.adim, gd, sira, { kod: e.kod || null, ad: e.kod && D.cards[e.kod] && !e.ad_kalir ? D.cards[e.kod].ad : e.ad, satir: [...e.satir, ...kartSat(e.kod && D.cards[e.kod] ? e.kod : null)] }, anim);
  if (e.sirali) { byStep[e.adim].push(parts[parts.length - 1]); timing[e.adim] = zamanla(byStep[e.adim], e.adim); }
  if (e.sirali) {   // BK-118: sürülen parçadan sonraki parçalar sürme bitince gelir: gecikme `gec` (sn), sırayı değiştirmez
    let gec = 0; [...byStep[e.adim]].sort((a, b) => a.order - b.order).forEach(p => { p.gec = gec; if (p.anim && p.anim.surme) gec += SURME_SN; }); timing[e.adim].total += gec; }
});
// D-212 evinde makas adımı 63 m² gibi oynar: parçalar sıra numarasına göre 0, 1, 2 … diye yeniden sıralanır, böylece her makas öncekinden
// sonra düşer. Cumba aşık C'si (800) ve veranda paneli iskeleti (900) makasların hemen ardından gelir (71 m²; Lokman 8.12.2026 07:50:49 UTC:
// "9. adımdaki makasların gelişinde 63 m² 508 parça ile kıyasla"). 63 m²'de sıra zaten 0–16 ardışık: değişmez.
if (D212 && AD.makas != null && byStep[AD.makas] && byStep[AD.makas].length) {
  [...byStep[AD.makas]].sort((a, b) => a.order - b.order).forEach((p, i) => { p.order = i; });
  timing[AD.makas] = zamanla(byStep[AD.makas], AD.makas);
}
const DROP = D.adimlar.map(a => a.drop);   // parçanın düştüğü yükseklik (m); alçıpan gibi alttan gelenlerde eksi

function cardRows(steps) {
  const c = new Map();
  parts.filter(p => steps.includes(p.step)).forEach(p => {
    const i = p.obj.userData.info, k = (i.kod || '') + '|' + i.ad;
    c.set(k, { kod: i.kod, ad: i.ad, n: (c.get(k)?.n || 0) + 1 });
  });
  return [...c.values()].sort((a, b) => (a.kod || 'zz').localeCompare(b.kod || 'zz', 'tr', { numeric: true }) || a.ad.localeCompare(b.ad, 'tr')).map(v => [v.kod, v.ad, v.n + ' adet', v.kod ? null : 'model']);
}
/* Adımlar veriden (D.adimlar): başlık, metin, liste satırları ([kart, ad, değer, kaynak]; '-' kartsız bilgi, 'grp' başlık), kamera, düşme.
   Yazılardaki {ad} yerleri modelden sayılır (SAY); oda adımlarının metni odanın kaydından (D.rooms[].metin). */
const SAY = {
  N, alt_dis: fmt(D.alt_m.dis), alt_ic: fmt(D.alt_m.ic),
  omega_ic_n: parts.filter(q => q.step === AD.omega && q.obj.userData.info.ad.includes('(iç duvar üstü)')).length,
  omega_ic_m: fmt(D.omega_duvar.filter(o => o.tur === 'ic').reduce((a, o) => a + o.a1 - o.a0, 0) / 100),
  izo_n: parts.filter(q => q.step === AD.izo).length,
  izo_m2: fmt(parts.filter(q => q.step === AD.izo).reduce((t, q) => t + q.obj.children[0].geometry.parameters.width * q.obj.children[0].geometry.parameters.depth, 0), 0),
  // levha ve kesim parçası; mahya ("Trapez sac mahyası" da aynı önekle başlar) sayılmaz
  kaplama_n: parts.filter(q => q.step === AD.kaplama && q.obj.userData.info.ad.startsWith(D.kaplama.metin.say_onek)
    && q.obj.userData.info.ad !== D.kaplama.metin.mahya_ad && q.obj.userData.info.ad !== D.kaplama.metin.cikan).length,
};
const satir = r => r.map((c, j) => j === 2 && typeof c === 'string' ? yaz(c, SAY) : c);
const STEPS = D.adimlar.map(a => {
  if (a.oda) { const r = ROOM[a.oda]; return { t: `${r.ad} (${fmt(r.m2, 2)} m²)`, p: r.metin, room: r.id, ad: r.ad, name: r.ad }; }
  return { t: yaz(a.t, SAY), p: yaz(a.p, SAY), head: a.head, ad: a.ad, name: a.ad, kamera: a.kamera, rows: a.rows && a.rows.map(satir), extra: a.extra && a.extra.map(satir) };
});
STEPS.forEach((st, i) => {
  if (i === 0 || st.rows) return;
  st.rows = cardRows([i]).concat(st.extra || []);
});
// Genel bakış: gruplu liste (D.genel: {grp} başlık, {pre, adlar} karttan ve addan seçilen satırlar, ya da hazır satır)
{
  const all = cardRows(Array.from({ length: N }, (_, i) => i + 1));
  const pick = (pre, adlar = []) => all.filter(r => (r[0] && pre.some(p => r[0].startsWith(p))) || (!r[0] && adlar.some(a => r[1].startsWith(a))));
  STEPS[0].rows = D.genel.flatMap(e => Array.isArray(e) ? [satir(e)] : e.grp ? [['grp', e.grp]] : pick(e.pre, e.adlar));
}
const NAMES = STEPS.map(s => s.ad);

/* ---------- Kamera ---------- */
function roomCenter(id) {
  let ax = 0, ay = 0, aw = 0;
  ROOM[id].rects.forEach(([x0, y0, x1, y1]) => { const w = (x1 - x0) * (y1 - y0); ax += (x0 + x1) / 2 * w; ay += (y0 + y1) / 2 * w; aw += w; });
  return [ax / aw, ay / aw];
}
function preset(step, aspZorla) {
  let t, az, el, dist;
  const st = STEPS[step];
  if (st.room) { const [cx, cy] = roomCenter(st.room); t = [X(cx), 0.7, Z(cy)]; az = 0.5; el = 1.0; dist = ROOM[st.room].kamera || 8; }
  else {
    const K = st.kamera;   // hedef: plan (cm, yükseklik m) ya da sahne (m); yön açısı, yükseklik açısı, uzaklık
    t = K.plan ? [X(K.t[0]), K.t[1], Z(K.t[2])] : K.t; az = K.az; el = K.el; dist = K.d;
  }
  const asp = aspZorla || vp.clientWidth / Math.max(1, vp.clientHeight);
  dist *= Math.max(1, 1.35 / asp);
  const target = new THREE.Vector3(...t);
  const pos = target.clone().add(new THREE.Vector3(Math.cos(el) * Math.sin(az), Math.sin(el), Math.cos(el) * Math.cos(az)).multiplyScalar(dist));
  return { pos, target };
}
let tween = null;
function flyTo(step, instant = false) {
  if (!controls) return;
  const p = preset(step);
  if (instant || reduced) { camera.position.copy(p.pos); controls.target.copy(p.target); tween = null; return; }
  tween = { t0: now(), from: camera.position.clone(), fromT: controls.target.clone(), to: p.pos, toT: p.target, dur: 1.1 };
}

/* ---------- Akış ---------- */
let cur = 0, stepT0 = 0, stepEnd = 0, animating = false, playing = false, cutaway = false;
const ROOF_STEPS = D.cati_adim;   // doğrama adımında gizlenen çatı, tavan ve izolasyon adımları
// BK-156 (D-266): katman adımı. Lokman, 20.12.2026 06:22:17 UTC: "… bana verdiğin 3B layerli yapalım yani katmanları açıp kapayabilelim …
// ekler misin 16. adıma"; 06:23:50 UTC: "16. adım makasları renklendir aynı bana verdiğin gibi layer koy … aşık layeride ekler misin?".
// Veri `D.katman` (yalnız parapetli kırma çatıda; öteki rehberlerde yok, davranışları aynı): bu adımda parça düşmez, bütün yapı görünür, her
// katman bir kutucukla açılır ya da kapanır. Rengi yazılı katmanın parçaları yalnız bu adımda o renge boyanır; adımdan çıkınca eski malzemesine döner.
const KAT = D.katman || null, katKapali = new Set();
let katBoyali = false;
const katUyar = (k, p) => k.adim.includes(p.step) && (!k.parca || k.parca.includes(p.obj.userData.info.ad));
function katmanBoya(ac) {
  if (ac === katBoyali) return;
  katBoyali = ac;
  KAT.katmanlar.forEach(k => {
    if (!k.renk) return;
    const km = ac ? new THREE.MeshStandardMaterial({ color: new THREE.Color(k.renk), roughness: 0.6, metalness: 0.1, side: THREE.DoubleSide }) : null;
    parts.filter(p => katUyar(k, p)).forEach(p => p.obj.traverse(o => {
      if (!o.isMesh) return;
      if (ac) { o.userData.katEski = o.material; o.material = km; } else if (o.userData.katEski) { o.material = o.userData.katEski; delete o.userData.katEski; }
    }));
  });
}
function katmanUygula() {
  if (!KAT) return;
  const bu = cur === KAT.adim;
  katmanBoya(bu);
  if (bu) KAT.katmanlar.forEach((k, i) => { if (katKapali.has(i)) parts.filter(p => katUyar(k, p)).forEach(p => { p.obj.visible = false; }); });
  if (selHelper && !isShown(selObj)) clearSel();
}
function katmanHtml() {
  return KAT.katmanlar.map((k, i) => {
    const ps = parts.filter(p => katUyar(k, p));
    let renk = k.renk;
    if (!renk && ps.length) ps[0].obj.traverse(o => { if (!renk && o.isMesh && o.material.color) renk = '#' + (o.userData.katEski || o.material).color.getHexString(); });
    return `<li><span><input type="checkbox" data-kat="${i}"${katKapali.has(i) ? '' : ' checked'} aria-label="${k.ad}"></span>` +
      `<span><i style="display:inline-block;width:12px;height:12px;border-radius:3px;margin-right:7px;vertical-align:-1px;background:${renk || '#999'}"></i>${k.ad}</span>` +
      `<span class="v">${ps.length}</span></li>`;
  }).join('');
}
if (KAT) $('stepParts').addEventListener('change', e => {
  const i = e.target.dataset ? e.target.dataset.kat : undefined;
  if (i === undefined || cur !== KAT.adim) return;
  if (e.target.checked) katKapali.delete(+i); else katKapali.add(+i);
  parts.filter(p => katUyar(KAT.katmanlar[+i], p)).forEach(p => { p.obj.visible = e.target.checked; });
  if (selHelper && !isShown(selObj)) clearSel();
});
function applyVisibility() {
  const upto = cur === 0 ? N : cur;
  for (let s = 1; s <= N; s++) groups[s].visible = s <= upto && !(cutaway && ROOF_STEPS.includes(s));
  const b = $('roofTog'); b.setAttribute('aria-pressed', String(cutaway)); b.textContent = cutaway ? 'Çatıyı göster' : 'Çatıyı gizle';
  if (selHelper && !isShown(selObj)) clearSel();
}
function goTo(i, animate = true) {
  cur = Math.max(0, Math.min(N, i));
  cutaway = cur === N && !(KAT && cur === KAT.adim);
  for (const p of parts) { p.obj.visible = true; p.obj.position.y = p.y; if (p.anim && p.anim.ackapa) ackapaAyarla(p.anim.ackapa, 0); if (p.anim && p.anim.serme) sermeAyarla(p.anim.serme, 1); if (p.anim && p.anim.serme2) sermeAyarla(p.anim.serme2, 1); if (p.anim && p.anim.surme) surmeAyarla(p.anim.surme, 1); }
  Object.entries(roomPatch).forEach(([s, g]) => g.visible = +s === cur);
  applyVisibility();
  katmanUygula();
  animating = cur > 0 && animate && !reduced && !(KAT && cur === KAT.adim);
  if (animating) { stepT0 = now(); byStep[cur].forEach(p => { p.obj.visible = false; }); }
  stepEnd = now() + (animating ? timing[cur].total : 0);
  if (controls) controls.autoRotate = false;
  renderUI(); flyTo(cur);
}
function rowsHtml(rows) {
  return rows.map(r => {
    if (r[0] === 'grp') return `<li class="grp">${r[1]}</li>`;
    const [k, ad, v, src] = r;
    return `<li>${k === '-' ? '<span></span>' : `<span class="k${k ? '' : ' none'}">${k || 'kart yok'}</span>`}<span>${ad}${src ? `<em class="src">${src}</em>` : ''}</span><span class="v">${v}</span></li>`;
  }).join('');
}
function renderUI() {
  const st = STEPS[cur];
  const isRoom = !!st.room, roomIdx = isRoom ? ODALAR.findIndex(r => r.id === st.room) + 1 : 0;
  $('eyebrow').textContent = cur === 0 ? `Genel bakış · ${N} adım` : isRoom ? `Adım ${cur} / ${N} · Oda ${roomIdx} / ${ODALAR.length}` : `Adım ${cur} / ${N}`;
  $('stepTitle').textContent = st.t;
  $('stepText').textContent = st.p;
  $('partsHead').textContent = st.head || 'Bu adımda';
  $('stepParts').innerHTML = KAT && cur === KAT.adim ? katmanHtml() : rowsHtml(st.rows);
  $('badgeNo').textContent = cur === 0 ? D.rozet : isRoom ? `Oda ${roomIdx} · adım ${cur}/${N}` : `Adım ${cur} / ${N}`;
  $('badgeTitle').textContent = cur === 0 ? 'Bitmiş bina' : NAMES[cur];
  $('stepList').querySelectorAll('button').forEach(b => {
    const idx = +b.dataset.i, done = cur > 0 && idx > 0 && idx < cur;
    b.classList.toggle('done', done);
    b.querySelector('.n').textContent = idx === 0 ? '—' : done ? '✓' : String(idx).padStart(2, '0');
    if (idx === cur) b.setAttribute('aria-current', 'step'); else b.removeAttribute('aria-current');
  });
  $('progress').querySelectorAll('button').forEach(b => {
    const s = +b.dataset.i;
    b.classList.toggle('on', cur > 0 && s < cur);
    b.classList.toggle('cur', s === cur);
  });
  $('prev').disabled = cur === 0;
  $('next').disabled = cur === N;
  updatePlay();
}
function updatePlay() {
  const b = $('play');
  const icon = playing ? '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M3.5 2h3v12h-3zM9.5 2h3v12h-3z"/></svg>' : '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M4 2l10 6-10 6V2z"/></svg>';
  const label = playing ? 'Duraklat' : (cur === 0 || cur === N) ? 'Baştan oynat' : 'Oynat';
  b.innerHTML = icon + '<span>' + label + '</span>';
  b.setAttribute('aria-label', label);
}
function setupLists() {
  const sec = { 1: 'Zemin', [ODA0]: 'Oda oda dizilim', [ODA1 + 1]: M.bolum_cati, [N]: KAT && KAT.adim === N ? KAT.bolum : 'Bitirme' };
  $('stepList').innerHTML = NAMES.map((n, i) => (sec[i] ? `<li class="sec">${sec[i]}</li>` : '') + `<li><button type="button" data-i="${i}"><span class="n"></span><span>${n}</span></button></li>`).join('');
  $('stepList').addEventListener('click', e => { const b = e.target.closest('button'); if (!b) return; playing = false; goTo(+b.dataset.i); });
  $('progress').innerHTML = NAMES.slice(1).map((n, i) => `<button type="button" class="${i + 1 >= ODA0 && i + 1 <= ODA1 ? 'room' : ''}" data-i="${i + 1}" aria-label="Adım ${i + 1}: ${n}"></button>`).join('');
  $('progress').addEventListener('click', e => { const b = e.target.closest('button'); if (!b) return; playing = false; goTo(+b.dataset.i); });
}
setupLists();
$('prev').addEventListener('click', () => { playing = false; goTo(cur - 1); });
$('next').addEventListener('click', () => { playing = false; goTo(cur + 1); });
$('play').addEventListener('click', () => {
  if (playing) { playing = false; updatePlay(); return; }
  playing = true;
  if (cur === 0 || cur === N) goTo(1); else if (!animating) goTo(cur + 1); else updatePlay();
});
$('roofTog').addEventListener('click', () => { cutaway = !cutaway; applyVisibility(); });
/* Dış Renkler sekmesi (BK-139, D-242): bitmiş binada dış yüzeyleri Polisan dış cephe kartelasındaki renkle gösterir. Parça, adım ve
   yazı değişmez; sekme yalnız `D.dis_renkler` varsa kurulur (kural dosyasının `evler` listesi). */
if (DR) {
  const PN = DR.pencere || null, pMats = PN ? [...matCache.values()].filter(m => m.name === PN.anahtar) : [];
  pMats.forEach(m => { m.userData.pstd = m.userData.canli.clone(); });
  const RK = DR.renkler, METAL = DR.metal_anahtarlar, panel = document.querySelector('.panel'), adim = [...panel.children];
  const st = document.createElement('style');
  st.textContent = `.tabs{display:flex;gap:4px;background:var(--surface);border:1px solid var(--line);border-radius:999px;padding:4px;flex:0 0 auto}
.tabs button{flex:1;font-family:var(--f-display);font-weight:600;font-size:15px;letter-spacing:.03em;border:0;border-radius:999px;padding:7px 10px;background:none;color:var(--ink);cursor:pointer}
.tabs button[aria-selected="true"]{background:var(--accent);color:var(--on-accent)}
.secili{display:flex;align-items:center;gap:12px;margin:8px 0 12px}
.secili i{flex:0 0 54px;height:54px;border-radius:8px;border:1px solid var(--line)}
.secili b{font-family:var(--f-display);font-size:22px;font-weight:600;line-height:1.1;display:block}
.secili span{font-family:var(--f-mono);font-size:12px;color:var(--muted)}
.rkmetal{display:flex;gap:8px;align-items:center;font-size:14px;margin:0 0 10px}
.rkstd{font-family:var(--f-display);font-weight:600;font-size:14px;border:1px solid var(--line);border-radius:999px;background:none;color:var(--ink);padding:5px 12px;cursor:pointer;margin-bottom:10px}
.kartela{display:grid;grid-template-columns:repeat(5,1fr);gap:8px 6px;margin:0;padding:0;list-style:none}
.kartela button{width:100%;border:0;background:none;padding:0;cursor:pointer;color:var(--ink);font:inherit;font-size:10.5px;line-height:1.2;text-align:center}
.kartela i{display:block;height:40px;border-radius:6px;border:1px solid var(--line);margin-bottom:3px}
.kartela button[aria-pressed="true"] i{outline:3px solid var(--accent);outline-offset:1px}
.kartela small{display:block;font-family:var(--f-mono);font-size:9.5px;color:var(--muted)}
.rkalt{margin:10px 0 6px}
.dikkat{font-size:12.5px;line-height:1.45;margin:12px 0 0!important;padding:8px 10px;border-radius:8px;background:color-mix(in srgb,var(--accent) 14%,transparent)}`;
  document.head.appendChild(st);
  const tabs = document.createElement('div'); tabs.className = 'tabs'; tabs.setAttribute('role', 'tablist');
  tabs.innerHTML = '<button type="button" role="tab" id="tabAdim" aria-selected="true">Montaj adımları</button><button type="button" role="tab" id="tabRenk" aria-selected="false">' + DR.sekme + '</button>';
  const pane = document.createElement('section'); pane.className = 'card'; pane.id = 'renkPane'; pane.style.display = 'none';
  pane.innerHTML = `<div class="eyebrow">${DR.baslik} · ${RK.length} renk</div><h2>${DR.sekme}</h2>
<div class="secili"><i id="rkKutu"></i><div><b id="rkAd"></b><span id="rkKod"></span></div></div>
<label class="rkmetal"><input type="checkbox" id="rkMetal" checked> ${DR.metal_kutusu}</label>
<button class="rkstd" id="rkStd" type="button">Standart renge dön</button>
${PN ? `<div class="eyebrow rkalt">${PN.baslik} · ${PN.renkler.length} renk</div><ul class="kartela" id="pkartela">${PN.renkler.map((r, k) => `<li><button type="button" data-k="${k}" aria-pressed="false" title="${r.ad}"><i style="background:${r.hex}"></i>${r.ad}</button></li>`).join('')}</ul><div class="eyebrow rkalt">${PN.duvar_baslik}</div>` : ''}
<ul class="kartela" id="kartela">${RK.map((r, k) => `<li><button type="button" data-k="${k}" aria-pressed="false" title="${r.kod} / ${r.cd} ${r.ad}"><i style="background:${r.hex}"></i>${r.ad}<small>${r.kod}</small></button></li>`).join('')}</ul>
<p class="dikkat"><b>DİKKAT:</b> ${DR.dikkat}</p><p class="note" style="margin-top:8px">${DR.aciklama}${PN ? ' ' + PN.aciklama : ''}</p>`;
  panel.prepend(tabs); tabs.after(pane);
  let secili = -1, pSecili = -1;                              // pSecili < 0: pencere evin kendi renginde
  const pUygula = () => {                                    // pencere rengi (D-245): yalnız pencere doğraması malzemesi
    pMats.forEach(m => { const c = pSecili < 0 ? m.userData.pstd : new THREE.Color(PN.renkler[pSecili].hex);
      m.userData.canli = c.clone(); m.userData.soluk = c.clone().lerp(new THREE.Color(0xffffff), D.soluk || 0); m.color.copy(c); });
    const std = pMats.length ? '#' + pMats[0].userData.pstd.getHexString() : '';
    [...$('pkartela').querySelectorAll('button')].forEach((b, k) => b.setAttribute('aria-pressed', String(pSecili < 0 ? PN.renkler[k].hex.toLowerCase() === std : k === pSecili)));
  };
  const uygula = () => {
    const cs = secili < 0 ? null : new THREE.Color(RK[secili].hex);
    boyaMats.forEach(m => { const c = cs && (!METAL.includes(m.userData.boya) || $('rkMetal').checked) ? cs : m.userData.std;
      m.userData.canli = c.clone(); m.userData.soluk = c.clone().lerp(new THREE.Color(0xffffff), D.soluk || 0); m.color.copy(c); });
    $('rkKutu').style.background = secili < 0 ? '#' + new THREE.Color(BASE.pdis.color).getHexString() : RK[secili].hex;
    $('rkAd').textContent = secili < 0 ? DR.standart : RK[secili].ad;
    $('rkKod').textContent = secili < 0 ? 'renk seçilmedi' : RK[secili].kod + ' / ' + RK[secili].cd;
    [...$('kartela').querySelectorAll('button')].forEach((b, k) => b.setAttribute('aria-pressed', String(k === secili)));
  };
  $('kartela').addEventListener('click', e => { const b = e.target.closest('button'); if (!b) return; secili = +b.dataset.k; uygula(); });
  $('rkMetal').addEventListener('change', uygula);
  $('rkStd').addEventListener('click', () => { secili = -1; uygula(); if (PN) { pSecili = -1; pUygula(); } });
  if (PN) { $('pkartela').addEventListener('click', e => { const b = e.target.closest('button'); if (!b) return; pSecili = +b.dataset.k; pUygula(); }); pUygula(); }
  const sekme = renk => { pane.style.display = renk ? '' : 'none'; adim.forEach(el => { el.style.display = renk ? 'none' : ''; });
    $('tabRenk').setAttribute('aria-selected', String(renk)); $('tabAdim').setAttribute('aria-selected', String(!renk));
    if (renk) { playing = false; goTo(0, false); } };
  $('tabRenk').addEventListener('click', () => sekme(true)); $('tabAdim').addEventListener('click', () => sekme(false));
  uygula();
  window.__disRenk = { RK, boyaMats, sec: k => { secili = k; uygula(); }, sekme };
}
/* Pencere düzeni sekmesi (BK-149, D-256; `kurallar/rehber/pencere_duzeni.json`): bitmiş binada bir pencereye dokunulur, kamera o cepheye
   yaklaşır, seçilen düzen yalnız seçili pencereye işlenir. Parça, adım ve yazı değişmez; sekme yalnız `D.pencere_duzeni` varsa kurulur
   (kural dosyasının `evler` listesi) ve Dış Renkler sekmesinin düğme satırına eklenir. */
if (PDZ && PD.length && DR && renderer) {
  const IKON = { tek_kanat: `<svg viewBox="0 0 64 48" width="64" height="48" fill="none" stroke="currentColor" stroke-width="1.6"><rect x="2" y="2" width="60" height="44"/><line x1="32" y1="2" x2="32" y2="46"/><path d="M4 4 30 24 4 44" stroke="#d33" stroke-dasharray="3 2"/><path d="M42 30l6-9M46 32l6-9"/></svg>`, iki_kanat_ortadan: `<svg viewBox="0 0 64 48" width="64" height="48" fill="none" stroke="currentColor" stroke-width="1.6"><rect x="2" y="2" width="60" height="44"/><line x1="32" y1="2" x2="32" y2="46"/><path d="M4 4 30 24 4 44M60 4 34 24 60 44" stroke="#d33" stroke-dasharray="3 2"/></svg>`, surgulu: `<svg viewBox="0 0 64 48" width="64" height="48" fill="none" stroke="currentColor" stroke-width="1.6"><rect x="2" y="2" width="60" height="44"/><line x1="32" y1="2" x2="32" y2="46"/><path d="M12 30l6-9M16 32l6-9"/><path d="M56 24H38m5-4-5 4 5 4" stroke="#d33"/></svg>` };
  const tabs = document.querySelector('.tabs'), KM = PDZ.kamera;
  const CEPHE = w => PDZ.cepheler[w.o + (w.out > 0 ? '+' : '-')];
  const st = document.createElement('style');
  st.textContent = `.pdsec{display:grid;gap:8px;margin:10px 0;padding:0;list-style:none}
.pdsec button{display:flex;gap:12px;align-items:center;width:100%;text-align:left;border:1px solid var(--line);border-radius:10px;background:none;color:var(--ink);padding:8px 10px;cursor:pointer;font:inherit}
.pdsec button[aria-pressed="true"]{outline:3px solid var(--accent);outline-offset:1px}
.pdsec b{display:block;font-family:var(--f-display);font-size:16px;font-weight:600}.pdsec span{font-size:12px;color:var(--muted)}
.pdkim{margin:10px 0;padding:10px 12px;border-radius:10px;border:1px dashed var(--line)}
.pdkim b{display:block;font-family:var(--f-display);font-size:18px;font-weight:600}.pdkim span{font-size:12.5px;color:var(--muted)}
#penPane .rkstd[aria-pressed="true"]{background:var(--accent);color:var(--on-accent)}
.tabs button{font-size:13.5px;padding:7px 6px}`;
  document.head.appendChild(st);
  const tb = document.createElement('button'); tb.type = 'button'; tb.setAttribute('role', 'tab'); tb.id = 'tabPen'; tb.setAttribute('aria-selected', 'false'); tb.textContent = PDZ.sekme;
  tabs.appendChild(tb);
  const pane = document.createElement('section'); pane.className = 'card'; pane.id = 'penPane'; pane.style.display = 'none';
  pane.innerHTML = `<div class="eyebrow">${PD.length} pencere</div><h2>${PDZ.sekme}</h2>
<p class="note">${PDZ.aciklama}</p>
<button class="rkstd" id="pdOn" type="button" aria-pressed="false">${PDZ.on}</button> <button class="rkstd" id="pdHep" type="button" aria-pressed="false">${PDZ.hepsi}</button> <button class="rkstd" id="pdTam" type="button">${PDZ.tamami}</button>
<div class="pdkim"><b id="pdAd"></b><span id="pdAlt"></span></div>
<ul class="pdsec" id="pdsec">${PDZ.duzenler.map((r, k) => `<li><button type="button" data-k="${k + 1}" aria-pressed="false">${IKON[r.anahtar] || ''}<div><b>${k + 1} · ${r.ad}</b><span>${r.aciklama}</span></div></button></li>`).join('')}</ul>
<button class="rkstd" id="pdStd" type="button">${PDZ.kendi}</button> <button class="rkstd" id="pdAc" type="button">${PDZ.ac_kapat}</button>
<p class="dikkat"><b>DİKKAT:</b> ${PDZ.dikkat}</p>`;
  $('renkPane').after(pane);
  let S = [], acik = false, t0 = 0, kip = '';
  const yardimci = [];
  const isaret = () => { yardimci.splice(0).forEach(h => { scene.remove(h); h.geometry.dispose(); });
    if (acik) S.forEach(i => { const h = new THREE.BoxHelper(PD[i].g, 0xf0a020); scene.add(h); yardimci.push(h); }); };
  const yaz = () => {
    const ws = S.map(i => PD[i]);
    $('pdAd').textContent = !ws.length ? PDZ.secilmedi : ws.length === 1 ? `${ws[0].oda} · ${ws[0].olcu}` : `${kip === 'on' ? PDZ.on : PDZ.hepsi} · ${ws.length} pencere`;
    $('pdAlt').textContent = !ws.length ? PDZ.dokun : ws.length === 1 ? `${CEPHE(ws[0])} cephe` : ws.map(w => `${w.oda} ${w.olcu}`).join(' · ');
    const ort = ws.length && ws.every(w => w.sec === ws[0].sec) ? ws[0].sec : -1;
    [...$('pdsec').querySelectorAll('button')].forEach(b => b.setAttribute('aria-pressed', String(+b.dataset.k === ort)));
    $('pdOn').setAttribute('aria-pressed', String(kip === 'on')); $('pdHep').setAttribute('aria-pressed', String(kip === 'hep'));
    isaret(); };
  const oynat = () => { const L = S.map(i => PD[i].hk).flat(), b = performance.now(); t0 = b;
    const adim = () => { if (t0 !== b) return; const t = (performance.now() - b) / (PDZ.oynatma_sn * 1000), a = t >= 1 ? 0 : Math.sin(Math.PI * t); ackapaAyarla(L, a); if (t < 1) requestAnimationFrame(adim); }; adim(); };
  const kapat = () => { t0 = 0; PD.forEach(w => ackapaAyarla(w.hk, 0)); };
  // seçilen düzenin alt grubu takılır; parçanın açılıp kapanan kanatları (`hk`) da o düzeninkiler olur: adım oynatması seçili düzeni oynatır
  const uygula = k => { if (!S.length) { yaz(); return; } kapat();
    S.forEach(i => { const w = PD[i]; w.V.forEach(v => w.g.remove(v)); w.g.add(w.V[k]); w.sec = k; w.hk.splice(0, w.hk.length, ...w.L[k]); });
    yaz(); oynat(); };
  const sec = (L, k = '') => { kapat(); S = L; kip = k; yaz(); };
  $('pdsec').addEventListener('click', e => { const b = e.target.closest('button'); if (b) uygula(+b.dataset.k); });
  $('pdStd').addEventListener('click', () => uygula(0)); $('pdAc').addEventListener('click', oynat);
  $('pdOn').addEventListener('click', () => sec(PD.map((w, i) => i).filter(i => CEPHE(PD[i]) === PDZ.on_cephe), 'on'));
  $('pdHep').addEventListener('click', () => sec(PD.map((w, i) => i), 'hep'));
  $('pdTam').addEventListener('click', () => goTo(0, false));
  const yaklas = i => {   // kamera pencerenin cephesine yaklaşır: cephe ekrana oturur, pencere ortada (ölçüler kural dosyasından: `kamera`)
    const c = new THREE.Box3().setFromObject(PD[i].g).getCenter(new THREE.Vector3()), all = new THREE.Box3(); PD.forEach(w => all.expandByObject(w.g));
    const o = all.getCenter(new THREE.Vector3()), d = new THREE.Vector3(c.x - o.x, 0, c.z - o.z);
    if (PD[i].o === 'v') d.set(Math.sign(d.x) || 1, 0, 0); else d.set(0, 0, Math.sign(d.z) || 1);
    const yan = new THREE.Vector3(-d.z, 0, d.x), to = c.clone().addScaledVector(d, KM.uzaklik_m).addScaledVector(yan, KM.yan_m); to.y = c.y + KM.yukari_m;
    tween = { t0: now(), from: camera.position.clone(), fromT: controls.target.clone(), to, toT: c.clone(), dur: KM.sure_sn }; };
  const rc = new THREE.Raycaster(), pt = new THREE.Vector2(); let dn = null;
  renderer.domElement.addEventListener('pointerdown', e => { dn = [e.clientX, e.clientY]; });
  renderer.domElement.addEventListener('pointerup', e => {
    if (!acik || !dn || Math.hypot(e.clientX - dn[0], e.clientY - dn[1]) > 6) return;
    const r = renderer.domElement.getBoundingClientRect(); pt.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
    rc.setFromCamera(pt, camera);
    const h = rc.intersectObjects(PD.map(w => w.g), true)[0];
    if (!h) return;
    const i = PD.findIndex(w => { for (let o = h.object; o; o = o.parent) if (o === w.g) return true; return false; });
    if (i >= 0) { sec([i]); yaklas(i); }
  });
  const ac = () => { window.__disRenk.sekme(true); $('renkPane').style.display = 'none'; $('tabRenk').setAttribute('aria-selected', 'false'); pane.style.display = ''; tb.setAttribute('aria-selected', 'true'); acik = true; clearSel(); yaz(); };
  const kapa = () => { pane.style.display = 'none'; tb.setAttribute('aria-selected', 'false'); acik = false; kapat(); isaret(); };
  tb.addEventListener('click', ac); $('tabRenk').addEventListener('click', kapa); $('tabAdim').addEventListener('click', kapa);
  window.__penDuzen = { uygula, sec, ac, PD, CEPHE, yaklas, acik: () => acik };
}/*__HAVA_TESTI__*/
/* Render görselleri (Blender Cycles; montaj hâli, ham malzeme) */
const GORSELLER = __GORSELLER__;
{
  const gal = $('gal'), img = $('galImg'), cap = $('galCap'), th = $('galThumbs'); let gi = 0;
  const goster = i => { gi = (i + GORSELLER.length) % GORSELLER.length; img.src = GORSELLER[gi][0]; img.alt = GORSELLER[gi][1]; cap.textContent = GORSELLER[gi][1];
    [...th.children].forEach((b, k) => b.setAttribute('aria-current', String(k === gi))); };
  GORSELLER.forEach(([src, ad], i) => { const b = document.createElement('button'); b.type = 'button'; b.setAttribute('aria-label', ad);
    const t = document.createElement('img'); t.src = src; t.alt = ''; t.loading = 'lazy'; b.appendChild(t); b.addEventListener('click', () => goster(i)); th.appendChild(b); });
  const ac = () => { gal.hidden = false; goster(gi); $('galX').focus(); }, kapa = () => { gal.hidden = true; $('galTog').focus(); };
  $('galTog').addEventListener('click', ac); $('galX').addEventListener('click', kapa);
  if (!GORSELLER.length) $('galTog').hidden = true;
  document.addEventListener('keydown', e => { if (gal.hidden) return; e.stopPropagation(); if (e.key === 'Escape') kapa(); else if (e.key === 'ArrowRight') goster(gi + 1); else if (e.key === 'ArrowLeft') goster(gi - 1); });
}
window.addEventListener('keydown', e => {
  if (e.key === 'ArrowRight') { playing = false; goTo(cur + 1); }
  if (e.key === 'ArrowLeft') { playing = false; goTo(cur - 1); }
  if (e.key === 'Escape') clearSel();
});
if (controls) controls.addEventListener('start', () => { tween = null; controls.autoRotate = false; });

/* ---------- Kimlik kartı: parçaya dokun ---------- */
const ray = new THREE.Raycaster(), ptr = new THREE.Vector2();
let down = null, selObj = null, selHelper = null;
function isShown(o) { for (let p = o; p; p = p.parent) if (!p.visible) return false; return true; }
function clearSel() { if (selHelper) { scene.remove(selHelper); selHelper.geometry.dispose(); } selHelper = null; selObj = null; $('info').hidden = true; }
function showInfo(obj) {
  clearSel();
  selObj = obj; selHelper = new THREE.BoxHelper(obj, 0xf0a020); scene.add(selHelper);
  const inf = obj.userData.info;
  $('infoK').textContent = inf.kod ? `Kimlik kartı ${inf.kod}` : 'Kimlik kartı henüz yok';
  $('infoK').className = 'ik' + (inf.kod ? '' : ' none');
  $('infoT').textContent = inf.ad;
  $('infoD').innerHTML = inf.satir.filter(r => r && r[1]).map(([a, b]) => `<dt>${a}</dt><dd>${b}</dd>`).join('');
  $('info').hidden = false;
}
$('infoX').addEventListener('click', clearSel);
if (renderer) {
  const el = renderer.domElement;
  el.addEventListener('pointerdown', e => { down = { x: e.clientX, y: e.clientY, t: now() }; });
  el.addEventListener('pointerup', e => {
    if (!down || Math.hypot(e.clientX - down.x, e.clientY - down.y) > 6 || now() - down.t > 0.5) { down = null; return; }
    down = null;
    if (window.__penDuzen && window.__penDuzen.acik()) return;   // Pencere düzeni sekmesi açıkken dokunuş pencere seçer; kimlik kartı açılmaz (BK-149)
    const r = el.getBoundingClientRect();
    ptr.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
    ray.setFromCamera(ptr, camera);
    const hits = ray.intersectObjects(groups.slice(1).filter(g => g.visible), true);
    for (const h of hits) {
      if (!isShown(h.object)) continue;
      let o = h.object; while (o && !o.userData.info) o = o.parent;
      if (o) { showInfo(o); return; }
    }
    clearSel();
  });
}

/* ---------- Döngü ---------- */
const easeOut = k => 1 - Math.pow(1 - k, 3);
const easeInOut = k => k < 0.5 ? 4 * k * k * k : 1 - Math.pow(-2 * k + 2, 3) / 2;
function resize() {
  if (!renderer) return;
  const w = vp.clientWidth, h = Math.max(1, vp.clientHeight);
  renderer.setSize(w, h, false); camera.aspect = w / h; camera.updateProjectionMatrix();
}
new ResizeObserver(resize).observe(vp);
function tick() {
  const t = now();
  if (animating) {
    const { stagger, dur } = timing[cur];
    let all = true;
    for (const p of byStep[cur]) {
      const k = (t - stepT0 - p.order * stagger - (p.gec || 0)) / dur;
      if (k <= 0) { p.obj.visible = false; all = false; continue; }
      p.obj.visible = true;
      if (k < 1) all = false;
      const e = easeOut(Math.min(1, k));
      if (p.anim && p.anim.ackapa) { const q = Math.min(1, k); ackapaAyarla(p.anim.ackapa, q < 0.25 ? 0 : Math.sin(Math.PI * (q - 0.25) / 0.75)); p.obj.position.y = p.y + (1 - easeOut(Math.min(1, q / 0.25))) * DROP[cur]; }
      else if (p.anim && p.anim.serme) sermeAyarla(p.anim.serme, easeInOut(Math.min(1, k)));
      else if (p.anim && p.anim.serme2) sermeAyarla(p.anim.serme2, easeInOut(Math.min(1, k)));
      else if (p.anim && p.anim.surme) { const ks = Math.min(1, k * dur / SURME_SN); if (ks < 1) all = false; surmeAyarla(p.anim.surme, ks); }
      else p.obj.position.y = p.y + (1 - e) * DROP[cur];
    }
    if (all) animating = false;
  }
  const glow = animating ? 1 : Math.max(0, 1 - (t - stepEnd) / 0.9);
  for (let s = 1; s <= N; s++) { const v = s === cur ? (D.soluk ? 0 : 0.08) + 0.34 * glow : 0; const sol = D.soluk && cur > 0 && s < cur && !D212;   /* BK-118 (D-213) (Lokman 6.12.2026 18:29:43 UTC: "geçmiş adımdaki malzemeler yeniden renksizleşmesin"; kart 17:56): geçmiş adımın parçaları solmaz, son rengiyle kalır */ for (const m of stepMats[s]) { m.emissiveIntensity = m.userData.parlamaz ? 0 : v; if (D.soluk) m.color.copy(sol ? m.userData.soluk : m.userData.canli); } }
  if (playing && !animating && t > stepEnd + 1.3) {
    if (cur < N) goTo(cur + 1); else { playing = false; if (controls) controls.autoRotate = true; updatePlay(); }
  }
  if (tween) {
    const k = Math.min(1, (t - tween.t0) / tween.dur), e = easeInOut(k);
    camera.position.lerpVectors(tween.from, tween.to, e); controls.target.lerpVectors(tween.fromT, tween.toT, e);
    if (k >= 1) tween = null;
  }
  if (selHelper) selHelper.update();
  if (controls) { controls.update(); yakinDuzlem(); }
  if (renderer) renderer.render(scene, camera);
  requestAnimationFrame(tick);
}
resize();
goTo(0, false);
flyTo(0, true);
tick();
window.__montaj = { goTo, parts, STEPS, camera, THREE, controls, preset, N, serme: e => parts.forEach(p => p.anim && p.anim.serme && sermeAyarla(p.anim.serme, e)), ackapa: a => parts.forEach(p => p.anim && p.anim.ackapa && ackapaAyarla(p.anim.ackapa, a)), kamera: (p, t) => { tween = null; camera.position.set(...p); if (controls) { controls.target.set(...t); controls.update(); } } };
