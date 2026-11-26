"""
data_manager.py – Persistence & validation layer for Recycling Drive Dashboard.

Handles:
  • CRUD operations for recyclable‑material collection records.
  • CSV / JSON dual‑format local storage with automatic schema checks.
  • Defensive input validation helpers.
  • Summary / aggregation computation.
  • Backup & restore utilities.
  • Activity audit logging.
"""

import csv
import json
import os
import re
import shutil
from datetime import datetime, date, timedelta
from dataclasses import dataclass, field, asdict
from typing import List, Optional, Dict, Tuple
import uuid
import math

# ─── Constants ──────────────────────────────────────────────────────────────
DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
CSV_PATH = os.path.join(DATA_DIR, "records.csv")
JSON_PATH = os.path.join(DATA_DIR, "records.json")
BACKUP_DIR = os.path.join(DATA_DIR, "backups")
LOG_PATH = os.path.join(DATA_DIR, "activity_log.json")

CATEGORIES = [
    "Paper",
    "Plastic",
    "Glass",
    "Metal",
    "Electronics",
    "Organic Waste",
    "Textiles",
    "Cardboard",
    "Batteries",
    "Other",
]

UNITS = ["kg", "lbs", "items", "bags", "tons"]

CSV_FIELDS = [
    "id",
    "date",
    "category",
    "item_name",
    "quantity",
    "unit",
    "collector",
    "location",
    "notes",
]

# Configurable thresholds for warning system
THRESHOLDS = {
    "high_quantity": 500,       # Warn when category total exceeds this
    "low_quantity": 5,          # Warn when category total is below this
    "daily_spike": 200,         # Warn when single-day collection exceeds this
    "inactive_days": 7,         # Warn when no collection for this many days
    "max_records_warning": 1000,  # Warn when total records approach this
}


# ─── Data Model ─────────────────────────────────────────────────────────────
@dataclass
class RecyclingRecord:
    id: str = ""
    date: str = ""
    category: str = ""
    item_name: str = ""
    quantity: float = 0.0
    unit: str = "kg"
    collector: str = ""
    location: str = ""
    notes: str = ""

    def __post_init__(self):
        if not self.id:
            self.id = uuid.uuid4().hex[:8]
        if not self.date:
            self.date = date.today().isoformat()


# ─── Validation Helpers ─────────────────────────────────────────────────────

def validate_quantity(value) -> float:
    """Return a positive float or raise ValueError."""
    try:
        q = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"Quantity must be a number, got '{value}'.")
    if q <= 0:
        raise ValueError("Quantity must be greater than zero.")
    if q > 1_000_000:
        raise ValueError("Quantity exceeds the maximum allowed (1,000,000).")
    if math.isnan(q) or math.isinf(q):
        raise ValueError("Quantity must be a finite number.")
    return round(q, 2)


def validate_date_str(d: str) -> str:
    """Ensure the string is a valid ISO date (YYYY‑MM‑DD)."""
    try:
        parsed = datetime.strptime(d, "%Y-%m-%d")
    except ValueError:
        raise ValueError(f"Invalid date format: '{d}'. Expected YYYY-MM-DD.")
    # Don't allow future dates
    if parsed.date() > date.today():
        raise ValueError(f"Date '{d}' is in the future.")
    return d


def validate_category(cat: str) -> str:
    if cat not in CATEGORIES:
        raise ValueError(f"Unknown category '{cat}'. Must be one of {CATEGORIES}.")
    return cat


def sanitize_text(text: str, max_len: int = 200) -> str:
    """Strip dangerous characters and limit length."""
    if not isinstance(text, str):
        text = str(text)
    text = re.sub(r"[^\w\s.,;:!?'\"-]", "", text.strip())
    return text[:max_len]


