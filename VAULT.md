# Foxe Studio — Vault & Preferensi Integrasi

Dokumentasi ini menghubungkan workspace Foxe Agent dengan **Obsidian Vault** pribadi pengguna (`C:\Users\ASUS\OneDrive\Documents\Obsidian Vault`).

---

## 1. Lokasi Dokumen Preferensi di Vault

| File Vault | Jalur Dokumen | Deskripsi |
|---|---|---|
| **Preferensi Pengguna** | `01 Profile/Preferensi Pengguna.md` | Preferensi kerja otomatis (YOLO), jadwal cron 2x sehari, Biru Foxe, PIN 363636, dan standar struk Telegram. |
| **Workflow Foxe Studio** | `04 Projects/Workflow Foxe Studio.md` | Prosedur pelaporan studio foto, alur trigger otomatis `ayo kerja`, dan jadwal cloud cron. |
| **Arsitektur Keuangan** | `04 Projects/Foxe Studio - Arsitektur Keuangan & Log Sistem.md` | Standar mutlak COGS/OPEX dari section Detail Neraca, layout responsif 7 kolom, logo resmi, dan modul gaji karyawan. |
| **Spesifikasi Parser** | `04 Projects/Foxe Studio - Parser Specs & Data Pipeline.md` | Dokumentasi teknis mendalam 4 parser produksi (`parser_neraca.py`, `parser_schedule.py`, `parser_log_order.py`, `deep_sync_foxe.py`). |
| **Analisis Wisuda & Slot Orange** | `04 Projects/Foxe Studio - Analisis Wisuda & Recovery Slot Orange.md` | Analisis perbandingan performa cluster wisuda UNSOED vs UMP, evaluasi wasting deposit September vs Oktober, dan 5 rekomendasi penyelamatan booking label Orange. |
| **Foxe Sentry Security** | `04 Projects/Foxe Studio - Sentry Security & Flow Reliability Agent.md` | Agen pengawas keandalan alur sistem: audit 5 checkpoint di jam malam (21:30 & 00:00 WIB), zero-guesswork eskalasi, format struk monospace 40 karakter di Telegram, dan auto-rollback. |
| **Rekap Historis 2026** | `04 Projects/Foxe Studio - Rekap Historis 2026 & Multi-Month Sync.md` | Integrasi data 8 bulan Januari–Agustus (3.218 order) via `parser_historical.py`, caching instan `historical_cache.json`, dan isolasi background sync. |
| **AI CRM & Demand Analytics** | `04 Projects/Foxe Studio/Foxe Studio - AI CRM & Automation Memory.md` | Standar integrasi CRM leads, harmonisasi tema Foxe Studio (`flow.html`), Dual-Period Switcher (MTD 1 Okt s.d. cut-off), timeline status harian, dan analitika tren paket (Demand Analytics). |

---

## 2. Rincian Konfigurasi Cron & Otomasi 24/7 (Jadwal Selalu Up-to-Date)

### A. Cloud Cron Serverless (GitHub Actions)
- **File Workflow**: `.github/workflows/daily_sync.yml`
- **Jadwal Operasional Studio**: 08:30 WIB (Pre-Opening Sync & Sentry Audit), serta 12:00, 15:00, 18:00, 21:00 WIB (Closing), 21:30 WIB (Nightly Audit), 00:00 WIB (Midnight Check).
- **Kredensial**: Menggunakan GitHub Secrets `TELEGRAM_BOT_TOKEN` dan `TELEGRAM_CHAT_ID`.
- **Aksi Otomatis**: Mengunduh 7 file resmi Google Drive (termasuk Log Order Oktober file1_okt.xlsm), mengeksekusi semua parser, merakit ulang dashboard, mengunggah pembaruan ke GitHub Pages, dan mengirim notifikasi closing ke Telegram via `@NunuFxBot`.

### B. Client-Side Silent Polling (Web & Flow Builder)
- Memeriksa data terbaru secara silent setiap 60 detik (`setInterval`) dan event `visibilitychange` saat tab kembali aktif.
- Menjamin tampilan jadwal booking studio di web (`index.html` dan `flow.html`) selalu mutakhir tanpa perlu reload manual.

