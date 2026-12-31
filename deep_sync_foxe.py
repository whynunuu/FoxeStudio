"""
=============================================================================
Foxe Studio — Mesin Sinkronisasi & Integrasi Google Drive Utama
=============================================================================
Skrip utama yang mengorkestrasikan parser modular berbasis Smart Monthly Lifecycle:
- months_registry.json & month_lifecycle.py (FROZEN / CLOSING / ACTIVE / UPCOMING)
- closed_months_cache.json (cache permanen bulan tertutup >= 2026-09)
- historical_cache.json (cache permanen Jan–Ags 2026)
- parser_log_order.py (File 1)
- parser_schedule.py  (File 2 & Event Wisuda)
- parser_neraca.py    (File Neraca multi-tab)
Dan merakit hasilnya ke:
- foxe_full_state.json
- index.html & v2/index.html (via assemble_app.py)
=============================================================================
"""

import argparse
import datetime
import json
import os
import shutil
import subprocess
import sys
import time
import openpyxl
import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from month_lifecycle import (
    determine_active_month,
    load_closed_cache,
    load_registry,
    now_wib,
    resolve_month_states,
    save_closed_cache,
    save_registry,
)
from parser_historical import parse_historical_months
from parser_log_order import parse_log_order
from parser_neraca import parse_neraca
from parser_schedule import parse_month_pipeline

# Tetap pertahankan konstanta ID untuk kompatibilitas modul lain
LOG_ORDER_FILE_ID = "1tQGIdkwGn4jXwroiMkctmOuEPb_444CJ"
LOG_ORDER_OKT_FILE_ID = "1xibgfKWJZWmcwh9lxR9Dt7IkHyMi7b75"
SCHEDULE_SHEET_ID = "14UfXpQhjpRpKtMIwGtdihL0Bu_n5SJpu6vNcLjZ7A8I"
NERACA_SHEET_ID = "1dvnCNyfZI5z-12081XJjGCVLtMaQpUStYT61qU3orKM"
WISUDA_UIN_1SEP_FILE_ID = "10ombL-MWte-Gfh9aOkBoSqRAbrA7KiNc"
WISUDA_UIN_2SEP_FILE_ID = "1QAJ6bRYkpawktaQFSdrPXcTEou0e1RTQ"
WISUDA_UNSOED_8SEP_FILE_ID = "14zX-ykMTFlff29otmXIlNbl9dF5Eu1vL"
WISUDA_UNSOED_9SEP_FILE_ID = "17v-GjdUESuSWDFmduvweCzCe5Cg7QtNn"
SCHEDULE_OKT_SHEET_ID = "17QPAAhmPZqkomwajFhAw3JBmDyBFuklfNMqyVqlK484"
LOG_ORDER_NOV_FILE_ID = "1PzwR4Z_H_36ey4pD891XnhOS_AyYxlDK"
SCHEDULE_NOV_SHEET_ID = "1GthM8cXx2Rm-Qplpc4iYu-jP24JtO3EGDgd3nO5epYw"
WISUDA_3OKT_FILE_ID = "1sRILPoZD09Rm5aKn6tswNxvxOiRkSu4Z"
WISUDA_4OKT_FILE_ID = "1hDeuOh-6fnsP7vzWAl4HVwlYoEumu1hA"
LOG_ORDER_DES_FILE_ID = "1H2KsFGwYojpSuxaw3zzxZ6UZKhMAemdo"
SCHEDULE_DES_SHEET_ID = "1ce_o0xCIMfMl4V0tP2R3eQO93fIPR5uOH14RVX4JbgE"
WISUDA_15DES_FILE_ID = "1dhwxpLiBdJxknLkSUE-RjNTAX-n8gB_P"


def safe_save_content(dest_path, content_bytes):
    if not content_bytes or len(content_bytes) < 1000:
        print(f"[WARN] Konten unduhan untuk {dest_path} tidak valid. Memakai salinan lokal.")
        return dest_path

    base, ext = os.path.splitext(dest_path)
    try:
        with open(dest_path, "wb") as f:
            f.write(content_bytes)
        print(f"[OK] Berhasil mengunduh & memperbarui {dest_path} ({len(content_bytes)} bytes)")
        return dest_path
    except PermissionError:
        pass

    candidates = [
        f"{base}_live{ext}",
        f"{base}_temp{ext}",
        f"{base}_dl_{int(time.time())}{ext}",
    ]
    for c in candidates:
        try:
            with open(c, "wb") as f:
                f.write(content_bytes)
            print(f"[WARN] {dest_path} sedang dibuka Excel. Memakai {c} ({len(content_bytes)} bytes)")
            return c
        except PermissionError:
            continue

    print(f"[WARN] Semua target penulisan {dest_path} terkunci. Memakai salinan lokal.")
    return dest_path


