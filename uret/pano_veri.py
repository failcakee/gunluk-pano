"""TJK günlük pano verisi (yalnız okur; depoya ve kayıtlara yazmaz).

Kullanım: python3 pano_veri.py <gün> <depo kökü> <çıktı klasörü>
Çıktı: kosular.json, atlar.json, tolga.json, gun.json  ({rows, meta})

Okunanlar (AGF, oran, ganyan ve yorumcu tahmini OKUNMAZ):
  raporlar/<gün>-puan.json, -kemal-v2.json, -kemal-v2-gunici.json, -puan-gunici.json, -v2-denetim.md,
  raporlar/<gün>-<hipodrom>-program.csv (yalnız koşu başlığı: saat, cins, mesafe, pist, ırk),
  raporlar/<gün>-kanit-etiket.csv, karne/kemal_karar.csv (sabah satırı), karne/tolga_oneri.csv,
  karne/tolga.csv (yalnız tür, at, yatırılan, tuttu, kasa sonrası; ödeme oranı sütunu okunmaz).
"""
import csv, glob, json, os, subprocess, sys, tempfile

GUN, KOK, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
R = os.path.join(KOK, "raporlar")
KOD = open(os.path.abspath(__file__), encoding="utf-8").read()


def js(ad):
    p = os.path.join(R, f"{GUN}-{ad}")
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else None


def satirlar(p, gun_sutun="tarih"):
    if not os.path.exists(p): return []
    return [r for r in csv.DictReader(open(p, encoding="utf-8")) if r.get(gun_sutun) == GUN]


def anahtar(hip):  # "Şanlıurfa" → "sanliurfa"
    t = str.maketrans("şŞıİğĞüÜöÖçÇ", "sSiIgGuUoOcC")
    return hip.translate(t).lower()


def sayi(x):
    try: return float(str(x).replace(",", "."))
    except (TypeError, ValueError): return None


puan, kv2, kv2g, pg = js("puan.json") or {}, js("kemal-v2.json") or {}, js("kemal-v2-gunici.json") or {}, js("puan-gunici.json") or {}
den_p = os.path.join(R, f"{GUN}-v2-denetim.md")
denetim = open(den_p, encoding="utf-8").readline().strip() if os.path.exists(den_p) else "denetim raporu yok"

baslik = {}  # kosu_id → program başlığı
prog_at = {}  # (kosu_id, at) → program numarası, jokey, kilo
for p in sorted(glob.glob(os.path.join(R, f"{GUN}-*-program.csv"))):
    hip_k = os.path.basename(p)[len(GUN) + 1:-len("-program.csv")]
    for r in csv.DictReader(open(p, encoding="utf-8")):
        baslik.setdefault(f"{hip_k}-{r['kosu']}", dict(saat=r["saat"], cins=r["cins"], mesafe=r["mesafe"], pist=r["pist"], irk=r["irk"]))
        prog_at[(f"{hip_k}-{r['kosu']}", r["at"])] = dict(no=int(r["no"]) if str(r.get("no", "")).isdigit() else None, jokey=r.get("jokey") or "", kilo=sayi(r.get("kilo")))

karar = {f"{anahtar(r['hipodrom'])}-{r['kosu_no']}": r for r in satirlar(os.path.join(KOK, "karne", "kemal_karar.csv")) if r["an"] == "sabah"}
gk = {f"{anahtar(r['hipodrom'])}-{r['kosu_no']}": r for r in satirlar(os.path.join(KOK, "karne", "kemal_karar.csv")) if r["an"] == "gunici"}
oneri = {f"{anahtar(r['hipodrom'])}-{r['kosu_no']}": r for r in satirlar(os.path.join(KOK, "karne", "tolga_oneri.csv"))}
kanit_p = os.path.join(R, f"{GUN}-kanit-etiket.csv")
kanit = {f"{anahtar(r['hipodrom'])}-{r['kosu_no']}": r for r in csv.DictReader(open(kanit_p, encoding="utf-8"))} if os.path.exists(kanit_p) else {}

