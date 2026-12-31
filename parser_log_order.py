"""
=============================================================================
Foxe Studio — Parser Log Order (File 1)
=============================================================================
Parser khusus untuk mengurai data dari buku kerja 'file1.xlsm' (Log Order).
Membaca sheet 1 s.d. 31 (setiap tanggal di bulan September 2026):
1. Tabel Transaksi Pembayaran (Cash, Transfer, DP, Pelunasan, Admin, Fotografer)
2. Shift Roster Crew (Admin 1/2, Fotografer 1/2 — 1 slot = 1 shift)
3. Kontrol Kas Harian (Pendapatan Tunai & pengeluaran kas kecil)
4. Leads & Funnel Marketing (Leads, Total DP, Sesi Foto, Transaksi Harian)
5. Nilai Evaluasi KPI Harian (Skala 1-5: Disiplin, Akurasi, SOP, Client, Produktivitas)
=============================================================================
"""

import datetime
import openpyxl

def dnum(v):
    if v is None:
        return 0.0
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip().replace("Rp", "").replace(".", "").replace(",", ".").replace(" ", "")
    if not s or s == "-":
        return 0.0
    try:
        return float(s)
    except:
        return 0.0

import re

def str_date(v, default_year="2026"):
    if isinstance(v, (datetime.date, datetime.datetime)):
        return v.strftime("%Y-%m-%d")
    s = str(v or "").strip()
    if not s:
        return None
    # match patterns like "6 okt", "6 oktober", "06 okt 2026"
    m = re.match(r'^(\d{1,2})\s+([a-zA-Z]+)(?:\s+(\d{4}))?$', s)
    if m:
        day_num = int(m.group(1))
        mon_str = m.group(2).lower()
        yr = m.group(3) or default_year
        month_map = {
            "jan": 1, "januari": 1, "feb": 2, "februari": 2, "mar": 3, "maret": 3,
            "apr": 4, "april": 4, "mei": 5, "jun": 6, "juni": 6, "jul": 7, "juli": 7,
            "ags": 8, "agt": 8, "agustus": 8, "sep": 9, "september": 9,
            "okt": 10, "oktober": 10, "nov": 11, "november": 11, "des": 12, "desember": 12
        }
        if mon_str in month_map:
            return f"{yr}-{month_map[mon_str]:02d}-{day_num:02d}"
    return s[:10] if s else None

def npak(p):
    s = str(p or "").strip()
    if s.lower() == "photo fox":
        return "Photofox"
    if s.lower().startswith("pass photo"):
        return "Pas Foto"
    return s