def download_gdrive(file_id, dest_path):
    session = requests.Session()
    session.verify = False
    url = "https://drive.google.com/uc?export=download"
    try:
        res = session.get(url, params={"id": file_id, "confirm": "t"}, stream=True, timeout=30)
        token = None
        for k, v in res.cookies.items():
            if k.startswith("download_warning"):
                token = v
                break
        if token:
            res = session.get(url, params={"id": file_id, "confirm": token}, stream=True, timeout=30)
        return safe_save_content(dest_path, res.content)
    except Exception as e:
        print(f"[WARN] Gagal mengunduh {dest_path}: {e}. Memakai salinan lokal.")
        return dest_path


def download_gsheet(sheet_id, dest_path):
    url = f"https://docs.google.com/spreadsheets/d/{sheet_id}/export?format=xlsx"
    try:
        res = requests.get(url, verify=False, timeout=30)
        if res.status_code == 200 and len(res.content) > 1000:
            return safe_save_content(dest_path, res.content)
        print(f"[WARN] Tidak dapat mengunduh Google Sheet {sheet_id} (status {res.status_code}). Memakai salinan lokal.")
        return dest_path
    except Exception as e:
        print(f"[WARN] Gagal mengunduh {dest_path}: {e}. Memakai salinan lokal.")
        return dest_path


def _acquire_file(fid, dest_path, is_gsheet=True, bootstrap_only=False):
    if bootstrap_only and os.path.exists(dest_path) and os.path.getsize(dest_path) > 1000:
        print(f"[LOCAL] Bootstrap cache memakai salinan lokal {dest_path}")
        return dest_path
    if is_gsheet:
        return download_gsheet(fid, dest_path) or dest_path
    return download_gdrive(fid, dest_path) or dest_path


def _empty_neraca():
    return {"expenses": [], "detail": [], "summary": {}, "rosterGaji": [], "rosterSummary": {}}


def _ensure_operational_bonus_members(kpi_list):
    """Ensure Fadel & Fahme/Fame share the same Bonus Pool without daily KPI sheets."""
    items = [dict(k) for k in (kpi_list or [])]
    names = {str(k.get("nama", "")).strip().upper() for k in items}
    defaults = [
        ("FADEL", ("FADEL",), "kp_ops_fadel"),
        ("FAME", ("FAME", "FAHME"), "kp_ops_fame"),
    ]
    for nama, aliases, kid in defaults:
        if not any(a in names for a in aliases):
            items.append({
                "id": kid,
                "nama": nama,
                "role": "Tim Operasional",
                "hariDinilai": 0,
                "disiplin": 5.0,
                "akurasi": 5.0,
                "sop": 5.0,
                "client": 5.0,
                "produktivitas": 5.0,
                "referral": 0,
            })
            names.add(nama)
    return items


DEFAULT_TARGETS = [
    {"tier": 1, "omzet": 70000000, "persen": 0.05},
    {"tier": 2, "omzet": 85000000, "persen": 0.06},
    {"tier": 3, "omzet": 100000000, "persen": 0.07},
]

_NON_KPI_JOB_RE = ("backup", "back-up", "khusus", "marketing", "training")


def _canon_kpi_name(name):
    n = str(name or "").strip().upper()
    if n in ("FAME", "FAHME"):
        return "FAME"
    return n


def _compute_kpi_bonus_pool(kpi_list, omzet=0.0, targets=None):
    """Canonical Bonus Pool & per-member Bonus Cair (rounded to integer Rupiah)."""
    tgt_sorted = sorted(targets or DEFAULT_TARGETS, key=lambda t: float(t.get("omzet", 0) or 0))
    omz = float(omzet or 0)
    tier_aktif = None
    for t in tgt_sorted:
        if omz >= float(t.get("omzet", 0) or 0):
            tier_aktif = t
    pool = round(omz * float(tier_aktif.get("persen", 0) or 0)) if tier_aktif else 0
    if not kpi_list or pool <= 0:
        return pool, tier_aktif, {_canon_kpi_name(kp.get("nama")): 0 for kp in (kpi_list or [])}

    bobot = 1.0 / len(kpi_list)
    bonus_max = pool * bobot
    kpi_cair_map = {}
    for kp in kpi_list:
        nm = _canon_kpi_name(kp.get("nama"))
        basic = float(kp.get("disiplin", 0) or 0)
        in_job = (
            (
                float(kp.get("akurasi", 0) or 0)
                + float(kp.get("sop", 0) or 0)
                + float(kp.get("client", 0) or 0)
                + float(kp.get("produktivitas", 0) or 0)
            )
            / 4.0
        ) * 3.0
        total_kpi = basic + in_job + float(kp.get("referral", 0) or 0)
        kpi_cair_map[nm] = round(bonus_max * (total_kpi / 100.0))
    return pool, tier_aktif, kpi_cair_map


