"""TJK günlük pano verisi (yalnız okur; depoya ve kayıtlara yazmaz).

Kullanım: python3 pano_veri.py <gün> <depo kökü> <çıktı klasörü>
Çıktı: kosular.json, atlar.json, tolga.json, gun.json  ({rows, meta})

Okunanlar (AGF, oran, ganyan ve yorumcu tahmini OKUNMAZ):
  raporlar/<gün>-puan.json, -kemal-v2.json, -kemal-v2-gunici.json, -puan-gunici.json, -v2-denetim.md,
  raporlar/<gün>-<hipodrom>-program.csv (yalnız koşu başlığı: saat, cins, mesafe, pist, ırk),
  raporlar/<gün>-kanit-etiket.csv, karne/kemal_karar.csv (sabah satırı), karne/tolga_oneri.csv,
  karne/tolga.csv (yalnız tür, at, yatırılan, tuttu, kasa sonrası; ödeme oranı sütunu okunmaz).
  raporlar/<gün>-v4-ikili*.json: V4 sıralı ikili gölgesinin koşu sonrası ikramiyesi (TJK CLAUDE.md üçüncü istisna, 29.12.2026).
"""
import re, collections, csv, glob, json, os, subprocess, sys, tempfile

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


# --- Sürümler (25.12.2026, Ömer): V2 = yukarıdaki canlı sıra (Kemal V2). V1 = puan.json "eski" sırası.
# V3 = raporlar/<gün>-v3.json (gölge; yarış öncesi kayıt). Güven, kanıt ve Tolga her sürümde V2'nindir.
def v3_oku(gun_, surum="v3"):
    # 26.12.2026 (Ömer): canlı kaydı olmayan koşular ve altılılar <gün>-v3-sinama.json'dan (geriye dönük, aynı yöntem,
    # yalnız o günden önceki veri) tamamlanır; bu kayıtlarda "geriye": True.
    p = os.path.join(R, f"{gun_}-{surum}.json"); ps = os.path.join(R, f"{gun_}-{surum}-sinama.json")
    d = json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {}
    # 27.12.2026 (Ömer): sayfa okuma hatasıyla at adı bozuk ("AD | kilo | derece") kaydedilen canlı koşular ve onlara
    # dayanan altılılar atılır; yerlerine geriye dönük kayıt geçer.
    bozuk = {k for k, r in (d.get("races") or {}).items() if any("|" in a for a in r.get("order", []))}
    if bozuk:
        d["races"] = {k: r for k, r in d["races"].items() if k not in bozuk}
        d["altili"] = [a for a in d.get("altili", []) if not any(f"{anahtar(a['hipodrom'])}-{n}" in bozuk for n in a.get("kosular", []))]
    if os.path.exists(ps):
        s_ = json.load(open(ps, encoding="utf-8"))
        d.setdefault("races", {}); d.setdefault("altili", [])
        for k, r in (s_.get("races") or {}).items():
            if k not in d["races"]: d["races"][k] = dict(r, geriye=True)
        var = {(a.get("hipodrom"), a.get("altili_no")) for a in d["altili"]}
        d["altili"] += [dict(a, geriye=True) for a in (s_.get("altili") or []) if (a.get("hipodrom"), a.get("altili_no")) not in var]
    # 28.12.2026 (Ömer "Evet, düzelt"): altılı art arda 6 koşudur. Gölge betiği atlanan koşuyu sayımdan düşürüp ayakları
    # kaydırdığı günlerde (26.12 Adana: [3,5,6,7,8,9]) kayıtta ayakları art arda olmayan kupon kaldı; gösterilmez.
    d["altili"] = [a for a in d.get("altili", []) if [int(n) for n in a.get("kosular", [])] == list(range(int(a["kosular"][0]), int(a["kosular"][0]) + 6))]
    return d


V3 = v3_oku(GUN)