### C. Railway 24/7 Scheduler & Webhook Receiver (`webhook_server.py`)
- Background task `state_sync_loop()` menyinkronkan data jadwal dari GitHub Pages setiap 15 menit.
- Background task `reminder_scheduler_loop()` dan GitHub Actions (`leads_reminder.yml`) mengirimkan daftar Hot & Warm Leads yang perlu di-follow up admin pada jadwal resmi: **10:00, 14:00, dan 20:00 WIB** ke WhatsApp dan Telegram.

### D. Local Task Scheduler (Windows)
- **Script Pendaftaran**: `Pasang_Jadwal_Windows_Task.bat`
- **Nama Task**: `FoxeStudioDailySync`
- **Jadwal**: Setiap hari pukul 08:30 WIB via `schtasks` (sebelum studio buka).

---

## 3. Format Struk Monospace Telegram (Estimate Omzet Akhir Bulan)

Di dalam struk laporan harian closing Telegram (blok `<pre>`), tepat di bawah `ESTIMASI NETT PROFIT` dan sebelum garis penutup `============================================`, wajib disematkan:
```text
--------------------------------------------
ESTIMATE OMZET SAMPAI AKHIR BULAN
Unrealized Cash In             Rp  4.300.000
DP (-)                         Rp  1.300.000
Total                          Rp  3.000.000

Unrealized Omzet               Rp 104.625.000
============================================
```
- **Unrealized Cash In**: Total nilai paket seluruh sesi booking terdaftar dari H+1 s.d. akhir bulan di `File 2 (Schedule)`.
- **DP (-)**: Total uang muka yang sudah diterima dari booking tersebut.
- **Total**: Sisa kas/pelunasan riil yang akan masuk saat klien datang foto.
- **Unrealized Omzet**: Estimasi total omzet akhir bulan (Omzet Realized MTD + Total Pelunasan).
- Seluruh teks diformat rata kanan sejajar 44 karakter presisi mengikuti lebar struk.

---

## 4. Keamanan Autentikasi & Master PIN Portal
- **Opening Gate (Pintu Gerbang Utama)**: Saat web dibuka, pengguna disambut gerbang 2 kartu:
  * **Portal A: Foxe Keuangan (Eksekutif)** ➔ Membuka keypad PIN Manajemen (`363636`).
  * **Portal B: Foxe CRM & Flow (Operasional)** ➔ Mengalihkan ke workspace CRM (`flow.html`) dengan PIN Operasional (`112233`).
- **Zero PIN Disclosure**: Tidak ada nomor PIN yang ditampilkan di kartu gerbang utama demi kerahasiaan penuh.
- **Master PIN Keuangan Aktif**: `363636` (Dashboard Laporan Keuangan `index.html`)
- **Master PIN CRM Leads Aktif**: `112233` (Foxe Flow & AI Leads CRM `flow.html`)
- **Mekanisme Anti-Ingat Perangkat**:
  - Fitur "Ingat perangkat ini (30 hari)" dinonaktifkan dan dihapus total dari lock screen.
  - Sisa token lama di `localStorage` otomatis dibersihkan saat web dibuka.
  - Autentikasi murni berbasis tab browser (`sessionStorage`). Setiap tab/browser ditutup, pengguna wajib memasukkan ulang PIN `363636`.
  - Dilengkapi header meta `Cache-Control: no-cache, no-store, must-revalidate` untuk mencegah browser menahan cache usang.
- **URL Live Keuangan**: 👉 **https://whynunuu.github.io/FoxeStudio/** (PIN: `363636`)
- **URL Live CRM**: 👉 **https://whynunuu.github.io/FoxeStudio/flow.html** (PIN: `112233`)

---

## 5. Kewajiban Pengiriman Review Pekerjaan Terstruktur
- Setiap kali Agent selesai bekerja (baik via trigger `ayo kerja`, modifikasi fitur, maupun perbaikan data), Agent **WAJIB menyertakan Review Pekerjaan Terstruktur** di responnya:
  1. Rincian pekerjaan & komponen yang selesai dituntaskan.
  2. Daftar file script & data yang diperbarui.
  3. Status sinkronisasi sistem (GitHub, Telegram, Obsidian).
  4. Metrik operasional penting studio & highlight yang butuh perhatian owner.

