"""İE-50 (D-286, D-288) · onaylı altı adımlı görüşme akışı, kalıcı akış (gerçek Postgres, sahte WhatsApp, kayıtlı okuma; LLM yok).

Lokman, 2 Ocak 2027 08:14:04 UTC kartı "Evet, taslaktaki gibi". Hedef metinler `testler/adim/hedef.json` (taslağın metinleri, birebir).
Denenen: dört yolun adım geçişleri (form, çizim, hazır ev, değiştirmek), cümle çeşitleri değil (D-286).

Koşum: PORTMAN_TEST_PG="host=127.0.0.1 port=55432 user=postgres" python -m pytest testler/kalici/test_adimli_akis.py -q
"""
from __future__ import annotations

from test_standart_adimi import ACIK, bas, bayi, bayi as _b, dugmeler, formu_gonder, patron, rev, yaz  # noqa: F401