kosular, atlar = [], []
for kid, r in puan.items():
    if kid.startswith("_"): continue
    hip_k, no = kid.rsplit("-", 1)
    k = kv2.get(kid, {}); b = baslik.get(kid, {}); kr = karar.get(kid, {}); o = oneri.get(kid, {}); g2 = kv2g.get(kid, {})
    hip = kr.get("hipodrom") or hip_k.title()
    kos = set(pg.get(kid, {}).get("kosmaz_gunici", []) or [])
    kosular.append(dict(
        kosu=kid, etiket=f"{hip} {no}", hipodrom=hip, kosu_no=int(no), saat=k.get("saat") or b.get("saat"),
        cins=b.get("cins"), mesafe=sayi(b.get("mesafe")), pist=b.get("pist"), irk=b.get("irk"), tip=r.get("tip"), saha=k.get("saha"),
        favori=(k.get("kemal") or {}).get("favori"), ikinci=(k.get("kemal") or {}).get("ikinci"), ucuncu=(k.get("kemal") or {}).get("ucuncu"),
        puan_farki=sayi(kr.get("puan_farki")), guven=sayi(kr.get("guven")), cezali_guven=sayi(kr.get("cezali_guven")),
        belirsiz=kr.get("belirsiz") or "", kanit=kr.get("kanit_kalitesi") or (kanit.get(kid) or {}).get("kanit_kalitesi") or "",
        kanit_gerekce=(kanit.get(kid) or {}).get("gerekce") or "",
        G=(k.get("guvenilirlik") or {}).get("G"), belirsizlikler="; ".join(k.get("belirsizlikler") or []),
        tolga_oneri=o.get("oneri_turu") or "", tolga_atlar=o.get("atlar") or "", tolga_gerekce=o.get("gerekce") or "",
        kasadan=o.get("kasadan_oynanir") or "", kosmaz_gunici=", ".join(sorted(kos)),
        gunici_favori=(g2.get("kemal") or {}).get("favori") or "", gunici_karar=(gk.get(kid) or {}).get("favori") or ""))
    gsira = {a["at"]: a for a in g2.get("atlar", [])}
    v1 = {a: i for i, (a, _) in enumerate((r.get("eski") or {}).get("order", []), 1)}
    for a in k.get("atlar", []):
        g = gsira.get(a["at"], {})
        atlar.append(dict(
            kosu=kid, sira=a["sira"], at=a["at"], puan=a["puan"], **prog_at.get((kid, a["at"]), dict(no=None, jokey="", kilo=None)),
            kazanma=round(100 * a["p_kazanma"], 1), ilk3=round(100 * a["p_ilk3"], 1),
            etken=(r.get("etken_sayisi") or {}).get(a["at"]), v1_sira=v1.get(a["at"]),
            gunici_sira=g.get("sira"), gunici_kazanma=round(100 * g["p_kazanma"], 1) if g.get("p_kazanma") is not None else None,
            kosmaz="evet" if a["at"] in kos else ""))

tolga = [dict(kosu=f"{anahtar(r['hipodrom'])}-{r['kosu_no']}", etiket=f"{r['hipodrom']} {r['kosu_no']}", tur=r["bahis_turu"], at=r["at"],
              yatirilan=sayi(r["yatirilan_tl"]), sonuc={"evet": "tuttu", "hayır": "kaybetti"}.get(r["tuttu"], r["tuttu"] or "bekliyor"),
              kasa_sonrasi=sayi(r["kasa_sonrasi_tl"]))
         for r in satirlar(os.path.join(KOK, "karne", "tolga.csv"))]

