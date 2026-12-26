"""İE-51 · kart resminin sunucu tarafı: nginx yolu (vps/nginx/portman.conf), yayın dizini (vps/nginx_uygula.sh) ve canlı açılış betiği
(vps/kart_ac.sh, PM_TEST). LLM, WhatsApp, Postgres ve canlı yok. nginx sınaması yerel nginx varsa koşar (yoksa atlanır): resim 200, adsız /
bilinmeyen / başka uzantı 404, POST 405, ad erişim ve hata günlüğüne girmez.

Koşum: python -m pytest testler/test_kart_yayini.py -q
"""
from __future__ import annotations

import http.client
import json
import os
import re
import shutil
import socket
import ssl
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[1]
for _y in (KOK, KOK / "kanal"):
    if str(_y) not in sys.path:
        sys.path.insert(0, str(_y))

import ayarlar as AY          # noqa: E402
import kartlar as KR          # noqa: E402

ALAN = "portman.ornek.invalid"


def _kos(betik: str, env: dict, *arg) -> subprocess.CompletedProcess:
    return subprocess.run(["bash", str(KOK / "vps" / betik), *arg], env={**os.environ, **env}, capture_output=True, text=True, timeout=180)


def _uygula(d: Path, data: Path) -> subprocess.CompletedProcess:
    etc = d / "etc"; etc.mkdir(exist_ok=True); (etc / "alan").write_text(ALAN + "\n")
    return _kos("nginx_uygula.sh", {"PM_ETC": str(etc), "PM_NGINX_DIR": str(d / "nginx"), "PM_LE_DIR": str(d / "le"), "PM_DATA": str(data), "PM_TEST": "1",
                                    "PM_KULLANICI": subprocess.run(["id", "-un"], capture_output=True, text=True).stdout.strip()}, str(KOK))


def test_nginx_uygula_kart_dizinini_acar(tmp_path):
    data = tmp_path / "data"; data.mkdir()
    r = _uygula(tmp_path, data)
    assert r.returncode == 0 and f"yayın: {data}/yayin/kart hazır (755; kart resmi, İE-51)" in r.stdout, r.stdout + r.stderr
    assert (data / "yayin" / "kart").stat().st_mode & 0o777 == 0o755


def _ortam(tmp_path, yayin=True, ayar=None) -> dict:
    kok = tmp_path / "kok"; data = kok / "data"; data.mkdir(parents=True); data.chmod(0o751)
    if yayin:
        (data / "yayin" / "kart").mkdir(parents=True); (data / "yayin").chmod(0o755); (data / "yayin" / "kart").chmod(0o755)
    (data / "settings.json").write_text(json.dumps({**AY.VARSAYILAN, **(ayar or {})}), encoding="utf-8")
    etc = tmp_path / "etc"; etc.mkdir(); (etc / "alan").write_text(ALAN + "\n")
    ngx = tmp_path / "nginx" / "sites-available"; ngx.mkdir(parents=True)
    (ngx / "portman.conf").write_text((KOK / "vps" / "nginx" / "portman.conf").read_text(encoding="utf-8").replace("__ALAN__", ALAN), encoding="utf-8")
    return {"PM_KOK": str(kok), "PM_ETC": str(etc), "PM_NGINX_DIR": str(tmp_path / "nginx"), "PM_PYTHON": sys.executable, "PM_OLARAK": "", "PM_TEST": "1"}


def test_kart_ac_ornek_yayimlar_ayari_acar_kapat_geri_alir(tmp_path):
    env = _ortam(tmp_path, ayar={"kayan_kart": {"acik": False, "taban_url": None, "oran": 1.5}})
    ayar = lambda: AY.oku(Path(env["PM_KOK"]) / "data")["kayan_kart"]
    r = _kos("kart_ac.sh", env)
    assert r.returncode == 0, r.stdout + r.stderr
    ad = re.search(rf"telefonda açın: https://{re.escape(ALAN)}/kart/(\S+)", r.stdout).group(1)
    resim = Path(env["PM_KOK"]) / "data" / "yayin" / "kart" / ad
    assert KR.ANAHTAR.fullmatch(resim.stem) and resim.read_bytes().startswith(b"\x89PNG") and resim.stat().st_mode & 0o777 == 0o644
    assert ayar() == {"acik": True, "taban_url": f"https://{ALAN}/kart", "oran": 1.5}                    # elle verilmiş oran korunur
    r = _kos("kart_ac.sh", env, "kapat")
    assert r.returncode == 0 and "kapatıldı" in r.stdout and ayar()["acik"] is False and resim.is_file(), r.stdout + r.stderr


@pytest.mark.parametrize("bozuk, neden", [("dizin", "yayin/kart yok"), ("nginx", "/kart/ konumu yok")])
def test_kart_ac_eksikte_durur_ayar_degismez(tmp_path, bozuk, neden):
    env = _ortam(tmp_path, yayin=bozuk != "dizin")
    if bozuk == "nginx":
        c = tmp_path / "nginx" / "sites-available" / "portman.conf"; c.write_text(c.read_text(encoding="utf-8").replace("/kart/", "/yok/"), encoding="utf-8")
    r = _kos("kart_ac.sh", env)
    assert r.returncode == 1 and neden in r.stderr and "ayar değişmedi" in r.stdout, r.stdout + r.stderr
    assert AY.oku(Path(env["PM_KOK"]) / "data")["kayan_kart"] == {"acik": False, "taban_url": None}