def validate_record(rec_dict: dict) -> List[str]:
    """Validate a full record dict. Returns list of error messages (empty = valid)."""
    errors = []
    if not rec_dict.get("item_name", "").strip():
        errors.append("Item name is required.")
    try:
        validate_quantity(rec_dict.get("quantity", 0))
    except ValueError as e:
        errors.append(str(e))
    if rec_dict.get("date"):
        try:
            validate_date_str(rec_dict["date"])
        except ValueError as e:
            errors.append(str(e))
    if rec_dict.get("category") and rec_dict["category"] not in CATEGORIES:
        errors.append(f"Invalid category: {rec_dict['category']}")
    if rec_dict.get("unit") and rec_dict["unit"] not in UNITS:
        errors.append(f"Invalid unit: {rec_dict['unit']}")
    return errors


# ─── Activity Log ────────────────────────────────────────────────────────────

def log_activity(action: str, user: str = "system", details: str = ""):
    """Append an entry to the activity audit log."""
    _ensure_data_dir()
    entry = {
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "action": action,
        "user": user,
        "details": details,
    }
    logs = load_activity_log()
    logs.append(entry)
    # Keep only the last 500 entries
    logs = logs[-500:]
    try:
        with open(LOG_PATH, "w", encoding="utf-8") as f:
            json.dump(logs, f, indent=2, ensure_ascii=False)
    except (PermissionError, OSError):
        pass


def load_activity_log() -> List[dict]:
    """Load the activity log."""
    if not os.path.exists(LOG_PATH):
        return []
    try:
        with open(LOG_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, list) else []
    except (json.JSONDecodeError, FileNotFoundError, PermissionError):
        return []


# ─── File I/O ────────────────────────────────────────────────────────────────

def _ensure_data_dir():
    os.makedirs(DATA_DIR, exist_ok=True)


def load_records_json() -> List[dict]:
    """Load records from JSON; return empty list on failure."""
    _ensure_data_dir()
    if not os.path.exists(JSON_PATH):
        return []
    try:
        with open(JSON_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, list):
            return data
        return []
    except (json.JSONDecodeError, FileNotFoundError, PermissionError):
        return []


def save_records_json(records: List[dict]):
    _ensure_data_dir()
    with open(JSON_PATH, "w", encoding="utf-8") as f:
        json.dump(records, f, indent=2, ensure_ascii=False)


