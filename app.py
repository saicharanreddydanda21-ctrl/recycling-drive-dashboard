"""
♻️ Recycling Drive Dashboard
─────────────────────────────
A Streamlit web application that tracks recyclable materials collected
by category and visualises totals with interactive charts, search/filter,
bulk import/export, and local CSV/JSON persistence.

Run:  streamlit run app.py
"""

import streamlit as st
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib
matplotlib.use("Agg")
from datetime import date, datetime, timedelta
import json
import hashlib
import os

from data_manager import (
    CATEGORIES, UNITS, CSV_FIELDS, THRESHOLDS,
    RecyclingRecord,
    load_records, save_records, add_record, delete_record, update_record,
    search_records, filter_by_category, filter_by_date_range,
    filter_by_collector, filter_by_location,
    compute_summary, compute_threshold_warnings, seed_sample_data,
    validate_quantity, validate_date_str, validate_category, sanitize_text,
    validate_record,
    bulk_import_csv, export_summary_markdown, export_plain_text_log,
    save_records_csv, load_records_json, save_records_json,
    create_backup, list_backups, restore_backup,
    log_activity, load_activity_log,
)

# ─── Page Config ────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="♻️ Recycling Drive Dashboard",
    page_icon="♻️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ─── Custom CSS ─────────────────────────────────────────────────────────────
st.markdown("""
<style>
    .main-header {
        background: linear-gradient(135deg, #2d6a4f 0%, #40916c 50%, #52b788 100%);
        padding: 1.5rem 2rem;
        border-radius: 12px;
        margin-bottom: 1.5rem;
        color: white;
        text-align: center;
    }
    .main-header h1 { margin: 0; font-size: 2.2rem; }
    .main-header p  { margin: 0.3rem 0 0 0; opacity: 0.9; font-size: 1.05rem; }
    .metric-card {
        background: #f8f9fa;
        border-left: 4px solid #40916c;
        padding: 1rem 1.2rem;
        border-radius: 8px;
        margin-bottom: 0.5rem;
    }
    .metric-card h3 { margin: 0; color: #2d6a4f; font-size: 1.6rem; }
    .metric-card p  { margin: 0; color: #6c757d; font-size: 0.85rem; }
    .warning-box {
        background: #fff3cd;
        border-left: 4px solid #ffc107;
        padding: 0.8rem 1rem;
        border-radius: 6px;
        margin: 0.5rem 0;
        font-size: 0.9rem;
    }
    .danger-box {
        background: #f8d7da;
        border-left: 4px solid #dc3545;
        padding: 0.8rem 1rem;
        border-radius: 6px;
        margin: 0.5rem 0;
        font-size: 0.9rem;
    }
    .info-box {
        background: #d1ecf1;
        border-left: 4px solid #17a2b8;
        padding: 0.8rem 1rem;
        border-radius: 6px;
        margin: 0.5rem 0;
        font-size: 0.9rem;
    }
    .success-box {
        background: #d4edda;
        border-left: 4px solid #28a745;
        padding: 0.8rem 1rem;
        border-radius: 6px;
        margin: 0.5rem 0;
        font-size: 0.9rem;
    }
    .login-header {
        text-align: center;
        margin-bottom: 1.5rem;
    }
    .login-header h2 { color: #2d6a4f; margin: 0.5rem 0 0.2rem 0; }
    .login-header p  { color: #6c757d; font-size: 0.9rem; margin: 0; }
    .login-footer {
        text-align: center;
        margin-top: 1rem;
        font-size: 0.8rem;
        color: #adb5bd;
    }
    .recent-card {
        background: #f8f9fa;
        border: 1px solid #e9ecef;
        border-radius: 8px;
        padding: 0.8rem 1rem;
        margin-bottom: 0.5rem;
    }
    .stat-highlight {
        background: linear-gradient(135deg, #2d6a4f, #52b788);
        color: white;
        padding: 1.2rem;
        border-radius: 10px;
        text-align: center;
    }
    .stat-highlight h2 { margin: 0; font-size: 2rem; }
    .stat-highlight p  { margin: 0.2rem 0 0 0; opacity: 0.85; font-size: 0.85rem; }
</style>
""", unsafe_allow_html=True)


# ═══════════════════════════════════════════════════════════════════════════
# AUTH: User management with local JSON file
# ═══════════════════════════════════════════════════════════════════════════

USERS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "users.json")


def _hash_password(password: str) -> str:
    """Hash a password with SHA-256 for simple local storage."""
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def _load_users() -> dict:
    """Load users from JSON file. Returns dict of {username: {password_hash, role, name}}."""
    if not os.path.exists(USERS_FILE):
        default_users = {
            "admin": {
                "password_hash": _hash_password("admin123"),
                "role": "admin",
                "name": "Administrator",
            },
            "user": {
                "password_hash": _hash_password("user123"),
                "role": "viewer",
                "name": "Demo User",
            },
        }
        os.makedirs(os.path.dirname(USERS_FILE), exist_ok=True)
        with open(USERS_FILE, "w", encoding="utf-8") as f:
            json.dump(default_users, f, indent=2)
        return default_users
    try:
        with open(USERS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, FileNotFoundError):
        return {}


def _save_users(users: dict):
    os.makedirs(os.path.dirname(USERS_FILE), exist_ok=True)
    with open(USERS_FILE, "w", encoding="utf-8") as f:
        json.dump(users, f, indent=2)


def authenticate(username: str, password: str) -> dict | None:
    """Return user info dict if credentials are valid, else None."""
    users = _load_users()
    user = users.get(username)
    if user and user["password_hash"] == _hash_password(password):
        return {"username": username, "role": user["role"], "name": user["name"]}
    return None


