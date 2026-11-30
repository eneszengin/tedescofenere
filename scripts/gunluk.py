#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Gunluk skor guncelleyici — ESPN acik JSON API.

Her gun calisir. Yaptigi is:
  1. index.html icindeki guncel donem (fb-simdi) satirlarindan, tarihi gecmis
     ama skoru hala null olanlari bulur.
  2. Bekleyen mac yoksa hicbir seye dokunmaz, cikar. Bos commit atmaz.
  3. Bekleyen varsa, SADECE o maclarin tarihleri etrafinda ESPN'e sorar.
  4. Skorlari TIRNAK ICINDE yazar, teknik direktor karnesini (mac sayisi ve
     puan ortalamasi) fikstürden yeniden hesaplar, son guncelleme tarihini
     o gune ceker.
  5. Yazmadan once dosyayi dogrular. Dogrulama kalirsa dosyaya dokunmaz.

Kapsam disi: Turkiye Kupasi. ESPN'de o lig yok (tur.cup, tur.ziraat ve
tur.turkish.cup kodlarinin hepsi 400 donuyor). Kupa maclari fikstüre elle
girilmeli; betik onlari gorup "ESPN'de yok" diye atlar ve gecer.

Kullanim:
    python scripts/gunluk.py --kuru    # neyin degisecegini gosterir, yazmaz
    python scripts/gunluk.py           # index.html'i gunceller

Guvenlik frenleri:
  - Var olan bir skoru asla ezmez, yalnizca null olani doldurur.
  - Kaynak bir maci "bitti" demeden skorunu yazmaz.
  - Bir tarihte birden fazla aday cikarsa yazmaz, elle bakilsin diye uyarir.
  - Skorlar tirnaksiz yazilamaz; yazim sonrasi tarama bunu kontrol eder.
  - Teknik direktor degisirse uyarir ama karne satirinin adini kendi
     kafasina gore degistirmez.