def parse_log_order(filepath="file1.xlsm", bulan="2026-09"):
    wb = openpyxl.load_workbook(filepath, data_only=True)
    
    orders = []
    shifts = []
    cash_control = []
    leads_list = []
    kpi_daily_map = {} # nama_crew -> {disiplin: [], akurasi: [], sop: [], client: [], produktivitas: []}
    
    order_idx = 1
    shift_idx = 1
    lead_idx = 1
    
    for day in range(1, 32):
        sname = str(day)
        if sname not in wb.sheetnames:
            continue
        ws = wb[sname]
        tgl_str = f"{bulan}-{day:02d}"
        
        rows = list(ws.iter_rows(values_only=True))
        if not rows:
            continue
            
        # 1. Parsing Tabel Transaksi
        in_tx = False
        for r in rows:
            is_header = False
            if len(r) > 3 and str(r[2] or "").strip().lower() == "nama" and str(r[3] or "").strip().lower() == "paket":
                is_header = True
            elif len(r) > 2 and str(r[1] or "").strip().lower() in ["no", "no."] and str(r[2] or "").strip().lower() == "nama":
                is_header = True
            elif len(r) > 2 and str(r[2] or "").strip().lower() == "nama" and any(str(x or "").strip().lower() == "paket" for x in r):
                is_header = True

            if is_header:
                in_tx = True
                continue
            if in_tx:
                col1 = str(r[1] or "").strip().lower()
                col2 = str(r[2] or "").strip()
                if col1 == "keterangan" or col2.lower() == "pendapatan tunai" or col2.lower() == "keterangan":
                    in_tx = False
                    continue
                if col2 and col2.lower() not in ["nama", "pendapatan tunai", "none", "keterangan", "-", ""]:
                    paket = npak(r[3])
                    tgl_foto = None
                    if len(r) > 5 and r[5]:
                        tgl_foto = str_date(r[5])
                    cash = dnum(r[6]) if len(r) > 6 else 0.0
                    transfer = dnum(r[7]) if len(r) > 7 else 0.0
                    pembayaran = str(r[8] or "").strip() if len(r) > 8 and r[8] else ""
                    admin = str(r[11] or "").strip().upper() if len(r) > 11 and r[11] else ""
                    fotografer = str(r[12] or "").strip().upper() if len(r) > 12 and r[12] else ""
                    
                    # Abaikan baris dummy kosong tanpa uang masuk di luar hari aktif
                    if cash == 0 and transfer == 0 and not paket and not tgl_foto:
                        continue
                    if col2.lower() in ["fadel", "saka", "adif", "penthil"] and cash == 0 and transfer == 0 and not paket:
                        continue
                    
                    orders.append({
                        "id": f"or_{order_idx}",
                        "tanggal": tgl_str,
                        "client": col2,
                        "paket": paket,
                        "tanggalFoto": tgl_foto,
                        "cash": cash,
                        "transfer": transfer,
                        "total": cash + transfer,
                        "pembayaran": pembayaran,
                        "admin": admin if admin != "BELUM DIISI" else "",
                        "fotografer": fotografer if fotografer != "BELUM DIISI" else ""
                    })
                    order_idx += 1
        
        # 2. Parsing Kas Harian & Shift Roster
        day_shifts_found = 0
        for r in rows:
            if len(r) > 2 and str(r[2] or "").strip() == "Pendapatan Tunai":
                val = dnum(r[3]) if len(r) > 3 else 0.0
                cash_control.append({
                    "id": f"cc_{tgl_str}",
                    "tanggal": tgl_str,
                    "nilai": val
                })
            # Kolom N & O (index 13 & 14): Admin 1, Admin 2, Fotografer 1, Fotografer 2
            if len(r) > 14 and str(r[13] or "").strip().startswith(("Admin", "Fotografer")):
                crew = str(r[14] or "").strip().upper()
                if crew and crew != "NAMA":
                    shifts.append({
                        "id": f"sh_{shift_idx}",
                        "tanggal": tgl_str,
                        "nama": crew,
                        "slot": 1
                    })
                    shift_idx += 1
                    day_shifts_found += 1
                    
        # Fallback roster shift jika tabel shift kolom N/O kosong tapi ada transaksi aktif
        if day_shifts_found == 0 and any(o["tanggal"] == tgl_str for o in orders):
            day_crew = set()
            for o in orders:
                if o["tanggal"] == tgl_str:
                    if o.get("admin") and o["admin"] not in ["BELUM DIISI", "-", ""]:
                        day_crew.add(o["admin"].strip().upper())
                    if o.get("fotografer") and o["fotografer"] not in ["BELUM DIISI", "-", ""]:
                        day_crew.add(o["fotografer"].strip().upper())
            for c_nm in sorted(day_crew):
                shifts.append({
                    "id": f"sh_{shift_idx}",
                    "tanggal": tgl_str,
                    "nama": c_nm,
                    "slot": 1
                })
                shift_idx += 1
                    
        # 3. Parsing Leads & Funnel (Kolom K & M: index 10 & 12)
        day_leads = None
        day_dp = None
        day_sesi = None
        day_tx = None
        for r in rows:
            if len(r) > 12:
                k11 = str(r[10] or "").strip()
                if k11 == "Leads":
                    day_leads = dnum(r[12])
                elif k11 == "Total DP":
                    day_dp = dnum(r[12])
                elif k11 == "Sesi Foto":
                    day_sesi = dnum(r[12])
                elif k11 == "Jumlah Transaksi Harian":
                    day_tx = dnum(r[12])
        if day_leads is not None or day_dp is not None:
            leads_list.append({
                "id": f"ld_{lead_idx}",
                "tanggal": tgl_str,
                "leads": day_leads,
                "dp": day_dp,
                "sesiFoto": day_sesi,
                "transaksi": day_tx
            })
            lead_idx += 1

        # 4. Parsing KPI Harian Skala 1-5 (Kolom K s.d. P)
        in_kpi = False
        for r in rows:
            if len(r) > 10 and str(r[10] or "").strip().startswith("KPI HARIAN"):
                in_kpi = True
                continue
            if in_kpi:
                if len(r) > 10 and str(r[10] or "").strip() == "Nama":
                    continue
                if len(r) > 10 and not r[10]:
                    in_kpi = False
                    continue
                c_nama = str(r[10] or "").strip().upper() if len(r) > 10 else ""
                if c_nama and c_nama not in ["NAMA", "SKALA"]:
                    if c_nama not in kpi_daily_map:
                        kpi_daily_map[c_nama] = {
                            "disiplin": [], "akurasi": [], "sop": [], "client": [], "produktivitas": []
                        }
                    if len(r) > 11 and r[11] is not None: kpi_daily_map[c_nama]["disiplin"].append(dnum(r[11]))
                    if len(r) > 12 and r[12] is not None: kpi_daily_map[c_nama]["akurasi"].append(dnum(r[12]))
                    if len(r) > 13 and r[13] is not None: kpi_daily_map[c_nama]["sop"].append(dnum(r[13]))
                    if len(r) > 14 and r[14] is not None: kpi_daily_map[c_nama]["client"].append(dnum(r[14]))
                    if len(r) > 15 and r[15] is not None: kpi_daily_map[c_nama]["produktivitas"].append(dnum(r[15]))

    wb.close()
    
    # Agregasi KPI Bulanan — hanya keluarkan baris jika ada penilaian harian nyata
    kpi_roles = {
        "ADIF": "Fotografer 1",
        "AMEL": "Admin 2",
        "INDAH": "Admin 1",
        "SAKA": "Fotografer 2"
    }
    kpi_aggregated = []
    if kpi_daily_map:
        for kp_idx, name in enumerate(["ADIF", "AMEL", "INDAH", "SAKA"], 1):
            scores = kpi_daily_map.get(name, {})
            hari_dinilai = len(scores.get("disiplin", []))
            if hari_dinilai <= 0:
                continue
            avg_s = lambda lst: round(sum(lst)/len(lst), 2) if lst else 0.0
            kpi_aggregated.append({
                "id": f"kp_{kp_idx}",
                "nama": name,
                "role": kpi_roles.get(name, "Crew"),
                "hariDinilai": hari_dinilai,
                "disiplin": avg_s(scores.get("disiplin", [])),
                "akurasi": avg_s(scores.get("akurasi", [])),
                "sop": avg_s(scores.get("sop", [])),
                "client": avg_s(scores.get("client", [])),
                "produktivitas": avg_s(scores.get("produktivitas", [])),
                "referral": 0
            })

    # Hitung tanggal aktif terakhir di bulan berjalan
    active_days = set()
    for o in orders:
        if o["total"] > 0 and o["tanggal"].startswith(f"{bulan}-"):
            d = int(o["tanggal"].split("-")[2])
            if d <= 31:
                active_days.add(d)
    latest_active_day = max(active_days) if active_days else 1
    cutoff_str = f"{bulan}-{latest_active_day:02d}"

    return {
        "orders": orders,
        "shifts": shifts,
        "cashControl": cash_control,
        "leads": leads_list,
        "kpi": kpi_aggregated,
        "kpi_raw": kpi_daily_map,
        "cutoff": cutoff_str,
        "hariBerjalan": latest_active_day
    }

if __name__ == "__main__":
    res = parse_log_order()
    print(f"Hasil Parser Log Order: {len(res['orders'])} order, Cut-off: {res['cutoff']}, {len(res['shifts'])} shift, {len(res['cashControl'])} kontrol kas, {len(res['leads'])} lead.")
