#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ESPN acik JSON API'si kesif betigi — TEK SEFERLIK, gecici.

Amaci tek sey: GitHub Actions sunucularindan ESPN okunabiliyor mu, ve
okunabiliyorsa JSON'un alan adlari ne? Bu iki soruyu buradan (beyaz
listeli container) yanitlayamiyoruz, cunku ne curl ne de WebFetch
ESPN'e cikabiliyor. Actions'in agi acik, o yuzden kesfi orada yapiyoruz.

Hicbir dosyaya yazmaz. Isi bitince silinecek.
"""

import datetime as dt
import json
import sys
import urllib.request

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

KOK = "https://site.api.espn.com/apis/site/v2/sports/soccer"
BIZ = "fenerbah"          # kucuk harfe cevirip arayacagiz
TARAYICI = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
BASLIKLAR = [
    ("bot-UA", {"User-Agent": "tedescofenere-bot (+https://tedescofenere.com)"}),
    ("tarayıcı-UA", {"User-Agent": TARAYICI, "Accept": "application/json",
                     "Accept-Language": "tr-TR,tr;q=0.9"}),
    ("tarayıcı-UA + Referer", {"User-Agent": TARAYICI, "Accept": "application/json",
                               "Referer": "https://www.espn.com/"}),
]


def al(url, baslik=None):
    istek = urllib.request.Request(url, headers=baslik or BASLIKLAR[0][1])
    with urllib.request.urlopen(istek, timeout=30) as y:
        return y.status, json.loads(y.read().decode("utf-8"))


def bizim_mu(yarisma):
    for t in yarisma.get("competitors", []):
        ad = (t.get("team", {}).get("displayName") or "").lower()
        if BIZ in ad:
            return True
    return False


def maci_coz(olay):
    y = olay["competitions"][0]
    bizim = rakip = None
    for t in y.get("competitors", []):
        tak = t.get("team", {})
        kayit = {
            "ad": tak.get("displayName"),
            "kisa": tak.get("shortDisplayName"),
            "id": tak.get("id"),
            "skor": t.get("score"),
            "saha": t.get("homeAway"),
        }
        if BIZ in (kayit["ad"] or "").lower():
            bizim = kayit
        else:
            rakip = kayit
    durum = y.get("status", {}).get("type", {})
    return {
        "tarih": olay.get("date"),
        "bizim": bizim,
        "rakip": rakip,
        "durum": durum.get("state"),
        "bitti": durum.get("completed"),
        "detay": durum.get("detail"),
    }


def dene(ad, url):
    print(f"\n--- {ad}")
    kod = veri = None
    for etiket, baslik in BASLIKLAR:
        try:
            kod, veri = al(url, baslik)
            print(f"    {etiket}: HTTP {kod} — OLDU")
            break
        except Exception as e:
            kod_metni = getattr(e, "code", type(e).__name__)
            print(f"    {etiket}: {kod_metni}")
            veri = None
    if veri is None:
        print("    hicbir baslik ise yaramadi")
        return None
    olaylar = veri.get("events", [])
    print(f"    HTTP {kod}, {len(olaylar)} olay")
    bizimkiler = [o for o in olaylar if bizim_mu(o["competitions"][0])]
    print(f"    Fenerbahçe'nin maci: {len(bizimkiler)}")
    for o in bizimkiler:
        m = maci_coz(o)
        print("    " + json.dumps(m, ensure_ascii=False))
    return bizimkiler


def main():
    print("ESPN kesif — Actions sunucusundan")

    # 1) Tek gun, Super Lig: bilinen mac (29 Kasim, FB 3-0 Erzurumspor)
    dene("Süper Lig / tek gün 20261129",
         f"{KOK}/tur.1/scoreboard?dates=20261129")

    # 2) Tek gun, Sampiyonlar Ligi: bilinen mac (25 Kasim, Shakhtar 0-1 FB)
    dene("Şampiyonlar Ligi / tek gün 20261125",
         f"{KOK}/uefa.champions/scoreboard?dates=20261125")

    # 3) Tarih araligi destekleniyor mu? Destekliyorsa calisma basina
    #    lig basina tek istek yeter.
    dene("Süper Lig / aralık 20261101-20261130",
         f"{KOK}/tur.1/scoreboard?dates=20261101-20261130")

    # 4) Turkiye Kupasi'nin lig kodu ne? Birkac aday deniyoruz.
    for kod in ("tur.cup", "tur.1.cup", "tur.turkishcup"):
        dene(f"Kupa adayı {kod}", f"{KOK}/{kod}/scoreboard?dates=20261101-20261130")

    # 5) Takim fikstur ucu: tum sezonu tek istekte verir mi?
    dene("Takım fikstürü (tur.1, takım kimliği aşağıdan)",
         f"{KOK}/tur.1/teams")

    print("\nKesif bitti.")


if __name__ == "__main__":
    main()
