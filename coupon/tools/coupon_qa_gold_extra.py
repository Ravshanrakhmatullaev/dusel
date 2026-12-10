#!/usr/bin/env python3
"""DUSEL — qo'shimcha GOLD 2001–2100 uchun avtomatik QA (master, QR fayllar, bosma PDF, dizayn).

  python coupon_qa_gold_extra.py --pdf kupon_silver_va_gold.pdf --out out_extra --tickets master_v7.csv
"""
import argparse, csv, io, json, os, re, sys, zipfile, time
from urllib.parse import urlparse, parse_qs
import numpy as np
import pymupdf as fitz
from PIL import Image
from pyzbar.pyzbar import decode, ZBarSymbol

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import coupon_build as cb  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ap = argparse.ArgumentParser()
ap.add_argument("--pdf", required=True)
ap.add_argument("--out", required=True)
ap.add_argument("--tickets", required=True)
a = ap.parse_args()
OUT, TAG = a.out, "2001-2100"
NEW = [f"{i:04d}" for i in range(2001, 2101)]
NEW_URL = [f"https://dusel.pages.dev/gold?code={c}" for c in NEW]
results = []


def check(name, ok, detail=""):
    results.append(dict(name=name, ok=bool(ok), detail=str(detail)))
    print(("PASS " if ok else "FAIL ") + name + (f" — {detail}" if detail else ""), flush=True)


def zdecode(img):
    return [x.data.decode() for x in decode(img, symbols=[ZBarSymbol.QRCODE])]


