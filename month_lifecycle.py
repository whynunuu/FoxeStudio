"""
=============================================================================
Foxe Studio — Smart Monthly Lifecycle Engine
=============================================================================
Mengatur siklus hidup setiap bulan secara otomatis dan efisien:
- FROZEN      : Tutup buku permanen. 0 download GDrive & 0 parse Excel (< 0.01s).
- CLOSING     : Masa transisi awal bulan (hari 1..grace_window_days WIB) agar
                susulan Neraca / gaji bulan sebelumnya tetap sinkron.
- ACTIVE      : Bulan berjalan aktif.
- UPCOMING    : Bulan depan (pre-load jadwal & pipeline lebih awal).
- AUTO_FREEZE : Bulan sebelumnya yang melewati grace window -> otomatis disegel
                ke closed_months_cache.json dan ditandai frozen di registry.
=============================================================================
"""

import datetime
import json
import os
from typing import Dict, List, Optional


REGISTRY_FILE = "months_registry.json"
CLOSED_CACHE_FILE = "closed_months_cache.json"


def now_wib(offset_hours: int = 7) -> datetime.datetime:
    """Return current timezone-aware datetime in WIB (default UTC+7)."""
    tz = datetime.timezone(datetime.timedelta(hours=offset_hours))
    return datetime.datetime.now(tz)


def shift_ym(ym: str, delta_months: int) -> str:
    """Shift 'YYYY-MM' by delta_months cleanly across year boundaries."""
    year, month = map(int, ym.split("-"))
    total = year * 12 + (month - 1) + delta_months
    new_year, new_month_idx = divmod(total, 12)
    return f"{new_year:04d}-{new_month_idx + 1:02d}"


def _atomic_write_json(path: str, payload: dict) -> None:
    tmp_path = f"{path}.tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    os.replace(tmp_path, path)


def load_registry(path: str = REGISTRY_FILE) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def save_registry(registry: dict, path: str = REGISTRY_FILE) -> None:
    _atomic_write_json(path, registry)


def load_closed_cache(path: str = CLOSED_CACHE_FILE) -> dict:
    if not os.path.exists(path):
        return {"months": {}}
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data, dict) and isinstance(data.get("months"), dict):
                return data
            return {"months": {}}
    except Exception:
        return {"months": {}}


def save_closed_cache(cache: dict, path: str = CLOSED_CACHE_FILE) -> None:
    _atomic_write_json(path, cache)


def resolve_month_states(
    registry: dict,
    now_dt: Optional[datetime.datetime] = None,
    reparse_months: Optional[List[str]] = None,
    freeze_months: Optional[List[str]] = None,
) -> Dict[str, str]:
    """
    Evaluate lifecycle mode for each non-historical month in registry:
      - 'reparse'     : explicit --reparse override (force live download + parse)
      - 'frozen'      : permanently frozen (serve from cache, 0 download)
      - 'active'      : current WIB month
      - 'upcoming'    : next month (current_ym + 1)
      - 'closing'     : previous month within grace_window_days (1..grace_window_days)
      - 'auto_freeze' : past auto month beyond grace window (parse once & freeze)
      - 'future'      : beyond next_ym (skip)
    """
    if now_dt is None:
        offset = int(registry.get("timezone_offset_hours", 7) or 7)
        now_dt = now_wib(offset)

    grace_days = int(registry.get("grace_window_days", 7) or 7)
    current_ym = now_dt.strftime("%Y-%m")
    next_ym = shift_ym(current_ym, 1)
    prev_ym = shift_ym(current_ym, -1)

    reparse_set = set(reparse_months or [])
    freeze_set = set(freeze_months or [])
    modes: Dict[str, str] = {}

    for entry in registry.get("months", []):
        if entry.get("cache_source") == "historical_cache.json":
            continue
        ym = entry["ym"]
        status = entry.get("status", "auto")

        if ym in reparse_set:
            modes[ym] = "reparse"
        elif ym in freeze_set or status == "frozen":
            modes[ym] = "frozen"
        elif ym == current_ym:
            modes[ym] = "active"
        elif ym == next_ym:
            modes[ym] = "upcoming"
        elif ym == prev_ym and now_dt.day <= grace_days:
            modes[ym] = "closing"
        elif ym < current_ym:
            modes[ym] = "auto_freeze"
        else:
            modes[ym] = "future"

    return modes


def _has_real_order(log_order_data: Optional[dict], ym: str) -> bool:
    if not log_order_data:
        return False
    for o in log_order_data.get("orders", []):
        tgl = str(o.get("tanggal") or "")
        total = float(o.get("total") or 0)
        if tgl.startswith(f"{ym}-") and total > 0:
            return True
    return False


def determine_active_month(
    registry: dict,
    parsed_log_orders: Dict[str, dict],
    now_dt: Optional[datetime.datetime] = None,
) -> str:
    """
    Opsi A Smart Switch:
    - Stay on current WIB calendar month (e.g. 2026-11 on 30 Nov) while closing.
    - Switch early to next_ym if next_ym already has >= 1 real order in Log Order.
    - Automatically switches to new month at 00:00 WIB on the 1st.
    """
    if now_dt is None:
        offset = int(registry.get("timezone_offset_hours", 7) or 7)
        now_dt = now_wib(offset)

    current_ym = now_dt.strftime("%Y-%m")
    next_ym = shift_ym(current_ym, 1)
    registered_yms = [m["ym"] for m in registry.get("months", [])]

    if next_ym in registered_yms and _has_real_order(parsed_log_orders.get(next_ym), next_ym):
        return next_ym

    if current_ym in registered_yms:
        return current_ym

    past_or_cur = [ym for ym in registered_yms if ym <= current_ym]
    if past_or_cur:
        return past_or_cur[-1]
    return registered_yms[-1] if registered_yms else current_ym
