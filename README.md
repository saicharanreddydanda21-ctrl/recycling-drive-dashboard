# ♻️ Recycling Drive Dashboard

> **Project #47** | Domain: Environment & Sustainability | Hackathon – Everyday Innovators

A full-featured **Python + Streamlit** web application that tracks recyclable materials collected by category and visualizes totals with interactive charts, smart alerts, and comprehensive data management.

---

## ✨ Features

### Core Features (Must-Have) ✅
| Feature | Description |
|---------|-------------|
| **🔐 User Authentication** | Login / Register system with SHA-256 hashed passwords and role-based access |
| **📊 Interactive Dashboard** | KPI cards, bar charts, pie charts, area trends, weekly summaries |
| **✅ Defensive Input Validation** | Real-time sanitization, range checks, type validation, regex filtering |
| **💾 Dual Persistence** | Automatic read/write to both JSON and CSV with schema checks and fallback |
| **🔍 Record Query & Search** | Multi-criteria filtering (keyword, category, collector, date range) |
| **📋 Executive Summary** | Totals, averages, std deviation, top items, collector leaderboard |
| **📈 Visual Data Plotting** | Matplotlib charts – bar, pie, area, box plot, heatmap, stacked area |

### Stretch Features (Good-to-Have) ✅
| Feature | Description |
|---------|-------------|
| **📤 Multi-Format Export** | Download as CSV, JSON, Markdown report, and plain-text audit log |
| **⚠️ Smart Threshold Alerts** | 4-level warning system (high, approaching, low, inactive) with visual indicators |
| **🖥️ Rich GUI** | Full Streamlit web interface with styled CSS, tabs, and responsive layout |
| **📥 Bulk CSV Import** | Upload CSV files with automatic validation and row-by-row error reporting |
| **✏️ Edit Records** | Full CRUD – update any existing record with validated form |
| **💾 Backup & Restore** | Timestamped backups with one-click restore |
| **📜 Activity Audit Log** | Tracks all user actions (login, add, edit, delete, import, backup) |

---

## 🛠️ Tech Stack

| Layer | Technology |
|-------|-----------|
| **Frontend/UI** | Streamlit with custom CSS styling |
| **Backend Logic** | Python 3.10+ (dataclasses, hashlib, math, uuid, datetime) |
| **Data Storage** | Local JSON + CSV dual persistence with schema validation |
| **Visualization** | Matplotlib (bar, pie, area, box plot, heatmap), Pandas for data wrangling |
| **Authentication** | SHA-256 password hashing, session-state auth gate |

---

## 🚀 Getting Started

### Prerequisites
- Python 3.10 or higher

### Installation

```bash
# 1. Clone or navigate to the project directory
cd clude

# 2. Install dependencies
pip install -r requirements.txt

# 3. Run the application
streamlit run app.py
```

### Default Login Credentials

| Role | Username | Password |
|------|----------|----------|
| Admin | `admin` | `admin123` |
| Viewer | `user` | `user123` |

---

## 📁 Project Structure

```
clude/
├── app.py                  # Main Streamlit application (UI + auth + pages)
├── data_manager.py         # Data layer (CRUD, validation, analytics, I/O)
├── requirements.txt        # Python dependencies
├── README.md               # Project documentation
└── data/                   # Auto-created data directory
    ├── records.json        # Primary data store
    ├── records.csv         # CSV mirror
    ├── users.json          # User credentials (auto-created)
    ├── activity_log.json   # Audit trail
    └── backups/            # Timestamped backup snapshots
```

---

## 📊 Pages & Navigation

### 1. 📊 Dashboard
- 6 KPI cards (total entries, quantity, average, max, categories, collectors)
- Horizontal bar chart & pie chart for category breakdown
- Daily collection trend with moving average overlay
- Weekly totals bar chart
- Top collected items table & recent collections feed
- Smart threshold alerts (🔴 high, 🟡 approaching, 🔵 low, 🟠 inactive)

### 2. ➕ Add Record
- Validated form with date picker, category dropdown, quantity input
- Real-time error messages for invalid entries
- Demonstration-ready: shows how validation catches blank names, bad quantities

### 3. 📋 View & Search Records
- Full data table with sortable columns
- 4-way filtering: keyword, category, collector, date range
- Filtered summary stats (records, total, average)
- Record deletion with confirmation

### 4. ✏️ Edit Record
- Select any record by ID and modify all fields
- Pre-populated form with current values
- Same defensive validation as Add Record

### 5. 📈 Analytics & Charts
- **By Category**: bar chart, entry counts, avg per entry, stacked area over time
- **By Collector**: leaderboard with 🥇🥈🥉 rankings, bar chart
- **By Location**: bar chart + Location × Category heatmap
- **Statistics**: std deviation, min/max, unit distribution pie, box plots

### 6. 📥 Import / Export
- **Bulk Import**: upload CSV with automatic validation and error log
- **Export**: download in 4 formats (CSV, JSON, Markdown report, TXT audit log)
- **Backup & Restore**: create/restore timestamped snapshots

### 7. 📜 Activity Log
- Audit trail of all system actions
- Filterable by action type and user
- Timestamps for every operation

### 8. ⚙️ Settings
- Seed sample data (10–100 records)
- Alert threshold configuration display
- Backup-before-clear safety feature
- Danger zone: clear all data
- About section

---

## 🛡️ Error Handling & Validation

- **File corruption recovery**: `try-except` blocks catch `FileNotFoundError`, `JSONDecodeError`, and `PermissionError`, automatically falling back to clean defaults
- **Input validation**: centralized validators for quantity (positive, finite, ≤ 1M), dates (ISO format, no future), categories (enum check), text (regex sanitization, length cap)
- **Bulk import**: row-by-row validation with detailed error log per failing row
- **Graceful degradation**: if JSON is corrupted, falls back to CSV; if both fail, starts fresh

---

## 📝 Sample Data

The app includes a built-in data seeder that generates **realistic test records** with:
- 10 material categories with category-specific item names
- 8 collectors and 9 campus locations
- Varied quantities (0.5 – 150), multiple units, and descriptive notes
- Date spread across ~55 days for meaningful trend analysis

---

## 🎓 Demo Walkthrough

1. **Launch** → Login with `admin` / `admin123`
2. **Seed data** → Settings → Seed 40 sample records
3. **Dashboard** → Explore KPI cards, charts, and threshold alerts
4. **Add Record** → Enter a new item; try invalid inputs to show validation
5. **View Records** → Filter by category and keyword; delete a record
6. **Edit Record** → Modify an existing entry
7. **Analytics** → Browse tabs: Category, Collector, Location, Statistics
8. **Export** → Download a Markdown summary report
9. **Close & Relaunch** → Verify data persists across sessions
10. **Activity Log** → Review the audit trail of all actions

---

## 📄 License

This project was built for the **Everyday Innovators Hackathon**.