def kuponlar(gun_):
    """Tolga'nın altılı kuponları (karne/altili_kupon.csv; ödeme sütunu yok, okunmaz da): ayak başına bir satır."""
    ak_p = os.path.join(KOK, "karne", "altili_kupon.csv")
    if not os.path.exists(ak_p): return []
    return [dict(tarih=gun_, kupon=f"{anahtar(r['hipodrom'])}-a{r['altili_no']}", hipodrom=r["hipodrom"], altili_no=int(r["altili_no"]),
                 ayak_no=int(r["ayak_no"]), kosu=f"{anahtar(r['hipodrom'])}-{r['kosu_no']}", kosu_no=int(r["kosu_no"]),
                 at_sayisi=int(r["at_sayisi"] or 0), atlar=r["atlar_ve_puan_sirasi"], guven=sayi(r["kemal_guven"]), belirsiz=r["belirsiz"],
                 disarida=r["disarida_en_guclu"], kombinasyon=int(r["kombinasyon"] or 0), maliyet=sayi(r["maliyet_tl"]),
                 durum=r["kupon_durumu"], kazanan=r["kazanan"] or None, kazanan_kuponda=r["kazanan_kuponda"] or None)
            for r in csv.DictReader(open(ak_p, encoding="utf-8")) if r["tarih"] == gun_]


altili = kuponlar(GUN)

gun = [dict(tarih=GUN, denetim=denetim, durum=denetim.split(":")[0], kosu_sayisi=len(kosular),
            hipodromlar=", ".join(dict.fromkeys(x["hipodrom"] for x in kosular)),
            bahis_sayisi=len(tolga), yatirilan=sum(x["yatirilan"] or 0 for x in tolga))]

meta = [dict(label="pano_veri.py", value=KOD, type="code", lang="python"), dict(label="Gün", value=GUN),
        dict(label="Girdi", value="raporlar/<gün>-puan.json, -kemal-v2(.gunici).json, -puan-gunici.json, -v2-denetim.md, -program.csv, -kanit-etiket.csv; karne/kemal_karar.csv, tolga_oneri.csv, tolga.csv")]
os.makedirs(OUT, exist_ok=True)
for ad, rows in [("kosular", kosular), ("atlar", atlar), ("tolga", tolga), ("gun", gun), ("altili", altili)]:
    json.dump(dict(rows=rows, meta=meta), open(os.path.join(OUT, f"{ad}.json"), "w", encoding="utf-8"), ensure_ascii=False)
print(f"{GUN}: {len(kosular)} koşu, {len(atlar)} at, {len(tolga)} bahis → {OUT}")

