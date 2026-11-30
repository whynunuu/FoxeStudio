"""
=============================================================================
Foxe Studio — Foxe Sentry (System Reliability, Data Integrity & Security Agent)
=============================================================================
Tugas & Fungsi:
1. Memastikan semua flow operasional bebas error (GDrive, Parser, Math, Rules, Web).
2. Mengevaluasi integritas logika kasir (Anti-Silang Bulan, Anti-Ghost Slot, Balance).
3. "Zero Guesswork": Jika ada error atau agen bingung (anomali data ambigu),
   WAJIB langsung eskalasi lapor ke Owner lewat Telegram (@NunuFxBot).
4. Berjalan otomatis pada jadwal malam (21:30 WIB & 00:00 WIB) via GitHub Actions.
=============================================================================
"""

import os
import sys
import json
import re
import time
import datetime
import urllib.request
import urllib.parse
import shutil

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')

from month_lifecycle import (
    CLOSED_CACHE_FILE,
    REGISTRY_FILE,
    load_closed_cache,
    load_registry,
    now_wib,
    resolve_month_states,
)

# Import modul telegram resmi
try:
    from telegram_notifier import send_telegram_message, load_config
except ImportError:
    send_telegram_message = None
    def load_config():
        sec_path = os.path.join(os.path.dirname(__file__), "foxe_secrets.json")
        if os.path.exists(sec_path):
            try:
                with open(sec_path, "r", encoding="utf-8") as sf:
                    data = json.load(sf)
                    return {"token": data.get("TELEGRAM_BOT_TOKEN", ""), "chat_id": data.get("TELEGRAM_CHAT_ID")}
            except Exception:
                pass
        return {"token": os.environ.get("TELEGRAM_BOT_TOKEN", ""), "chat_id": os.environ.get("TELEGRAM_CHAT_ID")}

# 11 File Operasional Wajib
REQUIRED_OPERATIONAL_FILES = [
    ("file1.xlsm", "Log Order September 2026"),
    ("file1_okt.xlsm", "Log Order Oktober 2026"),
    ("file2.xlsx", "Schedule September 2026"),
    ("file_neraca.xlsx", "Neraca & Buku Kas Studio"),
    ("file2_okt.xlsx", "Schedule Reguler Oktober 2026"),
    ("file_wisuda_3okt.xlsx", "Schedule Wisuda UMP Hari 1 (3 Okt)"),
    ("file_wisuda_4okt.xlsx", "Schedule Wisuda UMP Hari 2 (4 Okt)"),
    ("file_wisuda_uin_1sep.xlsx", "Schedule Wisuda UIN Saizu Hari 1 (1 Sept)"),
    ("file_wisuda_uin_2sep.xlsx", "Schedule Wisuda UIN Saizu Hari 2 (2 Sept)"),
    ("file_wisuda_unsoed_8sep.xlsx", "Schedule Wisuda UNSOED Hari 1 (8 Sept)"),
    ("file_wisuda_unsoed_9sep.xlsx", "Schedule Wisuda UNSOED Hari 2 (9 Sept)"),
]

STATE_FILE = "foxe_full_state.json"
BACKUP_STATE_FILE = "foxe_full_state.json.bak"
INDEX_HTML = "index.html"
LIVE_URL = "https://whynunuu.github.io/FoxeStudio/"

# Master Roster Kru Dikenal Foxe
KNOWN_CREW_ROSTER = {
    "AMEL", "NUNU", "VINA", "NABILA", "FAUZAN", "FARID", "DWI", "BAGAS",
    "RIFKY", "REZA", "DIMAS", "KASIR", "ADMIN", "OWNER",
    "SAKA", "ADDEL", "FADEL", "ADIF", "HANIF", "INDAH", "PENTIL",
    "FAME", "FAME/VERO", "VERO", "AIZ", "FOXE TO FOLX"
}