def load_records_csv() -> List[dict]:
    _ensure_data_dir()
    if not os.path.exists(CSV_PATH):
        return []
    try:
        with open(CSV_PATH, "r", newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            return [row for row in reader]
    except (FileNotFoundError, PermissionError, csv.Error):
        return []


def save_records_csv(records: List[dict]):
    _ensure_data_dir()
    with open(CSV_PATH, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        writer.writeheader()
        for rec in records:
            writer.writerow({k: rec.get(k, "") for k in CSV_FIELDS})


def save_records(records: List[dict]):
    """Persist to both JSON and CSV."""
    save_records_json(records)
    save_records_csv(records)


def load_records() -> List[dict]:
    """Load from JSON (primary); fall back to CSV."""
    records = load_records_json()
    if not records:
        records = load_records_csv()
    return records


# ─── Backup & Restore ───────────────────────────────────────────────────────

def create_backup(user: str = "system") -> str:
    """Create a timestamped backup of current data. Returns backup filename."""
    os.makedirs(BACKUP_DIR, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_name = f"backup_{timestamp}.json"
    backup_path = os.path.join(BACKUP_DIR, backup_name)
    records = load_records()
    with open(backup_path, "w", encoding="utf-8") as f:
        json.dump(records, f, indent=2, ensure_ascii=False)
    log_activity("backup_created", user, f"Backup: {backup_name} ({len(records)} records)")
    return backup_name


def list_backups() -> List[dict]:
    """Return list of available backups with metadata."""
    if not os.path.exists(BACKUP_DIR):
        return []
    backups = []
    for fname in sorted(os.listdir(BACKUP_DIR), reverse=True):
        if fname.endswith(".json"):
            fpath = os.path.join(BACKUP_DIR, fname)
            try:
                size = os.path.getsize(fpath)
                with open(fpath, "r", encoding="utf-8") as f:
                    data = json.load(f)
                count = len(data) if isinstance(data, list) else 0
                backups.append({
                    "filename": fname,
                    "size_kb": round(size / 1024, 1),
                    "records": count,
                    "created": fname.replace("backup_", "").replace(".json", ""),
                })
            except (json.JSONDecodeError, OSError):
                pass
    return backups


def restore_backup(filename: str, user: str = "system") -> int:
    """Restore data from a backup file. Returns number of records restored."""
    backup_path = os.path.join(BACKUP_DIR, filename)
    if not os.path.exists(backup_path):
        raise FileNotFoundError(f"Backup '{filename}' not found.")
    with open(backup_path, "r", encoding="utf-8") as f:
        records = json.load(f)
    if not isinstance(records, list):
        raise ValueError("Invalid backup file format.")
    save_records(records)
    log_activity("backup_restored", user, f"Restored: {filename} ({len(records)} records)")
    return len(records)


# ─── CRUD ────────────────────────────────────────────────────────────────────

def add_record(record: RecyclingRecord, user: str = "system") -> List[dict]:
    records = load_records()
    records.append(asdict(record))
    save_records(records)
    log_activity("record_added", user, f"{record.item_name} ({record.quantity} {record.unit})")
    return records


def delete_record(record_id: str, user: str = "system") -> List[dict]:
    records = load_records()
    deleted = [r for r in records if r.get("id") == record_id]
    records = [r for r in records if r.get("id") != record_id]
    save_records(records)
    if deleted:
        d = deleted[0]
        log_activity("record_deleted", user, f"{d.get('item_name','')} (ID: {record_id})")
    return records


def update_record(record_id: str, updates: dict, user: str = "system") -> List[dict]:
    records = load_records()
    for r in records:
        if r.get("id") == record_id:
            old_name = r.get("item_name", "")
            r.update(updates)
            log_activity("record_updated", user, f"{old_name} (ID: {record_id})")
            break
    save_records(records)
    return records


# ─── Search & Filter ────────────────────────────────────────────────────────

def search_records(records: List[dict], keyword: str) -> List[dict]:
    """Case‑insensitive keyword search across all text fields."""
    kw = keyword.lower()
    return [
        r for r in records
        if any(kw in str(v).lower() for v in r.values())
    ]


def filter_by_category(records: List[dict], category: str) -> List[dict]:
    return [r for r in records if r.get("category") == category]


def filter_by_date_range(records: List[dict], start: str, end: str) -> List[dict]:
    return [
        r for r in records
        if start <= r.get("date", "") <= end
    ]


def filter_by_collector(records: List[dict], collector: str) -> List[dict]:
    return [r for r in records if r.get("collector") == collector]


def filter_by_location(records: List[dict], location: str) -> List[dict]:
    return [r for r in records if r.get("location") == location]


# ─── Aggregation / Summary ──────────────────────────────────────────────────

def compute_summary(records: List[dict]) -> Dict:
    """Return aggregated metrics for the dashboard."""
    if not records:
        return {
            "total_records": 0,
            "total_quantity": 0,
            "avg_quantity": 0,
            "max_quantity": 0,
            "min_quantity": 0,
            "std_dev": 0,
            "by_category": {},
            "by_location": {},
            "by_collector": {},
            "by_unit": {},
            "daily_totals": {},
            "weekly_totals": {},
            "top_items": [],
            "recent_records": [],
            "date_range": {"start": "", "end": ""},
            "category_counts": {},
        }

    total_qty = 0.0
    quantities = []
    by_cat: Dict[str, float] = {}
    by_loc: Dict[str, float] = {}
    by_col: Dict[str, float] = {}
    by_unit: Dict[str, int] = {}
    daily: Dict[str, float] = {}
    item_counts: Dict[str, float] = {}
    cat_counts: Dict[str, int] = {}
    all_dates = []

    for r in records:
        try:
            q = float(r.get("quantity", 0))
        except (TypeError, ValueError):
            q = 0.0
        total_qty += q
        quantities.append(q)

        cat = r.get("category", "Other")
        by_cat[cat] = by_cat.get(cat, 0) + q
        cat_counts[cat] = cat_counts.get(cat, 0) + 1

        loc = r.get("location", "Unknown")
        if loc:
            by_loc[loc] = by_loc.get(loc, 0) + q

        col = r.get("collector", "Unknown")
        if col:
            by_col[col] = by_col.get(col, 0) + q

        unit = r.get("unit", "kg")
        by_unit[unit] = by_unit.get(unit, 0) + 1

        d = r.get("date", "")
        if d:
            daily[d] = daily.get(d, 0) + q
            all_dates.append(d)

        item = r.get("item_name", "")
        if item:
            item_counts[item] = item_counts.get(item, 0) + q

    n = len(records)
    avg = total_qty / n if n else 0
    max_q = max(quantities) if quantities else 0
    min_q = min(quantities) if quantities else 0

    # Standard deviation
    if n > 1:
        variance = sum((q - avg) ** 2 for q in quantities) / (n - 1)
        std_dev = math.sqrt(variance)
    else:
        std_dev = 0

    top_items = sorted(item_counts.items(), key=lambda x: x[1], reverse=True)[:10]

    # Weekly totals
    weekly: Dict[str, float] = {}
    for d_str, qty in daily.items():
        try:
            dt = datetime.strptime(d_str, "%Y-%m-%d")
            week_start = dt - timedelta(days=dt.weekday())
            week_key = week_start.strftime("%Y-%m-%d")
            weekly[week_key] = weekly.get(week_key, 0) + qty
        except ValueError:
            pass

    # Recent records (last 5)
    sorted_records = sorted(records, key=lambda r: r.get("date", ""), reverse=True)
    recent = sorted_records[:5]

    # Date range
    sorted_dates = sorted(all_dates) if all_dates else []
    date_range = {
        "start": sorted_dates[0] if sorted_dates else "",
        "end": sorted_dates[-1] if sorted_dates else "",
    }

    return {
        "total_records": n,
        "total_quantity": round(total_qty, 2),
        "avg_quantity": round(avg, 2),
        "max_quantity": round(max_q, 2),
        "min_quantity": round(min_q, 2),
        "std_dev": round(std_dev, 2),
        "by_category": dict(sorted(by_cat.items(), key=lambda x: x[1], reverse=True)),
        "by_location": dict(sorted(by_loc.items(), key=lambda x: x[1], reverse=True)),
        "by_collector": dict(sorted(by_col.items(), key=lambda x: x[1], reverse=True)),
        "by_unit": dict(sorted(by_unit.items(), key=lambda x: x[1], reverse=True)),
        "daily_totals": dict(sorted(daily.items())),
        "weekly_totals": dict(sorted(weekly.items())),
        "top_items": top_items,
        "recent_records": recent,
        "date_range": date_range,
        "category_counts": dict(sorted(cat_counts.items(), key=lambda x: x[1], reverse=True)),
    }


def compute_threshold_warnings(summary: Dict) -> List[dict]:
    """Generate threshold-based warnings. Returns list of {level, message} dicts."""
    warnings = []

    for cat, qty in summary.get("by_category", {}).items():
        if qty > THRESHOLDS["high_quantity"]:
            warnings.append({
                "level": "high",
                "icon": "🔴",
                "message": f"**{cat}** has exceeded {THRESHOLDS['high_quantity']} units "
                           f"({qty:,.1f}). Schedule a pickup immediately.",
            })
        elif qty > THRESHOLDS["high_quantity"] * 0.8:
            warnings.append({
                "level": "medium",
                "icon": "🟡",
                "message": f"**{cat}** is approaching the limit at {qty:,.1f} units "
                           f"(threshold: {THRESHOLDS['high_quantity']}).",
            })
        if qty < THRESHOLDS["low_quantity"]:
            warnings.append({
                "level": "low",
                "icon": "🔵",
                "message": f"**{cat}** has very low collection ({qty:,.1f}). "
                           f"Promote recycling awareness for this category.",
            })

    # Check for daily spikes
    for day, qty in summary.get("daily_totals", {}).items():
        if qty > THRESHOLDS["daily_spike"]:
            warnings.append({
                "level": "medium",
                "icon": "🟡",
                "message": f"Unusual spike on **{day}**: {qty:,.1f} units collected in a single day.",
            })

    # Check for inactive days
    date_range = summary.get("date_range", {})
    if date_range.get("end"):
        try:
            last_date = datetime.strptime(date_range["end"], "%Y-%m-%d").date()
            days_inactive = (date.today() - last_date).days
            if days_inactive > THRESHOLDS["inactive_days"]:
                warnings.append({
                    "level": "medium",
                    "icon": "🟠",
                    "message": f"No new collections in **{days_inactive} days**. "
                               f"Last entry was on {date_range['end']}.",
                })
        except ValueError:
            pass

    # Record count warning
    total = summary.get("total_records", 0)
    if total > THRESHOLDS["max_records_warning"]:
        warnings.append({
            "level": "low",
            "icon": "🔵",
            "message": f"Database has **{total}** records. Consider archiving old data.",
        })

    return warnings


# ─── Sample Data Seeder ─────────────────────────────────────────────────────

def seed_sample_data(count: int = 40) -> List[dict]:
    """Generate realistic sample records for demo/testing."""
    import random

    items_by_cat = {
        "Paper": ["Newspapers", "Office Paper", "Magazines", "Envelopes", "Notebooks"],
        "Plastic": ["PET Bottles", "HDPE Containers", "Plastic Bags", "Food Packaging", "Straws"],
        "Glass": ["Glass Bottles", "Jars", "Window Glass", "Light Bulbs"],
        "Metal": ["Aluminum Cans", "Steel Cans", "Copper Wire", "Tin Foil"],
        "Electronics": ["Old Phones", "Keyboards", "Cables", "Circuit Boards"],
        "Organic Waste": ["Food Scraps", "Yard Waste", "Coffee Grounds", "Fruit Peels"],
        "Textiles": ["Old Clothes", "Towels", "Bed Sheets", "Shoes"],
        "Cardboard": ["Shipping Boxes", "Cereal Boxes", "Egg Cartons", "Toilet Rolls"],
        "Batteries": ["AA Batteries", "Laptop Batteries", "Car Batteries", "Button Cells"],
        "Other": ["Mixed Recyclables", "Composites", "Tetra Paks"],
    }

    collectors = ["Alice", "Bob", "Charlie", "Diana", "Eve", "Frank", "Grace", "Hank"]
    locations = [
        "Main Campus", "Library", "Cafeteria", "Sports Complex",
        "Admin Block", "Lab Wing", "Hostel A", "Hostel B", "Parking Lot",
    ]

    records: List[dict] = []
    base = date(2026, 10, 1)

    for _ in range(count):
        cat = random.choice(CATEGORIES)
        items = items_by_cat.get(cat, ["Misc Item"])
        day_offset = random.randint(0, 55)
        d = date.fromordinal(base.toordinal() + day_offset)
        rec = RecyclingRecord(
            date=d.isoformat(),
            category=cat,
            item_name=random.choice(items),
            quantity=round(random.uniform(0.5, 150.0), 2),
            unit=random.choice(["kg", "items", "bags"]),
            collector=random.choice(collectors),
            location=random.choice(locations),
            notes=random.choice(["", "Good condition", "Sorted", "Needs cleaning", "Bulk pickup"]),
        )
        records.append(asdict(rec))

    save_records(records)
    log_activity("sample_data_seeded", "system", f"{count} records generated")
    return records


# ─── Bulk Import ─────────────────────────────────────────────────────────────

def bulk_import_csv(file_content: str, user: str = "system") -> tuple:
    """
    Import CSV text. Returns (imported_records, error_rows).
    Each error_row is (line_number, row_dict, error_message).
    """
    import io
    imported = []
    errors = []
    reader = csv.DictReader(io.StringIO(file_content))
    for i, row in enumerate(reader, start=2):
        try:
            q = validate_quantity(row.get("quantity", ""))
            cat = row.get("category", "Other")
            if cat not in CATEGORIES:
                cat = "Other"
            d = row.get("date", date.today().isoformat())
            try:
                validate_date_str(d)
            except ValueError:
                d = date.today().isoformat()

            rec = RecyclingRecord(
                date=d,
                category=cat,
                item_name=sanitize_text(row.get("item_name", "")),
                quantity=q,
                unit=row.get("unit", "kg") if row.get("unit") in UNITS else "kg",
                collector=sanitize_text(row.get("collector", "")),
                location=sanitize_text(row.get("location", "")),
                notes=sanitize_text(row.get("notes", "")),
            )
            imported.append(asdict(rec))
        except ValueError as e:
            errors.append((i, row, str(e)))

    if imported:
        existing = load_records()
        existing.extend(imported)
        save_records(existing)
        log_activity("bulk_import", user, f"Imported {len(imported)} records, {len(errors)} errors")

    return imported, errors


# ─── Export Helpers ──────────────────────────────────────────────────────────

def export_summary_markdown(summary: Dict) -> str:
    """Generate a Markdown report string."""
    lines = [
        "# ♻️ Recycling Drive Dashboard – Summary Report",
        f"**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
        "## Overview",
        "| Metric | Value |",
        "|--------|-------|",
        f"| Total Records | {summary['total_records']} |",
        f"| Total Quantity | {summary['total_quantity']} |",
        f"| Average per Entry | {summary['avg_quantity']} |",
        f"| Max Single Entry | {summary.get('max_quantity', 'N/A')} |",
        f"| Min Single Entry | {summary.get('min_quantity', 'N/A')} |",
        f"| Std Deviation | {summary.get('std_dev', 'N/A')} |",
        f"| Date Range | {summary.get('date_range', {}).get('start', '')} to {summary.get('date_range', {}).get('end', '')} |",
        "",
        "## Breakdown by Category",
        "| Category | Quantity | Entries |",
        "|----------|----------|---------|",
    ]
    cat_counts = summary.get("category_counts", {})
    for cat, qty in summary.get("by_category", {}).items():
        count = cat_counts.get(cat, "–")
        lines.append(f"| {cat} | {round(qty, 2)} | {count} |")

    lines.append("")
    lines.append("## Top Collectors")
    lines.append("| Collector | Quantity |")
    lines.append("|-----------|----------|")
    for col, qty in summary.get("by_collector", {}).items():
        lines.append(f"| {col} | {round(qty, 2)} |")

    lines.append("")
    lines.append("## Top Items")
    lines.append("| Item | Quantity |")
    lines.append("|------|----------|")
    for item, qty in summary.get("top_items", []):
        lines.append(f"| {item} | {round(qty, 2)} |")

    lines.append("")
    lines.append("## Collection by Location")
    lines.append("| Location | Quantity |")
    lines.append("|----------|----------|")
    for loc, qty in summary.get("by_location", {}).items():
        lines.append(f"| {loc} | {round(qty, 2)} |")

    lines.append("")
    lines.append("---")
    lines.append("*Report generated by Recycling Drive Dashboard*")
    return "\n".join(lines)


def export_plain_text_log(records: List[dict]) -> str:
    """Generate a plain-text audit log."""
    lines = [
        "=" * 60,
        "RECYCLING DRIVE DASHBOARD – AUDIT LOG",
        f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"Total Records: {len(records)}",
        "=" * 60,
        "",
    ]
    for i, r in enumerate(records, 1):
        lines.append(f"Record #{i}")
        lines.append(f"  ID:        {r.get('id', '')}")
        lines.append(f"  Date:      {r.get('date', '')}")
        lines.append(f"  Category:  {r.get('category', '')}")
        lines.append(f"  Item:      {r.get('item_name', '')}")
        lines.append(f"  Quantity:  {r.get('quantity', '')} {r.get('unit', '')}")
        lines.append(f"  Collector: {r.get('collector', '')}")
        lines.append(f"  Location:  {r.get('location', '')}")
        lines.append(f"  Notes:     {r.get('notes', '')}")
        lines.append("-" * 40)
    return "\n".join(lines)