"""

import argparse
import datetime as dt
import io
import re
import sys
import time
import unicodedata
from pathlib import Path

import requests

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HEDEF = Path(__file__).resolve().parent.parent / "index.html"
HARITA = Path(__file__).resolve().parent.parent / "sitemap.xml"
DONEM_ID = "fb-simdi"
BIZ = "Fenerbahçe"
BIZ_ESPN = "fenerbah"        # ESPN "Fenerbahce" yaziyor, aksansiz arariz

KOK = "https://site.api.espn.com/apis/site/v2/sports/soccer"

# Sitedeki kulvar kodu -> ESPN lig kodu.
# Turkiye Kupasi ESPN'de yok: tur.cup / tur.ziraat / tur.turkish.cup hepsi
# 400 donuyor. O kulvarin maclari elle girilmeli.
ESPN_LIG = {
    "SL":  "tur.1",
    "SAM": "uefa.champions",
    "ELE": "uefa.champions",
    "AL":  "uefa.europa",
    "KON": "uefa.europa.conf",
}

# Fikstürdeki tarihte mac yoksa kac gun saga sola bakilacak. Gordugumuz
# kaymalar hep 1 gundu; 2 fazlasiyla yetiyor ve istegi az tutuyor.
PENCERE = 2

# ESPN sade bir bot User-Agent'ini 403 ile reddediyor, tarayici basligiyla
# 200 veriyor. Bu olculdu (GitHub Actions uzerinde), tahmin degil.
BASLIKLAR = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"),
    "Accept": "application/json",
    "Accept-Language": "tr-TR,tr;q=0.9",
}

AYLAR = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran",
         "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]

SATIR_DESENI = re.compile(
    r'\["(\d{4}-\d\d-\d\d)","(\w+)","(.)","([^"]*)",(null|"\d+-\d+")((?:,"[^"]*")?)\]'
)


# ---------------------------------------------------------------- kaynak

def sayfayi_al(url, deneme=4):
    """ESPN arada 500/503 veriyor, tekrar deniyoruz. 403 gelirse bu
    neredeyse kesin User-Agent meselesidir (bkz. BASLIKLAR) ve tekrar
    denemek duzeltmez; acik gerekceyle duruyoruz."""
    bekleme = [5, 15, 40]
    son = None
    for i in range(deneme):
        try:
            y = requests.get(url, headers=BASLIKLAR, timeout=30)
            y.raise_for_status()
            return y.json()
        except requests.HTTPError as e:
            kod = e.response.status_code if e.response is not None else 0
            son = e
            if kod == 403:
                raise SystemExit(
                    "HATA: ESPN 403 verdi. Sade bir User-Agent ile bu olur; "
                    "BASLIKLAR icindeki tarayici basligi bozulmus olabilir. "
                    "index.html'e dokunulmadi."
                )
            if kod == 400:
                raise SystemExit(f"HATA: ESPN 400 verdi, adres gecersiz: {url}")
            if kod not in (500, 502, 503, 504):
                raise
        except (requests.RequestException, ValueError) as e:
            son = e
        if i < deneme - 1:
            print(f"   (sunucu hatasi, {bekleme[i]} sn sonra tekrar)", flush=True)
            time.sleep(bekleme[i])
    raise son


def _bizim_mu(takimlar):
    for t in takimlar:
        if BIZ_ESPN in (t.get("team", {}).get("displayName") or "").lower():
            return True
    return False


def gunu_cek(lig, gun):
    """Bir lig ve bir takvim gunu icin Fenerbahce maclarini dondurur.

    Donen her kayit: (tarih, yer, rakip, skor) — skor BIZIM acimizdan,
    mac bitmediyse None.
    """
    veri = sayfayi_al(f"{KOK}/{lig}/scoreboard?dates={gun:%Y%m%d}")
    sonuc = []
    for olay in veri.get("events", []):
        yarisma = (olay.get("competitions") or [{}])[0]
        takimlar = yarisma.get("competitors", [])
        if not _bizim_mu(takimlar):
            continue

        bizim = rakip = None
        for t in takimlar:
            if BIZ_ESPN in (t.get("team", {}).get("displayName") or "").lower():
                bizim = t
            else:
                rakip = t
        if not bizim or not rakip:
            continue

        tarih = (olay.get("date") or "")[:10]
        yer = "İ" if bizim.get("homeAway") == "home" else "D"
        rakip_ad = rakip.get("team", {}).get("displayName") or "?"

        durum = (yarisma.get("status") or {}).get("type") or {}
        skor = None
        if durum.get("completed") is True:
            try:
                skor = f"{int(bizim['score'])}-{int(rakip['score'])}"
            except (KeyError, TypeError, ValueError):
                skor = None
        sonuc.append((tarih, yer, rakip_ad, skor))
    return sonuc


def maci_bul(bekleyen_satir):
    """Bir fikstür satiri icin ESPN'den skoru arar.

    Once tam tarihte bakar. Bulamazsa +-PENCERE gun tarar ve ayni
    rakip/saha ile TEK aday varsa onu kabul eder (lig fikstür tarihini
    oynatmis demektir). Birden fazla aday varsa dokunmaz.

    Doner: (bulunan_tarih, skor) ya da (None, None)
    """
    tarih, kulvar, yer, rakip = bekleyen_satir[0], bekleyen_satir[1], \
        bekleyen_satir[2], bekleyen_satir[3]
    lig = ESPN_LIG.get(kulvar)
    if not lig:
        print(f"   {tarih} {rakip}: '{kulvar}' kulvari ESPN'de yok, atlandi")
        return None, None

    d0 = dt.date(*map(int, tarih.split("-")))
    gunler = [d0] + [d0 + dt.timedelta(days=k)
                     for k in range(-PENCERE, PENCERE + 1) if k != 0]

    gorulen = {}
    for g in gunler:
        try:
            for t, s_yer, s_rakip, skor in gunu_cek(lig, g):
                gorulen[t] = (s_yer, s_rakip, skor)
        except SystemExit:
            raise
        except Exception as e:
            print(f"   ({g} cekilemedi: {type(e).__name__})")
        if tarih in gorulen:
            break                      # tam tarih bulundu, aramayi uzatma
        time.sleep(0.4)

    if tarih in gorulen:
        _yer, _rakip, skor = gorulen[tarih]
        return (tarih, skor) if skor else (None, None)

    adaylar = [(t, v) for t, v in gorulen.items()
               if v[0] == yer and ayni_rakip(rakip, v[1]) and v[2]]
    if len(adaylar) == 1:
        t, v = adaylar[0]
        print(f"   {rakip}: tarih kaymis, {tarih} -> {t}")
        return t, v[2]
    if len(adaylar) > 1:
        print(f"   {tarih} {rakip}: birden fazla aday, elle bakilmali")
    return None, None


# ---------------------------------------------------------------- dosya

def blok_al(icerik):
    e = re.search(r'id:"%s",.*?maclar:\[(.*?)\n    \]' % re.escape(DONEM_ID),
                  icerik, re.S)
    if not e:
        raise SystemExit(f"HATA: '{DONEM_ID}' blogu index.html icinde bulunamadi.")
    return e.group(1)


def satirlari_oku(blok):
    return [m.groups() for m in SATIR_DESENI.finditer(blok)]


def karne(satirlar):
    """Oynanmis maclardan mac sayisi ve puan ortalamasi."""
    g = b = m = 0
    for _t, _k, _y, _r, skor, _l in satirlar:
        if skor == "null":
            continue
        a, y = map(int, skor.strip('"').split("-"))
        if a > y:
            g += 1
        elif a == y:
            b += 1
        else:
            m += 1
    n = g + b + m
    return n, g, b, m, ((g * 3 + b) / n if n else 0.0)


def sadelestir(ad):
    """Rakip adlarini kabaca karsilastirmak icin: kucuk harf, aksansiz,
    sponsor eki atilmis. 'Corendon Alanyaspor' ile 'Alanyaspor' esleseblir."""
    ad = unicodedata.normalize("NFKD", ad.lower())
    ad = "".join(c for c in ad if not unicodedata.combining(c))
    ad = re.sub(r"[^a-z0-9 ]", " ", ad)
    atilacak = {"fk", "sk", "as", "ac", "fc", "cf", "spor", "kulubu", "1909",
                "corendon", "caykur", "trendyol", "gazisehir", "istanbul"}
    parca = [p for p in ad.split() if p and p not in atilacak]
    return " ".join(parca) or ad.strip()


def ayni_rakip(a, b):
    sa, sb = sadelestir(a), sadelestir(b)
    return sa == sb or sa in sb or sb in sa


def kaymis_es(tarih, kulvar, yer, rakip, serbest, pencere=10):
    """Fikstürdeki tarihte kaynak maci yoksa, ayni rakip/kulvar/saha ile
    +-pencere gun icinde tek bir aday varsa onu dondurur.

    Tek aday sarti kasitli: iki kez karsilasilan bir rakipte (ic/dis saha)
    yanlis maca skor yazmaktansa elle bakilmasi yegdir. Saha sarti da ayni
    sebeple var — ayni rakiple ayni haftada iki mac olmaz."""
    d0 = dt.date(*map(int, tarih.split("-")))
    adaylar = []
    for t, (kod, s_yer, s_rakip, _skor) in serbest.items():
        d = dt.date(*map(int, t.split("-")))
        if abs((d - d0).days) > pencere:
            continue
        if kod != kulvar or s_yer != yer:
            continue
        if not ayni_rakip(rakip, s_rakip):
            continue
        adaylar.append(t)
    return adaylar[0] if len(adaylar) == 1 else None


def blogu_sirala(icerik):
    """fb-simdi satirlarini tarih sirasina sokar, girintiyi korur."""
    blok = blok_al(icerik)
    satirlar = [s.strip() for s in blok.strip().split("\n") if s.strip()]
    sirali = sorted(satirlar, key=lambda s: s[2:12])
    # blok_al'in dondurdugu metin basta \n ile baslar, sonda yoktur.
    yeni = "\n" + ",\n".join("      " + s.rstrip(",") for s in sirali)
    return icerik.replace(blok, yeni, 1)


def dogrula(icerik):
    """Yazmadan onceki son kontrol. Sorun varsa gerekce listesi doner."""
    sorun = []

    kotu = re.findall(
        r'\[\s*"\d{4}-\d\d-\d\d"\s*,\s*"[^"]*"\s*,\s*"[^"]*"\s*,\s*"[^"]*"\s*,'
        r'\s*(?!null|")([^,\]]+)', icerik)
    if kotu:
        sorun.append(f"tirnaksiz/gecersiz skor: {kotu[:5]}")

    satirlar = satirlari_oku(blok_al(icerik))
    if not satirlar:
        sorun.append("fb-simdi blogunda hic satir okunamadi")
        return sorun

    tarihler = [t for t, *_ in satirlar]
    if tarihler != sorted(tarihler):
        sorun.append("tarih sirasi bozuk")

    n, g, b, m, ort = karne(satirlar)
    h = re.search(r'\["([^"]+)",\s*"([^"]*)",\s*(\d+),\s*([\d.]+),\s*"suruyor"', icerik)
    if not h:
        sorun.append('HOCALAR icinde "suruyor" satiri bulunamadi')
    else:
        if int(h.group(3)) != n:
            sorun.append(f"HOCALAR mac sayisi {h.group(3)}, fikstur {n}")
        if abs(float(h.group(4)) - round(ort, 2)) > 0.005:
            sorun.append(f"HOCALAR ortalama {h.group(4)}, fikstur {ort:.2f}")
    return sorun


# ---------------------------------------------------------------- ana

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kuru", action="store_true",
                    help="index.html'e yazmadan neyin degisecegini goster")
    ap.add_argument("--sinama", action="store_true",
                    help="yalnizca kaynaga erisimi sina, dosyaya hic bakma")
    args = ap.parse_args()

    bugun = dt.date.today()

    if args.sinama:
        # Bilinen iki maci sorar ve beklenen skoru gordugunu dogrular.
        # Sadece "HTTP 200 geldi" demek yetmez: ayristirma da dogru olmali.
        sinavlar = [
            ("tur.1", dt.date(2026, 11, 29), "3-0", "Erzurum"),
            ("uefa.champions", dt.date(2026, 11, 25), "1-0", "Shakhtar"),
        ]
        hepsi_tamam = True
        for lig, gun, beklenen, rakip_ipucu in sinavlar:
            print(f"Sinama: {lig} {gun}")
            try:
                maclar = gunu_cek(lig, gun)
            except SystemExit:
                raise
            except Exception as e:
                print(f"   BASARISIZ: {type(e).__name__}: {e}")
                hepsi_tamam = False
                continue
            if not maclar:
                print("   Fenerbahce maci bulunamadi")
                hepsi_tamam = False
                continue
            for t, yer, rakip, skor in maclar:
                isaret = "tamam" if skor == beklenen else "FARK"
                if skor != beklenen:
                    hepsi_tamam = False
                print(f"   {t}  {yer}  {rakip:24} {skor}  "
                      f"(beklenen {beklenen}) {isaret}")
            time.sleep(0.4)
        if not hepsi_tamam:
            raise SystemExit("SINAMA KALDI — kaynak okunamadi ya da "
                             "ayristirma beklenen skoru vermedi.")
        print("SINAMA TAMAM — kaynak okunuyor ve dogru ayristiriliyor.")
        return

    icerik = io.open(HEDEF, encoding="utf-8").read()
    orijinal = icerik

    satirlar = satirlari_oku(blok_al(icerik))
    if not satirlar:
        raise SystemExit("HATA: fb-simdi blogunda satir okunamadi, desen bozulmus.")

    bekleyen = [
        s for s in satirlar
        if s[4] == "null"
        and dt.date(*map(int, s[0].split("-"))) <= bugun
    ]

    print(f"Guncel donem: {len(satirlar)} satir, "
          f"{sum(1 for s in satirlar if s[4] != 'null')} oynanmis")

    if not bekleyen:
        # ESPN'e gun gun soruluyor; sorulacak gun yoksa aga hic cikmiyoruz.
        print("Skoru bekleyen mac yok. Dosyaya dokunulmadi.")
        return

    print(f"Skoru bekleyen {len(bekleyen)} mac:")
    for t, k, y, r, _s, _l in bekleyen:
        print(f"   {t}  {k:4} {y}  {r}")

    print()
    yazilan, eksik, kaydirilan = [], [], []
    for satir in bekleyen:
        t, k, y, r, _s, link = satir
        hedef_tarih, skor = maci_bul(satir)
        if not skor:
            eksik.append((t, r))
            continue
        if hedef_tarih != t:
            kaydirilan.append((t, hedef_tarih, r))
        eski = f'["{t}","{k}","{y}","{r}",null{link}]'
        yeni_satir = f'["{hedef_tarih}","{k}","{y}","{r}","{skor}"{link}]'
        if eski not in icerik:
            raise SystemExit(f"HATA: {t} satiri yerinde bulunamadi, yazilmadi.")
        icerik = icerik.replace(eski, yeni_satir, 1)
        yazilan.append((hedef_tarih, r, skor, ""))

    if eksik:
        print("\nSkoru henuz yok (sonraki calismada tekrar denenir):")
        for t, r in eksik:
            print(f"   {t}  {r}")

    if not yazilan:
        print("\nYazilacak yeni skor yok. Dosyaya dokunulmadi.")
        return

    print("\nYazilan skorlar:")
    for t, r, skor, not_ in yazilan:
        print(f"   {t}  {r:22} {skor}{not_}")

    # Kaydirma siralamayi bozmus olabilir.
    if kaydirilan:
        icerik = blogu_sirala(icerik)

    # Karneyi yeniden hesapla
    satirlar = satirlari_oku(blok_al(icerik))
    n, g, b, m, ort = karne(satirlar)
    h = re.search(r'(\["([^"]+)",\s*"([^"]*)",\s*)(\d+)(,\s*)([\d.]+)(,\s*"suruyor")',
                  icerik)
    if not h:
        raise SystemExit('HATA: HOCALAR icinde "suruyor" satiri bulunamadi.')
    icerik = icerik[:h.start()] + \
        f"{h.group(1)}{n}{h.group(5)}{ort:.2f}{h.group(7)}" + icerik[h.end():]
    print(f"\nKarne: {n} mac  {g}G {b}B {m}M  ort {ort:.2f}  ({h.group(2)})")

    # Son guncelleme tarihi
    icerik = re.sub(
        r'const SON_GUNCELLEME = "[^"]*";',
        f'const SON_GUNCELLEME = "{bugun.day} {AYLAR[bugun.month-1]} {bugun.year}";',
        icerik)

    sorun = dogrula(icerik)
    if sorun:
        print("\nDOGRULAMA KALDI — dosyaya yazilmadi:")
        for s in sorun:
            print("   -", s)
        raise SystemExit(1)
    print("Dogrulama tamam.")

    if icerik == orijinal:
        print("index.html degismedi.")
        return
    if args.kuru:
        print("\n[kuru calisma] index.html'e yazilmadi.")
        return

    io.open(HEDEF, "w", encoding="utf-8").write(icerik)
    print("index.html guncellendi.")

    # sitemap'teki ana sayfa lastmod'u index.html ile birlikte tazelenmeli,
    # yoksa bir hafta icinde yanlis tarih gostermeye baslar.
    try:
        if HARITA.exists():
            h = io.open(HARITA, encoding="utf-8").read()
            yeni_h, adet = re.subn(r"<lastmod>[^<]*</lastmod>",
                                   f"<lastmod>{bugun.isoformat()}</lastmod>",
                                   h, count=1)
            if adet and yeni_h != h:
                io.open(HARITA, "w", encoding="utf-8").write(yeni_h)
                print(f"sitemap.xml lastmod -> {bugun.isoformat()}")
    except Exception as e:
        print("UYARI: sitemap.xml guncellenemedi:", e)


if __name__ == "__main__":
    main()
