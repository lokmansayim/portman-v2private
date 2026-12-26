#!/usr/bin/env bash
# PORTMAN · İE-51 (D-279) · kayan resim kartlarını aç / kapat (root). Canlı değişikliktir: Lokman'ın onayıyla, İE-51'li sürüm kurulduktan
# sonra (guncelle.sh nginx'in /kart/ yolunu ve yayın dizinini nginx_uygula.sh ile zaten açar; bu betik kartların bayiye gitmesini açar).
#   ssh -n portman-vps 'timeout 120 bash /opt/portman/guncel/vps/kart_ac.sh' > ie51_kart_ac.txt 2>&1
#   ssh -n portman-vps 'timeout 60 bash /opt/portman/guncel/vps/kart_ac.sh kapat' > ie51_kart_kapat.txt 2>&1
# Açarken sırayla denetler; biri düşerse DUR ve ayar değişmez:
#   1. yayın dizini data/yayin/kart (portman, 755) ve data'dan geçiş (o+x); 2. nginx'te 443 bloğu ve /kart/ konumu;
#   3. depodaki PA06 katalog planının kart resmi ajanın koduyla üretilir ve yayımlanır (portman kullanıcısıyla; izinler ajanınkiyle aynı);
#   4. sunucunun kendisinden https://<alan>/kart/<ad>.png = 200, türü image/png, gelen baytlar yayımlananla aynı; adsız yol, bilinmeyen ad
#      ve başka uzantı 404, POST 405; 5. ayar kayan_kart = {"acik": true, "taban_url": "https://<alan>/kart"} (servisler her turda okur).
# LLM çağrısı yok, WhatsApp mesajı yok. Bundan sonra plan ve çatı seçimi kartlarla gider. Kapatırken `acik` false olur, adres kalır;
# yayımlanmış resimler durur (silmek ayrı onay ister).
# Sınama: PM_KOK, PM_ETC, PM_NGINX_DIR, PM_PYTHON, PM_OLARAK, PM_CURL (ör. "curl --cacert sınama.pem"), PM_TEST=1 (HTTP denetimi atlanır).
set -euo pipefail
KOK="${PM_KOK:-/opt/portman}"; ETC="${PM_ETC:-/etc/portman}"; NGINX_DIR="${PM_NGINX_DIR:-/etc/nginx}"; TEST="${PM_TEST:-}"
DATA="$KOK/data"; YAYIN="$DATA/yayin/kart"
GUNCEL="$KOK/guncel"; [ -f "$GUNCEL/kanal/kartlar.py" ] || GUNCEL="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")/.." 2>/dev/null && pwd)"
dur() { echo "DUR: $*" >&2; echo "ayar değişmedi: kayan_kart = $(ayar_oku)"; exit 1; }
PY="${PM_PYTHON:-$GUNCEL/venv/bin/python}"; [ -x "$PY" ] || PY="$(command -v python3)"
ayar_oku() { "$PY" -c 'import json,sys; print(json.dumps(json.load(open(sys.argv[1])).get("kayan_kart")))' "$DATA/settings.json" 2>/dev/null < /dev/null || echo "?"; }
ayar_yaz() {   # $1: true|false · $2: taban ya da boş (boşsa ayardaki adres kalır). Öteki alt anahtarlar (oran) korunur
  local yeni; yeni="$("$PY" -c 'import json,sys
a = json.load(open(sys.argv[1])).get("kayan_kart"); a = a if isinstance(a, dict) else {}
a["acik"] = sys.argv[2] == "true"
if sys.argv[3]: a["taban_url"] = sys.argv[3]
print(json.dumps(a))' "$DATA/settings.json" "$1" "$2" < /dev/null)" || return 1
  "$PY" "$GUNCEL/kanal/ayarlar.py" --veri "$DATA" yaz kayan_kart "$yeni" > /dev/null < /dev/null
}
[ -f "$GUNCEL/kanal/kartlar.py" ] || dur "kanal/kartlar.py yok: kurulu sürüm İE-51'den eski ($GUNCEL)"
[ -f "$DATA/settings.json" ] || dur "$DATA/settings.json yok"
ALAN="$(cat "$ETC/alan" 2>/dev/null || true)"
[[ "$ALAN" =~ ^[a-z0-9]([a-z0-9.-]*[a-z0-9])?$ ]] || dur "alan adı okunamadı ($ETC/alan)"
TABAN="https://$ALAN/kart"
echo "== Portman kayan resim kartları · $(date '+%Y-%m-%d %H:%M:%S %Z') · sürüm $(cat "$GUNCEL/SURUM" 2>/dev/null || echo '?') · alan $ALAN"

if [ "${1:-ac}" = "kapat" ]; then
  ayar_yaz false "" || dur "ayar yazılamadı"
  echo "   kapatıldı: kayan_kart = $(ayar_oku). Plan ve çatı seçimi eski görselle gider; gönderilmiş kartların düğmeleri çalışır."
  exit 0
fi
[ "${1:-ac}" = "ac" ] || { echo "kullanım: kart_ac.sh [ac|kapat]" >&2; exit 2; }