# 28.12.2026 (Ömer: "gölgeye alalım 400 TL'den" · "çıksın"): V4 sıralı ikili gölgesi. raporlar/<gün>-v4-ikili.json
# (yarış öncesi kayıt), eksik koşular -v4-ikili-sinama.json'dan (geriye dönük). Sanal; ikramiye okunmaz.
def ikili_oku(gun_):
    d = {}
    for f, geriye in ((f"{gun_}-v4-ikili.json", False), (f"{gun_}-v4-ikili-sinama.json", True)):
        p = os.path.join(R, f)
        if not os.path.exists(p): continue
        for k, c in json.load(open(p, encoding="utf-8")).get("kuponlar", {}).items():
            if k not in d: d[k] = dict(c, geriye=geriye)
    rows = []
    for k, c in sorted(d.items(), key=lambda kv: (kv[1].get("saat") or "", kv[1]["hipodrom"], kv[1]["kosu_no"])):
        t = c.get("tuttu")
        rows.append(dict(tarih=gun_, kosu=f"{anahtar(c['hipodrom'])}-{c['kosu_no']}", etiket=f"{c['hipodrom']} {c['kosu_no']}", saat=c.get("saat"),
                         favori=c["favori"], favori_olasilik=round(100 * c["favori_olasilik"], 1), yanindakiler=", ".join(c["yanindakiler"]),
                         kombinasyonlar=" · ".join(c["kombinasyonlar"]), tutar=c["maliyet_tl"], geriye=c["geriye"],
                         sonuc=None if t is None else ("tuttu" if t else "tutmadı"), ilk_iki=" – ".join(c.get("ilk_iki") or []),
                         ikramiye=c.get("ikramiye_tl"), odeme_durumu=c.get("odeme_durumu")))
    return rows


def ikili_karne():
    top = {}
    for f in sorted(os.listdir(R)):
        if not re.match(r"\d{4}-\d{2}-\d{2}-v4-ikili(-sinama)?\.json$", f): continue
        d = json.load(open(os.path.join(R, f), encoding="utf-8")); tur = "geriye dönük" if d.get("amac") == "sınama" else "canlı"
        for c in d.get("kuponlar", {}).values():
            if "tuttu" not in c: continue
            x = top.setdefault(tur, dict(kayit=tur, kosu=0, tutan=0, harcanan=0, ikramiye=0, odemeli_harcanan=0, bekleyen=0, ilk_gun=d["gun"], son_gun=d["gun"]))
            # 29.12.2026: koşu sonrası ikramiye (TJK CLAUDE.md üçüncü istisna); net yalnız ödemesi işlenmiş kuponlardan
            if c.get("ikramiye_tl") is not None: x["ikramiye"] += c["ikramiye_tl"]; x["odemeli_harcanan"] += c["maliyet_tl"]
            else: x["bekleyen"] += 1
            x["kosu"] += 1; x["tutan"] += int(c["tuttu"]); x["harcanan"] += c["maliyet_tl"]; x["son_gun"] = max(x["son_gun"], d["gun"]); x["ilk_gun"] = min(x["ilk_gun"], d["gun"])
    return [top[k] for k in ("canlı", "geriye dönük") if k in top]


ikili = ikili_oku(GUN)
# 28.12.2026 (Ömer): V4 gölgesi (raporlar/<gün>-v4.json), V3 ile aynı biçim.
V4 = v3_oku(GUN, "v4")


def surum_sira(kid, surum, v3):
    """(sıra listesi, puan sözlüğü, kazanma % sözlüğü) ya da None."""
    if surum == "v1":
        o = ((puan.get(kid) or {}).get("eski") or {}).get("order") or []
        return ([a for a, _ in o], {a: p for a, p in o}, {}) if o else None
    r = (v3.get("races") or {}).get(kid)
    return (r["order"], {}, {a: round(100 * p, 1) for a, p in r["p_kazanma"].items()}) if r else None