# Dün (bugünden önceki son yarış günü): o günün koşu ve at verisi aynı betikle kurulur, sonuclar/<dün>.sonuc.json'dan
# yalnız sıra, derece ve fark eklenir (ganyan okunmaz). İç çağrı (PANO_IC=1) dünü yeniden aramaz.
if not os.environ.get("PANO_IC"):
    kk_p = os.path.join(KOK, "karne", "kemal_karar.csv")
    gunler = {r["tarih"] for r in csv.DictReader(open(kk_p, encoding="utf-8")) if r["an"] == "sabah"} if os.path.exists(kk_p) else set()
    DUN = max((g for g in gunler if g < GUN), default=None)
    dun_k, dun_a, dt = [], [], []
    if DUN:
        with tempfile.TemporaryDirectory() as td:
            subprocess.run([sys.executable, os.path.abspath(__file__), DUN, KOK, td], check=True, env={**os.environ, "PANO_IC": "1"}, stdout=subprocess.DEVNULL)
            dk = json.load(open(os.path.join(td, "kosular.json"), encoding="utf-8"))["rows"]
            da = json.load(open(os.path.join(td, "atlar.json"), encoding="utf-8"))["rows"]
            dt = json.load(open(os.path.join(td, "tolga.json"), encoding="utf-8"))["rows"]
        sp = os.path.join(KOK, "sonuclar", f"{DUN}.sonuc.json")
        son = json.load(open(sp, encoding="utf-8")) if os.path.exists(sp) else {}
        # Ganyan YALNIZ dünün, sonucu kesinleşmiş koşuları için ve yalnız karne/ganyan_tum.csv'den (koşu sonrası kayıt;
        # CLAUDE.md istisnası). Bugünün koşularına hiçbir zaman ganyan yazılmaz.
        gy_p = os.path.join(KOK, "karne", "ganyan_tum.csv")
        gny = {(f"{anahtar(r['hipodrom'])}-{r['kosu_no']}", r["at"]): sayi(r["ganyan"])
               for r in (csv.DictReader(open(gy_p, encoding="utf-8")) if os.path.exists(gy_p) else []) if r["tarih"] == DUN and DUN < GUN}
        for k in dk:
            s = son.get(k["kosu"]) or {}
            sira = {a: int(v) for a, v in (s.get("sira") or {}).items() if str(v).isdigit()}
            kazanan = next((a for a, v in sira.items() if v == 1), None)
            tamam = (son.get("_durum") or {}).get(k["kosu"], {}).get("durum") == "tamamlandı" and kazanan is not None
            bizim = [k["favori"], k["ikinci"], k["ucuncu"]]
            t = next((x for x in dt if x["kosu"] == k["kosu"]), None)
            dun_k.append(dict(k, tarih=DUN, durum="tamamlandı" if tamam else "sonuç yok", kazanan=kazanan if tamam else None,
                              fav_sira=sira.get(k["favori"]) if tamam else None,
                              kazanan_bizim=(bizim.index(kazanan) + 1 if kazanan in bizim else None) if tamam else None,
                              ilk3_isabet=sum(1 for x in bizim if sira.get(x, 99) <= 3) if tamam else None,
                              tolga_at=t["at"] if t else None, tolga_tur=t["tur"] if t else None, tolga_sonuc=t["sonuc"] if t else None))
            bizde = {a["at"] for a in da if a["kosu"] == k["kosu"]}
            for a in da:
                if a["kosu"] != k["kosu"]: continue
                v = (s.get("sira") or {}).get(a["at"])
                dun_a.append(dict(a, ganyan=gny.get((k["kosu"], a["at"])) if tamam else None, gercek_sira=int(v) if str(v).isdigit() else None, gercek_durum="" if str(v).isdigit() else (v or "sonuç yok"),
                                  derece=(s.get("derece") or {}).get(a["at"]) or "", fark=(s.get("fark") or {}).get(a["at"]) or ""))
            for at, v in (s.get("sira") or {}).items():  # sonuçta olup bizim listemizde olmayan at
                if at not in bizde:
                    dun_a.append(dict(kosu=k["kosu"], at=at, ganyan=gny.get((k["kosu"], at)) if tamam else None, sira=None, puan=None, kazanma=None, ilk3=None, gercek_sira=int(v) if str(v).isdigit() else None,
                                      gercek_durum="" if str(v).isdigit() else v, derece=(s.get("derece") or {}).get(at) or "", fark=(s.get("fark") or {}).get(at) or ""))
    dun_alt = kuponlar(DUN) if DUN else []
    meta_d = meta + [dict(label="Dün", value=DUN or "yok"), dict(label="Sonuç", value="sonuclar/<dün>.sonuc.json: sıra, derece, fark; ganyan yalnız dünün biten koşuları için karne/ganyan_tum.csv'den (koşu sonrası)")]
    for ad, rows in [("dun", dun_k), ("dun_atlar", dun_a), ("dun_tolga", [dict(x, tarih=DUN) for x in dt]), ("dun_altili", dun_alt)]:
        json.dump(dict(rows=rows, meta=meta_d), open(os.path.join(OUT, f"{ad}.json"), "w", encoding="utf-8"), ensure_ascii=False)
    print(f"dün {DUN}: {len(dun_k)} koşu, {len(dun_a)} at")
