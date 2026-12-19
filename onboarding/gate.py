# ============================================================
# EML SENTINEL — ONBOARDING GATE
# File location in your repo:  onboarding/gate.py
#
# First-time members see a 3-step onboarding:
#   1) Welcome  2) Create Sentinel profile  3) Risk acknowledgment
# The profile is saved to sentinel_profile.json in the app root
# and kept in st.session_state. Returning members skip straight
# to the Command Center. The dashboard stays READ ONLY —
# onboarding never touches Alpaca or trading functions.
# ============================================================

import json
import os
from datetime import datetime

import streamlit as st

PROFILE_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "sentinel_profile.json",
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
# PROFILE STORAGE
# ==========================

def load_profile():
    """Return the saved Sentinel profile dict, or None."""
    if st.session_state.get("sentinel_profile"):
        return st.session_state["sentinel_profile"]
    try:
        if os.path.exists(PROFILE_PATH):
            with open(PROFILE_PATH, "r") as f:
                profile = json.load(f)
            st.session_state["sentinel_profile"] = profile
            return profile
    except Exception:
        pass
    return None


def save_profile(profile):
    st.session_state["sentinel_profile"] = profile
    try:
        with open(PROFILE_PATH, "w") as f:
            json.dump(profile, f, indent=2)
    except Exception:
        # Session copy still works even if the disk is read-only.
        pass


# ==========================
# ONBOARDING SCREENS
# ==========================

def _welcome():
    st.title("🤖 Welcome to the X7 Sentinel Command Center")
    st.markdown(
        "**EML SENTINEL** watches the market so you don't have to stare at charts all day.\n\n"
        "- 📊 Live Alpaca account intelligence — equity, cash, buying power\n"
        "- 🔍 The Sentinel Scanner — MA / ATR setups across the watchlist\n"
        "- 🧠 Sentinel AI — ask about your account, positions and risk\n"
        "- 🌐 The full EML ecosystem hub\n\n"
        "**My bot trades. My dashboard watches.** This dashboard is read-only."
    )
    if st.button("🚀 Begin Setup", use_container_width=True):
        st.session_state["ob_step"] = 2
        st.rerun()


def _profile_form(existing=None):
    st.subheader("🧠 Create Your Sentinel Profile")
    existing = existing or {}
    with st.form("sentinel_onboarding_form"):
        callsign = st.text_input(
            "Callsign / Name",
            value=existing.get("callsign", ""),
            placeholder="e.g. SLIME",
        )
        tier = st.selectbox(
            "Your Tier",
            TIERS,
            index=TIERS.index(existing["tier"]) if existing.get("tier") in TIERS else 0,
        )
        mode = st.radio(
            "Trading Mode",
            ["Paper Trading (practice money)", "Live Trading (real money)"],
            index=1 if existing.get("mode", "").startswith("Live") else 0,
            help="Paper trading uses simulated funds. Live trading uses your real Alpaca account.",
        )
        st.markdown("**Before you enter, read and accept:**")
        for point in RISK_POINTS:
            st.markdown(f"- {point}")
        agree = st.checkbox(
            "I understand the risks. I know Sentinel is educational only and this dashboard is read-only."
        )
        submitted = st.form_submit_button("✅ Create My Profile & Enter", use_container_width=True)

    if submitted:
        if not callsign.strip():
            st.error("Pick a callsign first — that's your Sentinel name in the Command Center.")
            return
        if not agree:
            st.error("You must check the risk box to enter the Command Center.")
            return
        profile = {
            "callsign": callsign.strip(),
            "tier": tier,
            "mode": mode,
            "risk_accepted": True,
            "created_at": existing.get("created_at") or datetime.now().isoformat(timespec="seconds"),
            "updated_at": datetime.now().isoformat(timespec="seconds"),
        }
        save_profile(profile)
        st.session_state["ob_step"] = 3
        st.session_state["ob_edit"] = False
        st.rerun()


def _done(profile):
    st.success(f"🦎 Profile locked in. Welcome to the Command Center, {profile['callsign']}.")
    st.markdown(
        f"- **Tier:** {profile['tier']}\n"
        f"- **Mode:** {profile['mode']}\n"
        "- **Dashboard:** READ ONLY — Sentinel watches, you decide."
    )
    if st.button("Enter the Command Center →", use_container_width=True):
        st.session_state["ob_step"] = 0
        st.rerun()


# ==========================
# GATE — call once from dashboard.py
# ==========================

def run_onboarding():
    """
    Returns True when the visitor may see the dashboard.
    Returns False while onboarding is on screen (caller should st.stop()).
    """
    profile = load_profile()

    # Editing an existing profile
    if profile and st.session_state.get("ob_edit"):
        st.title("🤖 EML SENTINEL AI COMMAND CENTER")
        _profile_form(existing=profile)
        if st.button("Cancel"):
            st.session_state["ob_edit"] = False
            st.rerun()
        return False

    # Returning member — straight in, with a small sidebar chip
    if profile:
        with st.sidebar:
            st.markdown(f"🧠 **Sentinel:** {profile.get('callsign', 'Member')}")
            st.caption(f"{profile.get('tier', '')} • {profile.get('mode', '')}")
            if st.button("Edit profile"):
                st.session_state["ob_edit"] = True
                st.rerun()
        return True

    # New member — onboarding flow
    st.title("🤖 EML SENTINEL AI COMMAND CENTER")
    st.caption("🤖 SENTINEL AI CORE | 🔒 DASHBOARD READ ONLY")
    step = st.session_state.get("ob_step", 1)
    if step == 1:
        _welcome()
    elif step == 2:
        _profile_form()
    elif step == 3:
        _done(load_profile())
        return False
    return False