def surum_uret(kos, atl, surum, v3):
    ks, as_ = [], []
    for k in kos:
        ss = surum_sira(k["kosu"], surum, v3)
        o = ss[0] if ss else []
        as_k = [a for a in atl if a["kosu"] == k["kosu"]]
        kos_disi = {a["at"] for a in as_k if a.get("kosmaz") == "evet"}
        o_ = [a for a in o if a not in kos_disi] if surum in ("v3", "v4") else o
        ks.append(dict(k, favori=o_[0] if len(o_) > 0 else None, ikinci=o_[1] if len(o_) > 1 else None,
                       ucuncu=o_[2] if len(o_) > 2 else None, surum_yok="" if ss else "evet"))
        for a in as_k:
            i = o.index(a["at"]) + 1 if a["at"] in o else None
            as_.append(dict(a, sira=i, puan=ss[1].get(a["at"]) if ss else None, kazanma=ss[2].get(a["at"]) if ss else None, ilk3=None))
    return ks, as_


def v3_kupon(gun_, v3, sonuc=None, etiket="V3", esik="%8,96"):
    """V3 altılı kuponları, Tolga'nın kupon satırlarıyla aynı biçimde (ayak başına bir satır)."""
    out = []
    for c in v3.get("altili", []):
        hk = anahtar(c["hipodrom"])
        for i, (kn, atl_) in enumerate(zip(c["kosular"], c["ayaklar"]), 1):
            kid = f"{hk}-{kn}"; o = ((v3.get("races") or {}).get(kid) or {}).get("order") or []
            kaz = kuponda = None
            if sonuc is not None:
                s = sonuc.get(kid) or {}
                tamam = (sonuc.get("_durum") or {}).get(kid, {}).get("durum") == "tamamlandı"
                kaz = next((a for a, v in (s.get("sira") or {}).items() if str(v) == "1"), None) if tamam else None
                kuponda = ("evet" if kaz in atl_ else "hayır") if kaz else None
            out.append(dict(tarih=gun_, kupon=f"{hk}-a{c['altili_no']}", hipodrom=c["hipodrom"], altili_no=c["altili_no"], ayak_no=i,
                            kosu=kid, kosu_no=kn, at_sayisi=len(atl_), atlar=" · ".join(f"{a} ({o.index(a) + 1 if a in o else '?'})" for a in atl_),
                            guven=None, belirsiz="", disarida="", kombinasyon=c["kombinasyon"], maliyet=c["maliyet_tl"],
                            durum="oynanır" if c["oyna"] else "oynanmaz", not_=f"{etiket} · 6/6 olasılığı %{100 * c['olasilik_6_6']:.1f}".replace(".", ",") + f" · {'oynanır' if c['oyna'] else f'oynanmaz (eşik {esik})'}" + (" · geriye dönük" if c.get("geriye") else ""),
                            kazanan=kaz, kazanan_kuponda=kuponda))
    return out


kos_v1, atl_v1 = surum_uret(kosular, atlar, "v1", V3)
kos_v3, atl_v3 = surum_uret(kosular, atlar, "v3", V3)
kos_v4, atl_v4 = surum_uret(kosular, atlar, "v4", V4)

# 28.12.2026 (Ömer): V2 ile V3'ün favorisinin ayrıştığı koşular her sürümde işaretlenir.
_f2 = {k["kosu"]: k.get("favori") for k in kosular}
_f3 = {k["kosu"]: k.get("favori") for k in kos_v3 if not k.get("surum_yok")}
for _rows in (kosular, kos_v1, kos_v3):
    for k in _rows:
        a2, a3 = _f2.get(k["kosu"]), _f3.get(k["kosu"])
        k.update(v2_favori=a2, v3_favori=a3, ayrisma="evet" if a2 and a3 and a2 != a3 else "")


# 28.12.2026 (Ömer): gün içinde gelen sonuçlar. veri/<gün>/sonuc/ yenibeygir sonuç sayfalarından YALNIZ bitiş sırası okunur
# (sonuc_isle.py'nin okumasının sadeleştirilmiş hali; ganyan, derece ve ödeme okunmaz). Karne ertesi sabah sonuc_isle.py ile yazılır.
def _ad_key(x): return re.sub(r"\s+", "", (x or "").upper().replace("İ", "I"))