---

## 6. Kalender Marketing & Meta Ads Tracker 2026/2027
- Terintegrasi dengan artefak resmi PDF & Excel Marketing Boosting Calendar (Agustus 2026 s.d. Juli 2027).
- Berisi 43 agenda momentum akademik lengkap dengan action pill, momentum acara, paket fokus, dan alasan strategis.
- Meta Ads Tracker dilengkapi dual-switcher bulan berjalan (Oktober 2026 Live Tracker & September 2026 Arsip).

---

## 7. Aturan Mutlak Keselarasan Periode Bulan (Anti-Cross-Month Desync)
- Seluruh modul data dan rendering web mengacu pada satu variabel rujukan: `activeMonth` / `R.c.bulan`.
- Dilarang keras menggunakan variabel state bulan lokal independen yang tidak tersinkronisasi (seperti `adsMonth`) atau melakukan fallback paksa data bulan lain.
- Jika user memilih **Oktober 2026**, seluruh section (termasuk Jadwal Ads & Realized Ads dari Neraca) **WAJIB membuka dan menampilkan data Oktober 2026**.
- Jika user memilih **September 2026**, seluruh section **WAJIB membuka dan menampilkan data September 2026**.

---

## 8. Binding Multi-Sheet Neraca Oktober 2026
- `parser_neraca.py` mengikat sheet `September 2026` dan sheet `Oktober 2026` dari `file_neraca.xlsx`.
- State `neracaByMonth["2026-10"]` aktif dan siap menerima data mutasi debit/kredit finance secara real-time.
- Error boundary `try...catch` aktif pada `render()` untuk menjamin stabilitas runtime.

---

## 9. Standarisasi Aturan Kode Warna Sel KHUSUS File Schedule
- **Lingkup Eksklusif**: Aturan warna ini **HANYA DAN KHUSUS BERLAKU UNTUK FILE SCHEDULE** (`file2.xlsx`, `file2_okt.xlsx`, `file_wisuda_3okt.xlsx`, `file_wisuda_4okt.xlsx`). File Log Order dan Neraca tetap independen.
- **5 Standar Kode Warna Schedule**:
  1. ⚪ **Putih / No Fill** (`FFFFFFFF` / `00000000`): **Slot Kosong** (Available untuk booking baru).
  2. 🟢 **Hijau** (`FF00FF00`): **Slot Terisi (Confirmed Booking)**. Booking sah terjadwal, masuk penuh ke dalam potensi pipeline dan estimasi pelunasan (*cash-in*).
  3. 🔵 **Biru / Cyan** (`FF00FFFF`): **Selesai / Sedang Sesi / Hadir (Live Case)**. Klien sudah datang di studio, sesi berlangsung atau sudah selesai, dan uang direalisasikan di kasir.
  4. 🟠 **Orange** (`FFFF9900`): **Kendala Jadwal (Reschedule / Telat / Tidak Datang / CLOSED)**. Slot bertuliskan `CLOSED` atau pesanan yang reschedule/batal otomatis disaring dari estimasi sisa uang masuk agar tidak terjadi over-estimasi atau *double-count*.
  5. 🔴 **Merah** (`FFFF0000` / `FFF4CCCC`): **Full Slot / Batas Order**. Kuota ditutup atau penanda batas jam operasional, otomatis dikecualikan dari perhitungan booking klien.
- **Logika Perhitungan Warna Orange**:
  - Slot Orange menandakan sesi tidak berlanjut pada slot tersebut, sehingga **estimasi pelunasan (*cash-in*) otomatis Rp 0** agar tidak terjadi over-estimasi.
  - Jika reschedule ke tanggal baru, sesi akan dicatat di slot baru untuk mencegah *double counting*.
  - **Ketentuan Masa Berlaku DP (30 Hari)**: Uang DP klien pada slot Orange **TETAP BERLAKU SELAMA 30 HARI** sejak tanggal sesi aslinya. Booking Orange dialihkan ke **Pipeline Recovery CRM** untuk di-follow up penjadwalan ulang (*re-booking*) sebelum 30 hari berakhir demi menyelamatkan potensi pelunasan yang tertunda.


