# ============================================================
# EML SENTINEL — ACCOUNTS GATE (v3.1, member-code hardened)
# File location in your repo:  onboarding/gate.py
#
# Real member accounts for the Command Center:
#   - Sign up: callsign, username, password, tier, mode, risk check
#   - Log in: username + password (PBKDF2-hashed, salted — never plain)
#   - Profiles live in a SQLite database, so the app REMEMBERS
#     every member's name across visits.
#   - Sidebar: profile chip, Edit profile, Log out.
#
# Database path: /app/data/sentinel_users.db when the Railway
# Volume is mounted there, else <repo>/data/sentinel_users.db
# (override with env var SENTINEL_DB_PATH).
# IMPORTANT: on Railway, attach a Volume mounted at /app/data or
# the database resets on every redeploy. See README-DEPLOY.md.
#
# MEMBER CODE: creating an account requires the member code in
# env var SENTINEL_INVITE_CODE (set it in Railway Variables —
# never hard-code it here, this file goes to GitHub). Without
# that variable, sign-ups stay closed, so a stranger with the
# app link cannot self-register into the dashboard.
#
# The dashboard stays READ ONLY — accounts never touch Alpaca
# or trading functions.
# ============================================================

import hashlib
import hmac
import os
import secrets
import sqlite3
from datetime import datetime

import streamlit as st

def _default_db_path():
    # Railway Volume mount wins, wherever the repo root sits.
    if os.path.isdir("/app/data"):
        return "/app/data/sentinel_users.db"
    return os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "data",
        "sentinel_users.db",
    )


DB_PATH = os.getenv("SENTINEL_DB_PATH") or _default_db_path()


def invite_code_ok(code):
    """True only if a member code is configured and matches."""
    expected = (os.getenv("SENTINEL_INVITE_CODE") or "").strip()
    if not expected:
        return False
    # Compare as UTF-8 bytes: hmac.compare_digest on str raises TypeError
    # when either side contains non-ASCII characters.
    return hmac.compare_digest(
        (code or "").strip().encode("utf-8"), expected.encode("utf-8")
    )

TIERS = [
    "Starter — Paper Trading",
    "Smart Trader — Live Trading",
    "Elite AI Trader — VIP Edition",
    "Members Only",
    "Just exploring",
]

RISK_POINTS = [
    "X7 Sentinel is an educational tool. It is not financial advice.",
    "Trading stocks involves real risk. You can lose money, including money you invest.",
    "Past performance never guarantees future results.",
    "This dashboard is READ ONLY — it watches the market and your account. It places no trades.",
    "You are responsible for every trading decision you make in your own brokerage account.",
]


# ==========================
# DATABASE
# ==========================