def bugun_sonuc(gun_, atlar_):
    y_, a_, g_ = gun_.split("-"); out = {}
    adlar_k = collections.defaultdict(list)
    for a in atlar_: adlar_k[a["kosu"]].append(a["at"])
    for kid, adlar in adlar_k.items():
        hip, n = kid.rsplit("-", 1)
        p = os.path.join(KOK, "veri", gun_, "sonuc", f"yenibeygir.com_{g_}-{a_}-{y_}_{hip}_{n}_sonuclar.txt")
        if not os.path.exists(p): continue
        sira = {}
        ad_s = sorted(adlar, key=len, reverse=True)
        for satir in open(p, encoding="utf-8").read().splitlines():
            c = [x.strip() for x in satir.split("|")]
            if len(c) > 8 and c[0].isdigit() and c[1]:
                ad = next((x for x in ad_s if _ad_key(re.sub(r"\(\d+\)|\(Koşmaz\)", " ", c[1])).startswith(_ad_key(x))), None)
                if ad and ad not in sira: sira[ad] = int(c[0])
        if 1 in sira.values(): out[kid] = sira
    return out


SON_BUGUN = bugun_sonuc(GUN, atlar)
for _k, _a in ((kosular, atlar), (kos_v1, atl_v1), (kos_v3, atl_v3), (kos_v4, atl_v4)):
    for k in _k:
        s_ = SON_BUGUN.get(k["kosu"])
        if not s_: continue
        kaz = next(a for a, v in s_.items() if v == 1); bizim = [k.get("favori"), k.get("ikinci"), k.get("ucuncu")]
        k.update(sonuc_kazanan=kaz, sonuc_fav_sira=s_.get(k.get("favori")), sonuc_bizim=bizim.index(kaz) + 1 if kaz in bizim else None)
    for a in _a:
        s_ = SON_BUGUN.get(a["kosu"])
        if s_: a["gercek_sira"] = s_.get(a["at"])
print(f"bugünün sonuçları: {len(SON_BUGUN)} koşu")
altili_v3 = v3_kupon(GUN, V3)
altili_v4 = v3_kupon(GUN, V4, etiket="V4", esik="%9,05")

gun = [dict(tarih=GUN, denetim=denetim, durum=denetim.split(":")[0], kosu_sayisi=len(kosular),
            hipodromlar=", ".join(dict.fromkeys(x["hipodrom"] for x in kosular)),
            bahis_sayisi=len(tolga), yatirilan=sum(x["yatirilan"] or 0 for x in tolga))]

meta = [dict(label="pano_veri.py", value=KOD, type="code", lang="python"), dict(label="Gün", value=GUN),
        dict(label="Girdi", value="raporlar/<gün>-puan.json, -kemal-v2(.gunici).json, -puan-gunici.json, -v2-denetim.md, -program.csv, -kanit-etiket.csv; karne/kemal_karar.csv, tolga_oneri.csv, tolga.csv")]
os.makedirs(OUT, exist_ok=True)
for ad, rows in [("kosular", kosular), ("atlar", atlar), ("tolga", tolga), ("gun", gun), ("altili", altili),
                 ("kosular_v1", kos_v1), ("atlar_v1", atl_v1), ("altili_v1", []),
                 ("kosular_v3", kos_v3), ("atlar_v3", atl_v3), ("altili_v3", altili_v3),
                 ("kosular_v4", kos_v4), ("atlar_v4", atl_v4), ("altili_v4", altili_v4),
                 ("ikili", ikili), ("ikili_karne", ikili_karne())]:
    json.dump(dict(rows=rows, meta=meta), open(os.path.join(OUT, f"{ad}.json"), "w", encoding="utf-8"), ensure_ascii=False)
print(f"{GUN}: {len(kosular)} koşu, {len(atlar)} at, {len(tolga)} bahis → {OUT}")


# Sabah raporu özeti (28.12.2026, Ömer: "notlar kısmında rapor olarak gözüksün"): raporlar/<gün>.md'nin başlığı,
# en üstteki uyarı satırları ve "Günün özeti" bölümü; yalnız metin (markdown işaretleri temizlenir).
def _temiz(x):
    x = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", x)
    return x.replace("`", "").strip()