def register_user(username: str, password: str, name: str) -> tuple:
    """Register a new user. Returns (success, message)."""
    if len(username) < 3:
        return False, "Username must be at least 3 characters."
    if len(password) < 5:
        return False, "Password must be at least 5 characters."
    if not name.strip():
        return False, "Display name is required."
    users = _load_users()
    if username.lower() in users:
        return False, "Username already exists."
    users[username.lower()] = {
        "password_hash": _hash_password(password),
        "role": "viewer",
        "name": name.strip(),
    }
    _save_users(users)
    return True, "Account created successfully! You can now log in."


def show_login_page():
    """Render the login / register page."""

    st.markdown("""
    <div class="login-header" style="margin-top: 2rem;">
        <h1 style="font-size: 3rem; margin-bottom: 0;">♻️</h1>
        <h2>Recycling Drive Dashboard</h2>
        <p>Sign in to access the dashboard</p>
    </div>
    """, unsafe_allow_html=True)

    login_tab, register_tab = st.tabs(["🔐 Login", "📝 Register"])

    with login_tab:
        with st.form("login_form"):
            username = st.text_input("👤 Username", placeholder="Enter your username")
            password = st.text_input("🔒 Password", type="password", placeholder="Enter your password")
            col1, col2 = st.columns([3, 1])
            with col1:
                submit = st.form_submit_button("🔓 Sign In", use_container_width=True)

            if submit:
                if not username or not password:
                    st.error("❌ Please enter both username and password.")
                else:
                    user_info = authenticate(username.lower().strip(), password)
                    if user_info:
                        st.session_state["authenticated"] = True
                        st.session_state["user"] = user_info
                        log_activity("login", user_info["username"], f"User logged in")
                        st.success(f"✅ Welcome back, **{user_info['name']}**!")
                        st.rerun()
                    else:
                        st.error("❌ Invalid username or password.")

        st.markdown("""
        <div class="login-footer">
            <strong>Default Accounts:</strong><br>
            Admin → <code>admin</code> / <code>admin123</code><br>
            User → <code>user</code> / <code>user123</code>
        </div>
        """, unsafe_allow_html=True)

    with register_tab:
        with st.form("register_form"):
            new_name = st.text_input("👤 Display Name", placeholder="e.g. Alice Johnson")
            new_user = st.text_input("🆔 Username", placeholder="Choose a username (min 3 chars)")
            new_pass = st.text_input("🔒 Password", type="password", placeholder="Choose a password (min 5 chars)")
            new_pass2 = st.text_input("🔒 Confirm Password", type="password", placeholder="Re-enter password")
            reg_submit = st.form_submit_button("📝 Create Account", use_container_width=True)

            if reg_submit:
                if new_pass != new_pass2:
                    st.error("❌ Passwords do not match.")
                else:
                    success, msg = register_user(new_user.strip(), new_pass, new_name)
                    if success:
                        st.success(f"✅ {msg}")
                        log_activity("register", new_user.strip().lower(), "New account created")
                    else:
                        st.error(f"❌ {msg}")

    st.divider()
    st.caption("♻️ Recycling Drive Dashboard • Secure Login")


# ═══════════════════════════════════════════════════════════════════════════
# AUTH GATE
# ═══════════════════════════════════════════════════════════════════════════

if "authenticated" not in st.session_state:
    st.session_state["authenticated"] = False

if not st.session_state["authenticated"]:
    show_login_page()
    st.stop()


# ─── Helpers ────────────────────────────────────────────────────────────────
def refresh_data():
    st.session_state["records"] = load_records()

def get_current_user() -> str:
    return st.session_state.get("user", {}).get("username", "system")

if "records" not in st.session_state:
    refresh_data()


# ─── Header ─────────────────────────────────────────────────────────────────
st.markdown("""
<div class="main-header">
    <h1>♻️ Recycling Drive Dashboard</h1>
    <p>Track recyclable materials collected by category &amp; visualise totals</p>
</div>
""", unsafe_allow_html=True)


# ─── Sidebar ────────────────────────────────────────────────────────────────
with st.sidebar:
    user = st.session_state.get("user", {})
    st.markdown(f"👋 **{user.get('name', 'User')}**")
    st.caption(f"Role: {user.get('role', 'viewer').title()}")
    if st.button("🚪 Logout", use_container_width=True):
        log_activity("logout", get_current_user(), "User logged out")
        for key in ["authenticated", "user", "records"]:
            st.session_state.pop(key, None)
        st.rerun()
    st.divider()

    st.title("Navigation")
    page = st.radio(
        "Go to",
        [
            "📊 Dashboard",
            "➕ Add Record",
            "📋 View & Search Records",
            "✏️ Edit Record",
            "📈 Analytics & Charts",
            "📥 Import / Export",
            "📜 Activity Log",
            "⚙️ Settings",
        ],
        label_visibility="collapsed",
    )

    st.divider()
    total = len(st.session_state["records"])
    st.metric("Total Records", total)

    # Quick stats in sidebar
    if total > 0:
        summary_quick = compute_summary(st.session_state["records"])
        st.metric("Total Collected", f"{summary_quick['total_quantity']:,.1f}")
        warns = compute_threshold_warnings(summary_quick)
        if warns:
            st.warning(f"⚠️ {len(warns)} alert(s)")

    if st.button("🔄 Refresh Data"):
        refresh_data()
        st.rerun()


