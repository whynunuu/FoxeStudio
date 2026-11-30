"""
Updates multiyear_cache.json and foxe_full_state.json with full daily cash/transfer
and full detailed COGS & OPEX expenses for 2026 (Jan–Nov Live).
"""

import json
import os

def clean_num(val):
    if val is None:
        return 0.0
    if isinstance(val, (int, float)):
        return float(val)
    s = str(val).strip().replace("Rp", "").replace(".", "").replace(",", ".").replace(" ", "")
    try:
        return float(s)
    except:
        return 0.0

def build_daily(orders, iso_prefix):
    days_map = {}
    for o in orders:
        t = str(o.get("tanggal", ""))
        if not t.startswith(iso_prefix):
            continue
        parts = t.split("-")
        d = int(parts[2]) if len(parts) == 3 and parts[2].isdigit() else 1
        if d not in days_map:
            days_map[d] = {"cash": 0.0, "transfer": 0.0, "total": 0.0}
        c = float(clean_num(o.get("cash", 0)))
        tr = float(clean_num(o.get("transfer", 0)))
        tot = float(clean_num(o.get("total", 0)))
        if tot == 0.0 and (c + tr) > 0:
            tot = c + tr
        days_map[d]["cash"] += c
        days_map[d]["transfer"] += tr
        days_map[d]["total"] += tot
    
    daily_res = []
    for d in sorted(days_map.keys()):
        daily_res.append({
            "tgl": f"{iso_prefix}-{d:02d}",
            "day": d,
            "cash": round(days_map[d]["cash"]),
            "transfer": round(days_map[d]["transfer"]),
            "total": round(days_map[d]["total"])
        })
    return daily_res

def norm_exp(raw_list, iso_prefix):
    norm = []
    for e in raw_list:
        tgl = str(e.get("tanggal") or e.get("tgl") or f"{iso_prefix}-01")
        parts = tgl.split("-")
        d = int(parts[2]) if len(parts) == 3 and parts[2].isdigit() else 1
        desc = str(e.get("deskripsi") or e.get("desc") or "Pengeluaran").strip()
        jenis = str(e.get("jenis") or "OPEX").strip().upper()
        kat = str(e.get("kategori") or "Lainnya").strip()
        val = round(clean_num(e.get("nilai", 0)))
        norm.append({
            "tgl": tgl,
            "day": d,
            "desc": desc,
            "jenis": jenis,
            "kategori": kat,
            "nilai": val
        })
    return norm