---

## 10. Arsitektur Pemisahan Tabel Booking di Halaman Estimasi Omzet

- **Pemisahan Sesi Booking (Oktober 2026)**:
  - Antarmuka tidak lagi mencampur sesi terjadwal dengan sesi yang sudah selesai dalam satu tabel panjang.
  - Dipisahkan menjadi **dua kartu tabel terpisah**:
    * 🟢 **Kartu Sesi Terjadwal (113 Booking)**: Nilai paket Rp 40,95 jt, estimasi kas masuk Rp 30,55 jt. Dilengkapi filter & search box mandiri (`#confSearchInput`, `#confCatFilter`).
    * 🔵 **Kartu Sesi Selesai (31 Booking)**: Nilai paket Rp 10,23 jt, pelunasan kasir masuk Rp 7,33 jt. Dilengkapi filter & search box mandiri (`#doneSearchInput`, `#doneCatFilter`).
    * 🟠 **Kartu Pipeline Recovery CRM (10 Booking)**: Menampung slot kendala/reschedule berlabel orange dengan DP aman Rp 900.000 (masa berlaku 30 hari) dan potensi pelunasan tertunda Rp 2.900.000.
  - **Master Segment Switcher (`#segOktSplit`)**:
    `[ 📋 Tampilkan Keduanya (Pisah) ]`, `[ 🟢 Sesi Terjadwal (113) ]`, `[ 🔵 Sudah Foto / Selesai (31) ]`, `[ 🟠 Reschedule (10) ]`.

---