# ════════════════════════════════════════════════════════════════════════════
# PAGE: Dashboard
# ════════════════════════════════════════════════════════════════════════════
if page == "📊 Dashboard":
    records = st.session_state["records"]
    summary = compute_summary(records)

    # ── KPI row ──────────────────────────────────────────────────────────
    c1, c2, c3, c4, c5, c6 = st.columns(6)
    with c1:
        st.markdown(f'<div class="stat-highlight"><h2>{summary["total_records"]}</h2><p>Total Entries</p></div>', unsafe_allow_html=True)
    with c2:
        st.markdown(f'<div class="stat-highlight"><h2>{summary["total_quantity"]:,.1f}</h2><p>Total Quantity</p></div>', unsafe_allow_html=True)
    with c3:
        st.markdown(f'<div class="stat-highlight"><h2>{summary["avg_quantity"]:,.1f}</h2><p>Avg per Entry</p></div>', unsafe_allow_html=True)
    with c4:
        st.markdown(f'<div class="stat-highlight"><h2>{summary["max_quantity"]:,.1f}</h2><p>Max Entry</p></div>', unsafe_allow_html=True)
    with c5:
        st.markdown(f'<div class="stat-highlight"><h2>{len(summary["by_category"])}</h2><p>Categories</p></div>', unsafe_allow_html=True)
    with c6:
        st.markdown(f'<div class="stat-highlight"><h2>{len(summary["by_collector"])}</h2><p>Collectors</p></div>', unsafe_allow_html=True)

    if not records:
        st.info("🗂️ No records found. Add entries or seed sample data from **Settings**.")
    else:
        # ── Charts side by side ──────────────────────────────────────────
        col_left, col_right = st.columns(2)

        with col_left:
            st.subheader("📦 Collection by Category")
            fig1, ax1 = plt.subplots(figsize=(6, 4))
            cats = list(summary["by_category"].keys())
            vals = list(summary["by_category"].values())
            colors = plt.cm.Greens([0.3 + 0.6 * i / max(len(cats) - 1, 1) for i in range(len(cats))])
            bars = ax1.barh(cats[::-1], vals[::-1], color=colors[::-1], edgecolor="white")
            ax1.set_xlabel("Quantity")
            ax1.set_title("Total Collected per Category")
            for bar, val in zip(bars, vals[::-1]):
                ax1.text(bar.get_width() + max(vals) * 0.01, bar.get_y() + bar.get_height() / 2,
                         f'{val:,.1f}', va='center', fontsize=8)
            plt.tight_layout()
            st.pyplot(fig1)

        with col_right:
            st.subheader("🥧 Category Distribution")
            fig2, ax2 = plt.subplots(figsize=(6, 4))
            if cats:
                wedges, texts, autotexts = ax2.pie(
                    vals, labels=cats, autopct="%1.1f%%",
                    colors=plt.cm.Set3.colors[:len(cats)],
                    startangle=140, pctdistance=0.8,
                )
                for t in autotexts:
                    t.set_fontsize(7)
                for t in texts:
                    t.set_fontsize(8)
            ax2.set_title("Share by Category")
            plt.tight_layout()
            st.pyplot(fig2)

        # ── Daily trend ──────────────────────────────────────────────────
        st.subheader("📅 Daily Collection Trend")
        daily = summary["daily_totals"]
        if daily:
            fig3, ax3 = plt.subplots(figsize=(10, 3.5))
            dates_sorted = sorted(daily.keys())
            values = [daily[d] for d in dates_sorted]
            ax3.fill_between(range(len(dates_sorted)), values, alpha=0.3, color="#40916c")
            ax3.plot(range(len(dates_sorted)), values, marker="o", color="#2d6a4f",
                     markersize=4, linewidth=1.5)
            # Moving average line
            if len(values) >= 3:
                window = min(5, len(values))
                moving_avg = []
                for i in range(len(values)):
                    start_idx = max(0, i - window + 1)
                    moving_avg.append(sum(values[start_idx:i+1]) / (i - start_idx + 1))
                ax3.plot(range(len(dates_sorted)), moving_avg, color="#ff6b6b",
                         linewidth=2, linestyle="--", alpha=0.7, label=f"{window}-day Moving Avg")
                ax3.legend(fontsize=7)
            step = max(1, len(dates_sorted) // 12)
            ax3.set_xticks(range(0, len(dates_sorted), step))
            ax3.set_xticklabels([dates_sorted[i] for i in range(0, len(dates_sorted), step)],
                                rotation=45, fontsize=7)
            ax3.set_ylabel("Quantity")
            ax3.set_title("Collection Over Time")
            ax3.grid(axis="y", alpha=0.3)
            plt.tight_layout()
            st.pyplot(fig3)

        # ── Weekly trend bar chart ───────────────────────────────────────
        weekly = summary.get("weekly_totals", {})
        if weekly and len(weekly) > 1:
            st.subheader("📊 Weekly Collection Totals")
            fig_w, ax_w = plt.subplots(figsize=(10, 3))
            weeks = list(weekly.keys())
            week_vals = list(weekly.values())
            week_colors = plt.cm.Blues([0.4 + 0.5 * i / max(len(weeks) - 1, 1) for i in range(len(weeks))])
            ax_w.bar(range(len(weeks)), week_vals, color=week_colors, edgecolor="white", width=0.7)
            ax_w.set_xticks(range(len(weeks)))
            ax_w.set_xticklabels([f"Wk {w}" for w in weeks], rotation=45, fontsize=7)
            ax_w.set_ylabel("Quantity")
            ax_w.set_title("Weekly Collection Totals")
            ax_w.grid(axis="y", alpha=0.3)
            plt.tight_layout()
            st.pyplot(fig_w)

        # ── Top items + recent records ───────────────────────────────────
        col_top, col_recent = st.columns(2)
        with col_top:
            st.subheader("🏆 Top Collected Items")
            if summary["top_items"]:
                top_df = pd.DataFrame(summary["top_items"], columns=["Item", "Quantity"])
                top_df.index = range(1, len(top_df) + 1)
                top_df["Quantity"] = top_df["Quantity"].round(1)
                st.dataframe(top_df, use_container_width=True)

        with col_recent:
            st.subheader("🕐 Recent Collections")
            for rec in summary.get("recent_records", [])[:5]:
                st.markdown(
                    f'<div class="recent-card">'
                    f'<strong>{rec.get("item_name","")}</strong> '
                    f'<span style="color:#6c757d">({rec.get("category","")})</span><br>'
                    f'📅 {rec.get("date","")} · ⚖️ {rec.get("quantity","")} {rec.get("unit","")} '
                    f'· 👤 {rec.get("collector","")}</div>',
                    unsafe_allow_html=True,
                )

        # ── Threshold warnings ───────────────────────────────────────────
        st.subheader("⚠️ Threshold Alerts")
        warnings = compute_threshold_warnings(summary)
        if warnings:
            for w in warnings:
                css_class = "danger-box" if w["level"] == "high" else "warning-box" if w["level"] == "medium" else "info-box"
                st.markdown(f'<div class="{css_class}">{w["icon"]} {w["message"]}</div>', unsafe_allow_html=True)
        else:
            st.markdown('<div class="success-box">✅ All metrics within normal thresholds. Great work!</div>',
                        unsafe_allow_html=True)


# ════════════════════════════════════════════════════════════════════════════
# PAGE: Add Record
# ════════════════════════════════════════════════════════════════════════════
elif page == "➕ Add Record":
    st.header("➕ Add New Recycling Record")
    st.markdown("Fill in the details below. Fields marked with **\\*** are required.")

    with st.form("add_form", clear_on_submit=True):
        col1, col2 = st.columns(2)
        with col1:
            rec_date = st.date_input("📅 Collection Date *", value=date.today(),
                                     max_value=date.today())
            category = st.selectbox("🏷️ Category *", CATEGORIES)
            item_name = st.text_input("📦 Item Name *", placeholder="e.g. PET Bottles")
            quantity = st.number_input("⚖️ Quantity *", min_value=0.01, max_value=1000000.0,
                                       value=1.0, step=0.5)
        with col2:
            unit = st.selectbox("📏 Unit", UNITS)
            collector = st.text_input("👤 Collector Name", placeholder="e.g. Alice")
            location = st.text_input("📍 Location", placeholder="e.g. Main Campus")
            notes = st.text_area("📝 Notes", placeholder="Optional notes…", max_chars=200)

        submitted = st.form_submit_button("✅ Add Record", use_container_width=True)

        if submitted:
            errors = []
            if not item_name.strip():
                errors.append("Item Name is required.")
            try:
                q = validate_quantity(quantity)
            except ValueError as e:
                errors.append(str(e))
                q = quantity

            if errors:
                for err in errors:
                    st.error(f"❌ {err}")
            else:
                rec = RecyclingRecord(
                    date=rec_date.isoformat(),
                    category=category,
                    item_name=sanitize_text(item_name),
                    quantity=q,
                    unit=unit,
                    collector=sanitize_text(collector),
                    location=sanitize_text(location),
                    notes=sanitize_text(notes),
                )
                add_record(rec, get_current_user())
                refresh_data()
                st.success(f"✅ Record **{rec.item_name}** added successfully!")
                st.balloons()

    # Quick-add guidance
    with st.expander("💡 Tips for data entry"):
        st.markdown("""
        - **Category**: Choose the closest matching material type
        - **Quantity**: Enter the numeric amount collected
        - **Unit**: Select the measurement unit (kg, items, bags, lbs, tons)
        - **Collector**: Who collected the materials
        - **Location**: Where the collection took place
        - Intentionally enter a **blank item name** or **negative quantity** to see
          how the defensive validation catches errors
        """)


# ════════════════════════════════════════════════════════════════════════════
# PAGE: View & Search Records
# ════════════════════════════════════════════════════════════════════════════
elif page == "📋 View & Search Records":
    st.header("📋 Records Viewer")
    records = st.session_state["records"]

    if not records:
        st.info("No records to display. Add entries or seed sample data.")
    else:
        # ── Filters ──────────────────────────────────────────────────────
        with st.expander("🔍 Search & Filter", expanded=True):
            fc1, fc2, fc3, fc4 = st.columns(4)
            with fc1:
                search_kw = st.text_input("🔎 Search keyword", placeholder="Type to search…")
            with fc2:
                cat_filter = st.multiselect("🏷️ Categories", CATEGORIES, default=[])
            with fc3:
                all_collectors = sorted(set(r.get("collector", "") for r in records if r.get("collector")))
                coll_filter = st.multiselect("👤 Collectors", all_collectors, default=[])
            with fc4:
                date_range = st.date_input("📅 Date range", value=[], key="date_filter")

        filtered = records[:]

        if search_kw:
            filtered = search_records(filtered, search_kw)
        if cat_filter:
            filtered = [r for r in filtered if r.get("category") in cat_filter]
        if coll_filter:
            filtered = [r for r in filtered if r.get("collector") in coll_filter]
        if date_range and len(date_range) == 2:
            start_d, end_d = date_range
            filtered = filter_by_date_range(filtered, start_d.isoformat(), end_d.isoformat())

        st.markdown(f"**Showing {len(filtered)} of {len(records)} records**")

        if filtered:
            df = pd.DataFrame(filtered)
            display_cols = [c for c in CSV_FIELDS if c in df.columns]
            df = df[display_cols]
            if "quantity" in df.columns:
                df["quantity"] = pd.to_numeric(df["quantity"], errors="coerce")

            st.dataframe(
                df,
                use_container_width=True,
                height=min(600, 40 + 35 * len(df)),
                column_config={
                    "id": st.column_config.TextColumn("ID", width="small"),
                    "date": st.column_config.TextColumn("Date", width="small"),
                    "category": st.column_config.TextColumn("Category"),
                    "item_name": st.column_config.TextColumn("Item"),
                    "quantity": st.column_config.NumberColumn("Qty", format="%.2f"),
                    "unit": st.column_config.TextColumn("Unit", width="small"),
                    "collector": st.column_config.TextColumn("Collector"),
                    "location": st.column_config.TextColumn("Location"),
                    "notes": st.column_config.TextColumn("Notes"),
                },
            )

            # Filtered summary
            if len(filtered) != len(records):
                filt_summary = compute_summary(filtered)
                fc_1, fc_2, fc_3 = st.columns(3)
                with fc_1:
                    st.metric("Filtered Records", filt_summary["total_records"])
                with fc_2:
                    st.metric("Filtered Quantity", f"{filt_summary['total_quantity']:,.2f}")
                with fc_3:
                    st.metric("Filtered Average", f"{filt_summary['avg_quantity']:,.2f}")

        # ── Delete record ────────────────────────────────────────────────
        with st.expander("🗑️ Delete a Record"):
            ids = [r.get("id", "") for r in records]
            labels = [f"{r.get('id','')} — {r.get('item_name','')} ({r.get('date','')})" for r in records]
            if labels:
                chosen = st.selectbox("Select record to delete", labels)
                idx = labels.index(chosen)
                if st.button("🗑️ Delete", type="primary"):
                    delete_record(ids[idx], get_current_user())
                    refresh_data()
                    st.success("Record deleted.")
                    st.rerun()


# ════════════════════════════════════════════════════════════════════════════
# PAGE: Edit Record
# ════════════════════════════════════════════════════════════════════════════
elif page == "✏️ Edit Record":
    st.header("✏️ Edit Existing Record")
    records = st.session_state["records"]

    if not records:
        st.info("No records to edit. Add entries first.")
    else:
        labels = [f"{r.get('id','')} — {r.get('item_name','')} ({r.get('category','')}, {r.get('date','')})" for r in records]
        chosen_label = st.selectbox("Select record to edit", labels)
        idx = labels.index(chosen_label)
        rec = records[idx]

        st.divider()
        st.subheader(f"Editing: {rec.get('item_name', '')}")

        with st.form("edit_form"):
            col1, col2 = st.columns(2)
            with col1:
                edit_date = st.date_input("📅 Date", value=datetime.strptime(rec.get("date", date.today().isoformat()), "%Y-%m-%d").date(),
                                           max_value=date.today())
                edit_category = st.selectbox("🏷️ Category", CATEGORIES, index=CATEGORIES.index(rec.get("category", "Other")))
                edit_item = st.text_input("📦 Item Name", value=rec.get("item_name", ""))
                edit_qty = st.number_input("⚖️ Quantity", min_value=0.01, max_value=1000000.0,
                                            value=float(rec.get("quantity", 1.0)), step=0.5)
            with col2:
                edit_unit = st.selectbox("📏 Unit", UNITS, index=UNITS.index(rec.get("unit", "kg")) if rec.get("unit", "kg") in UNITS else 0)
                edit_collector = st.text_input("👤 Collector", value=rec.get("collector", ""))
                edit_location = st.text_input("📍 Location", value=rec.get("location", ""))
                edit_notes = st.text_area("📝 Notes", value=rec.get("notes", ""), max_chars=200)

            save_btn = st.form_submit_button("💾 Save Changes", use_container_width=True)

            if save_btn:
                errors = []
                if not edit_item.strip():
                    errors.append("Item Name is required.")
                try:
                    q = validate_quantity(edit_qty)
                except ValueError as e:
                    errors.append(str(e))
                    q = edit_qty

                if errors:
                    for err in errors:
                        st.error(f"❌ {err}")
                else:
                    updates = {
                        "date": edit_date.isoformat(),
                        "category": edit_category,
                        "item_name": sanitize_text(edit_item),
                        "quantity": q,
                        "unit": edit_unit,
                        "collector": sanitize_text(edit_collector),
                        "location": sanitize_text(edit_location),
                        "notes": sanitize_text(edit_notes),
                    }
                    update_record(rec.get("id", ""), updates, get_current_user())
                    refresh_data()
                    st.success(f"✅ Record **{edit_item}** updated successfully!")


# ════════════════════════════════════════════════════════════════════════════
# PAGE: Analytics & Charts
# ════════════════════════════════════════════════════════════════════════════
elif page == "📈 Analytics & Charts":
    st.header("📈 Analytics & Charts")
    records = st.session_state["records"]

    if not records:
        st.info("No data for analytics. Add records first.")
    else:
        summary = compute_summary(records)
        df = pd.DataFrame(records)
        if "quantity" in df.columns:
            df["quantity"] = pd.to_numeric(df["quantity"], errors="coerce")

        tab1, tab2, tab3, tab4 = st.tabs(["📊 By Category", "👥 By Collector", "📍 By Location", "📐 Statistics"])

        # ── By Category ──────────────────────────────────────────────────
        with tab1:
            st.subheader("Category Breakdown")
            cat_df = pd.DataFrame(list(summary["by_category"].items()), columns=["Category", "Quantity"])
            cat_counts = summary.get("category_counts", {})
            cat_df["Entries"] = cat_df["Category"].map(cat_counts).fillna(0).astype(int)
            cat_df["Avg per Entry"] = (cat_df["Quantity"] / cat_df["Entries"].replace(0, 1)).round(2)

            col_a, col_b = st.columns([3, 2])
            with col_a:
                fig, ax = plt.subplots(figsize=(7, 4))
                colors = plt.cm.viridis([i / max(len(cat_df) - 1, 1) for i in range(len(cat_df))])
                ax.bar(cat_df["Category"], cat_df["Quantity"], color=colors, edgecolor="white")
                ax.set_ylabel("Quantity")
                ax.set_title("Total Collection by Category")
                plt.xticks(rotation=45, ha="right", fontsize=8)
                plt.tight_layout()
                st.pyplot(fig)
            with col_b:
                st.dataframe(cat_df, use_container_width=True, hide_index=True)

            # Stacked area: category over time
            if "date" in df.columns and "category" in df.columns:
                st.subheader("📈 Category Trends Over Time")
                pivot = df.pivot_table(index="date", columns="category", values="quantity",
                                       aggfunc="sum", fill_value=0).sort_index()
                if len(pivot) > 1:
                    fig_stack, ax_stack = plt.subplots(figsize=(10, 4))
                    pivot.plot.area(ax=ax_stack, alpha=0.7, colormap="Set3")
                    ax_stack.set_ylabel("Quantity")
                    ax_stack.set_title("Category Contributions Over Time")
                    ax_stack.legend(fontsize=7, loc="upper left", ncol=3)
                    plt.xticks(rotation=45, fontsize=7)
                    plt.tight_layout()
                    st.pyplot(fig_stack)

        # ── By Collector ─────────────────────────────────────────────────
        with tab2:
            st.subheader("Collector Leaderboard")
            col_data = summary["by_collector"]
            if col_data:
                col_df = pd.DataFrame(list(col_data.items()), columns=["Collector", "Quantity"])
                col_df = col_df.sort_values("Quantity", ascending=False).reset_index(drop=True)
                col_df.index = range(1, len(col_df) + 1)
                col_df["Rank"] = ["🥇","🥈","🥉"] [:len(col_df)] + [""] * max(0, len(col_df) - 3)

                fig, ax = plt.subplots(figsize=(7, 4))
                colors = plt.cm.cool([i / max(len(col_df) - 1, 1) for i in range(len(col_df))])
                bars = ax.barh(col_df["Collector"][::-1], col_df["Quantity"][::-1], color=colors)
                ax.set_xlabel("Quantity")
                ax.set_title("Top Collectors")
                for bar, val in zip(bars, col_df["Quantity"][::-1]):
                    ax.text(bar.get_width() + max(col_df["Quantity"]) * 0.01,
                            bar.get_y() + bar.get_height() / 2,
                            f'{val:,.1f}', va='center', fontsize=8)
                plt.tight_layout()
                st.pyplot(fig)

                st.dataframe(col_df[["Rank", "Collector", "Quantity"]], use_container_width=True)
            else:
                st.info("No collector data available.")

        # ── By Location ──────────────────────────────────────────────────
        with tab3:
            st.subheader("Location Analysis")
            loc_data = summary["by_location"]
            if loc_data:
                loc_df = pd.DataFrame(list(loc_data.items()), columns=["Location", "Quantity"])
                loc_df = loc_df.sort_values("Quantity", ascending=False).reset_index(drop=True)

                fig, ax = plt.subplots(figsize=(7, 4))
                colors = plt.cm.Oranges([0.3 + 0.6 * i / max(len(loc_df) - 1, 1) for i in range(len(loc_df))])
                ax.bar(loc_df["Location"], loc_df["Quantity"], color=colors, edgecolor="white")
                ax.set_ylabel("Quantity")
                ax.set_title("Collection by Location")
                plt.xticks(rotation=45, ha="right", fontsize=8)
                plt.tight_layout()
                st.pyplot(fig)

                st.dataframe(loc_df, use_container_width=True, hide_index=True)

                # Heatmap: Location × Category
                if "location" in df.columns and "category" in df.columns:
                    st.subheader("🗺️ Location × Category Heatmap")
                    heatmap_data = df.pivot_table(index="location", columns="category",
                                                   values="quantity", aggfunc="sum", fill_value=0)
                    fig_h, ax_h = plt.subplots(figsize=(10, 5))
                    im = ax_h.imshow(heatmap_data.values, cmap="YlGn", aspect="auto")
                    ax_h.set_xticks(range(len(heatmap_data.columns)))
                    ax_h.set_xticklabels(heatmap_data.columns, rotation=45, ha="right", fontsize=8)
                    ax_h.set_yticks(range(len(heatmap_data.index)))
                    ax_h.set_yticklabels(heatmap_data.index, fontsize=8)
                    ax_h.set_title("Quantity by Location and Category")
                    # Add value labels
                    for i in range(len(heatmap_data.index)):
                        for j in range(len(heatmap_data.columns)):
                            val = heatmap_data.values[i, j]
                            if val > 0:
                                ax_h.text(j, i, f"{val:.0f}", ha="center", va="center", fontsize=7,
                                          color="white" if val > heatmap_data.values.max() * 0.6 else "black")
                    plt.colorbar(im, ax=ax_h, shrink=0.8, label="Quantity")
                    plt.tight_layout()
                    st.pyplot(fig_h)
            else:
                st.info("No location data available.")

        # ── Statistics ───────────────────────────────────────────────────
        with tab4:
            st.subheader("📐 Detailed Statistics")
            stats_col1, stats_col2, stats_col3 = st.columns(3)
            with stats_col1:
                st.metric("Total Records", summary["total_records"])
                st.metric("Total Quantity", f"{summary['total_quantity']:,.2f}")
                st.metric("Date Range", f"{summary['date_range']['start']} → {summary['date_range']['end']}")
            with stats_col2:
                st.metric("Average per Entry", f"{summary['avg_quantity']:,.2f}")
                st.metric("Max Entry", f"{summary['max_quantity']:,.2f}")
                st.metric("Min Entry", f"{summary['min_quantity']:,.2f}")
            with stats_col3:
                st.metric("Std Deviation", f"{summary['std_dev']:,.2f}")
                st.metric("Categories Used", len(summary["by_category"]))
                st.metric("Locations", len(summary["by_location"]))

            # Unit distribution
            st.subheader("📏 Unit Distribution")
            by_unit = summary.get("by_unit", {})
            if by_unit:
                unit_df = pd.DataFrame(list(by_unit.items()), columns=["Unit", "Count"])
                fig_u, ax_u = plt.subplots(figsize=(5, 3))
                ax_u.pie(unit_df["Count"], labels=unit_df["Unit"], autopct="%1.0f%%",
                         colors=plt.cm.Pastel1.colors[:len(unit_df)], startangle=90)
                ax_u.set_title("Records by Measurement Unit")
                plt.tight_layout()
                st.pyplot(fig_u)

            # Box plot by category
            st.subheader("📦 Quantity Distribution by Category")
            if "category" in df.columns and "quantity" in df.columns:
                cats_in_data = df["category"].unique()
                fig_box, ax_box = plt.subplots(figsize=(10, 4))
                data_by_cat = [df[df["category"] == c]["quantity"].dropna().values for c in cats_in_data]
                bp = ax_box.boxplot(data_by_cat, labels=cats_in_data, patch_artist=True)
                colors_bp = plt.cm.Set3.colors[:len(cats_in_data)]
                for patch, color in zip(bp["boxes"], colors_bp):
                    patch.set_facecolor(color)
                ax_box.set_ylabel("Quantity")
                ax_box.set_title("Quantity Spread per Category")
                plt.xticks(rotation=45, ha="right", fontsize=8)
                plt.tight_layout()
                st.pyplot(fig_box)


# ════════════════════════════════════════════════════════════════════════════
# PAGE: Import / Export
# ════════════════════════════════════════════════════════════════════════════
elif page == "📥 Import / Export":
    st.header("📥 Import / 📤 Export")

    imp_tab, exp_tab, bak_tab = st.tabs(["📥 Bulk Import", "📤 Export", "💾 Backup & Restore"])

    # ── Import ───────────────────────────────────────────────────────────
    with imp_tab:
        st.subheader("Import Records from CSV")
        st.markdown(
            "Upload a CSV file with headers: "
            "`date, category, item_name, quantity, unit, collector, location, notes`"
        )
        uploaded = st.file_uploader("Choose CSV file", type=["csv"])
        if uploaded is not None:
            content = uploaded.read().decode("utf-8")
            st.text_area("Preview", content[:2000], height=150, disabled=True)
            if st.button("🚀 Import Now"):
                imported, errors = bulk_import_csv(content, get_current_user())
                refresh_data()
                st.success(f"✅ Imported **{len(imported)}** records.")
                if errors:
                    st.warning(f"⚠️ {len(errors)} rows had errors:")
                    for line_no, row, msg in errors[:20]:
                        st.text(f"  Row {line_no}: {msg}")

    # ── Export ───────────────────────────────────────────────────────────
    with exp_tab:
        st.subheader("Export Data")
        records = st.session_state["records"]
        if not records:
            st.info("Nothing to export yet.")
        else:
            ec1, ec2, ec3, ec4 = st.columns(4)
            with ec1:
                df = pd.DataFrame(records)
                csv_data = df.to_csv(index=False)
                st.download_button(
                    "📥 Download CSV",
                    data=csv_data,
                    file_name=f"recycling_records_{date.today().isoformat()}.csv",
                    mime="text/csv",
                    use_container_width=True,
                )
            with ec2:
                json_data = json.dumps(records, indent=2, ensure_ascii=False)
                st.download_button(
                    "📥 Download JSON",
                    data=json_data,
                    file_name=f"recycling_records_{date.today().isoformat()}.json",
                    mime="application/json",
                    use_container_width=True,
                )
            with ec3:
                summary = compute_summary(records)
                md = export_summary_markdown(summary)
                st.download_button(
                    "📥 Report (Markdown)",
                    data=md,
                    file_name=f"recycling_report_{date.today().isoformat()}.md",
                    mime="text/markdown",
                    use_container_width=True,
                )
            with ec4:
                txt = export_plain_text_log(records)
                st.download_button(
                    "📥 Audit Log (TXT)",
                    data=txt,
                    file_name=f"recycling_audit_{date.today().isoformat()}.txt",
                    mime="text/plain",
                    use_container_width=True,
                )

    # ── Backup & Restore ─────────────────────────────────────────────────
    with bak_tab:
        st.subheader("💾 Backup & Restore")
        b_col1, b_col2 = st.columns(2)
        with b_col1:
            st.markdown("**Create Backup**")
            st.caption("Save a snapshot of all current records.")
            if st.button("💾 Create Backup Now", use_container_width=True):
                name = create_backup(get_current_user())
                st.success(f"✅ Backup created: **{name}**")

        with b_col2:
            st.markdown("**Restore from Backup**")
            backups = list_backups()
            if backups:
                backup_labels = [f"{b['filename']} ({b['records']} records, {b['size_kb']} KB)" for b in backups]
                chosen_backup = st.selectbox("Choose backup", backup_labels)
                idx = backup_labels.index(chosen_backup)
                if st.button("♻️ Restore", type="primary", use_container_width=True):
                    count = restore_backup(backups[idx]["filename"], get_current_user())
                    refresh_data()
                    st.success(f"✅ Restored **{count}** records from backup.")
                    st.rerun()
            else:
                st.info("No backups available yet.")


# ════════════════════════════════════════════════════════════════════════════
# PAGE: Activity Log
# ════════════════════════════════════════════════════════════════════════════
elif page == "📜 Activity Log":
    st.header("📜 Activity Log")
    st.caption("Audit trail of all user actions in the system.")

    logs = load_activity_log()
    if not logs:
        st.info("No activity recorded yet. Actions like adding, editing, and deleting records will appear here.")
    else:
        logs_reversed = list(reversed(logs))

        # Filters
        fc1, fc2 = st.columns(2)
        with fc1:
            actions = sorted(set(l.get("action", "") for l in logs))
            action_filter = st.multiselect("Filter by action", actions, default=[])
        with fc2:
            users = sorted(set(l.get("user", "") for l in logs))
            user_filter = st.multiselect("Filter by user", users, default=[])

        filtered_logs = logs_reversed
        if action_filter:
            filtered_logs = [l for l in filtered_logs if l.get("action") in action_filter]
        if user_filter:
            filtered_logs = [l for l in filtered_logs if l.get("user") in user_filter]

        st.markdown(f"**Showing {len(filtered_logs)} entries**")
        log_df = pd.DataFrame(filtered_logs)
        if not log_df.empty:
            st.dataframe(
                log_df,
                use_container_width=True,
                height=min(500, 40 + 35 * len(log_df)),
                column_config={
                    "timestamp": st.column_config.TextColumn("Timestamp", width="medium"),
                    "action": st.column_config.TextColumn("Action"),
                    "user": st.column_config.TextColumn("User"),
                    "details": st.column_config.TextColumn("Details", width="large"),
                },
            )


# ════════════════════════════════════════════════════════════════════════════
# PAGE: Settings
# ════════════════════════════════════════════════════════════════════════════
elif page == "⚙️ Settings":
    st.header("⚙️ Settings & Tools")

    # ── Seed sample data ─────────────────────────────────────────────────
    st.subheader("🌱 Sample Data")
    st.markdown("Populate the dashboard with realistic demo data for testing.")
    num_samples = st.slider("Number of sample records", 10, 100, 40)
    if st.button("🌱 Seed Sample Data", type="primary"):
        records = seed_sample_data(num_samples)
        refresh_data()
        st.success(f"✅ Seeded {len(records)} sample records!")
        st.rerun()

    st.divider()

    # ── Threshold config ─────────────────────────────────────────────────
    st.subheader("🎚️ Alert Thresholds")
    st.caption("Configure when warning alerts are triggered on the Dashboard.")
    th_col1, th_col2 = st.columns(2)
    with th_col1:
        st.number_input("🔴 High quantity limit", value=THRESHOLDS["high_quantity"],
                         min_value=50, max_value=10000, step=50, key="th_high", disabled=True,
                         help="Warn when a category total exceeds this.")
        st.number_input("🔵 Low quantity limit", value=THRESHOLDS["low_quantity"],
                         min_value=1, max_value=100, step=1, key="th_low", disabled=True,
                         help="Warn when a category total is below this.")
    with th_col2:
        st.number_input("🟡 Daily spike limit", value=THRESHOLDS["daily_spike"],
                         min_value=50, max_value=5000, step=50, key="th_spike", disabled=True,
                         help="Warn on unusually large single-day collection.")
        st.number_input("🟠 Inactive days", value=THRESHOLDS["inactive_days"],
                         min_value=1, max_value=60, step=1, key="th_inactive", disabled=True,
                         help="Warn when no new data is added for this many days.")

    st.divider()

    # ── Danger zone ──────────────────────────────────────────────────────
    st.subheader("🗑️ Danger Zone")
    st.markdown("**Permanently** delete all records. This cannot be undone.")
    dcol1, dcol2 = st.columns(2)
    with dcol1:
        if st.button("💾 Backup Before Clear", use_container_width=True):
            name = create_backup(get_current_user())
            st.success(f"Backup saved: {name}")
    with dcol2:
        if st.button("🗑️ Clear All Data", type="secondary", use_container_width=True):
            save_records([])
            log_activity("data_cleared", get_current_user(), "All records deleted")
            refresh_data()
            st.warning("All records deleted.")
            st.rerun()

    st.divider()

    # ── About ────────────────────────────────────────────────────────────
    st.subheader("ℹ️ About")
    st.markdown("""
    **Recycling Drive Dashboard** v2.0

    A Python + Streamlit application for tracking recyclable materials
    collected by category, with:
    - 🔐 User authentication (login / register)
    - 📊 Interactive charts and advanced analytics
    - ✅ Defensive input validation with detailed error messages
    - 💾 Local CSV/JSON dual persistence
    - 🔍 Multi-criteria search & filter
    - ✏️ Full CRUD (Create, Read, Update, Delete)
    - 📥 Bulk CSV import with row-by-row error reporting
    - 📤 Multi-format export (CSV, JSON, Markdown, Plain Text)
    - ⚠️ Smart threshold warning system
    - 💾 Backup & restore functionality
    - 📜 Activity audit logging
    - 📈 Statistical analysis (std dev, box plots, heatmaps)

    Built with **Python 3.10+**, **Streamlit**, **Matplotlib**, and **Pandas**.
    """)


# ─── Footer ─────────────────────────────────────────────────────────────────
st.divider()
st.caption("♻️ Recycling Drive Dashboard v2.0 • Built with Python & Streamlit • Data persisted locally in CSV & JSON")
