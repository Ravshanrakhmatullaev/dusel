#!/usr/bin/env python3
"""
DUSEL — qo'shimcha GOLD kuponlar 2001–2100 (100 dona), 10.12.2026.

Avvalgi GOLD (0001–2000) bilan aynan bir xil format: coupon_build.py dagi o'sha funksiyalar
(QR v4-M 17 mm, Montserrat Bold, K100, 450×320 mm list, 6 × 200×100 mm, kesish belgilari, ISO Coated v2 OutputIntent).
Dizayn manbasi — dizaynerning kupon_silver_va_gold.pdf fayli (2-sahifa GOLD), o'zgarishsiz.

coupon_build.py ga tegilmaydi: u 0001–2000 tirajini qayta yaratadi; bu skript faqat yangi 100 tani chiqaradi.

Ishlatish:
  python coupon_build_gold_extra.py --pdf kupon_silver_va_gold.pdf --out out_extra [--append-master]
"""
import argparse, csv, io, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import coupon_build as cb  # noqa: E402

T, FIRST, LAST = "GOLD", 2001, 2100
TAG = f"{FIRST}-{LAST}"
MASTER = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "master", "DUSEL_COUPON_GOLD_MASTER.csv")


def rows():
    return [dict(TYPE=T, COUPON_NUMBER=f"{i:04d}", QR_URL=cb.url(T, f"{i:04d}")) for i in range(FIRST, LAST + 1)]


def write_tables(out, data):
    p = os.path.join(out, f"DUSEL_COUPON_GOLD_{TAG}.csv")
    with open(p, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=["TYPE", "COUPON_NUMBER", "QR_URL"])
        w.writeheader()
        w.writerows(data)
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment
    wb = Workbook()
    ws = wb.active
    ws.title = T
    ws.append(["TYPE", "COUPON_NUMBER", "QR_URL"])
    for r in data:
        ws.append([r["TYPE"], r["COUPON_NUMBER"], r["QR_URL"]])
    for c in ws["B"]:
        c.number_format = "@"
    for c in ws[1]:
        c.font, c.fill, c.alignment = Font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor="C9A227"), Alignment(horizontal="center")
    ws.column_dimensions["A"].width, ws.column_dimensions["B"].width, ws.column_dimensions["C"].width = 10, 16, 58
    ws.freeze_panes = "A2"
    wb.save(os.path.join(out, f"DUSEL_COUPON_GOLD_{TAG}.xlsx"))
    return p


def qr_package(out, data):
    """coupon_build.qr_files bilan bir xil SVG/PNG; ZIP nomi va ichidagi CSV — faqat yangi 100 ta."""
    import shutil, zipfile
    tmp = os.path.join(out, "_qr_tmp")
    os.makedirs(tmp, exist_ok=True)
    shutil.copy(os.path.join(out, f"DUSEL_COUPON_GOLD_{TAG}.csv"), os.path.join(tmp, f"DUSEL_COUPON_{T}_MASTER.csv"))
    cb.qr_files(tmp, {T: data})
    src_zip = os.path.join(tmp, f"DUSEL_COUPON_{T}_QR.zip")
    dst_zip = os.path.join(out, f"DUSEL_COUPON_GOLD_{TAG}_QR.zip")
    with zipfile.ZipFile(src_zip) as zi, zipfile.ZipFile(dst_zip, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zo:
        for n in zi.namelist():
            name = f"DUSEL_COUPON_GOLD_{TAG}.csv" if n.endswith("_MASTER.csv") else n
            zo.writestr(name, zi.read(n))
    shutil.move(os.path.join(tmp, "qr_gold"), os.path.join(out, "qr_gold"))
    shutil.rmtree(tmp)


def append_master(data):
    raw = open(MASTER, "rb").read()
    assert raw.startswith(b"\xef\xbb\xbf") and raw.endswith(b"\r\n")
    old = list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))))
    nums = [r["COUPON_NUMBER"] for r in old]
    if nums[-1] == f"{LAST:04d}":
        print("master: allaqachon 2100 gacha — o'zgartirilmadi")
        return
    assert nums == [f"{i:04d}" for i in range(1, FIRST)], "master kutilgan 0001–2000 emas"
    add = "".join(f"{r['TYPE']},{r['COUPON_NUMBER']},{r['QR_URL']}\r\n" for r in data).encode()
    open(MASTER, "wb").write(raw + add)
    print("master: +", len(data), "qator")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdf", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--append-master", action="store_true")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    data = rows()
    write_tables(a.out, data)
    qr_package(a.out, data)
    cb.impose(a.pdf, T, data, os.path.join(a.out, f"DUSEL_COUPON_GOLD_{TAG}_PRINT.pdf"))
    if a.append_master:
        append_master(data)


if __name__ == "__main__":
    main()