def _inject_kpi_into_roster(roster_list, kpi_list, omzet=0.0, targets=None):
    if not roster_list:
        return 0.0, 0.0
    _, _, kpi_cair_map = _compute_kpi_bonus_pool(kpi_list, omzet=omzet, targets=targets)
    assigned_kpi = set()

    for r in roster_list:
        tot_gaji = float(r.get("total_gaji", 0) or 0)
        job_l = str(r.get("job", "") or "").strip().lower()
        add = float(r.get("additional", 0) or 0)
        bon = float(r.get("bon", 0) or 0)
        bonus = float(r.get("bonus", 0) or 0)
        huk = float(r.get("hukuman", 0) or 0)

        # Skip non-eligible rows (zero salary, backup/khusus/marketing/training, or already settled in Excel col AM)
        if tot_gaji <= 0 or any(tag in job_l for tag in _NON_KPI_JOB_RE) or bonus > 0:
            r["bonus_kpi"] = 0.0
            r["thp"] = tot_gaji + add + bonus - huk - bon
            continue

        rn = _canon_kpi_name(r.get("nama"))
        matched_kpi = 0
        if rn in kpi_cair_map and rn not in assigned_kpi:
            matched_kpi = kpi_cair_map[rn]
            assigned_kpi.add(rn)

        r["bonus_kpi"] = float(matched_kpi)
        r["thp"] = tot_gaji + float(matched_kpi) + add + bonus - huk - bon

    return (
        sum(float(r.get("bonus_kpi", 0) or 0) for r in roster_list),
        sum(float(r.get("thp", 0) or 0) for r in roster_list),
    )


def _build_sept_wisuda_compat(pipeline_sep, events_meta):
    bookings = pipeline_sep.get("bookings", [])
    w_bookings = [b for b in bookings if b.get("kategori") != "Studio Reguler"]
    bd = pipeline_sep.get("breakdown", {})
    compat_bd = {}
    for ev in events_meta:
        k = ev.get("key")
        ev_stats = bd.get(k, {"sesi": 0, "nilai": 0.0})
        compat_bd[k] = {"sesi": ev_stats.get("sesi", 0), "nilai": ev_stats.get("nilai", 0.0)}
    return {
        "bookings": w_bookings,
        "total": len(w_bookings),
        "totalNilai": sum(b.get("harga", 0.0) for b in w_bookings),
        "totalDp": sum(b.get("dp", 0.0) for b in w_bookings),
        "breakdown": compat_bd,
    }