BAHIS = re.compile(r"Tolga|kasa|bahis|plase|ikili|ganyan|altılı|kupon|misli", re.I)


def rapor_ozet(gun_):
    p = os.path.join(R, f"{gun_}.md")
    if not os.path.exists(p): return []
    out, bolum = [], None
    for s in open(p, encoding="utf-8").read().splitlines():
        if s.startswith("# "):
            out.append(dict(tur="baslik", etiket="", metin=_temiz(s[2:]))); bolum = "ust"; continue
        if s.startswith("## "):
            bolum = "ozet" if s[3:].strip().startswith("Günün özeti") else None; continue
        if bolum and s.strip() and not s.lstrip().startswith(("|", "<")):
            m = re.match(r"^\s*(?:[-*]\s+)?\*\*(.+?)\*\*:?\s*(.*)$", s)
            etiket, metin = (m.group(1).rstrip(":"), m.group(2)) if m else ("", s.strip().lstrip("-* ").strip())
            # Ömer: notlarda bahisle ilgili bir şey olmasın — etiketi bahisse satır, değilse yalnız bahis cümleleri atılır.
            ayikla = lambda t: " ".join(c for c in re.split(r"(?<=[.;])\s+", t) if not BAHIS.search(c)).strip().rstrip(";").strip()
            if BAHIS.search(etiket) and len(etiket) < 60: continue
            etiket, metin = ayikla(etiket), ayikla(metin)
            if not metin and not etiket: continue
            out.append(dict(tur="uyari" if bolum == "ust" else "ozet", etiket=_temiz(etiket.replace("**", "")),
                            metin=_temiz(metin.replace("**", ""))))
    return out


if not os.environ.get("PANO_IC"):
    rap = rapor_ozet(GUN)
    json.dump(dict(rows=rap, meta=meta), open(os.path.join(OUT, "rapor.json"), "w", encoding="utf-8"), ensure_ascii=False)
    print(f"sabah raporu: {len(rap)} satır")

# Dün (bugünden önceki son yarış günü): o günün koşu ve at verisi aynı betikle kurulur, sonuclar/<dün>.sonuc.json'dan
# yalnız sıra, derece ve fark eklenir (ganyan okunmaz). İç çağrı (PANO_IC=1) dünü yeniden aramaz.
if not os.environ.get("PANO_IC"):
    kk_p = os.path.join(KOK, "karne", "kemal_karar.csv")
    gunler = {r["tarih"] for r in csv.DictReader(open(kk_p, encoding="utf-8")) if r["an"] == "sabah"} if os.path.exists(kk_p) else set()
    DUN = max((g for g in gunler if g < GUN), default=None)
    SUR = {"": [[], []], "_v1": [[], []], "_v3": [[], []], "_v4": [[], []]}; dt = []
    son = {}
    if DUN:
        with tempfile.TemporaryDirectory() as td:
            subprocess.run([sys.executable, os.path.abspath(__file__), DUN, KOK, td], check=True, env={**os.environ, "PANO_IC": "1"}, stdout=subprocess.DEVNULL)
            oku = lambda ad: json.load(open(os.path.join(td, ad + ".json"), encoding="utf-8"))["rows"]
            DK = {suf: (oku("kosular" + suf), oku("atlar" + suf)) for suf in SUR}
            dt = oku("tolga")
        sp = os.path.join(KOK, "sonuclar", f"{DUN}.sonuc.json")
        son = json.load(open(sp, encoding="utf-8")) if os.path.exists(sp) else {}
        # Ganyan YALNIZ dünün, sonucu kesinleşmiş koşuları için ve yalnız karne/ganyan_tum.csv'den (koşu sonrası kayıt;
        # CLAUDE.md istisnası). Bugünün koşularına hiçbir zaman ganyan yazılmaz.
        gy_p = os.path.join(KOK, "karne", "ganyan_tum.csv")
        gny = {(f"{anahtar(r['hipodrom'])}-{r['kosu_no']}", r["at"]): sayi(r["ganyan"])
               for r in (csv.DictReader(open(gy_p, encoding="utf-8")) if os.path.exists(gy_p) else []) if r["tarih"] == DUN and DUN < GUN}
        for suf, (dk, da) in DK.items():
            dun_k, dun_a = SUR[suf]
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
    dun_alt3 = v3_kupon(DUN, v3_oku(DUN), son) if DUN else []
    dun_alt4 = v3_kupon(DUN, v3_oku(DUN, "v4"), son, etiket="V4", esik="%9,05") if DUN else []
    meta_d = meta + [dict(label="Dün", value=DUN or "yok"), dict(label="Sonuç", value="sonuclar/<dün>.sonuc.json: sıra, derece, fark; ganyan yalnız dünün biten koşuları için karne/ganyan_tum.csv'den (koşu sonrası)")]
    for ad, rows in [("dun", SUR[""][0]), ("dun_atlar", SUR[""][1]), ("dun_tolga", [dict(x, tarih=DUN) for x in dt]), ("dun_altili", dun_alt),
                     ("dun_v1", SUR["_v1"][0]), ("dun_atlar_v1", SUR["_v1"][1]), ("dun_altili_v1", []),
                     ("dun_v3", SUR["_v3"][0]), ("dun_atlar_v3", SUR["_v3"][1]), ("dun_altili_v3", dun_alt3),
                     ("dun_v4", SUR["_v4"][0]), ("dun_atlar_v4", SUR["_v4"][1]), ("dun_altili_v4", dun_alt4),
                     ("dun_ikili", ikili_oku(DUN) if DUN else [])]:
        json.dump(dict(rows=rows, meta=meta_d), open(os.path.join(OUT, f"{ad}.json"), "w", encoding="utf-8"), ensure_ascii=False)
    print(f"dün {DUN}: {len(SUR[''][0])} koşu, {len(SUR[''][1])} at; V3 {sum(1 for x in SUR['_v3'][0] if not x.get('surum_yok'))} koşu")