## 11. Foxe Sentry — Flow Security, Zero-Guesswork & Nightly Audit Protocol
- **Dokumen Terkait**: `04 Projects/Foxe Studio - Sentry Security & Flow Reliability Agent.md` dan [`foxe_sentry.py`](file:///c:/Users/ASUS/OneDrive/Documents/Foxe%20Agent/foxe_sentry.py).
- **Misi**: Menjamin kelancaran seluruh aliran data (GDrive ➔ Multi-Parser ➔ Reconcile Kasir ➔ JSON State ➔ Build Web) bebas dari *silent error*.
- **Jadwal Nightly Cron (GitHub Actions)**:
  - File: `.github/workflows/nightly_sentry.yml`
  - Closing Studio: **21:30 WIB** (`30 14 * * *` UTC).
  - Midnight Readiness: **00:00 WIB** (`0 17 * * *` UTC).
- **Zero-Guesswork & Human-In-The-Loop Escalation**:
  - Jika terjadi kegagalan teknis (file corrupt/hilang, skema rusak) **ATAU agen mengalami keraguan/kebingungan** (selisih kasir gantung, kru baru tak terdaftar, partisi tanggal bocor antar-bulan), agen **DILARANG BERASUMSI**, melainkan **WAJIB LANGSUNG ESKALASI KE OWNER VIA TELEGRAM (@NunuFxBot)** dan proses auto-push otomatis **DITAHAN**.
- **Standar Desain Struk Monospace Telegram (Fit-In 40 Karakter)**:
  - Seluruh laporan audit Sentry wajib dibungkus dalam blok `<pre>...</pre>` dengan batas lebar **presisi 40 kolom karakter**.
  - Mengeliminasi problem *text-wrapping* / patah baris pada layar smartphone portrait.
  - Mempertahankan keselarasan visual dengan struk closing kasir harian studio.
- **Mekanisme Self-Healing & Rollback**:
  - Snapshot terverifikasi sehat disimpan ke `foxe_full_state.json.bak`. Jika terjadi error fatal saat audit, state otomatis di-rollback ke snapshot tersebut untuk mencegah web crash.

---

## 12. Protokol Background Sync Harian/Malam & Isolasi Bulan Aktif
- **Fokus Murni Bulan Aktif**:
  - Background process harian/malam (GitHub Actions `daily_sync.yml`, `nightly_sentry.yml`, maupun Railway scheduler) **HANYA DAN KHUSUS menyinkronkan data bulan aktif berjalan** (September rekap final & Oktober live kasir / pipeline booking).
  - Closed-books Januari–Agustus dibaca instan (< 0.01 detik) via file cache lokal `historical_cache.json`.
- **Zero-Scan Folder Google Drive Arsip**:
  - Sistem **DILARANG dan TIDAK PERNAH** melakukan screening atau download ulang semua folder arsip lama di Google Drive.
  - Akses Google Drive API dibatasi presisi ke **7 file operasional aktif**:
    1. `file1.xlsm` (Log Order September)
    2. `file1_okt.xlsm` (Log Order Oktober)
    3. `file2.xlsx` (Schedule September)
    4. `file2_okt.xlsx` (Schedule Reguler Oktober)
    5. `file_wisuda_3okt.xlsx` (Wisuda UMP Hari 1 / 3 Okt)
    6. `file_wisuda_4okt.xlsx` (Wisuda UMP Hari 2 / 4 Okt)
    7. `file_neraca.xlsx` (File Neraca Keuangan)
- **Performa Ringan & Cepat**: Durasi eksekusi sinkronisasi serverless berkisar antara **15 s.d. 25 detik**, hemat kuota API, dan bebas risiko merusak data masa lalu.

---

## 13. UI Security Modal Konfirmasi Universal & Standarisasi Format Rupiah
- **Modal Dialog Konfirmasi Interaktif (`#confModal`)**:
  - Mencegah kekeliruan input (*human error*) atau ketidaksengajaan klik tombol hapus di dashboard produksi live:
    * **Edit Data / Penggantian Status**: Memunculkan dialog konfirmasi `"Kamu yakin untuk menginput/mengubah data ini? [Yes / No]"`.
    * **Hapus Data (Tombol Silang `✕`)**: Memunculkan dialog konfirmasi `"Kamu yakin untuk menghapus data ini? [No / Yes]"`.
  - Melindungi seluruh tabel: Transaksi Kasir (`#orderTbody`), Biaya Neraca COGS & OPEX (`#neracaTable`), Funnel Leads (`#leadsTbody`), KPI Kru (`#kpiTbody`), dan Roster Gaji Kru (`#payrollTable` & `.btn-del-payroll`).
- **Standarisasi Format Mata Uang Rupiah**:
  - Seluruh nominal kas, omzet, DP, pelunasan, dan beban neraca wajib ditampilkan dalam format baku Rupiah (`Rp X.XXX.XXX`) dengan pemisah ribuan titik tanpa desimal ganjil.

---

## 14. Spesifikasi Parser Data Historis (`parser_historical.py`)
- **Modul Produksi**: `parser_historical.py` bertugas mengolah 16 file arsip operasional (8 File Log Order + 8 File Schedule) serta sheet bulanan di `file_neraca.xlsx` untuk periode Januari s.d. Agustus 2026.
- **Hasil Rekonsiliasi Kasir vs Neraca (Varians 0,017%)**:
  - Total Omzet Realized Jan–Ags: **Rp 623.973.450** (3.218 order)
  - Total Omzet YTD (Jan–Sep 2026): **Rp 741.988.450** (3.739 order)
  - Nett Profit YTD Bersih: **Rp 414.896.451** (Margin 55,9%)
- **Mekanisme Caching**: Data olahan disimpan ke `historical_cache.json` (~203 KB). Skrip harian `deep_sync_foxe.py` otomatis memakai cache ini sehingga proses sinkronisasi instan (< 0.01 detik).

---

## 15. Protokol Investigasi & Solusi Cepat "Desync Dashboard vs Log Order" (Tombol Update Tidak Berubah)
- **Indikasi Kasus / Pertanyaan Owner**:
  Owner menanyakan *"udah di pastiin sync sama log order kan?"* atau mengeluhkan *"di dashboard belum update padahal udah klik tombol Update"*.
- **Penyebab Utama (Root Causes)**:
  1. **Fallback Cut-Off Statis**: Parameter cut-off di Javascript (`compute()` / `vTahunan()`) memiliki nilai fallback statis (misal `"2026-10-02"` atau `"2026-10-04"`), sehingga transaksi baru otomatis tersembunyi dari visual dashboard.
  2. **Integritas Objek State `oktoberLogOrder`**: Properti `state["oktoberLogOrder"]` di `foxe_full_state.json` tertimpa snapshot lama atau tidak terisi.
  3. **Fast Refresh Mode vs GitHub Pages Deploy**: Tombol `🔄 Update` di web memicu Fast Refresh dari GitHub Pages. Jika commit lokal belum di-push ke GitHub (`origin main`), atau ter-overwrite sinkronisasi Cloud Cron lama, browser client hanya me-reload data lama.
  4. **Browser Cache & BUILD_ID**: Browser client menahan cache `localStorage` dan file HTML. `BUILD_ID` wajib di-bump agar `checkNewBuild()` otomatis mendeteksi pembaruan dan memicu reload halaman secara mandiri.
- **Standar Eksekusi Resolusi Cepat**:
  1. Pastikan cut-off dihitung 100% dinamis dari tanggal order aktif tertinggi (`oktMaxDay` dari `S.orders`), bebas hardcoded.
  2. Jalankan `python deep_sync_foxe.py` untuk mengunduh 11 sumber Google Drive dan memperbarui `foxe_full_state.json`.
  3. Jalankan `python assemble_app.py` untuk membump `BUILD_ID` dan merakit bundle `index.html`.
  4. Jalankan `git add`, `git commit`, dan `git push origin main`.
  5. Instruksikan owner untuk melakukan **Hard Refresh** (`Ctrl + F5` / `Ctrl + Shift + R` di PC atau tutup tab buka baru di HP).

---

## 16. Spesifikasi Opening Gate Multi-Portal & Sistem Dual-Theme Formal Eksekutif
- **Opening Gate Multi-Portal**:
  - Halaman pembuka gerbang sistem terpadu Foxe Studio (`index.html`) menyajikan 2 Option Cards interaktif tanpa membocorkan PIN rahasia:
    * **Portal A (Foxe Keuangan · Eksekutif)**: Akses Owner & Manajemen Studio (PIN: `363636`). Membuka laporan keuangan, kasir, buku neraca COGS/OPEX, analitik tahunan, dan slip gaji karyawan.
    * **Portal B (Foxe CRM · Operasional)**: Akses Tim Operasional & Admin WhatsApp (PIN: `112233` di `flow.html`). Membuka pustaka leads prospek WhatsApp Fonnte, AI rekomendasi chat balasan cepat, demand analytics, dan webhook n8n engine.
  - Dilengkapi tombol universal navigasi kembali `← Kembali ke Pilihan Portal` di setiap keypad screen.
- **Sistem Dual-Theme Formal Eksekutif (Bebas Efek Cyberpunk)**:
  - Mengadopsi sistem desain formal modern (*Value Analytics UI*):
    * **Executive Formal Dark (`[data-theme="dark"]`)**: Kanvas midnight navy-slate (`#0f1322`), kartu permukaan dark slate-indigo (`#181d33`), hairline subtle (`#262e49`), teks putih jernih (`#f8fafc`), dan aksen sapphire/royal blue (`#3b82f6`).
    * **Executive Crisp Light (`:root`)**: Kanvas soft grey-periwinkle (`#eef2f8`), kartu permukaan pure white (`#ffffff`), hairline lembut (`#e2e8f2`), teks slate gelap kontras tinggi (`#111827`), dan aksen deep royal blue (`#2563eb`).
  - **Sinkronisasi Otomatis Lintas Portal**:
    * Pilihan tema disimpan di `localStorage.setItem("foxe_studio_theme", theme)` dan sinkron 100% antara Portal Keuangan (`index.html`) dan Portal CRM (`flow.html`).
    * Toggle tema interaktif tersedia di Opening Gate (`#btnGateTheme`), sidebar rail (`#themeSwitchPill`), topbar Keuangan (`#btnTheme`), dan topbar CRM (`#btnThemeFlow`).
    * Script early-load di `<head>` menjamin nol kedipan (*zero flash of unstyled content*).


---

## 17. Checkpoint Year-Rollover 2026 → 2027 (31 Desember 2026)
- **Commit Live (`origin/main`):** `e23c875` (`e23c875f17297874dc67863433393729d662fb57`, di atas `58ae724`, `1a40ff7`, `80b1c5d`)
- **Build & Sync ID:** `build=1798718913` | `sync=sy_20261231-1905`
- **Website Live:** https://whynunuu.github.io/FoxeStudio/ (PIN: `363636`)

### Binding Sumber Januari 2027 (`months_registry.json`)
- **Schedule (`file2_jan27.xlsx`):** `17AExTHJVNOmROfX1bntv2kw32XN7aUerTx51evFXtWg`
- **Log Order (`file1_jan27.xlsm`):** `1O5q5fXN5KBnwtGnyTzswLWCqmgO7LzR5`
- **Neraca Tab Target:** `Januari 2027` (belum dibuat tim finance, aman kosong `Rp 0`)
- **Status Lifecycle (`status: "auto"`):** Hari ini `2026-12` (`ACTIVE`) & `2027-01` (`UPCOMING`); otomatis beralih pada `00:00 WIB` 1 Januari 2027 menjadi `2027-01` (`ACTIVE`) dan `2026-12` (`CLOSING`, masa transisi 7 hari).

### Perubahan UI Frontend
- File: `assets/index-D5fuKfIf.js` & `v2/assets/index-D5fuKfIf.js`
- Menambahkan switcher tahun **`2026 | 2027`** pada komponen **Laporan Tahunan (`function Zw`)**.
- Tahun default mengikuti bulan aktif (`2026` hari ini, otomatis `2027` besok).
- Mengisolasi lookup data historis/alias 2026 (`historicalMonths`, `oktoberPipeline`, `Sep/Okt 2026`) agar tidak bocor ke tampilan 2027.

### Snapshot Metrik Terverifikasi (`sync=sy_20261231-1905`)
- **Desember 2026 (`ACTIVE`, cutoff `2026-12-31`):**
  - Log Order: **487 transaksi** | **124 shift**
  - Omzet MTD: **Rp 108.475.000** (Cash **Rp 17.090.000** + Transfer **Rp 91.385.000**)
  - Neraca (`Desember 2026`): **52 pos biaya** | 68 mutasi debit/kredit | 12 roster gaji
  - Schedule: **252 booking** (Potensi **Rp 101.950.000**, Sisa Cash-In **Rp 0**)
  - YTD 2026: **Rp 1.009.733.450**
- **Januari 2027 (`UPCOMING`):**
  - Log Order: **0 transaksi**, 0 shift (cutoff `2027-01-01`)
  - Schedule: **16 booking bersih** (`0` kebocoran Desember; rentang tanggal `2027-01-01` s.d. `2027-01-21`)
  - Potensi Pipeline: **Rp 7.375.000** | DP: **Rp 1.375.000** | Sisa Cash-In: **Rp 6.000.000**

### Catatan Incident & Perbaikan
- Saat `git merge -X ours origin/main` (`58ae724`), **9 entri booking `2026-12-26..31`** non-konflik dari `origin/main` sempat ikut tergabung ke `scheduleByMonth["2027-01"]` (menjadikan daftar 25 sesi).
- Terdeteksi saat live browser QC, lalu dibersihkan dengan membangun ulang `foxe_full_state.json` langsung dari Google Drive via `python deep_sync_foxe.py`, menyamakan `foxe_full_state.json.bak`, memverifikasi `0` tanggal Desember di `2027-01`, dan push ke `origin/main` (`e23c875`).
- Catatan tambahan: notifikasi Telegram belum terkirim di sesi ini (`Belum ada Chat ID terdaftar` — buka `@NunuFxBot` lalu klik Start bila ingin mengaktifkan kembali).