echo "-- [1/5] yayın dizini"
[ -d "$YAYIN" ] || dur "$YAYIN yok (sürüm kurulumunda nginx_uygula.sh açar: bash $GUNCEL/vps/nginx_uygula.sh $GUNCEL)"
[ "$(stat -c %a "$YAYIN")" = "755" ] || dur "$YAYIN izni $(stat -c %a "$YAYIN"), 755 olmalı (nginx_uygula.sh düzeltir)"
[ $(( 0$(stat -c %a "$DATA") & 1 )) = 1 ] || dur "$DATA'dan geçilemiyor (izin $(stat -c %a "$DATA"); nginx_uygula.sh o+x verir)"
echo "   $YAYIN 755 · data $(stat -c %a "$DATA") · sahibi $(stat -c %U "$YAYIN")"

echo "-- [2/5] nginx"
CONF="$NGINX_DIR/sites-available/portman.conf"
grep -q 'listen 443' "$CONF" 2>/dev/null || dur "$CONF'ta 443 bloğu yok (sertifika?)"
grep -qF 'location ~ "^/kart/' "$CONF" || dur "$CONF'ta /kart/ konumu yok (nginx_uygula.sh uygulanmamış)"
echo "   $CONF: 443 ve /kart/ konumu var"

echo "-- [3/5] örnek kart resmi (depodaki PA06; ajanın kodu)"
if [ -n "${PM_OLARAK+x}" ]; then read -r -a OLARAK <<< "$PM_OLARAK"; elif [ "$(id -u)" = "0" ] && id portman >/dev/null 2>&1; then OLARAK=(sudo -u portman); else OLARAK=(); fi
cd /tmp
ORNEK="$("${OLARAK[@]}" env HOME=/tmp MPLCONFIGDIR=/tmp "$PY" "$GUNCEL/kanal/kartlar.py" ornek --veri "$DATA" --taban "$TABAN" < /dev/null | tail -1)" || dur "örnek kart resmi üretilemedi"
alan_al() { "$PY" -c 'import json,sys; print(json.loads(sys.argv[1]).get(sys.argv[2]) or "")' "$ORNEK" "$1" < /dev/null; }
URL="$(alan_al url)"; AD="$(alan_al ad)"
[ -n "$URL" ] && [ -n "$AD" ] || dur "örnek yayımlanamadı"
RESIM="$YAYIN/$AD"
[ "$(stat -c %a "$RESIM")" = "644" ] || dur "örnek resmin izni $(stat -c %a "$RESIM"), 644 olmalı"
echo "   yayımlandı: $(du -k "$RESIM" | cut -f1) KB · resim 644"

echo "-- [4/5] sunucunun kendisinden HTTPS"
if [ -n "$TEST" ]; then
  echo "   PM_TEST: HTTP denetimi atlandı"
else
  read -r -a CURL <<< "${PM_CURL:-curl}"
  GEC="$(mktemp -d /tmp/portman_kart_dogrula_XXXXXX)"
  kod() { local k; k="$("${CURL[@]}" -sS --noproxy "*" --max-time 20 --resolve "$ALAN:443:127.0.0.1" -o "${2:-/dev/null}" -D "${3:-/dev/null}" -w '%{http_code}' "${@:4}" "https://$ALAN$1" < /dev/null)" || true; echo "${k:-000}"; }
  K="$(kod "/kart/$AD" "$GEC/resim" "$GEC/baslik")"
  [ "$K" = "200" ] || dur "örnek adres $K döndü, 200 bekleniyordu"
  cmp -s "$GEC/resim" "$RESIM" || dur "gelen resim yayımlanan dosyayla aynı değil"
  grep -qi '^content-type: image/png' "$GEC/baslik" || dur "içerik türü image/png değil"
  K2="$(kod "/kart/")"; K3="$(kod "/kart/AAAAAAAAAAAAAAAAAAAAAA.png")"; K4="$(kod "/kart/${AD%.png}.json")"; K5="$(kod "/kart/$AD" "" "" -X POST)"
  [ "$K2" = "404" ] && [ "$K3" = "404" ] && [ "$K4" = "404" ] && [ "$K5" = "405" ] \
    || dur "beklenmeyen yanıt: adsız $K2, bilinmeyen ad $K3, başka uzantı $K4 (404 bekleniyordu), POST $K5 (405 bekleniyordu)"
  echo "   örnek 200, image/png, baytlar aynı · adsız $K2 · bilinmeyen ad $K3 · başka uzantı $K4 · POST $K5"
fi

echo "-- [5/5] ayar"
ayar_yaz true "$TABAN" || dur "ayar yazılamadı"
echo "   kayan_kart = $(ayar_oku) (servisler her turda okur; yeniden başlatma gerekmez)"
echo "== bitti. Örnek resmi telefonda açın: $URL"
echo "   Bundan sonra plan ve çatı seçimi kayan kartlarla gider. Kapatmak: bash $GUNCEL/vps/kart_ac.sh kapat"