# ───────────────────────── nginx (yerel nginx varsa) ─────────────────────────
def _bos_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="module")
def sunucu():
    if not shutil.which("nginx") or not shutil.which("openssl"):
        pytest.skip("yerel nginx ya da openssl yok")
    d = Path(tempfile.mkdtemp(prefix="pm_kart_ngx_", dir="/var/tmp" if Path("/var/tmp").is_dir() else None)); d.chmod(0o755)
    data = d / "data"; data.mkdir(); data.chmod(0o750); (data / "settings.json").write_text("{}")
    le = d / "le" / "live" / ALAN; le.mkdir(parents=True)
    subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "2", "-subj", f"/CN={ALAN}", "-addext", f"subjectAltName=DNS:{ALAN}",
                    "-keyout", str(le / "privkey.pem"), "-out", str(le / "fullchain.pem")], check=True, capture_output=True)
    r = _uygula(d, data)
    assert r.returncode == 0, r.stderr
    p80, p443 = _bos_port(), _bos_port()
    site = "\n".join(x for x in (d / "nginx" / "sites-available" / "portman.conf").read_text(encoding="utf-8").splitlines() if "listen [::]" not in x)
    site = (site.replace("/opt/portman/data", str(data)).replace("/etc/letsencrypt", str(d / "le")).replace("/var/log/nginx/portman.access.log", str(d / "access.log"))
            .replace("/var/www/portman-acme", str(d)).replace("listen 80;", f"listen 127.0.0.1:{p80};").replace("listen 443 ssl http2;", f"listen 127.0.0.1:{p443} ssl;"))
    (d / "site.conf").write_text(site, encoding="utf-8"); (d / "tmp").mkdir()
    (d / "nginx.conf").write_text(f"worker_processes 1; pid {d}/nginx.pid; error_log {d}/error.log;\nevents {{}}\n"
                                  f"http {{ types {{ text/html html; image/png png; }} default_type application/octet-stream; client_body_temp_path {d}/tmp;"
                                  f" proxy_temp_path {d}/tmp; fastcgi_temp_path {d}/tmp; uwsgi_temp_path {d}/tmp; scgi_temp_path {d}/tmp; include {d}/site.conf; }}\n",
                                  encoding="utf-8")
    png = b"\x89PNG\r\n\x1a\n" + b"kart" * 50
    ad = KR.yayinla(png, {"taban_url": f"https://{ALAN}/kart"}, data / "yayin" / "kart").rsplit("/", 1)[1]
    r = subprocess.run(["nginx", "-e", str(d / "error.log"), "-c", str(d / "nginx.conf")], capture_output=True, text=True)
    if r.returncode != 0:
        pytest.skip(f"nginx başlatılamadı: {r.stderr.strip()[-200:]}")
    time.sleep(0.5)
    ctx = ssl.create_default_context(cafile=str(le / "fullchain.pem")); ctx.check_hostname = False
    yield {"port": p443, "ctx": ctx, "ad": ad, "png": png, "log": d / "access.log", "hata_log": d / "error.log", "yayin": data / "yayin" / "kart"}
    subprocess.run(["nginx", "-e", str(d / "error.log"), "-c", str(d / "nginx.conf"), "-s", "stop"], capture_output=True)


def _iste(s: dict, yol: str, yontem: str = "GET") -> tuple[int, dict, bytes]:
    c = http.client.HTTPSConnection("127.0.0.1", s["port"], context=s["ctx"], timeout=10)
    c.request(yontem, yol, headers={"Host": ALAN})
    r = c.getresponse(); govde = r.read(); c.close()
    return r.status, {k.lower(): v for k, v in r.getheaders()}, govde


def test_nginx_yalniz_kart_resmini_sunar(sunucu):
    s, ad = sunucu, sunucu["ad"]
    kod, b, govde = _iste(s, f"/kart/{ad}")
    assert kod == 200 and govde == s["png"] and b["content-type"] == "image/png"
    for h in ("content-security-policy", "strict-transport-security", "x-content-type-options", "x-frame-options", "referrer-policy", "x-robots-tag"):
        assert h in b, h
    (s["yayin"] / f".{Path(ad).stem}.1.yeni").write_bytes(b"yarim")
    for yol in ("/kart/", "/kart", f"/kart/{'A' * 22}.png", f"/kart/{Path(ad).stem}", f"/kart/{Path(ad).stem}.json", f"/kart/.{Path(ad).stem}.1.yeni", f"/kart/x{ad}",
                "/kart/../settings.json", "/kart/%2e%2e/settings.json", f"/yayin/kart/{ad}", f"/3d/{ad}"):
        assert _iste(s, yol)[0] == 404, yol
    assert _iste(s, f"/kart/{ad}", "POST")[0] == 405 and _iste(s, f"/kart/{ad}", "HEAD")[0] == 200
    time.sleep(0.2)
    kayit = "\n".join(x for x in s["log"].read_text(encoding="utf-8").splitlines() if " /yayin/kart/" not in x)
    assert Path(ad).stem not in kayit and "/kart/-" in kayit
    assert Path(ad).stem not in (s["hata_log"].read_text(encoding="utf-8") if s["hata_log"].exists() else "")
