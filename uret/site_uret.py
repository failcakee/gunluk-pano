#!/usr/bin/env python3
"""Şifreli pano sitesini üretir.

Kullanım: PANO_SIFRE=... python3 site_uret.py <pano_veri çıktı klasörü> <site klasörü>

- <site>/index.html: kabuk.html + pano.html (panonun kendi sayfası). Veri içermez.
- <site>/veri.enc.json: pano verisi, AES-256-GCM ile şifreli; anahtar şifreden PBKDF2-SHA256 ile türetilir.
- <site>/veri.ozet: şifresiz verinin SHA-256'sı (veri değişmediyse yeniden yayın gerekmez).
Şifre ortam değişkeninden okunur, hiçbir dosyaya yazılmaz.
"""
import base64, datetime, hashlib, json, os, sys

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.primitives import hashes

BURASI = os.path.dirname(os.path.abspath(__file__))
VERILER = ["gun", "kosular", "atlar", "tolga", "altili", "dun", "dun_atlar", "dun_tolga", "dun_altili",
           "surum_karne", "v3_altili_karne", "rapor", "karne_gunluk", "ikili", "dun_ikili", "ikili_karne"] + [k + "_" + v for v in ("v1", "v3", "v4") for k in ("kosular", "atlar", "altili", "dun", "dun_atlar", "dun_altili")]
TUR = 600_000


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    giris, cikis = sys.argv[1], sys.argv[2]
    sifre = os.environ.get("PANO_SIFRE", "")
    if len(sifre) < 10:
        sys.exit("PANO_SIFRE yok ya da 10 karakterden kısa; site üretilmedi.")

    veri = {}
    for ad in VERILER:
        p = os.path.join(giris, ad + ".json")
        veri[ad] = json.load(open(p, encoding="utf-8"))["rows"] if os.path.exists(p) else []
    acik = json.dumps(veri, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode("utf-8")
    ozet = hashlib.sha256(acik).hexdigest()

    tuz = os.urandom(16)
    anahtar = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=tuz, iterations=TUR).derive(sifre.encode("utf-8"))
    iv = os.urandom(12)
    sifreli = AESGCM(anahtar).encrypt(iv, acik, None)
    b = lambda x: base64.b64encode(x).decode("ascii")
    paket = {"surum": 1, "tur": TUR, "tuz": b(tuz), "iv": b(iv), "veri": b(sifreli),
             "uretildi": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")}

    kabuk = open(os.path.join(BURASI, "kabuk.html"), encoding="utf-8").read()
    pano = open(os.path.join(BURASI, "pano.html"), encoding="utf-8").read()
    pano = "\n".join(s for s in pano.splitlines() if not s.lstrip().startswith("<meta name=\"dash-"))
    i = pano.index("<script>")
    sayfa = kabuk.replace("<!--PANO-->", pano[:i]).replace("<!--PANO_SCRIPT-->", pano[i:])

    os.makedirs(cikis, exist_ok=True)
    open(os.path.join(cikis, "index.html"), "w", encoding="utf-8").write(sayfa)
    json.dump(paket, open(os.path.join(cikis, "veri.enc.json"), "w", encoding="ascii"))
    open(os.path.join(cikis, "veri.ozet"), "w").write(ozet + "\n")
    open(os.path.join(cikis, ".nojekyll"), "w").write("")
    satir = {ad: len(v) for ad, v in veri.items()}
    print(f"site: {cikis} · {len(acik)} bayt veri · {satir}")


if __name__ == "__main__":
    main()