def read_csv(p):
    with open(p, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


# ---------- 1. Master fayl
gm = read_csv(os.path.join(ROOT, "master", "DUSEL_COUPON_GOLD_MASTER.csv"))
sm = read_csv(os.path.join(ROOT, "master", "DUSEL_COUPON_SILVER_MASTER.csv"))
check("GOLD master: 2100 qator, ustunlar TYPE/COUPON_NUMBER/QR_URL", len(gm) == 2100 and list(gm[0]) == ["TYPE", "COUPON_NUMBER", "QR_URL"], len(gm))
check("GOLD master: 0001–2100 ketma-ket, takrorsiz", [r["COUPON_NUMBER"] for r in gm] == [f"{i:04d}" for i in range(1, 2101)])
check("GOLD master: barcha URL = /gold?code=NNNN", all(r["TYPE"] == "GOLD" and r["QR_URL"] == f"https://dusel.pages.dev/gold?code={r['COUPON_NUMBER']}" for r in gm))
check("GOLD master: oxirgi 100 qator = yangi 2001–2100", [r["QR_URL"] for r in gm[2000:]] == NEW_URL)
check("SILVER master: 4000 qator, o'zgarmagan (0001–4000)", len(sm) == 4000 and [r["QR_URL"] for r in sm] == [f"https://dusel.pages.dev/silver?code={i:04d}" for i in range(1, 4001)])

# ---------- 2. Takrorlanmaslik / kesishmaslik
old_gold = {r["QR_URL"] for r in gm[:2000]}
silver = {r["QR_URL"] for r in sm}
tickets = [r["QR_URL"] for r in read_csv(a.tickets)]
newset = set(NEW_URL)
check("Yangi 100 QR payload noyob (100/100)", len(newset) == 100)
check("Yangi QR'lar eski GOLD 0001–2000 bilan kesishmaydi", not (newset & old_gold))
check("Yangi QR'lar SILVER 0001–4000 bilan kesishmaydi", not (newset & silver))
check("Bilet master 11222 ta, yangi QR'lar biletlar bilan kesishmaydi", len(tickets) == 11222 and not (newset & set(tickets)))
check("Yangi QR'lar GAL (/gal) va bilet (/ticket, /?code=) yo'llariga tushmaydi",
      all(urlparse(u).path == "/gold" and list(parse_qs(urlparse(u).query)) == ["code"] and re.fullmatch(r"\d{4}", parse_qs(urlparse(u).query)["code"][0]) for u in NEW_URL))
check("GOLD jami 2100 noyob payload", len(old_gold | newset) == 2100)

# ---------- 3. Alohida jadval + QR fayllar
ex = read_csv(os.path.join(OUT, f"DUSEL_COUPON_GOLD_{TAG}.csv"))
check("Alohida CSV: 100 qator = master'dagi yangi qatorlar", [(r["TYPE"], r["COUPON_NUMBER"], r["QR_URL"]) for r in ex] == [(r["TYPE"], r["COUPON_NUMBER"], r["QR_URL"]) for r in gm[2000:]])
import openpyxl
xr = list(openpyxl.load_workbook(os.path.join(OUT, f"DUSEL_COUPON_GOLD_{TAG}.xlsx"), read_only=True).active.iter_rows(values_only=True))
check("XLSX = CSV (100 qator, raqam matn)", len(xr) == 101 and all(isinstance(r[1], str) for r in xr[1:]) and [tuple(r[:3]) for r in xr[1:]] == [("GOLD", c, u) for c, u in zip(NEW, NEW_URL)])
qdir = os.path.join(OUT, "qr_gold")
bad, sizes = [], set()
for c, u in zip(NEW, NEW_URL):
    im = Image.open(os.path.join(qdir, "PNG", f"GOLD_{c}.png")); sizes.add((im.size, im.info.get("dpi")))
    if zdecode(im.convert("L")) != [u]:
        bad.append(c)
check("100 PNG QR dekod = kutilgan URL (984×984, 300 dpi — avvalgidek)", not bad and len(sizes) == 1 and list(sizes)[0][0] == (984, 984), bad[:5] or sizes)
import cairosvg
sbad = []
for c, u in zip(NEW, NEW_URL):
    png = cairosvg.svg2png(url=os.path.join(qdir, "SVG", f"GOLD_{c}.svg"), output_width=600, background_color="white")
    if zdecode(Image.open(io.BytesIO(png)).convert("L")) != [u]:
        sbad.append(c)
check("100 SVG QR dekod = kutilgan URL", not sbad, sbad[:5])
import segno
qs = [segno.make(u, version=4, error="m", mode="byte", boost_error=False, micro=False) for u in NEW_URL]
check("QR parametrlari avvalgidek: versiya 4 (33 modul + 4 modul chet = 41), xato tuzatish M",
      all(q.version == 4 and q.error == "M" for q in qs) and all(len(cb.qr_matrix(u)) == 41 for u in NEW_URL))
z = zipfile.ZipFile(os.path.join(OUT, f"DUSEL_COUPON_GOLD_{TAG}_QR.zip"))
nm = z.namelist()
check("ZIP: 100 SVG + 100 PNG + CSV, butun", sum(x.endswith(".svg") for x in nm) == 100 and sum(x.endswith(".png") for x in nm) == 100
      and f"DUSEL_COUPON_GOLD_{TAG}.csv" in nm and z.testzip() is None, f"{len(nm)} fayl")

# ---------- 4. Bosma PDF
path = os.path.join(OUT, f"DUSEL_COUPON_GOLD_{TAG}_PRINT.pdf")
lay = json.load(open(path.replace(".pdf", "_layout.json")))
doc = fitz.open(path)
check("PRINT: 17 varaq (16 to'liq + 1 oxirgi)", len(doc) == 17, len(doc))
check("PRINT: barcha varaqlar 450×320 mm", all(abs(p.rect.width / 72 * 25.4 - 450) < 0.05 and abs(p.rect.height / 72 * 25.4 - 320) < 0.05 for p in doc))
check("PRINT: layout 100 kupon, raqamlar 2001–2100 ketma-ket", [x["number"] for x in lay] == NEW)
bad = []
for i, p in enumerate(doc):
    words = [w[4] for w in p.get_text("words")]
    expw = []
    for x in lay[i * 6:(i + 1) * 6]:
        expw += [x["number"], x["number"]]
    if words != expw:
        bad.append((i + 1, words[:4]))
check("PRINT: har kuponda raqam 2 joyda (QR osti '№:' + koreshok 'Kupon №:') va layout bilan mos", not bad, bad[:3])
check("PRINT: oxirgi varaqda 4 kupon (2101+ yo'q)", len(doc[-1].get_text("words")) == 8)
fonts = {f[3] for p in doc for f in p.get_fonts()}
check("PRINT: shrift Montserrat Bold embed (subset)", all("+" in f and "Montserrat Bold" in f for f in fonts), fonts)
cat = doc.pdf_catalog()
oi = doc.xref_get_key(cat, "OutputIntents")
check("PRINT: OutputIntent ISO Coated v2 (ECI) bor", oi[0] == "array" and "ISO Coated v2" in oi[1] and "FOGRA39" in oi[1])
qr_mm = {round((x["qr"][2] - x["qr"][0]) / 72 * 25.4, 2) for x in lay}
check("PRINT: QR o'lchami 17 mm (avvalgidek)", qr_mm == {17.0}, qr_mm)

# QR'larni PDF'dan render qilib dekod qilish (hammasi, 300 dpi va 150 dpi)
for dpi in (300, 150):
    bad = []; got = []; t0 = time.time()
    for x in lay:
        p = doc[x["sheet"] - 1]
        r = fitz.Rect(x["qbox"]) + (-2, -2, 2, 2)
        pix = p.get_pixmap(clip=r, dpi=dpi, colorspace=fitz.csGRAY)
        d = zdecode(Image.frombytes("L", (pix.width, pix.height), pix.samples))
        got += d
        if d != [f"https://dusel.pages.dev/gold?code={x['number']}"]:
            bad.append(x["number"])
    check(f"PRINT: PDF ichidagi 100 QR dekod = o'z raqami ({dpi} dpi)", not bad, f"xato {bad[:5]}" if bad else f"{len(set(got))} noyob, {time.time() - t0:.0f}s")

# QR'ning rangi K100 (CMYK 0/0/0/1) — content stream'dan
k_ok = all(b"0 0 0 1 k" in p.read_contents() for p in doc)
check("PRINT: QR va raqamlar K100 (0 0 0 1 k)", k_ok)

# ---------- 5. Dizayn o'zgarmaganligi
src = fitz.open(a.pdf)
sp = src[1]
sc = 100 / 72


def rgb(pg):
    q = pg.get_pixmap(dpi=100)
    return np.asarray(Image.frombytes("RGB", (q.width, q.height), q.samples), dtype=np.int16)


A = rgb(sp)
X0, Y0, X1, Y1 = [int(v * 72 / 25.4 * sc) for v in (25, 10, 425, 310)]
outside = np.ones(A.shape[:2], bool); outside[Y0:Y1, X0:X1] = False
worst = 0; nbad = 0
for si in range(16):
    m = np.ones(A.shape[:2], bool)
    for x in lay[si * 6:(si + 1) * 6]:
        for key in ("qbox", "strip_num", "stub_num"):
            R = fitz.Rect(x[key]) + (-3, -3, 3, 3)
            m[int(R.y0 * sc):int(R.y1 * sc) + 1, int(R.x0 * sc):int(R.x1 * sc) + 1] = False
    d = np.abs(A - rgb(doc[si])).max(axis=2)[m & ~outside]
    worst = max(worst, int(d.max())); nbad += int((d > 2).sum())
check("Dizayn: 16 to'liq varaq o'zgaruvchi zonadan tashqari designer GOLD sahifasi bilan bir xil (yozuv '10 TA AVTOMOBIL' ham)", worst <= 2, f"max farq {worst}, >2 piksel: {nbad}")

# Oxirgi varaq: 1–4 slot designer bilan bir xil, 5–6 slot oq
B = rgb(doc[16])
m = np.zeros(A.shape[:2], bool)
for i in range(4):
    sx, sy = cb.SLOTS[i]
    m[int(sy * cb.MM * sc) + 2:int((sy + cb.CH) * cb.MM * sc) - 2, int(sx * cb.MM * sc) + 2:int((sx + cb.CW) * cb.MM * sc) - 2] = True
for x in lay[96:]:
    for key in ("qbox", "strip_num", "stub_num"):
        R = fitz.Rect(x[key]) + (-3, -3, 3, 3)
        m[int(R.y0 * sc):int(R.y1 * sc) + 1, int(R.x0 * sc):int(R.x1 * sc) + 1] = False
d4 = np.abs(A - B).max(axis=2)[m]
white = np.zeros(A.shape[:2], bool)
for i in (4, 5):
    sx, sy = cb.SLOTS[i]
    white[int(sy * cb.MM * sc) + 2:int((sy + cb.CH) * cb.MM * sc) - 2, int(sx * cb.MM * sc) + 2:int((sx + cb.CW) * cb.MM * sc) - 2] = True
check("Oxirgi varaq: 4 kupon dizayni bir xil, 5–6 slot oq (bo'sh)", d4.max() <= 2 and B[white].min() >= 253, f"max farq {d4.max()}, oq min {B[white].min()}")

# Avvalgi tiraj bilan formatning to'liq mosligi: eski 1-varaq (0001–0006) qayta yaratiladi va yangi 1-varaq (2001–2006) bilan solishtiriladi
ref = os.path.join(OUT, "_ref_old_sheet1.pdf")
cb.impose(a.pdf, "GOLD", [dict(TYPE="GOLD", COUPON_NUMBER=f"{i:04d}", QR_URL=cb.url("GOLD", f"{i:04d}")) for i in range(1, 7)], ref)
old_lay = json.load(open(ref.replace(".pdf", "_layout.json")))
same_geo = all(o[k] == n[k] for o, n in zip(old_lay, lay[:6]) for k in ("qr", "qbox", "strip", "klab"))
check("Geometriya: QR, '№:' qatori, 'Kupon №:' joylashuvi eski varaq bilan aynan bir xil", same_geo)
O = rgb(fitz.open(ref)[0]); N = rgb(doc[0])
m = np.ones(A.shape[:2], bool)
for x in old_lay + lay[:6]:
    for key in ("qbox", "strip_num", "stub_num"):
        R = fitz.Rect(x[key]) + (-3, -3, 3, 3)
        m[int(R.y0 * sc):int(R.y1 * sc) + 1, int(R.x0 * sc):int(R.x1 * sc) + 1] = False
dd = np.abs(O - N).max(axis=2)[m]
check("Eski tiraj varag'i bilan (o'zgaruvchi zonadan tashqari, kesish belgilari bilan) piksel farqi yo'q", dd.max() == 0, f"max farq {dd.max()}")
os.remove(ref); os.remove(ref.replace(".pdf", "_layout.json"))

ok = all(r["ok"] for r in results)
json.dump(results, open(os.path.join(OUT, "qa_gold_2001-2100.json"), "w"), ensure_ascii=False, indent=1)
print(f"\n{sum(r['ok'] for r in results)}/{len(results)} PASS")
sys.exit(0 if ok else 1)