def _db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            username   TEXT PRIMARY KEY,
            callsign   TEXT NOT NULL,
            tier       TEXT NOT NULL,
            mode       TEXT NOT NULL,
            pw_hash    TEXT NOT NULL,
            pw_salt    TEXT NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
        """
    )
    conn.commit()
    return conn


def _hash_pw(password, salt_hex):
    return hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), 200_000
    ).hex()


def _row_to_profile(row):
    return {
        "username": row["username"],
        "callsign": row["callsign"],
        "tier": row["tier"],
        "mode": row["mode"],
        "created_at": row["created_at"],
    }


def create_user(username, password, callsign, tier, mode):
    """Returns (True, profile) or (False, error_message)."""
    username = username.strip().lower()
    if len(username) < 3:
        return False, "Username needs at least 3 characters."
    if len(password) < 6:
        return False, "Password needs at least 6 characters."
    if not callsign.strip():
        return False, "Pick a callsign — that's your Sentinel name."
    salt = secrets.token_hex(16)
    now = datetime.now().isoformat(timespec="seconds")
    conn = None
    try:
        conn = _db()
        conn.execute(
            "INSERT INTO users (username, callsign, tier, mode, pw_hash, pw_salt, created_at, updated_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (username, callsign.strip(), tier, mode, _hash_pw(password, salt), salt, now, now),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
        return True, _row_to_profile(row)
    except sqlite3.IntegrityError:
        return False, "That username is taken — pick another."
    except Exception as e:
        return False, f"Account error: {e}"
    finally:
        if conn is not None:
            conn.close()


def verify_user(username, password):
    """Return the profile dict if the login is correct, else None."""
    try:
        conn = _db()
        row = conn.execute(
            "SELECT * FROM users WHERE username = ?", (username.strip().lower(),)
        ).fetchone()
        conn.close()
        if row is None:
            return None
        candidate = _hash_pw(password, row["pw_salt"])
        if hmac.compare_digest(candidate, row["pw_hash"]):
            return _row_to_profile(row)
    except Exception:
        pass
    return None


def update_user_profile(username, callsign, tier, mode):
    try:
        conn = _db()
        conn.execute(
            "UPDATE users SET callsign = ?, tier = ?, mode = ?, updated_at = ? WHERE username = ?",
            (callsign.strip(), tier, mode, datetime.now().isoformat(timespec="seconds"), username),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
        conn.close()
        return _row_to_profile(row)
    except Exception:
        return None


# ==========================
# SESSION
# ==========================

def load_profile():
    return st.session_state.get("sentinel_profile")


def _log_in(profile):
    st.session_state["sentinel_profile"] = profile
    st.session_state["ob_edit"] = False


def _log_out():
    st.session_state.pop("sentinel_profile", None)
    st.session_state["ob_edit"] = False


# ==========================
# SCREENS
# ==========================

def _welcome_blurb():
    st.markdown(
        "**EML SENTINEL** watches the market so you don't have to stare at charts all day.\n\n"
        "- 📊 Live Alpaca account intelligence — equity, cash, buying power\n"
        "- 🔍 The Sentinel Scanner — MA / ATR setups across the watchlist\n"
        "- 🧠 Sentinel AI — ask about your account, positions and risk\n"
        "- 🌐 The full EML ecosystem hub\n\n"
        "**My bot trades. My dashboard watches.** This dashboard is read-only."
    )


def _login_tab():
    with st.form("sentinel_login_form"):
        username = st.text_input("Username")
        password = st.text_input("Password", type="password")
        submitted = st.form_submit_button("Log In →", use_container_width=True)
    if submitted:
        profile = verify_user(username, password)
        if profile:
            _log_in(profile)
            st.rerun()
        else:
            st.error("Username or password didn't match. Try again.")


def _signup_tab():
    with st.form("sentinel_signup_form"):
        callsign = st.text_input("Callsign / Name", placeholder="e.g. SLIME")
        username = st.text_input("Choose a Username", placeholder="3+ characters")
        password = st.text_input("Choose a Password", type="password", help="6+ characters")
        password2 = st.text_input("Repeat Password", type="password")
        member_code = st.text_input(
            "Member Code",
            type="password",
            help="The code you got when you joined. No code, no account.",
        )
        tier = st.selectbox("Your Tier", TIERS)
        mode = st.radio(
            "Trading Mode",
            ["Paper Trading (practice money)", "Live Trading (real money)"],
            help="Paper trading uses simulated funds. Live trading uses your real Alpaca account.",
        )
        st.markdown("**Before you enter, read and accept:**")
        for point in RISK_POINTS:
            st.markdown(f"- {point}")
        agree = st.checkbox(
            "I understand the risks. I know Sentinel is educational only and this dashboard is read-only."
        )
        submitted = st.form_submit_button("✅ Create My Account", use_container_width=True)
    if submitted:
        if not invite_code_ok(member_code):
            st.error("That member code isn't right. Accounts are for members only.")
            return
        if password != password2:
            st.error("Passwords don't match.")
            return
        if not agree:
            st.error("You must check the risk box to create an account.")
            return
        ok, result = create_user(username, password, callsign, tier, mode)
        if ok:
            _log_in(result)
            st.success(f"🦎 Account created. Welcome to the Command Center, {result['callsign']}.")
            st.rerun()
        else:
            st.error(result)


def _edit_form(profile):
    st.subheader("🧠 Edit Your Sentinel Profile")
    with st.form("sentinel_edit_form"):
        callsign = st.text_input("Callsign / Name", value=profile["callsign"])
        tier = st.selectbox(
            "Your Tier",
            TIERS,
            index=TIERS.index(profile["tier"]) if profile["tier"] in TIERS else 0,
        )
        mode = st.radio(
            "Trading Mode",
            ["Paper Trading (practice money)", "Live Trading (real money)"],
            index=1 if profile["mode"].startswith("Live") else 0,
        )
        submitted = st.form_submit_button("Save Changes", use_container_width=True)
    if submitted:
        updated = update_user_profile(profile["username"], callsign, tier, mode)
        if updated:
            _log_in(updated)
            st.rerun()
        else:
            st.error("Couldn't save — try again.")
    if st.button("Cancel"):
        st.session_state["ob_edit"] = False
        st.rerun()


# ==========================
# GATE — call once from dashboard.py
# ==========================

def run_onboarding():
    """
    Returns True when a logged-in member may see the dashboard.
    Returns False while login / signup / edit is on screen
    (caller should st.stop()).
    """
    profile = load_profile()

    if profile:
        if st.session_state.get("ob_edit"):
            st.title("🤖 EML SENTINEL AI COMMAND CENTER")
            _edit_form(profile)
            return False
        with st.sidebar:
            st.markdown(f"🧠 **Sentinel:** {profile['callsign']}")
            st.caption(f"@{profile['username']} • {profile['tier']} • {profile['mode']}")
            if st.button("Edit profile"):
                st.session_state["ob_edit"] = True
                st.rerun()
            if st.button("Log out"):
                _log_out()
                st.rerun()
        return True

    st.title("🤖 EML SENTINEL AI COMMAND CENTER")
    st.caption("🤖 SENTINEL AI CORE | 🔒 DASHBOARD READ ONLY")
    st.header("🤖 Welcome to the X7 Sentinel Command Center")
    _welcome_blurb()
    tab_login, tab_signup = st.tabs(["Log In", "Create Account"])
    with tab_login:
        _login_tab()
    with tab_signup:
        _signup_tab()
    return False