def sync_multiyear_cache(state=None):
    """
    Synchronizes multiyear_cache.json and state['multiyearArsip']
    with the latest 2026 data up to November live.
    """
    my_path = "multiyear_cache.json"
    if not os.path.exists(my_path):
        print(f"[WARN] {my_path} tidak ditemukan.")
        return state

    with open(my_path, "r", encoding="utf-8") as f:
        my = json.load(f)

    if state is None:
        fs_path = "foxe_full_state.json"
        if not os.path.exists(fs_path):
            print(f"[WARN] {fs_path} tidak ditemukan.")
            return None
        with open(fs_path, "r", encoding="utf-8") as f:
            state = json.load(f)

    hc = {}
    if os.path.exists("historical_cache.json"):
        with open("historical_cache.json", "r", encoding="utf-8") as f:
            hc = json.load(f)

    nb = state.get("neracaByMonth", {})
    ho = hc.get("historicalOrders", [])
    so = state.get("orders", [])
    oo = state.get("oktoberLogOrder", {}).get("orders", [])
    if not oo:
        oo = [o for o in so if o.get("tanggal", "").startswith("2026-10-")]
    no = state.get("novemberLogOrder", {}).get("orders", [])
    if not no:
        no = [o for o in so if o.get("tanggal", "").startswith("2026-11-")]
    do = state.get("desemberLogOrder", {}).get("orders", [])
    if not do:
        do = [o for o in so if o.get("tanggal", "").startswith("2026-12-")]

    m_list = my["years"]["2026"]["months"]
    y_omz = 0
    y_cash = 0
    y_trf = 0
    y_cg = 0
    y_op = 0
    y_out = 0
    y_nt = 0

    for m_obj in m_list:
        m = m_obj["month"]
        iso = f"2026-{m:02d}"
        if m <= 8:
            raw_exp = nb.get(iso, {}).get("expenses", [])
            m_obj["expenses"] = norm_exp(raw_exp, iso)
            m_obj["daily"] = build_daily(ho, iso)
        elif m == 9:
            raw_exp = nb.get(iso, {}).get("expenses", [])
            m_obj["expenses"] = norm_exp(raw_exp, iso)
            m_obj["daily"] = build_daily(so, iso)
        elif m == 10:
            raw_exp = nb.get(iso, {}).get("expenses", [])
            m_obj["expenses"] = norm_exp(raw_exp, iso)
            m_obj["daily"] = build_daily(oo, iso)
            m_obj["omzet"] = sum(d["total"] for d in m_obj["daily"])
            m_obj["cash"] = sum(d["cash"] for d in m_obj["daily"])
            m_obj["transfer"] = sum(d["transfer"] for d in m_obj["daily"])
        elif m == 11:
            raw_exp = nb.get(iso, {}).get("expenses", [])
            m_obj["expenses"] = norm_exp(raw_exp, iso)
            m_obj["daily"] = build_daily(no, iso)
            m_obj["omzet"] = sum(d["total"] for d in m_obj["daily"])
            m_obj["cash"] = sum(d["cash"] for d in m_obj["daily"])
            m_obj["transfer"] = sum(d["transfer"] for d in m_obj["daily"])
        elif m == 12:
            raw_exp = nb.get(iso, {}).get("expenses", [])
            m_obj["expenses"] = norm_exp(raw_exp, iso)
            m_obj["daily"] = build_daily(do, iso)
            m_obj["omzet"] = sum(d["total"] for d in m_obj["daily"])
            m_obj["cash"] = sum(d["cash"] for d in m_obj["daily"])
            m_obj["transfer"] = sum(d["transfer"] for d in m_obj["daily"])
        else:
            m_obj["expenses"] = []
            m_obj["daily"] = []
            m_obj["omzet"] = 0
            m_obj["cash"] = 0
            m_obj["transfer"] = 0

        if m <= 12:
            cg = sum(e["nilai"] for e in m_obj["expenses"] if e["jenis"] == "COGS")
            op = sum(e["nilai"] for e in m_obj["expenses"] if e["jenis"] == "OPEX")
            outc = cg + op
            omz = m_obj["omzet"]
            nt = omz - outc
            mg = (nt / omz * 100.0) if omz > 0 else 0.0
            ads = sum(e["nilai"] for e in m_obj["expenses"] if e.get("kategori") == "Marketing / Ads / KOL" or "ads" in e.get("desc", "").lower() or "iklan" in e.get("desc", "").lower())

            m_obj["cogs"] = cg
            m_obj["opex"] = op
            m_obj["outcome"] = outc
            m_obj["nettProfit"] = nt
            m_obj["margin"] = round(mg, 2)
            m_obj["ads"] = ads

            y_omz += omz
            y_cash += m_obj["cash"]
            y_trf += m_obj["transfer"]
            y_cg += cg
            y_op += op
            y_out += outc
            y_nt += nt

    y_mg = (y_nt / y_omz * 100.0) if y_omz > 0 else 0.0
    my["years"]["2026"]["omzet"] = y_omz
    my["years"]["2026"]["cash"] = y_cash
    my["years"]["2026"]["transfer"] = y_trf
    my["years"]["2026"]["cogs"] = y_cg
    my["years"]["2026"]["opex"] = y_op
    my["years"]["2026"]["outcome"] = y_out
    my["years"]["2026"]["nettProfit"] = y_nt
    my["years"]["2026"]["margin"] = round(y_mg, 2)

    with open(my_path, "w", encoding="utf-8") as f:
        json.dump(my, f, ensure_ascii=False, indent=2)

    state["multiyearArsip"] = my
    return state

def main():
    print("Reading data sources...")
    with open("foxe_full_state.json", "r", encoding="utf-8") as f:
        fs = json.load(f)

    fs = sync_multiyear_cache(fs)
    with open("foxe_full_state.json", "w", encoding="utf-8") as f:
        json.dump(fs, f, ensure_ascii=False, indent=2)
    print("Multiyear cache & foxe_full_state.json successfully updated for 2026 (Jan–Des Live)!")

if __name__ == "__main__":
    main()