def run_integration(reparse_months=None, freeze_months=None, no_tg=False):
    print("==================================================")
    print("   FOXE STUDIO — SMART LIFECYCLE SYNC ENGINE      ")
    print("==================================================")
    now_local = datetime.datetime.now()
    now_iso = now_local.astimezone(datetime.timezone.utc).isoformat()
    sync_id = f"sy_{now_local.strftime('%Y%m%d-%H%M')}"
    print(f"Waktu mulai: {now_local.strftime('%Y-%m-%d %H:%M:%S')}")

    state_file = "foxe_full_state.json"
    state = {}
    if os.path.exists(state_file):
        try:
            with open(state_file, "r", encoding="utf-8") as f:
                state = json.load(f)
        except Exception as err:
            print(f"[WARN] Gagal membaca {state_file}: {err}. Mencoba backup...")
            bak_file = state_file + ".bak"
            if os.path.exists(bak_file):
                try:
                    with open(bak_file, "r", encoding="utf-8") as fb:
                        state = json.load(fb)
                    print("[OK] Berhasil pulihkan state dari backup.")
                except Exception as b_err:
                    print(f"[ERROR] Backup juga gagal: {b_err}")

    if "sync" not in state:
        state["sync"] = []

    if "multiyearArsip" not in state or not state["multiyearArsip"]:
        if os.path.exists("multiyear_cache.json"):
            try:
                with open("multiyear_cache.json", "r", encoding="utf-8") as mcf:
                    state["multiyearArsip"] = json.load(mcf)
                print("[OK] multiyearArsip dimuat dari multiyear_cache.json.")
            except Exception as e_mcf:
                print(f"[WARN] Gagal memuat multiyear_cache.json: {e_mcf}")

    current_sync = {
        "id": sync_id,
        "mulai": now_iso,
        "status": "berjalan",
        "ringkas": "Sinkronisasi Smart Lifecycle sedang berlangsung...",
    }
    state["sync"].insert(0, current_sync)
    with open(state_file, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)

    try:
        registry = load_registry()
        closed_cache = load_closed_cache()
        now_dt = now_wib(int(registry.get("timezone_offset_hours", 7) or 7))
        modes = resolve_month_states(
            registry,
            now_dt=now_dt,
            reparse_months=reparse_months,
            freeze_months=freeze_months,
        )

        print(f"\n[1/5] Smart Lifecycle Check (WIB: {now_dt.strftime('%Y-%m-%d %H:%M WIB')}):")
        print("      • 2026-01..2026-08 : FROZEN (historical_cache.json)")
        for entry in registry.get("months", []):
            if entry.get("cache_source") == "historical_cache.json":
                continue
            ym = entry["ym"]
            md = modes.get(ym, "future")
            cached_tag = " [cached]" if ym in closed_cache.get("months", {}) else " [bootstrap needed]"
            tag = cached_tag if md == "frozen" else ""
            print(f"      • {ym} ({entry.get('label', ym)}): {md.upper()}{tag}")

        # Cek bulan mana saja yang butuh Neraca / parse live
        month_entries = [
            e for e in registry.get("months", [])
            if e.get("cache_source") != "historical_cache.json"
        ]
        need_live_entries = [
            e for e in month_entries
            if modes.get(e["ym"]) not in ("frozen", "future")
            or (modes.get(e["ym"]) == "frozen" and e["ym"] not in closed_cache.get("months", {}))
        ]

        neraca_file = registry.get("neraca_file", "file_neraca.xlsx")
        neraca_sheet_id = registry.get("neraca_sheet_id", NERACA_SHEET_ID)
        nrc_sheets = set()
        if need_live_entries:
            print("\n[2/5] Mengunduh Neraca & sumber bulan non-frozen...")
            p_neraca = download_gsheet(neraca_sheet_id, neraca_file) or neraca_file
            wb_nrc = openpyxl.load_workbook(p_neraca, read_only=True)
            nrc_sheets = set(wb_nrc.sheetnames)
            wb_nrc.close()
        else:
            p_neraca = neraca_file
            print("\n[2/5] Semua bulan berstatus FROZEN & cached (0 download).")

        month_bundles = {}
        cache_dirty = False
        registry_dirty = False
        dl_count = 0

        for entry in month_entries:
            ym = entry["ym"]
            md = modes.get(ym, "future")
            if md == "future":
                continue

            if md == "frozen" and ym in closed_cache.get("months", {}):
                month_bundles[ym] = closed_cache["months"][ym]
                print(f"[CACHE] {ym} ({entry.get('label', ym)}) dimuat instan dari closed_months_cache.json [0 download].")
                continue

            bootstrap_only = (md == "frozen")
            print(f"\n[SYNC] Memproses {ym} ({entry.get('label', ym)}) [mode={md}]...")

            p_log = _acquire_file(
                entry["log_order_id"],
                entry["log_order_file"],
                is_gsheet=False,
                bootstrap_only=bootstrap_only,
            )
            if not bootstrap_only:
                dl_count += 1

            p_sch = _acquire_file(
                entry["schedule_id"],
                entry["schedule_file"],
                is_gsheet=True,
                bootstrap_only=bootstrap_only,
            )
            if not bootstrap_only:
                dl_count += 1

            ev_paths = []
            for ev in entry.get("events", []):
                p_ev = _acquire_file(
                    ev["id"],
                    ev["file"],
                    is_gsheet=True,
                    bootstrap_only=bootstrap_only,
                )
                if not bootstrap_only:
                    dl_count += 1
                ev_copy = dict(ev)
                ev_copy["file"] = p_ev
                ev_paths.append(ev_copy)

            res_lo = parse_log_order(p_log, bulan=ym)
            print(f"[OK] Log Order {ym}: {len(res_lo['orders'])} tx, {len(res_lo['shifts'])} shift, cutoff {res_lo['cutoff']}")

            res_pip = parse_month_pipeline(ym, p_sch, events=ev_paths)
            print(f"[OK] Schedule {ym}: {res_pip['totalBookings']} booking (Potensi Rp {res_pip['potentialOmzet']:,.0f}, Sisa Cash-In Rp {res_pip['remainingCashIn']:,.0f})")

            actual_shifts = {}
            for s in res_lo.get("shifts", []):
                nm = str(s.get("nama") or "").upper().strip()
                if nm:
                    actual_shifts[nm] = actual_shifts.get(nm, 0) + s.get("slot", 1)

            nrc_sheet_name = entry.get("neraca_sheet", "")
            if nrc_sheet_name and nrc_sheet_name in nrc_sheets:
                res_nrc = parse_neraca(p_neraca, sheet_name=nrc_sheet_name, actual_shifts=actual_shifts)
                print(f"[OK] Neraca '{nrc_sheet_name}': {len(res_nrc['expenses'])} pos biaya, {len(res_nrc['detail'])} mutasi, {len(res_nrc['rosterGaji'])} roster.")
            else:
                res_nrc = _empty_neraca()
                print(f"[INFO] Sheet '{nrc_sheet_name}' belum ada di Neraca (aman kosong Rp 0 sampai tim finance membuat tab).")

            bundle = {
                "ym": ym,
                "label": entry.get("label", ym),
                "logOrder": res_lo,
                "pipeline": res_pip,
                "neraca": res_nrc,
            }
            if ym == "2026-09":
                bundle["septemberWisuda"] = _build_sept_wisuda_compat(res_pip, entry.get("events", []))

            month_bundles[ym] = bundle

            if md in ("frozen", "auto_freeze") or (md == "reparse" and entry.get("status") == "frozen"):
                closed_cache.setdefault("months", {})[ym] = bundle
                cache_dirty = True
                print(f"[FREEZE] {ym} disegel ke closed_months_cache.json.")
                if md == "auto_freeze" or ym in (freeze_months or []):
                    entry["status"] = "frozen"
                    registry_dirty = True

        if cache_dirty:
            save_closed_cache(closed_cache)
            print("[OK] closed_months_cache.json diperbarui.")
        if registry_dirty:
            save_registry(registry)
            print("[OK] months_registry.json diperbarui (auto-freeze).")

        # STEP 3: Load cache historis Jan-Ags (< 0.01s)
        print("\n[3/5] Memuat data historis Jan–Ags & merakit state multi-bulan...")
        hist_res = parse_historical_months(p_neraca)
        state["historicalMonths"] = {str(k): v for k, v in hist_res.get("historicalMonths", {}).items()}

        neraca_by_month = {}
        roster_gaji_by_month = {}
        sch_by_month = dict(hist_res.get("scheduleByMonth", {}))
        log_order_by_month = {}
        pipeline_by_month = {}
        all_expenses = []

        # Jan–Ags Neraca & Roster
        for iso_key, nrc_data in hist_res.get("neracaByMonth", {}).items():
            neraca_by_month[iso_key] = nrc_data
            if nrc_data and "expenses" in nrc_data:
                all_expenses.extend(nrc_data["expenses"])
        for iso_key, rg_data in hist_res.get("rosterGajiByMonth", {}).items():
            roster_gaji_by_month[iso_key] = rg_data

        # Sep+ dari month_bundles
        for ym in sorted(month_bundles.keys()):
            b = month_bundles[ym]
            log_order_by_month[ym] = b["logOrder"]
            pipeline_by_month[ym] = b["pipeline"]
            sch_by_month[ym] = b["pipeline"].get("bookings", [])
            nrc = b.get("neraca") or _empty_neraca()
            neraca_by_month[ym] = nrc
            roster_gaji_by_month[ym] = nrc.get("rosterGaji", [])
            if nrc.get("expenses"):
                all_expenses.extend(nrc["expenses"])

        state["neracaByMonth"] = neraca_by_month
        state["rosterGajiByMonth"] = roster_gaji_by_month
        state["scheduleByMonth"] = sch_by_month
        state["logOrderByMonth"] = log_order_by_month
        state["pipelineByMonth"] = pipeline_by_month
        state["expenses"] = all_expenses

        # Compat aliases
        sep_bundle = month_bundles.get("2026-09", {})
        okt_bundle = month_bundles.get("2026-10", {})
        nov_bundle = month_bundles.get("2026-11", {})
        des_bundle = month_bundles.get("2026-12", {})

        res_f1 = sep_bundle.get("logOrder", {"orders": [], "shifts": [], "cashControl": [], "leads": [], "kpi": [], "cutoff": "2026-09-30"})
        res_f1_okt = okt_bundle.get("logOrder", {"orders": [], "shifts": [], "cashControl": [], "leads": [], "kpi": [], "cutoff": "2026-10-31"})
        res_f1_nov = nov_bundle.get("logOrder", {"orders": [], "shifts": [], "cashControl": [], "leads": [], "kpi": [], "cutoff": "2026-11-30"})
        res_f1_des = des_bundle.get("logOrder", {"orders": [], "shifts": [], "cashControl": [], "leads": [], "kpi": [], "cutoff": "2026-12-01"})

        state["oktoberLogOrder"] = res_f1_okt
        state["oktoberPipeline"] = okt_bundle.get("pipeline", {"bulan": "2026-10", "totalBookings": 0, "bookings": []})
        state["novemberLogOrder"] = res_f1_nov
        state["novemberPipeline"] = nov_bundle.get("pipeline", {"bulan": "2026-11", "totalBookings": 0, "bookings": []})
        state["desemberLogOrder"] = res_f1_des
        state["desemberPipeline"] = des_bundle.get("pipeline", {"bulan": "2026-12", "totalBookings": 0, "bookings": []})

        res_neraca_sep = sep_bundle.get("neraca") or _empty_neraca()
        state["neracaDetail"] = res_neraca_sep.get("detail", [])
        state["neracaSummary"] = res_neraca_sep.get("summary", {})
        state["rosterGaji"] = list(res_neraca_sep.get("rosterGaji", []))
        state["rosterSummary"] = dict(res_neraca_sep.get("rosterSummary", {}))

        # History months 2026
        if "history" not in state or not isinstance(state["history"], dict):
            state["history"] = {"months": []}
        h_2025 = [m for m in state["history"].get("months", []) if m.get("tahun") == 2025]
        h_2026 = []
        for m_idx in range(1, 9):
            m_val = state["historicalMonths"].get(str(m_idx)) or state["historicalMonths"].get(m_idx)
            if m_val:
                h_2026.append({"tahun": 2026, "no": m_idx, "omzet": m_val["omzet"]})

        for m_idx, ym in [(9, "2026-09"), (10, "2026-10"), (11, "2026-11"), (12, "2026-12")]:
            lo = log_order_by_month.get(ym, {})
            m_omz = sum(o.get("total", 0) for o in lo.get("orders", []) if str(o.get("tanggal", "")).startswith(f"{ym}-"))
            if ym == "2026-09" and m_omz == 0:
                m_omz = 118015000
            elif ym == "2026-10" and m_omz == 0:
                m_omz = 91695000
            if m_idx <= 11 or m_omz > 0:
                h_2026.append({"tahun": 2026, "no": m_idx, "omzet": m_omz})
        state["history"]["months"] = h_2025 + h_2026

        # STEP 4: Active Month Determination (Opsi A Smart Switch)
        active_ym = determine_active_month(registry, log_order_by_month, now_dt=now_dt)
        active_lo = log_order_by_month.get(active_ym, {})
        active_orders = active_lo.get("orders", [])
        active_days = [
            int(str(o["tanggal"]).split("-")[2])
            for o in active_orders
            if str(o.get("tanggal", "")).startswith(f"{active_ym}-") and float(o.get("total", 0) or 0) > 0
        ]
        cutoff_date = f"{active_ym}-{max(active_days):02d}" if active_days else f"{active_ym}-01"

        cfg = state.get("config", {})
        cfg["bulan"] = active_ym
        cfg["cutoff"] = cutoff_date
        cfg["status"] = "Progressive"
        if "targets" not in cfg:
            cfg["targets"] = [
                {"tier": 1, "omzet": 70000000, "persen": 0.05},
                {"tier": 2, "omzet": 85000000, "persen": 0.06},
                {"tier": 3, "omzet": 100000000, "persen": 0.07},
            ]
        state["config"] = cfg

        hist_orders = hist_res.get("historicalOrders", [])
        hist_shifts = hist_res.get("historicalShifts", [])
        all_orders = list(hist_orders)
        all_shifts = list(hist_shifts)
        all_cash_ctrl = []
        all_leads = []
        for ym in sorted(log_order_by_month.keys()):
            lo = log_order_by_month[ym]
            all_orders.extend(lo.get("orders", []))
            all_shifts.extend(lo.get("shifts", []))
            all_cash_ctrl.extend(lo.get("cashControl", []))
            if ym == "2026-09":
                all_leads.extend(lo.get("leads", []))
            else:
                all_leads.extend([l for l in lo.get("leads", []) if l.get("transaksi") or l.get("dp") or l.get("leads")])

        state["orders"] = all_orders
        state["shifts"] = all_shifts
        state["cashControl"] = all_cash_ctrl
        state["leads"] = all_leads

        # Pastikan setiap bulan dinilai di logOrderByMonth memuat 6 anggota KPI pool
        for ym, lo in log_order_by_month.items():
            ym_kpi = lo.get("kpi", [])
            if ym_kpi and any(k.get("hariDinilai", 0) > 0 for k in ym_kpi):
                lo["kpi"] = _ensure_operational_bonus_members(ym_kpi)
            else:
                lo["kpi"] = []

        # Pilih KPI terbaru yang sudah memiliki hariDinilai > 0
        selected_kpi = []
        for ym in sorted(log_order_by_month.keys(), reverse=True):
            if ym > active_ym:
                continue
            cand = log_order_by_month[ym].get("kpi", [])
            if cand and any(k.get("hariDinilai", 0) > 0 for k in cand):
                selected_kpi = cand
                break
        state["kpi"] = _ensure_operational_bonus_members(selected_kpi) if selected_kpi else []

        # Injeksi KPI per bulan menggunakan KPI & omzet bulan tersebut (anti-cross-month & anti-double-count)
        targets_cfg = cfg.get("targets") or DEFAULT_TARGETS
        for ym, rg_list in roster_gaji_by_month.items():
            if ym >= "2026-09" and rg_list:
                lo = log_order_by_month.get(ym, {})
                ym_kpi = lo.get("kpi", [])
                ym_omzet = sum(
                    float(o.get("total", 0) or 0)
                    for o in lo.get("orders", [])
                    if str(o.get("tanggal", "")).startswith(f"{ym}-")
                )
                if ym == "2026-09" and ym_omzet == 0:
                    ym_omzet = 118015000.0
                elif ym == "2026-10" and ym_omzet == 0:
                    ym_omzet = 91695000.0
                ym_bkpi, ym_thp = _inject_kpi_into_roster(rg_list, ym_kpi, omzet=ym_omzet, targets=targets_cfg)
                if ym in neraca_by_month and isinstance(neraca_by_month[ym], dict):
                    nrc_sum = neraca_by_month[ym].setdefault("rosterSummary", {})
                    nrc_sum["total_bonus_kpi"] = ym_bkpi
                    nrc_sum["grand_total_thp"] = ym_thp

        # Injeksi compat rosterGaji (September 2026) memakai KPI & omzet September sendiri
        sep_lo = log_order_by_month.get("2026-09", {})
        sep_omzet = sum(
            float(o.get("total", 0) or 0)
            for o in sep_lo.get("orders", [])
            if str(o.get("tanggal", "")).startswith("2026-09-")
        ) or 118015000.0
        tot_bkpi, tot_thp = _inject_kpi_into_roster(
            state["rosterGaji"], sep_lo.get("kpi", []), omzet=sep_omzet, targets=targets_cfg
        )
        if state["rosterGaji"] and "rosterSummary" in state:
            state["rosterSummary"]["total_bonus_kpi"] = tot_bkpi
            state["rosterSummary"]["grand_total_thp"] = tot_thp

        state["baseline"] = state.get("baseline", {"label": "September 2025", "omzet": 88000000, "net": 35000000})
        state["ads"] = state.get("ads", {})
        state["adsByMonth"] = state.get("adsByMonth", {})
        state["marketingCalendar"] = state.get("marketingCalendar", [])

        sept_bk = sch_by_month.get("2026-09", [])
        state["schedule"] = {
            "bulan": "2026-09",
            "sumber": "Schedule Terpadu September 2026 (Studio Reguler + Wisuda UIN & UNSOED)",
            "lgPerOrang": 25000,
            "bookings": sept_bk if sept_bk else state.get("schedule", {}).get("bookings", []),
            "septemberWisuda": sep_bundle.get("septemberWisuda", state.get("schedule", {}).get("septemberWisuda", {})),
        }

        state["activeLifecycle"] = {
            "activeMonth": active_ym,
            "modes": modes,
            "frozenMonths": sorted([ym for ym, md in modes.items() if md in ("frozen", "auto_freeze")]),
            "graceWindowDays": int(registry.get("grace_window_days", 7) or 7),
            "evaluatedAtWib": now_dt.isoformat(),
        }

        state["gdrive"] = {
            "file1_id": LOG_ORDER_FILE_ID,
            "file1_okt_id": LOG_ORDER_OKT_FILE_ID,
            "file2_id": SCHEDULE_SHEET_ID,
            "file_neraca_id": NERACA_SHEET_ID,
            "file2_okt_id": SCHEDULE_OKT_SHEET_ID,
            "wisuda_3okt_id": WISUDA_3OKT_FILE_ID,
            "wisuda_4okt_id": WISUDA_4OKT_FILE_ID,
            "wisuda_uin_1sep_id": WISUDA_UIN_1SEP_FILE_ID,
            "wisuda_uin_2sep_id": WISUDA_UIN_2SEP_FILE_ID,
            "wisuda_unsoed_8sep_id": WISUDA_UNSOED_8SEP_FILE_ID,
            "wisuda_unsoed_9sep_id": WISUDA_UNSOED_9SEP_FILE_ID,
            "file1_nov_id": LOG_ORDER_NOV_FILE_ID,
            "file2_nov_id": SCHEDULE_NOV_SHEET_ID,
            "file1_des_id": LOG_ORDER_DES_FILE_ID,
            "file2_des_id": SCHEDULE_DES_SHEET_ID,
            "wisuda_15des_id": WISUDA_15DES_FILE_ID,
            "last_sync": now_dt.astimezone(datetime.timezone.utc).isoformat(),
        }

        # Sinkronkan Multiyear Cache (Jan–Des 2026)
        try:
            from update_multiyear_2026 import sync_multiyear_cache
            state = sync_multiyear_cache(state) or state
            print("[OK] multiyearArsip & multiyear_cache.json disinkronkan (Jan–Des 2026).")
        except Exception as my_err:
            print(f"[WARN] Gagal sinkron multiyear: {my_err}")

        frozen_cnt = len(state["activeLifecycle"]["frozenMonths"])
        des_bk_cnt = state["desemberPipeline"].get("totalBookings", 0)
        current_sync["status"] = "sukses"
        current_sync["ringkas"] = (
            f"Smart Sync OK [{active_ym}]: {len(active_orders)} order aktif (cutoff {cutoff_date}), "
            f"{des_bk_cnt} pipeline Des, {frozen_cnt} bulan frozen dari cache ({dl_count} file live diunduh)."
        )

        # Rekonsiliasi Leads CRM
        try:
            from agentic_lead_engine import AgenticLeadEngine
            lead_engine = AgenticLeadEngine()
            lead_engine.state = state
            clean_res = lead_engine.reconcile_and_clean_leads()
            print(f"[OK] Rekonsiliasi Leads CRM berhasil ({clean_res.get('total_cleaned', 0)} leads diperbarui di leads_vault.json).")
        except Exception as l_err:
            print(f"[WARN] Rekonsiliasi Leads CRM dilewati: {l_err}")

        print("\n[4/5] Menyimpan state dan merender artefak...")
        try:
            if os.path.exists(state_file):
                shutil.copy2(state_file, state_file + ".bak")
            with open(state_file + ".tmp", "w", encoding="utf-8") as f:
                json.dump(state, f, ensure_ascii=False, indent=2)
            os.replace(state_file + ".tmp", state_file)
            if os.path.exists("/opt/rag-stack/"):
                shutil.copy2(state_file, "/opt/rag-stack/foxe_full_state.json")
            print("[OK] foxe_full_state.json tersimpan atomic dan disinkronkan.")
        except Exception as e_save:
            print(f"[ERROR] Gagal atomic save: {e_save}")
            with open(state_file, "w", encoding="utf-8") as f:
                json.dump(state, f, ensure_ascii=False, indent=2)

        subprocess.run([sys.executable, "assemble_app.py"], check=True)
        print("[OK] index.html & v2/index.html berhasil dirakit ulang!")

        for c_id in [
            "a6e12579-a5c3-4902-b644-cd0292034410",
            "a9b8acb9-5ee7-437b-8fa7-362a5c8bfb84",
            "a202e1d1-7772-49fd-ab2a-7c3772959edd",
            "b33216a3-0a5f-4df8-aff3-aeef2408089b",
            "cab0ebc5-5150-4303-bbe6-c97db01a1692",
        ]:
            art_dir = os.path.join(r"C:\Users\ASUS\.gemini\antigravity\brain", c_id)
            if os.path.exists(art_dir):
                try:
                    target_file = os.path.join(art_dir, "foxe_studio_keuangan.html")
                    shutil.copy("index.html", target_file)
                    print(f"[OK] Artifact disalin ke: {target_file}")
                except Exception as copy_err:
                    print(f"[WARN] Lewati salin artifact ke {c_id}: {copy_err}")

        print("\n[5/5] Finalisasi & Telegram...")
        if not no_tg and "--no-tg" not in sys.argv and "--silent" not in sys.argv:
            try:
                from telegram_notifier import build_summary_message, send_telegram_message
                tg_msg = build_summary_message(state)
                send_telegram_message(tg_msg)
            except Exception as tg_err:
                print(f"[WARN] Gagal kirim notifikasi Telegram: {tg_err}")
        else:
            print("[INFO] Notifikasi Telegram dilewati (mode silent).")

        print("\n==================================================")
        print("   SMART LIFECYCLE SYNC BERHASIL LENGKAP!        ")
        print("==================================================")
    except Exception as e:
        print(f"\n[ERROR] Sinkronisasi terputus: {e}", file=sys.stderr)
        current_sync["status"] = "gagal"
        current_sync["ringkas"] = f"Gagal di tengah proses: {str(e)}"
        with open(state_file, "w", encoding="utf-8") as f:
            json.dump(state, f, ensure_ascii=False, indent=2)
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Foxe Studio Smart Lifecycle Sync Engine")
    parser.add_argument("--no-tg", "--silent", action="store_true", dest="no_tg", help="Skip Telegram notification")
    parser.add_argument("--reparse", action="append", default=[], metavar="YYYY-MM", help="Force re-download & re-parse month")
    parser.add_argument("--freeze", action="append", default=[], metavar="YYYY-MM", help="Freeze month into cache")
    args, _ = parser.parse_known_args()
    run_integration(reparse_months=args.reparse, freeze_months=args.freeze, no_tg=args.no_tg)