# --- Sürüm karnesi (25.12.2026): V3 gölgesinin başladığı günden bugüne, sonucu kesinleşmiş koşularda üç sürüm aynı
# koşu kümesinde. Koşmayan atlar her sıralamadan çıkarılır. Yalnız sıra okunur; ganyan ve ödeme okunmaz.
if not os.environ.get("PANO_IC"):
    K_ = {v: dict(surum=v, kosu=0, birinci=0, ilk2=0, ilk3=0, cift_top=0.0, cift_kosu=0) for v in ("V1", "V2", "V3", "V4")}
    A3 = dict(kupon=0, oynanan=0, tutan=0, oynanan_tutan=0, maliyet=0.0)
    gunler_ = sorted({f[:10] for f in os.listdir(R) if f.endswith("-v3.json")} | {f[:10] for f in os.listdir(R) if f.endswith("-v3-sinama.json") and f[:10] >= "2026-12-25"})
    GG = []   # 28.12.2026: gün gün birincilik (Notlar'daki karne grafiği)
    for g_ in gunler_:
        sp = os.path.join(KOK, "sonuclar", f"{g_}.sonuc.json")
        if g_ >= GUN or not os.path.exists(sp): continue
        GG.append(dict(gun=g_, **{v: (K_[v]["birinci"], K_[v]["kosu"]) for v in K_}))
        so = json.load(open(sp, encoding="utf-8")); v3_ = v3_oku(g_); v4_ = v3_oku(g_, "v4")
        pj = os.path.join(R, f"{g_}-puan.json"); kj = os.path.join(R, f"{g_}-kemal-v2.json")
        pu = json.load(open(pj, encoding="utf-8")) if os.path.exists(pj) else {}
        kv = json.load(open(kj, encoding="utf-8")) if os.path.exists(kj) else {}
        for kid, r3 in (v3_.get("races") or {}).items():
            s_ = so.get(kid) or {}
            if (so.get("_durum") or {}).get(kid, {}).get("durum") != "tamamlandı": continue
            sira_ = {a: int(v) for a, v in (s_.get("sira") or {}).items() if str(v).isdigit()}
            kaz = next((a for a, v in sira_.items() if v == 1), None)
            O = {"V1": [a for a, _ in ((pu.get(kid) or {}).get("eski") or {}).get("order") or []],
                 "V2": [a["at"] for a in sorted((kv.get(kid) or {}).get("atlar") or [], key=lambda a: a["sira"])],
                 "V3": r3["order"]}
            if not kaz or not all(O.values()): continue
            # V4 yalnız kendi kaydı olan koşularda sayılır (28.12.2026'dan; satırında kendi koşu sayısı yazar).
            r4 = (v4_.get("races") or {}).get(kid)
            if r4: O["V4"] = r4["order"]
            for v, o in O.items():
                o = [a for a in o if a in sira_]
                if kaz not in o: continue
                p = o.index(kaz) + 1; e = K_[v]
                e["kosu"] += 1; e["birinci"] += p == 1; e["ilk2"] += p <= 2; e["ilk3"] += p <= 3
                # Genel sıralama puanı: farklı bitirişli bütün at çiftlerinden doğru sıralananların payı (koşu eşit ağırlıklı).
                ds = dc = 0
                for i in range(len(o)):
                    for j in range(i + 1, len(o)):
                        if sira_[o[i]] != sira_[o[j]]: ds += 1; dc += sira_[o[i]] < sira_[o[j]]
                if ds: e["cift_top"] += dc / ds; e["cift_kosu"] += 1
        kup = collections.defaultdict(list)
        for c in v3_kupon(g_, v3_, so): kup[c["kupon"]].append(c)
        for ays in kup.values():
            if len(ays) != 6 or any(a["kazanan_kuponda"] is None for a in ays): continue
            tut = all(a["kazanan_kuponda"] == "evet" for a in ays); oy = ays[0]["durum"] == "oynanır"
            A3["kupon"] += 1; A3["tutan"] += tut; A3["oynanan"] += oy; A3["oynanan_tutan"] += tut and oy
            A3["maliyet"] += ays[0]["maliyet"] if oy else 0
    karne = [dict(e, siralama_puani=round(100 * e["cift_top"] / e["cift_kosu"], 1) if e["cift_kosu"] else None, baslangic=gunler_[0] if gunler_ else None,
                  gun_sayisi=sum(1 for g_ in gunler_ if g_ < GUN and os.path.exists(os.path.join(KOK, "sonuclar", f"{g_}.sonuc.json"))))
             for e in K_.values()]
    meta_k = meta + [dict(label="Karne", value="V3 gölgesinin günleri (raporlar/<gün>-v3.json); V1 = puan.json eski sırası, V2 = kemal-v2 sırası, V3 = v3.json (eksik koşular v3-sinama.json, geriye dönük); sonuç sonuclar/<gün>.sonuc.json")]
    json.dump(dict(rows=karne, meta=meta_k), open(os.path.join(OUT, "surum_karne.json"), "w", encoding="utf-8"), ensure_ascii=False)
    json.dump(dict(rows=[A3], meta=meta_k), open(os.path.join(OUT, "v3_altili_karne.json"), "w", encoding="utf-8"), ensure_ascii=False)
    # Gün sonu birikimli birincilik: GG her günün BAŞINDAKİ birikimi tutar; bir sonrakine kaydırıp sonuna son durum eklenir.
    gunluk = []
    son_ = {v: (K_[v]["birinci"], K_[v]["kosu"]) for v in K_}
    for i, x in enumerate(GG):
        sonra = GG[i + 1] if i + 1 < len(GG) else dict(gun=None, **son_)
        gunluk.append(dict(gun=x["gun"], **{v: round(100 * sonra[v][0] / sonra[v][1], 1) if sonra[v][1] else None for v in K_},
                           kosu=sonra["V2"][1]))
    json.dump(dict(rows=gunluk, meta=meta_k), open(os.path.join(OUT, "karne_gunluk.json"), "w", encoding="utf-8"), ensure_ascii=False)
    print("sürüm karnesi:", {e["surum"]: (e["kosu"], e["birinci"], e["ilk3"]) for e in karne}, "| V3 altılı:", A3)