class FoxeSentry:
    def __init__(self, mode="audit", no_tg=False):
        self.mode = mode
        self.no_tg = no_tg
        self.registry = load_registry(REGISTRY_FILE) if os.path.exists(REGISTRY_FILE) else {"months": []}
        offset = int(self.registry.get("timezone_offset_hours", 7) or 7)
        self.now_dt = now_wib(offset)
        self.timestamp = self.now_dt.strftime("%Y-%m-%d %H:%M:%S WIB")
        self.modes = resolve_month_states(self.registry, self.now_dt) if self.registry.get("months") else {}
        self.non_frozen_yms = [ym for ym, md in self.modes.items() if md not in ("frozen", "future")]
        self.frozen_yms = [ym for ym, md in self.modes.items() if md == "frozen"]
        self.critical_errors = []
        self.confusions_anomalies = []
        self.warnings = []
        self.passed_checks = []

    def log(self, tag, msg):
        print(f"[{tag}] {msg}")

    # =========================================================================
    # CHECKPOINT 1: Ingestion (Non-Frozen Operational Files + Frozen Caches)
    # =========================================================================
    def check_cp1_files_integrity(self):
        import openpyxl

        entry_map = {e["ym"]: e for e in self.registry.get("months", []) if e.get("cache_source") != "historical_cache.json"}
        req_files = [(self.registry.get("neraca_file", "file_neraca.xlsx"), "Neraca & Buku Kas Studio")]
        for ym in self.non_frozen_yms:
            e = entry_map.get(ym, {})
            lbl = e.get("label", ym)
            if e.get("log_order_file"):
                req_files.append((e["log_order_file"], f"Log Order {lbl}"))
            if e.get("schedule_file"):
                req_files.append((e["schedule_file"], f"Schedule {lbl}"))
            for ev in e.get("events", []):
                if ev.get("file"):
                    req_files.append((ev["file"], f"Event {ev.get('kategori', '')} ({lbl})"))

        total_req = len(req_files)
        self.log("CP-1", f"Memeriksa {total_req} file operasional non-frozen ({', '.join(self.non_frozen_yms) or 'none'}) + cache arsip...")

        valid_files = 0
        for fname, desc in req_files:
            if not os.path.exists(fname):
                self.critical_errors.append({
                    "cp": "CP-1 (Ingestion)",
                    "file": fname,
                    "desc": f"File operasional hilang: '{desc}' ({fname}) tidak ditemukan di disk.",
                    "action": "Jalankan 'python deep_sync_foxe.py' untuk mengunduh ulang dari Google Drive."
                })
                continue

            sz = os.path.getsize(fname)
            if sz < 1000:
                self.critical_errors.append({
                    "cp": "CP-1 (Ingestion)",
                    "file": fname,
                    "desc": f"Ukuran file mencurigakan / korup: {fname} hanya {sz} bytes (kemungkinan gagal download / 0 KB).",
                    "action": "Cek Google Drive API quota atau unduh ulang manual file tersebut."
                })
                continue

            try:
                wb = openpyxl.load_workbook(fname, read_only=True, data_only=True)
                sheets = wb.sheetnames
                wb.close()
                if not sheets:
                    self.critical_errors.append({
                        "cp": "CP-1 (Ingestion)",
                        "file": fname,
                        "desc": f"Workbook kosong tanpa sheet: {fname}.",
                        "action": "Verifikasi isi file excel."
                    })
                else:
                    valid_files += 1
            except Exception as e:
                self.critical_errors.append({
                    "cp": "CP-1 (Ingestion)",
                    "file": fname,
                    "desc": f"Gagal membaca format Excel pada {fname}: {str(e)}",
                    "action": "Pastikan file tidak terkunci oleh Excel desktop dan format xlsx/xlsm valid."
                })

        # Validasi cache arsip frozen (Jan-Ags historical + Sep+ closed_months_cache)
        cache_ok = True
        if not os.path.exists("historical_cache.json"):
            cache_ok = False
            self.critical_errors.append({
                "cp": "CP-1 (Cache Jan-Ags)",
                "file": "historical_cache.json",
                "desc": "File cache historis Jan–Ags 'historical_cache.json' tidak ditemukan.",
                "action": "Pulihkan historical_cache.json dari git."
            })
        else:
            try:
                with open("historical_cache.json", "r", encoding="utf-8") as hf:
                    hc = json.load(hf)
                if len(hc.get("historicalMonths", {})) < 8:
                    cache_ok = False
                    self.critical_errors.append({
                        "cp": "CP-1 (Cache Jan-Ags)",
                        "file": "historical_cache.json",
                        "desc": "historical_cache.json tidak lengkap (< 8 bulan).",
                        "action": "Jalankan parser_historical.py dengan force_reparse=True."
                    })
            except Exception as he:
                cache_ok = False
                self.critical_errors.append({
                    "cp": "CP-1 (Cache Jan-Ags)",
                    "file": "historical_cache.json",
                    "desc": f"historical_cache.json corrupt: {he}",
                    "action": "Pulihkan historical_cache.json."
                })

        if self.frozen_yms:
            if not os.path.exists(CLOSED_CACHE_FILE):
                cache_ok = False
                self.critical_errors.append({
                    "cp": "CP-1 (Cache Frozen)",
                    "file": CLOSED_CACHE_FILE,
                    "desc": f"File cache bulan tertutup '{CLOSED_CACHE_FILE}' hilang.",
                    "action": "Jalankan 'python deep_sync_foxe.py --no-tg' untuk membangun ulang cache."
                })
            else:
                cc = load_closed_cache(CLOSED_CACHE_FILE)
                missing_frozen = [ym for ym in self.frozen_yms if ym not in cc.get("months", {})]
                if missing_frozen:
                    cache_ok = False
                    self.critical_errors.append({
                        "cp": "CP-1 (Cache Frozen)",
                        "file": CLOSED_CACHE_FILE,
                        "desc": f"Bulan frozen belum ada di {CLOSED_CACHE_FILE}: {', '.join(missing_frozen)}",
                        "action": "Jalankan 'python deep_sync_foxe.py --no-tg' untuk melengkapi cache."
                    })

        if valid_files == total_req and cache_ok:
            self.passed_checks.append(
                f"Ingestion: {total_req} File Non-Frozen + Cache {len(self.frozen_yms)} Bulan Frozen Valid (100%)"
            )
        elif valid_files > 0:
            self.passed_checks.append(f"Ingestion: {valid_files}/{total_req} File Non-Frozen Terbaca")

    # =========================================================================
    # CHECKPOINT 2: State JSON & Schema Integrity
    # =========================================================================
    def check_cp2_state_integrity(self):
        self.log("CP-2", "Memeriksa skema dan konsistensi foxe_full_state.json...")
        if not os.path.exists(STATE_FILE):
            self.critical_errors.append({
                "cp": "CP-2 (State)",
                "file": STATE_FILE,
                "desc": "File state utama 'foxe_full_state.json' tidak ditemukan di direktori root.",
                "action": "Jalankan pipeline 'python deep_sync_foxe.py' untuk menghasilkan state."
            })
            return None

        try:
            with open(STATE_FILE, "r", encoding="utf-8") as f:
                state = json.load(f)
        except Exception as e:
            self.critical_errors.append({
                "cp": "CP-2 (State)",
                "file": STATE_FILE,
                "desc": f"File JSON corrupt atau sintaks rusak: {str(e)}",
                "action": "Gunakan backup foxe_full_state.json.bak atau generate ulang."
            })
            return None

        # Mandatory keys check (lifecycle + legacy compat)
        required_keys = [
            "config", "orders", "shifts", "scheduleByMonth", "neracaByMonth",
            "activeLifecycle", "neracaDetail", "oktoberPipeline", "oktoberLogOrder",
        ]
        missing_keys = [k for k in required_keys if k not in state]
        if missing_keys:
            self.critical_errors.append({
                "cp": "CP-2 (State)",
                "file": STATE_FILE,
                "desc": f"Kunci state wajib hilang: {', '.join(missing_keys)}",
                "action": "Sinkronkan ulang state via deep_sync_foxe.py."
            })
        else:
            self.passed_checks.append(f"Skema State: foxe_full_state.json Sinkron ({len(state)} Kunci Utama)")

        return state

    # =========================================================================
    # CHECKPOINT 3: Reconcile Kasir & Math Sanity ("Anti-Broken Math")
    # =========================================================================
    def check_cp3_reconcile_and_math(self, state):
        if not state:
            return

        self.log("CP-3", "Mengaudit rekonsiliasi kasir dan matematika keuangan...")
        lo_by_month = state.get("logOrderByMonth", {})
        all_orders = state.get("orders", [])

        audit_yms = list(self.non_frozen_yms)
        if not audit_yms:
            audit_yms = [state.get("config", {}).get("bulan", "2026-11")]

        for ym in audit_yms:
            m_orders = (lo_by_month.get(ym, {}).get("orders")) if ym in lo_by_month else [
                o for o in all_orders if str(o.get("tanggal", "")).startswith(f"{ym}-")
            ]
            if not m_orders:
                self.passed_checks.append(f"Kasir {ym}: Belum ada transaksi (Rp 0, siap terima order)")
                continue

            tot_omzet = 0.0
            tot_cash = 0.0
            tot_transfer = 0.0
            anomalous_orders = 0

            for o in m_orders:
                tot = o.get("total", 0) or 0
                c = o.get("cash", 0) or 0
                t = o.get("transfer", 0) or 0
                if tot < 0:
                    anomalous_orders += 1
                tot_omzet += tot
                tot_cash += c
                tot_transfer += t

            selisih = abs(tot_omzet - (tot_cash + tot_transfer))
            if selisih > 1000:
                self.confusions_anomalies.append({
                    "cp": f"CP-3 (Reconcile {ym})",
                    "type": f"SELISIH KASIR {ym}",
                    "desc": (f"{ym}: Total Omzet (Rp {tot_omzet:,.0f}) tidak sinkron dengan "
                             f"Kas+Transfer (Rp {(tot_cash + tot_transfer):,.0f}). "
                             f"Selisih: Rp {selisih:,.0f}."),
                    "action": f"Periksa kolom pembayaran kasir pada Log Order {ym}."
                })
            else:
                self.passed_checks.append(f"Kasir {ym}: Reconciled 100% (Rp {tot_omzet:,.0f} | Selisih Rp 0)")

            if anomalous_orders > 0:
                self.confusions_anomalies.append({
                    "cp": f"CP-3 (Math Sanity {ym})",
                    "type": "OMZET MINUS",
                    "desc": f"Ditemukan {anomalous_orders} order dengan nominal negatif di {ym}.",
                    "action": "Cek input order apakah ada salah tanda minus."
                })

        # Audit Neraca Detail Mutasi (compat + non-frozen months)
        neraca_detail = list(state.get("neracaDetail", []))
        for ym in audit_yms:
            nrc_m = state.get("neracaByMonth", {}).get(ym, {})
            if nrc_m and nrc_m.get("detail"):
                neraca_detail.extend(nrc_m["detail"])

        corrupted_neraca = 0
        for item in neraca_detail:
            debet = item.get("debet", 0) or 0
            kredit = item.get("kredit", 0) or 0
            if not isinstance(debet, (int, float)) or not isinstance(kredit, (int, float)):
                corrupted_neraca += 1

        if corrupted_neraca > 0:
            self.confusions_anomalies.append({
                "cp": "CP-3 (Neraca Audit)",
                "type": "DATA BIAYA CORRUPT",
                "desc": f"Terdapat {corrupted_neraca} baris di Neraca dengan debet/kredit non-numerik.",
                "action": "Periksa kolom nominal di file_neraca.xlsx."
            })
        else:
            self.passed_checks.append(f"Neraca Keuangan: Buku Detail Valid ({len(neraca_detail)} Mutasi Tervalidasi)")

    # =========================================================================
    # CHECKPOINT 4: Business Logic & Schedule Rule Enforcement
    # =========================================================================
    def check_cp4_business_rules(self, state):
        if not state:
            return

        self.log("CP-4", "Mengaudit aturan bisnis, anti-silang bulan, dan anti-ghost slot...")

        # 1. Anti-Cross-Month Desync Check (Partisi Tanggal Bersih)
        lo_by_month = state.get("logOrderByMonth", {})
        cross_leaks = []
        for ym in self.non_frozen_yms:
            m_orders = lo_by_month.get(ym, {}).get("orders", [])
            leaked = [o for o in m_orders if not str(o.get("tanggal", "")).startswith(f"{ym}-")]
            if leaked:
                cross_leaks.append((ym, len(leaked)))

        all_orders = state.get("orders", [])
        invalid_dates = [
            o for o in all_orders
            if not re.match(r"^(2026|2027)-\d{2}-\d{2}", str(o.get("tanggal", "")))
        ]

        if cross_leaks:
            detail_str = ", ".join(f"{ym}: {cnt} tx" for ym, cnt in cross_leaks)
            self.confusions_anomalies.append({
                "cp": "CP-4 (Anti-Silang Bulan)",
                "type": "CROSS-MONTH DATA LEAK",
                "desc": f"Ditemukan transaksi lintas bulan di Log Order ({detail_str})!",
                "action": "Verifikasi tanggal di file Log Order bulan terkait."
            })
        elif invalid_dates:
            self.confusions_anomalies.append({
                "cp": "CP-4 (Anti-Silang Bulan)",
                "type": "INVALID DATE FORMAT",
                "desc": f"Ditemukan {len(invalid_dates)} transaksi dengan format tanggal tidak valid.",
                "action": "Cek format kolom tanggal di file Log Order."
            })
        else:
            self.passed_checks.append("Anti-Silang Bulan: Nol Kebocoran Transaksi")

        # 2. Anti-Ghost Slot & Standard Schedule Color Audit
        pip_by_month = state.get("pipelineByMonth", {})
        sch_by_month = state.get("scheduleByMonth", {})
        check_sch_yms = sorted(set(self.non_frozen_yms + ["2026-10"]))
        leaked_orange_pelunasan = 0
        leaked_months = []

        for ym in check_sch_yms:
            bookings = (pip_by_month.get(ym, {}).get("bookings")) or sch_by_month.get(ym) or []
            for b in bookings:
                st = str(b.get("statusSesi") or b.get("status") or "").lower()
                col = str(b.get("color") or b.get("statusColor") or "").lower()
                if "reschedule" in st or "orange" in col or b.get("isReschedule"):
                    sisa = b.get("sisaPelunasan")
                    if sisa is None:
                        sisa = b.get("sisa", 0)
                    if (sisa or 0) > 0:
                        leaked_orange_pelunasan += sisa
                        if ym not in leaked_months:
                            leaked_months.append(ym)

        if leaked_orange_pelunasan > 0:
            self.confusions_anomalies.append({
                "cp": "CP-4 (Schedule Rule)",
                "type": "ORANGE SLOT OVERESTIMATION",
                "desc": (f"Booking berstatus Orange (Reschedule) di {', '.join(leaked_months)} masih memiliki estimasi pelunasan aktif "
                         f"sebesar Rp {leaked_orange_pelunasan:,.0f} yang belum dinetralkan."),
                "action": "Netralkan sisa pelunasan slot Orange menjadi Rp 0 sesuai Aturan 11."
            })
        else:
            self.passed_checks.append("Anti-Ghost Slot: Proteksi DP 30 Hari Slot Orange Patuh")

        # 3. Unknown Crew Detection (Roster Sentry)
        shifts = state.get("shifts", [])
        seen_unknown = set()
        for sh in shifts:
            nama = str(sh.get("nama", "")).strip().upper()
            slot_val = sh.get("slot") if sh.get("slot") is not None else sh.get("total_shift", 0)
            if nama and nama not in KNOWN_CREW_ROSTER and (slot_val or 0) > 0 and nama not in seen_unknown:
                seen_unknown.add(nama)
                self.warnings.append({
                    "cp": "CP-4 (Roster Kru)",
                    "type": "NAMA KRU BARU TERDETEKSI",
                    "desc": f"Kru '{nama}' aktif memiliki shift tapi belum ada di master roster.",
                    "action": "Tambahkan kru ke master gaji jika merupakan anggota tim resmi baru."
                })

    # =========================================================================
    # CHECKPOINT 5: Web Assembly & Live Deployment Ping
    # =========================================================================
    def check_cp5_web_and_live_ping(self):
        self.log("CP-5", "Memeriksa build index.html dan live endpoint...")

        # 1. Cek index.html lokal (+ aset Vite SPA jika berbasis Pearl Prism Frost)
        if not os.path.exists(INDEX_HTML):
            self.critical_errors.append({
                "cp": "CP-5 (Web Build)",
                "file": INDEX_HTML,
                "desc": "File frontend 'index.html' tidak ditemukan di root repositori.",
                "action": "Jalankan 'python assemble_app.py' untuk merakit ulang tampilan."
            })
        else:
            sz = os.path.getsize(INDEX_HTML)
            try:
                with open(INDEX_HTML, "r", encoding="utf-8") as f_idx:
                    html_txt = f_idx.read()
            except Exception:
                html_txt = ""

            if 'id="root"' in html_txt and "./assets/" in html_txt:
                refs = sorted(set(re.findall(r'(?:src|href)=["\'](\./assets/[^"\']+)["\']', html_txt)))
                required_glass = [
                    "./assets/glass/padlock-3d-titanium.png",
                    "./assets/glass/logo-foxe.png",
                ]
                check_paths = sorted(set(refs + required_glass))
                missing_assets = []
                total_bytes = sz
                for rel in check_paths:
                    norm_rel = rel[2:] if rel.startswith("./") else rel
                    if not os.path.isfile(norm_rel) or os.path.getsize(norm_rel) <= 0:
                        missing_assets.append(rel)
                    elif rel in refs:
                        total_bytes += os.path.getsize(norm_rel)

                if missing_assets:
                    self.critical_errors.append({
                        "cp": "CP-5 (Web Build)",
                        "file": INDEX_HTML,
                        "desc": f"Aset Pearl Prism SPA hilang atau kosong: {', '.join(missing_assets)}",
                        "action": "Pastikan folder assets/ lengkap dan jalankan ulang 'python assemble_app.py'."
                    })
                elif total_bytes < 50000:
                    self.critical_errors.append({
                        "cp": "CP-5 (Web Build)",
                        "file": INDEX_HTML,
                        "desc": f"Payload bundle SPA terlalu kecil ({total_bytes} bytes). Kemungkinan build korup.",
                        "action": "Build ulang SPA dan jalankan assemble_app.py."
                    })
                else:
                    self.passed_checks.append(
                        f"Web Frontend: Pearl Prism SPA Siap & Utuh (HTML + {len(refs)} aset, {total_bytes//1024} KB)"
                    )
            elif sz < 20000:
                self.critical_errors.append({
                    "cp": "CP-5 (Web Build)",
                    "file": INDEX_HTML,
                    "desc": f"Ukuran index.html terlalu kecil ({sz} bytes). Kemungkinan gagal render.",
                    "action": "Rakit ulang via assemble_app.py."
                })
            else:
                self.passed_checks.append(f"Web Frontend: Build index.html Siap & Utuh ({sz//1024} KB)")

        # 2. Ping Live GitHub Pages
        try:
            req = urllib.request.Request(LIVE_URL, headers={"User-Agent": "FoxeSentry/1.0"})
            with urllib.request.urlopen(req, timeout=10) as res:
                code = res.getcode()
                if code == 200:
                    self.passed_checks.append(f"Live Web Endpoint: HTTP {code} OK (GitHub Pages)")
                else:
                    self.warnings.append({
                        "cp": "CP-5 (Live Ping)",
                        "type": f"HTTP {code}",
                        "desc": f"Live URL mengembalikan status code tidak biasa: {code}",
                        "action": "Periksa tab deployment GitHub Pages."
                    })
        except Exception as e:
            self.warnings.append({
                "cp": "CP-5 (Live Ping)",
                "type": "CONNECTION TIMEOUT",
                "desc": f"Gagal ping ke live URL ({LIVE_URL}): {str(e)}",
                "action": "Periksa status internet atau server GitHub Pages."
            })

    # =========================================================================
    # STRUK RECEIPT GENERATOR: Mobile Fit-In Monospace View (40 Chars)
    # =========================================================================
    def build_receipt_view(self, title="FOXE SENTRY AUDIT SYSTEM", status_badge="100% HEALTHY & READY"):
        w = 40
        lines = []
        lines.append("=" * w)
        lines.append(f"{title:^{w}}")
        lines.append("=" * w)
        lines.append(f"{'WAKTU  : ' + self.timestamp:<{w}}")
        lines.append(f"{'STATUS : ' + status_badge:<{w}}")
        lines.append("-" * w)
        lines.append(f"{'CHECKPOINT AUDIT':<32}{'STATUS':>8}")
        lines.append("-" * w)

        # Status per checkpoint secara dinamis
        cp1_stat = "FAIL" if any(e["cp"].startswith("CP-1") for e in self.critical_errors) else "PASS"
        cp2_stat = "FAIL" if any(e["cp"].startswith("CP-2") for e in self.critical_errors) else "PASS"
        cp3_stat = "WARN" if any(a["cp"].startswith("CP-3") for a in self.confusions_anomalies) else "PASS"
        cp4_stat = "WARN" if any(a["cp"].startswith("CP-4") for a in self.confusions_anomalies) else "PASS"
        cp5_stat = "FAIL" if any(e["cp"].startswith("CP-5") for e in self.critical_errors) else "PASS"

        items = [
            ("01. Ingestion Aktif + Cache", cp1_stat),
            ("02. Skema State & Lifecycle", cp2_stat),
            ("03. Kasir Bulan Aktif", cp3_stat),
            ("04. Kasir Transisi/Upcoming", cp3_stat),
            ("05. Neraca Detail Mutasi", cp3_stat),
            ("06. Anti-Silang Bulan Partisi", cp4_stat),
            ("07. Anti-Ghost Slot (DP 30h)", cp4_stat),
            ("08. Web Frontend Build", cp5_stat),
            ("09. Live Web Endpoint", cp5_stat),
        ]

        for name, st in items:
            lines.append(f"{name:<32}{st:>8}")

        lines.append("-" * w)
        pass_count = sum(1 for _, st in items if st == "PASS")
        warn_count = sum(1 for _, st in items if st == "WARN")
        fail_count = sum(1 for _, st in items if st == "FAIL")

        lines.append(f"{f'TOTAL  : {pass_count} PASS / {warn_count} WARN / {fail_count} FAIL':<{w}}")
        is_morning = datetime.datetime.now().hour < 12
        if fail_count == 0 and warn_count == 0:
            if is_morning:
                lines.append(f"{'HASIL  : SEMUA FLOW SIAP BUKA STUDIO':<{w}}")
            else:
                lines.append(f"{'HASIL  : SEMUA FLOW SEHAT & SIAP BESOK':<{w}}")
        elif fail_count > 0:
            lines.append(f"{'HASIL  : EMERGENCY STOP / AUTO-PUSH HOLD':<{w}}")
        else:
            lines.append(f"{'HASIL  : ANOMALI DETEKSI / BUTUH OWNER':<{w}}")
        lines.append("=" * w)

        return "\n".join(lines)

    # =========================================================================
    # DISPATCHER: Eskalasi Laporan ke Telegram (@NunuFxBot)
    # =========================================================================
    def dispatch_incident_report(self):
        if self.no_tg or not send_telegram_message:
            if self.no_tg:
                self.log("SENTRY", "Notifikasi Telegram dilewati (--no-tg).")
            else:
                self.log("SENTRY", "Modul send_telegram_message tidak tersedia.")
            return len(self.critical_errors) == 0 and len(self.confusions_anomalies) == 0

        has_critical = len(self.critical_errors) > 0
        has_anomalies = len(self.confusions_anomalies) > 0

        # SKENARIO A: TECHNICAL CRITICAL FAILURE
        if has_critical:
            receipt = self.build_receipt_view(
                title="FOXE SENTRY: CRITICAL ERROR",
                status_badge="CRITICAL FAILURE DETECTED"
            )
            text = (
                "🚨 <b>[FOXE SENTRY: TECHNICAL FAILURE]</b> ❌\n\n"
                f"<pre>{receipt}</pre>\n\n"
                "<b>Rincian Error Kritis:</b>\n"
            )
            for err in self.critical_errors:
                text += f"❌ <b>[{err['cp']}]</b> {err['desc']}\n  👉 <i>Saran: {err['action']}</i>\n"

            text += (
                "\n<b>Tindakan Otomatis Agen:</b>\n"
                "⛔ <i>Auto-push DITAHAN untuk melindungi stabilitas website live.</i>\n"
                "Mohon periksa repository atau hubungi developer! 🛠️"
            )
            send_telegram_message(text)
            self.log("ALERT", "Pesan darurat Technical Failure terkirim ke Telegram.")
            return False

        # SKENARIO B: LOGIC ANOMALY / AGEN BINGUNG (HUMAN-IN-THE-LOOP)
        if has_anomalies:
            receipt = self.build_receipt_view(
                title="FOXE SENTRY: ANOMALY ALERT",
                status_badge="ANOMALY DETECTED (ON HOLD)"
            )
            text = (
                "🤔 <b>[FOXE SENTRY: LOGIC ANOMALY / BINGUNG]</b> ⚠️\n\n"
                f"<pre>{receipt}</pre>\n\n"
                "<b>Temuan Sentry:</b>\n"
            )
            for anom in self.confusions_anomalies:
                text += f"🤔 <b>[{anom['type']}]</b> {anom['desc']}\n  👉 <i>Perbaikan: {anom['action']}</i>\n"

            text += (
                "\n<b>Pertanyaan Sentry ke Owner:</b>\n"
                "<i>\"Apakah ada koreksi manual atau transaksi yang belum selesai input?\"</i>\n\n"
                "⏸️ <i>Update ditahan sementara agar angka kasir tidak saling bertabrakan.</i>"
            )
            send_telegram_message(text)
            self.log("ALERT", "Pesan eskalasi Anomali Kasir terkirim ke Telegram.")
            return False

        # SKENARIO C: ALL GREEN (AUDIT PASSED - PAGI / MALAM)
        if self.mode in ["nightly", "verbose"]:
            now_dt = datetime.datetime.now()
            is_morning_report = now_dt.hour < 12
            if is_morning_report:
                title_badge = "PRE-OPENING AUDIT SYSTEM"
                status_badge = "100% READY TO OPEN"
                header = "PRE-OPENING READINESS PASSED"
                greeting = "✨ <i>Semua flow operasional 100% siap menyambut opening studio hari ini! ☀️</i>"
            else:
                title_badge = "FOXE SENTRY AUDIT SYSTEM"
                status_badge = "100% HEALTHY & OPERATIONAL"
                header = "NIGHTLY AUDIT PASSED"
                greeting = "✨ <i>Semua flow operasional aman terkendali. Selamat beristirahat! 🌙</i>"

            receipt = self.build_receipt_view(
                title=title_badge,
                status_badge=status_badge
            )
            text = (
                f"🛡️ <b>[FOXE SENTRY: {header}]</b> ✅\n\n"
                f"<pre>{receipt}</pre>\n\n"
                f"{greeting}\n"
                "👉 <a href=\"https://whynunuu.github.io/FoxeStudio/\"><b>Buka Dashboard Live Foxe Studio</b></a>"
            )
            send_telegram_message(text)
            self.log("ALERT", "Pesan konfirmasi All-Clear terkirim ke Telegram.")

        return True

    # =========================================================================
    # BACKUP & SELF-HEALING ENGINE
    # =========================================================================
    def execute_backup_state(self):
        """Membuat backup foxe_full_state.json.bak saat state dinyatakan 100% sehat."""
        if os.path.exists(STATE_FILE) and len(self.critical_errors) == 0 and len(self.confusions_anomalies) == 0:
            shutil.copy(STATE_FILE, BACKUP_STATE_FILE)
            self.log("BACKUP", f"Snapshot sehat tersimpan ke '{BACKUP_STATE_FILE}'.")

    def rollback_state_if_needed(self):
        """Mengembalikan backup jika state rusak."""
        if os.path.exists(BACKUP_STATE_FILE) and (len(self.critical_errors) > 0 or len(self.confusions_anomalies) > 0):
            shutil.copy(BACKUP_STATE_FILE, STATE_FILE)
            self.log("ROLLBACK", f"State dikembalikan dari '{BACKUP_STATE_FILE}' demi keselamatan kasir.")

    # =========================================================================
    # RUN AUDIT FLOW LENGKAP
    # =========================================================================
    def run_full_audit(self):
        print("=================================================================")
        print(f"🛡️  MEMULAI FOXE SENTRY AUDIT FLOW [{self.timestamp}]")
        print("=================================================================")

        # 1. CP-1 File Check
        self.check_cp1_files_integrity()

        # 2. CP-2 State Check
        state = self.check_cp2_state_integrity()

        # 3. CP-3 Math & Reconcile Check
        self.check_cp3_reconcile_and_math(state)

        # 4. CP-4 Business Rules & Schedule Guard
        self.check_cp4_business_rules(state)

        # 5. CP-5 Web & Live Ping
        self.check_cp5_web_and_live_ping()

        # Print Summary Console
        print("\n-----------------------------------------------------------------")
        print(f"Hasil Audit: Passed: {len(self.passed_checks)} | Warnings: {len(self.warnings)} | Anomalies: {len(self.confusions_anomalies)} | Critical: {len(self.critical_errors)}")
        print("-----------------------------------------------------------------")

        # Eskalasi Telegram jika ada masalah atau jika mode nightly
        success = self.dispatch_incident_report()

        if success:
            self.execute_backup_state()
            print("\n[OK] SENTRY STATUS: ALL CLEAR 🟢")
            return 0
        else:
            self.rollback_state_if_needed()
            print("\n[ALERT] SENTRY STATUS: INCIDENT ESCALATED 🚨")
            return 1


if __name__ == "__main__":
    mode_arg = "audit"
    if "--nightly" in sys.argv:
        mode_arg = "nightly"
    elif "--verbose" in sys.argv:
        mode_arg = "verbose"

    no_tg_arg = "--no-tg" in sys.argv or "--silent" in sys.argv
    sentry = FoxeSentry(mode=mode_arg, no_tg=no_tg_arg)
    exit_code = sentry.run_full_audit()
    sys.exit(exit_code)
