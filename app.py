import base64
import io
import os
import re
from datetime import datetime
from pathlib import Path
from typing import List

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from fpdf import FPDF
from google import genai
from google.genai import types
from pydantic import BaseModel, Field
from pypdf import PdfReader
from supabase import create_client

st.set_page_config(
    page_title="RegiComp | Schedule M Intelligence",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# --- Futuristic Cyber-Pharma Command Center Theme (Toolbar Preserved + Clearance) ---
st.markdown(
    """
    <style>
    @keyframes haloSpin {
        from { transform: rotate(0deg); }
        to { transform: rotate(360deg); }
    }
    @keyframes pulseDot {
        0%, 100% { opacity: 1; transform: scale(1); }
        50% { opacity: 0.45; transform: scale(0.85); }
    }
    @keyframes scanSweep {
        0% { transform: translateX(-110%); }
        100% { transform: translateX(260%); }
    }

    /* Smooth WebView scrolling & prevent rubber-band PTR interrupts */
    html, body, .stApp, .main, [data-testid="stAppViewContainer"] {
        overscroll-behavior-y: none !important;
        overscroll-behavior: contain !important;
        -webkit-overflow-scrolling: touch !important;
    }
    [data-testid="stAppViewContainer"], .main, .block-container {
        touch-action: pan-y pinch-zoom !important;
    }

    .stApp {
        background-color: #090608;
        background-image:
            linear-gradient(rgba(251, 113, 133, 0.035) 1px, transparent 1px),
            linear-gradient(90deg, rgba(251, 113, 133, 0.035) 1px, transparent 1px),
            radial-gradient(circle at 88% 8%, rgba(225, 29, 72, 0.18), transparent 36%),
            radial-gradient(circle at 12% 24%, rgba(190, 24, 93, 0.12), transparent 44%);
        background-size: 32px 32px, 32px 32px, 100% 100%, 100% 100%;
        color: #FFF5F5;
    }
    header[data-testid="stHeader"] {
        background: rgba(9, 6, 8, 0.88) !important;
        backdrop-filter: blur(6px);
        height: 3.3rem !important;
    }
    .block-container {
        padding-top: 4.1rem !important;
        padding-bottom: 3rem !important;
        max-width: 1180px;
    }

    /* Top HUD Telemetry Bar */
    .rc-hud-bar {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        justify-content: space-between;
        gap: 10px;
        padding: 9px 16px;
        margin-top: 4px;
        margin-bottom: 14px;
        border-radius: 12px;
        background: rgba(20, 12, 16, 0.9);
        border: 1px solid rgba(251, 113, 133, 0.28);
        font-size: 11.5px;
        letter-spacing: 0.07em;
        text-transform: uppercase;
        color: #E2CECA;
    }
    .rc-status-dot {
        display: inline-block;
        width: 8px;
        height: 8px;
        border-radius: 999px;
        background: #FB7185;
        box-shadow: 0 0 12px #FB7185;
        margin-right: 8px;
        animation: pulseDot 2s ease-in-out infinite;
    }

    /* Futuristic Hero Card */
    .hero-card {
        position: relative;
        overflow: hidden;
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        justify-content: space-between;
        gap: 20px;
        background: linear-gradient(135deg, rgba(24, 14, 20, 0.96) 0%, rgba(42, 14, 25, 0.94) 55%, rgba(15, 8, 12, 0.98) 100%);
        border: 1px solid rgba(251, 113, 133, 0.42);
        border-radius: 20px;
        padding: 22px 24px;
        margin-bottom: 16px;
        box-shadow: 0 20px 50px rgba(0, 0, 0, 0.6);
    }
    .hero-card::before {
        content: "";
        position: absolute;
        top: 0;
        left: 0;
        right: 0;
        height: 2px;
        background: linear-gradient(90deg, transparent, #E11D48, #FDA4AF, #FB7185, transparent);
    }
    .hero-corner-tl, .hero-corner-br {
        position: absolute;
        width: 16px;
        height: 16px;
        pointer-events: none;
    }
    .hero-corner-tl {
        top: 10px;
        left: 10px;
        border-top: 2px solid #FB7185;
        border-left: 2px solid #FB7185;
    }
    .hero-corner-br {
        bottom: 10px;
        right: 10px;
        border-bottom: 2px solid #FB7185;
        border-right: 2px solid #FB7185;
    }
    .hero-copy {
        flex: 1 1 320px;
        min-width: 0;
    }
    .hero-pill {
        display: inline-block;
        background: rgba(251, 113, 133, 0.14);
        border: 1px solid rgba(251, 113, 133, 0.78);
        color: #FDA4AF;
        font-size: 10.5px;
        font-weight: 700;
        letter-spacing: 0.08em;
        padding: 4px 12px;
        border-radius: 999px;
        margin-bottom: 10px;
    }
    .hero-title {
        margin: 0;
        font-size: clamp(21px, 3.2vw, 32px);
        line-height: 1.2;
        font-weight: 800;
        word-break: normal;
        overflow-wrap: break-word;
        hyphens: none;
        background: linear-gradient(90deg, #FFFFFF 0%, #FFE4E6 55%, #FDA4AF 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
    }
    .hero-sub {
        margin: 9px 0 0;
        color: #E2CECA;
        font-size: 13.5px;
        line-height: 1.5;
    }

    /* Orbital Halo Badge */
    .hero-orbit-wrap {
        position: relative;
        flex: 0 0 132px;
        width: 132px;
        height: 132px;
        display: flex;
        align-items: center;
        justify-content: center;
    }
    .hero-orbit-ring {
        position: absolute;
        inset: 0;
        border-radius: 999px;
        border: 2px dashed rgba(251, 113, 133, 0.65);
        box-shadow: 0 0 22px rgba(225, 29, 72, 0.25);
        will-change: transform;
        animation: haloSpin 18s linear infinite;
    }
    .hero-photo {
        width: 114px;
        height: 114px;
        border-radius: 999px;
        overflow: hidden;
        border: 2px solid #FB7185;
        background: #120B0E;
        box-shadow: 0 0 26px rgba(251, 113, 133, 0.42);
    }
    .hero-photo img {
        width: 100%;
        height: 100%;
        object-fit: cover;
        border-radius: 999px;
        display: block;
    }

    /* Telemetry Strip */
    .rc-strip {
        display: grid;
        grid-template-columns: repeat(4, minmax(0, 1fr));
        gap: 10px;
        margin-bottom: 18px;
    }
    .rc-chip {
        background: linear-gradient(180deg, rgba(26, 16, 22, 0.92) 0%, rgba(16, 10, 13, 0.95) 100%);
        border: 1px solid rgba(251, 113, 133, 0.22);
        border-left: 3px solid #FB7185;
        border-radius: 12px;
        padding: 11px 14px;
    }
    .rc-chip-label {
        font-size: 10px;
        text-transform: uppercase;
        letter-spacing: 0.08em;
        color: #CBB5B0;
    }
    .rc-chip-val {
        font-size: 14px;
        font-weight: 700;
        color: #FFF5F5;
        margin-top: 3px;
        white-space: nowrap;
        overflow: hidden;
        text-overflow: ellipsis;
    }

    /* Section & Verdict Banners */
    .rc-section-head {
        display: flex;
        align-items: center;
        gap: 8px;
        font-size: 12.5px;
        font-weight: 700;
        letter-spacing: 0.08em;
        text-transform: uppercase;
        color: #FDA4AF;
        margin: 14px 0 8px;
    }
    .rc-verdict {
        border-radius: 16px;
        padding: 16px 20px;
        margin-bottom: 14px;
        border: 1px solid rgba(251, 113, 133, 0.45);
        background: linear-gradient(135deg, rgba(64, 14, 28, 0.92) 0%, rgba(20, 11, 16, 0.97) 100%);
    }
    .rc-verdict.warn {
        border-color: rgba(245, 158, 11, 0.55);
        background: linear-gradient(135deg, rgba(58, 36, 12, 0.88) 0%, rgba(20, 13, 14, 0.97) 100%);
    }
    .rc-verdict.ok {
        border-color: rgba(52, 211, 153, 0.55);
        background: linear-gradient(135deg, rgba(12, 54, 41, 0.88) 0%, rgba(14, 19, 17, 0.97) 100%);
    }
    .rc-verdict-title {
        font-size: 15px;
        font-weight: 800;
        letter-spacing: 0.05em;
        color: #FFF5F5;
    }
    .rc-verdict-sub {
        font-size: 13px;
        color: #E2CECA;
        margin-top: 5px;
        line-height: 1.45;
    }
    .rc-panel {
        background: linear-gradient(180deg, rgba(26, 16, 22, 0.9) 0%, rgba(18, 10, 14, 0.94) 100%);
        border: 1px solid rgba(251, 113, 133, 0.24);
        border-radius: 16px;
        padding: 16px 20px;
        margin-bottom: 14px;
    }

    /* Auth Card */
    .rc-auth-card {
        max-width: 480px;
        margin: 24px auto 14px auto;
        padding: 22px 24px;
        border-radius: 18px;
        background: linear-gradient(135deg, rgba(28, 14, 21, 0.97) 0%, rgba(15, 8, 12, 0.99) 100%);
        border: 1px solid rgba(251, 113, 133, 0.45);
        box-shadow: 0 20px 50px rgba(0, 0, 0, 0.65);
        text-align: center;
    }

    /* Futuristic Scan HUD Loader */
    .rc-scan-hud {
        position: relative;
        overflow: hidden;
        margin-top: 12px;
        margin-bottom: 14px;
        padding: 15px 18px;
        border-radius: 15px;
        background: linear-gradient(135deg, rgba(34, 13, 22, 0.96) 0%, rgba(16, 9, 13, 0.98) 100%);
        border: 1px solid rgba(251, 113, 133, 0.55);
    }
    .rc-scan-top {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 10px;
        flex-wrap: wrap;
    }
    .rc-scan-title {
        display: flex;
        align-items: center;
        gap: 10px;
        font-size: 13px;
        font-weight: 800;
        color: #FFF5F5;
    }
    .rc-scan-ring {
        width: 16px;
        height: 16px;
        border-radius: 999px;
        border: 2.5px solid rgba(253, 164, 175, 0.25);
        border-top-color: #FB7185;
        animation: haloSpin 0.85s linear infinite;
    }
    .rc-scan-model {
        font-size: 10.5px;
        font-weight: 700;
        color: #FDA4AF;
        padding: 3px 10px;
        border-radius: 999px;
        background: rgba(225, 29, 72, 0.22);
        border: 1px solid rgba(251, 113, 133, 0.55);
    }
    .rc-scan-stages {
        display: flex;
        flex-wrap: wrap;
        gap: 7px;
        margin-top: 10px;
    }
    .rc-scan-stage {
        font-size: 10px;
        font-weight: 700;
        padding: 3px 9px;
        border-radius: 8px;
        color: #E2CECA;
        background: rgba(255, 245, 245, 0.05);
        border: 1px solid rgba(251, 113, 133, 0.22);
    }
    .rc-scan-stage.active {
        color: #FFF5F5;
        background: rgba(225, 29, 72, 0.28);
        border-color: #FB7185;
    }
    .rc-scan-track {
        position: relative;
        overflow: hidden;
        height: 5px;
        margin-top: 12px;
        border-radius: 999px;
        background: rgba(255, 245, 245, 0.08);
    }
    .rc-scan-sweep {
        position: absolute;
        top: 0;
        bottom: 0;
        width: 45%;
        border-radius: 999px;
        background: linear-gradient(90deg, transparent, #E11D48, #FB7185, #FDA4AF, transparent);
        animation: scanSweep 1.6s ease-in-out infinite;
    }

    /* Ranked Pillar Action Rows */
    .rc-pillar-list {
        display: flex;
        flex-direction: column;
        gap: 10px;
    }
    .rc-pillar-row {
        background: linear-gradient(145deg, rgba(28, 15, 22, 0.96) 0%, rgba(15, 9, 13, 0.98) 100%);
        border: 1px solid rgba(251, 113, 133, 0.24);
        border-radius: 14px;
        padding: 12px 15px;
    }
    .rc-pillar-head {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 8px;
        flex-wrap: wrap;
        margin-bottom: 7px;
    }
    .rc-pillar-name {
        font-size: 13px;
        font-weight: 700;
        color: #FFF5F5;
    }
    .rc-pillar-stats {
        display: flex;
        align-items: center;
        gap: 8px;
        font-size: 12px;
        font-variant-numeric: tabular-nums;
    }
    .rc-delta-neg { color: #FDA4AF; font-weight: 700; }
    .rc-delta-pos { color: #6EE7B7; font-weight: 700; }
    .rc-track {
        position: relative;
        width: 100%;
        height: 9px;
        border-radius: 999px;
        background: rgba(255, 245, 245, 0.08);
        overflow: hidden;
    }
    .rc-fill-crit {
        height: 100%;
        border-radius: 999px;
        background: linear-gradient(90deg, #9F1239 0%, #E11D48 55%, #FB7185 100%);
    }
    .rc-fill-warn {
        height: 100%;
        border-radius: 999px;
        background: linear-gradient(90deg, #B45309 0%, #F59E0B 65%, #FCD34D 100%);
    }
    .rc-fill-ok {
        height: 100%;
        border-radius: 999px;
        background: linear-gradient(90deg, #047857 0%, #10B981 65%, #6EE7B7 100%);
    }

    /* Priority Action Queue Cards */
    .rc-finding-card {
        background: linear-gradient(135deg, rgba(28, 16, 22, 0.95) 0%, rgba(17, 10, 14, 0.98) 100%);
        border: 1px solid rgba(251, 113, 133, 0.25);
        border-left: 4px solid #FB7185;
        border-radius: 14px;
        padding: 15px 18px;
        margin-bottom: 12px;
    }
    .rc-badge-crit, .rc-badge-med, .rc-badge-low {
        display: inline-block;
        padding: 3px 10px;
        border-radius: 999px;
        font-size: 10.5px;
        font-weight: 700;
    }
    .rc-badge-crit { background: rgba(225, 29, 72, 0.24); border: 1px solid #FB7185; color: #FDA4AF; }
    .rc-badge-med { background: rgba(245, 158, 11, 0.16); border: 1px solid #F59E0B; color: #FCD34D; }
    .rc-badge-low { background: rgba(16, 185, 129, 0.16); border: 1px solid #34D399; color: #6EE7B7; }
    .rc-meta-pill {
        display: inline-block;
        margin-top: 6px;
        margin-right: 6px;
        padding: 2px 8px;
        border-radius: 7px;
        font-size: 11px;
        color: #E2CECA;
        background: rgba(255, 245, 245, 0.06);
        border: 1px solid rgba(251, 113, 133, 0.22);
    }

    /* Streamlit Input & Button Upgrades */
    [data-testid="stFileUploaderDropzone"] {
        background: linear-gradient(180deg, #191016 0%, #120B0E 100%) !important;
        border: 1.5px dashed rgba(251, 113, 133, 0.48) !important;
        border-radius: 14px !important;
    }
    .stTextArea textarea {
        background-color: #130B10 !important;
        border: 1px solid rgba(251, 113, 133, 0.28) !important;
        border-radius: 14px !important;
        color: #FFF5F5 !important;
        overscroll-behavior: contain !important;
    }
    .stButton > button {
        border-radius: 12px !important;
        border: 1px solid rgba(251, 113, 133, 0.3) !important;
        background: rgba(28, 17, 23, 0.9) !important;
        color: #FFF5F5 !important;
        font-weight: 600 !important;
    }
    .stButton > button[kind="primary"] {
        background: linear-gradient(135deg, #BE123C 0%, #E11D48 52%, #FB7185 100%) !important;
        color: #FFF5F5 !important;
        border: 1px solid rgba(255, 245, 245, 0.22) !important;
        border-radius: 14px !important;
        font-weight: 700 !important;
        padding: 0.72rem 1.2rem !important;
    }
    div[data-testid="stMetric"] {
        background: linear-gradient(180deg, #1B1117 0%, #130B10 100%);
        border: 1px solid rgba(251, 113, 133, 0.28);
        border-radius: 14px;
        padding: 14px 16px;
    }
    [data-testid="stDataFrame"] {
        overscroll-behavior: contain !important;
    }

    @media (max-width: 768px) {
        header[data-testid="stHeader"] {
            height: 3.6rem !important;
        }
        .block-container {
            padding-top: 4.65rem !important;
        }
        .hero-card { flex-direction: column-reverse; align-items: flex-start; padding: 18px; gap: 14px; }
        .hero-orbit-wrap { flex: 0 0 104px; width: 104px; height: 104px; align-self: center; }
        .hero-photo { width: 88px; height: 88px; }
        .rc-strip { grid-template-columns: 1fr; }
    }
    @media (prefers-reduced-motion: reduce) {
        .hero-orbit-ring, .rc-status-dot, .rc-scan-ring, .rc-scan-sweep { animation: none !important; }
    }
    </style>
    """,
    unsafe_allow_html=True,
)


# --- Pydantic Schemas for Structured Gemini Output ---
class PillarScores(BaseModel):
    quality_management_qrm: int = Field(ge=0, le=100)
    premises_contamination_control: int = Field(ge=0, le=100)
    storage_warehouse_controls: int = Field(ge=0, le=100)
    equipment_calibration: int = Field(ge=0, le=100)
    documentation_data_integrity: int = Field(ge=0, le=100)
    personnel_hygiene_pest_control: int = Field(ge=0, le=100)


class ComplianceGap(BaseModel):
    clause_ref: str
    observation: str
    severity: int = Field(ge=1, le=10)
    occurrence: int = Field(ge=1, le=10)
    detection: int = Field(ge=1, le=10)
    capa_recommendation: str


class ComplianceReport(BaseModel):
    overall_compliance_score: int = Field(ge=0, le=100)
    risk_classification: str
    executive_summary: str
    pillar_scores: PillarScores
    findings: List[ComplianceGap]


# --- Sample SOP Texts ---
FAULTY_SOP = """SOP: Raw Material Warehouse Storage (SOP-WH-01)
1. All raw materials shall be stored in the warehouse area.
2. Temperature will be checked once a week manually by the storekeeper and noted in a rough notebook.
3. If any material is rejected, it can be kept in the corner of the same rack with a handwritten chalk mark.
4. Access to the warehouse is open to all factory staff for easy material movement.
5. No pest control log is maintained as the building is new."""

PARTIAL_SOP = """SOP: Raw Material Warehouse Storage (SOP-WH-02)
1. Raw materials are stored on pallets off the floor in designated zones.
2. Temperature and humidity are recorded twice daily on printed log sheets; calibration of sensors is scheduled annually.
3. Rejected materials are tagged with red labels and moved to a separate taped corner in the main bay.
4. Warehouse entry is restricted to store personnel, though visitors occasionally enter without sign-in.
5. Pest control traps are inspected quarterly by an external vendor."""

COMPLIANT_SOP = """SOP: Raw Material Warehouse Storage & Quarantine Control (SOP-WH-03)
1. All raw materials shall be received, sampled in an ISO-classified sampling booth, and stored on clean non-wood pallets >=15 cm above floor and >=30 cm from walls.
2. Automated calibrated continuous temperature/RH data loggers with audio-visual excursion alarms and 21 CFR Part 11 / ALCOA+ audit trails monitor all zones 24x7.
3. Rejected, recalled, or returned materials shall be immediately segregated in a physically locked, access-controlled Quarantine Cage with status reconciliation in ERP/QMS.
4. Biometric / badge-controlled access is enforced; authorized personnel and escorted visitors must log entry/exit in the controlled access register.
5. Integrated Pest Management (IPM) is executed weekly by an approved agency with layout bait maps, trend review, and CAPA on any threshold breach."""

SCOPE_OPTIONS = [
    "All Key Revised Schedule M Modules",
    "Part I - Quality Management & QRM (ICH Q9)",
    "Part I - Premises, Storage & Sanitation",
    "Part I - Documentation & Data Integrity (ALCOA+)",
    "Part II - Sterile / Parenteral Controls",
]

MODEL_OPTIONS = [
    "gemini-3.5-flash-lite",
    "gemini-2.5-flash",
    "gemini-2.5-pro",
]


@st.cache_data
def load_hero_image_data_uri(filename: str = "images_1.jpg") -> str | None:
    img_path = Path(__file__).resolve().parent / filename
    if not img_path.exists():
        return None
    ext = img_path.suffix.lower()
    mime = "image/png" if ext == ".png" else "image/jpeg"
    encoded = base64.b64encode(img_path.read_bytes()).decode("utf-8")
    return f"data:{mime};base64,{encoded}"


def get_secret_or_env(name: str) -> str:
    try:
        val = st.secrets.get(name, "")
        if val:
            return str(val).strip()
    except Exception:
        pass
    return os.environ.get(name, "").strip()


def get_api_key(override_key: str) -> str:
    if override_key and override_key.strip():
        return override_key.strip()
    return get_secret_or_env("GEMINI_API_KEY")


# --- Supabase Auth & Private Vault Helpers ---
@st.cache_resource
def get_supabase_client():
    url = get_secret_or_env("SUPABASE_URL")
    key = get_secret_or_env("SUPABASE_ANON_KEY")
    if not url or not key:
        return None
    return create_client(url, key)


def get_authed_db():
    client = get_supabase_client()
    session = st.session_state.get("auth_session")
    if client and session and getattr(session, "access_token", None):
        client.postgrest.auth(session.access_token)
    return client


def render_auth_gate():
    st.markdown(
        """
        <div class="rc-auth-card">
            <div class="hero-pill">REGICOMP // PRIVATE VAULT AUTH</div>
            <h2 style="margin:6px 0 4px;color:#FFF5F5;">Sign In to RegiComp</h2>
            <p style="margin:0;color:#D6C1BD;font-size:13px;">
                Har user ka audit history aur CAPA data RLS ke saath privately store hota hai.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    client = get_supabase_client()
    if client is None:
        st.error(
            "Supabase Secrets missing hain. Streamlit Cloud Settings -> Secrets mein "
            "`SUPABASE_URL` aur `SUPABASE_ANON_KEY` set karein."
        )
        st.stop()

    _, center, _ = st.columns([1, 1.8, 1])
    with center:
        tab_login, tab_signup = st.tabs(["🔐 Login", "✨ Create Account"])

        with tab_login:
            with st.form("rc_login_form"):
                email = st.text_input("Email", placeholder="auditor@company.com")
                password = st.text_input("Password", type="password", placeholder="••••••••")
                if st.form_submit_button("Sign In", type="primary", use_container_width=True):
                    try:
                        res = client.auth.sign_in_with_password(
                            {"email": email.strip(), "password": password}
                        )
                        st.session_state.auth_session = res.session
                        st.session_state.last_report = None
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Login failed: {exc}")

        with tab_signup:
            with st.form("rc_signup_form"):
                su_email = st.text_input("Email", key="rc_su_email", placeholder="newuser@company.com")
                su_pass = st.text_input("Password (min 6 chars)", type="password", key="rc_su_pass")
                if st.form_submit_button("Create Private Account", use_container_width=True):
                    try:
                        res = client.auth.sign_up(
                            {"email": su_email.strip(), "password": su_pass}
                        )
                        if res.session:
                            st.session_state.auth_session = res.session
                            st.session_state.last_report = None
                            st.rerun()
                        st.success("Account ban gaya! Email verify karke Login tab se sign in karein.")
                    except Exception as exc:
                        st.error(f"Sign up failed: {exc}")


def save_audit_record(
    authed_db,
    user_id: str,
    facility: str,
    doc_id: str,
    scope_val: str,
    report_obj: ComplianceReport,
    max_rpn: int,
) -> tuple[bool, str]:
    try:
        authed_db.table("audit_records").insert({
            "user_id": user_id,
            "facility_name": facility,
            "document_id": doc_id,
            "risk_level": report_obj.risk_classification,
            "rpn_score": int(max_rpn),
            "summary_json": {
                "scope": scope_val,
                "score": report_obj.overall_compliance_score,
                "executive_summary": report_obj.executive_summary,
                "report": report_obj.model_dump(),
            },
        }).execute()
        return True, "Saved to your private vault."
    except Exception as exc:
        return False, str(exc)


def load_my_audit_records(authed_db) -> list[dict]:
    try:
        resp = (
            authed_db.table("audit_records")
            .select("id, facility_name, document_id, risk_level, rpn_score, summary_json, created_at")
            .order("created_at", desc=True)
            .limit(50)
            .execute()
        )
        return resp.data or []
    except Exception:
        return []


def delete_audit_record(authed_db, record_id: str) -> tuple[bool, str]:
    try:
        authed_db.table("audit_records").delete().eq("id", record_id).execute()
        return True, "Record deleted."
    except Exception as exc:
        return False, str(exc)


def extract_pdf_text(uploaded_file) -> str:
    reader = PdfReader(io.BytesIO(uploaded_file.getvalue()))
    pages = [page.extract_text() or "" for page in reader.pages]
    return "\n\n".join(p.strip() for p in pages if p.strip())


def estimate_sop_signals(text: str) -> dict:
    lowered = text.lower()
    words = len(re.findall(r"\b\w+\b", text))
    risk_hits = sum(
        kw in lowered
        for kw in ["rough notebook", "chalk mark", "no pest control", "open to all", "without sign-in", "manually"]
    )
    control_hits = sum(
        kw in lowered
        for kw in ["alcoa+", "21 cfr part 11", "audit trail", "quarantine cage", "biometric", "calibrated", "24x7"]
    )
    if risk_hits >= 2:
        signal = "HIGH RISK CUES"
    elif control_hits >= 3:
        signal = "STRONG CONTROLS"
    else:
        signal = "REVIEW REQUIRED"
    return {"words": words, "signal": signal}


def sla_and_owner(rpn: int, clause_ref: str) -> tuple[str, str]:
    ref_l = clause_ref.lower()
    if any(k in ref_l for k in ["quarantine", "storage", "warehouse", "temp"]):
        owner = "Warehouse & QA Lead"
    elif any(k in ref_l for k in ["calibrat", "equipment", "sensor"]):
        owner = "Engineering & QA"
    elif any(k in ref_l for k in ["doc", "alcoa", "record", "log"]):
        owner = "QMS / CSV Officer"
    else:
        owner = "QA Compliance Head"
    if rpn >= 200:
        return "24h Containment", owner
    if rpn >= 80:
        return "7d CAPA", owner
    return "30d Cycle", owner


def render_scan_hud(model_name: str, sop_label: str) -> str:
    return (
        f'<div class="rc-scan-hud">'
        f'<div class="rc-scan-top">'
        f'<div class="rc-scan-title"><span class="rc-scan-ring"></span><span>NEURAL GMP AUDIT IN PROGRESS</span></div>'
        f'<span class="rc-scan-model">{model_name.upper()}</span>'
        f'</div>'
        f'<div style="font-size:12px;color:#E2CECA;margin-top:6px;">Evaluating <strong>{sop_label}</strong> against Revised Schedule M (2023) &amp; ICH Q9...</div>'
        f'<div class="rc-scan-stages">'
        f'<span class="rc-scan-stage active">01 PARSING SOP</span>'
        f'<span class="rc-scan-stage active">02 ICH Q9 RPN</span>'
        f'<span class="rc-scan-stage">03 CAPA MATRIX</span>'
        f'</div>'
        f'<div class="rc-scan-track"><div class="rc-scan-sweep"></div></div>'
        f'</div>'
    )


def render_ranked_pillars(pillar_map: dict, target: int = 80) -> None:
    ranked = sorted(pillar_map.items(), key=lambda item: int(item[1]))
    rows = []
    for label, raw_score in ranked:
        score = max(0, min(100, int(raw_score)))
        delta = score - target
        delta_html = (
            f'<span class="rc-delta-pos">+{delta} vs target</span>'
            if delta >= 0
            else f'<span class="rc-delta-neg">{delta} vs target</span>'
        )
        if score < 50:
            badge_cls, badge_txt, fill_cls = "rc-badge-crit", "HOLD", "rc-fill-crit"
        elif score < 80:
            badge_cls, badge_txt, fill_cls = "rc-badge-med", "IMPROVE", "rc-fill-warn"
        else:
            badge_cls, badge_txt, fill_cls = "rc-badge-low", "PASS", "rc-fill-ok"
        rows.append(
            f'<div class="rc-pillar-row">'
            f'<div class="rc-pillar-head">'
            f'<span class="rc-pillar-name">{label}</span>'
            f'<span class="rc-pillar-stats">{delta_html}<strong>{score}/100</strong><span class="{badge_cls}">{badge_txt}</span></span>'
            f'</div>'
            f'<div class="rc-track"><div class="{fill_cls}" style="width: {score}%;"></div></div>'
            f'</div>'
        )
    st.markdown(f'<div class="rc-pillar-list">{"".join(rows)}</div>', unsafe_allow_html=True)


def build_rpn_bar_chart(rpn_rows: list) -> go.Figure:
    top_rows = sorted(rpn_rows, key=lambda x: x["RPN"], reverse=True)[:6]
    labels = [f"{r['Clause'][:24]} (#{i+1})" for i, r in enumerate(top_rows)]
    values = [r["RPN"] for r in top_rows]
    colors = ["#E11D48" if v >= 200 else ("#F59E0B" if v >= 80 else "#10B981") for v in values]
    fig = go.Figure(
        go.Bar(
            x=values[::-1],
            y=labels[::-1],
            orientation="h",
            marker=dict(color=colors[::-1], line=dict(width=0)),
            text=values[::-1],
            textposition="outside",
        )
    )
    fig.update_layout(
        title=dict(text="Top Risk Priority Numbers (S × O × D)", font=dict(color="#FDA4AF", size=14)),
        paper_bgcolor="#140C10",
        plot_bgcolor="#191216",
        font=dict(color="#FFF5F5", size=11),
        xaxis=dict(range=[0, max(values + [100]) * 1.18], gridcolor="#3F1D2B", fixedrange=True),
        yaxis=dict(gridcolor="#2B141E", fixedrange=True),
        margin=dict(l=12, r=42, t=42, b=20),
        height=290,
    )
    return fig


def run_compliance_scan(
    api_key: str,
    model_name: str,
    facility_name: str,
    sop_no: str,
    scope: str,
    document_text: str,
) -> ComplianceReport:
    client = genai.Client(api_key=api_key)
    prompt = f"""You are a senior CDSCO Revised Schedule M (2023) & ICH Q9 Pharmaceutical GMP Lead Auditor.
Analyze the following SOP / BMR / Checklist document and produce a structured compliance audit report.

Facility: {facility_name}
Document / SOP No.: {sop_no}
Audit Scope: {scope}

Document Text:
\"\"\"
{document_text}
\"\"\"

Evaluate against CDSCO Revised Schedule M (2023) requirements and ICH Q9 Quality Risk Management:
- Assign an overall_compliance_score (0-100) and risk_classification ("High Risk", "Medium Risk", or "Low Risk / Audit Ready").
- Score all 6 regulatory pillars (0-100).
- List specific GMP gaps with clause references, Severity (1-10), Occurrence (1-10), Detection (1-10), and actionable CAPA recommendations.
"""
    response = client.models.generate_content(
        model=model_name,
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=ComplianceReport,
            temperature=0.2,
        ),
    )
    if response.parsed is not None:
        return response.parsed
    return ComplianceReport.model_validate_json(response.text)


def _pdf_safe_text(text: str) -> str:
    replacements = {
        "—": "-", "–": "-", "•": "*", "≥": ">=", "≤": "<=",
        "“": '"', "”": '"', "’": "'", "‘": "'",
    }
    cleaned = text or ""
    for src, dst in replacements.items():
        cleaned = cleaned.replace(src, dst)
    return cleaned.encode("latin-1", errors="replace").decode("latin-1")


def build_pdf_report(report: ComplianceReport, facility_name: str, sop_no: str, scope: str) -> bytes:
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    usable_w = pdf.epw

    def write_block(text: str, line_h: float = 5.5, bold: bool = False, size: int = 10):
        pdf.set_x(pdf.l_margin)
        pdf.set_font("Helvetica", "B" if bold else "", size)
        pdf.multi_cell(usable_w, line_h, _pdf_safe_text(text), new_x="LMARGIN", new_y="NEXT")

    write_block("RegiComp - Revised Schedule M & ICH Q9 Audit Report", line_h=9, bold=True, size=15)
    write_block(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}", line_h=6, size=10)
    write_block(f"Facility: {facility_name}", line_h=6, size=10)
    write_block(f"Document / SOP No.: {sop_no}", line_h=6, size=10)
    write_block(f"Scope: {scope}", line_h=6, size=10)
    pdf.ln(3)

    write_block(
        f"Overall Compliance Score: {report.overall_compliance_score}/100 ({report.risk_classification})",
        line_h=7, bold=True, size=12,
    )
    write_block(report.executive_summary, line_h=6, size=10)
    pdf.ln(3)

    write_block("GMP Gap Findings & ICH Q9 RPN Assessment", line_h=7, bold=True, size=12)
    for idx, gap in enumerate(report.findings, start=1):
        rpn = gap.severity * gap.occurrence * gap.detection
        sla, owner = sla_and_owner(rpn, gap.clause_ref)
        write_block(
            f"{idx}. [{gap.clause_ref}] RPN={rpn} ({sla} | {owner})",
            line_h=6, bold=True, size=10,
        )
        write_block(f"Gap: {gap.observation}", line_h=5.5, size=10)
        write_block(f"CAPA: {gap.capa_recommendation}", line_h=5.5, size=10)
        pdf.ln(2)

    return bytes(pdf.output())


# --- Session State Initialization ---
if "auth_session" not in st.session_state:
    st.session_state.auth_session = None
if "sop_text" not in st.session_state:
    st.session_state.sop_text = FAULTY_SOP
if "last_report" not in st.session_state:
    st.session_state.last_report = None

# --- Enforce Private User Login Gate ---
if not st.session_state.auth_session:
    render_auth_gate()
    st.stop()

current_user = st.session_state.auth_session.user
authed_db = get_authed_db()

# --- Sidebar ---
with st.sidebar:
    st.caption(f"👤 {getattr(current_user, 'email', 'Authenticated User')}")
    if st.button("🚪 Logout", use_container_width=True):
        try:
            sb = get_supabase_client()
            if sb:
                sb.auth.sign_out()
        except Exception:
            pass
        st.session_state.auth_session = None
        st.session_state.last_report = None
        st.rerun()
    st.divider()
    st.subheader("⚙️ Audit Control Panel")
    api_key_override = st.text_input("🔑 Gemini API Key (Optional override)", type="password")
    selected_model = st.selectbox("🤖 Gemini Model", MODEL_OPTIONS, index=0)
    facility_name = st.text_input("🏭 Facility Name", value="Apex Pharma Formulations (Unit-II)")
    sop_no = st.text_input("📄 Document / SOP No.", value="SOP-WH-01 (Warehouse Storage)")
    scope = st.selectbox("📋 Schedule M Scope", SCOPE_OPTIONS, index=0)

# --- Top HUD Bar ---
st.markdown(
    '<div class="rc-hud-bar">'
    '<div><span class="rc-status-dot"></span><strong>REGICOMP // COMMAND CENTER</strong> • CDSCO REVISED SCHEDULE M (2023)</div>'
    f'<div>VAULT: {getattr(current_user, "email", "PRIVATE")}</div>'
    '</div>',
    unsafe_allow_html=True,
)

# --- Hero Card ---
hero_img_uri = load_hero_image_data_uri("images_1.jpg")
hero_photo_html = (
    f'<div class="hero-orbit-wrap"><div class="hero-orbit-ring"></div>'
    f'<div class="hero-photo"><img src="{hero_img_uri}" alt="RegiComp Audit Emblem" /></div></div>'
    if hero_img_uri else ""
)
st.markdown(
    f'<div class="hero-card"><div class="hero-corner-tl"></div><div class="hero-corner-br"></div>'
    f'<div class="hero-copy"><div class="hero-pill">AUTONOMOUS GMP INTELLIGENCE • ICH Q9 &amp; ALCOA+</div>'
    f'<h1 class="hero-title">RegiComp — Pharmaceutical Compliance Suite</h1>'
    f'<p class="hero-sub">Actionable Schedule M gap triage, ranked pillar deficits, RPN SLA queues &amp; boardroom exports.</p></div>'
    f'{hero_photo_html}</div>',
    unsafe_allow_html=True,
)

# --- Telemetry Strip ---
signals = estimate_sop_signals(st.session_state.sop_text)
st.markdown(
    f'<div class="rc-strip">'
    f'<div class="rc-chip"><div class="rc-chip-label">Facility</div><div class="rc-chip-val">{facility_name}</div></div>'
    f'<div class="rc-chip"><div class="rc-chip-label">Document ID</div><div class="rc-chip-val">{sop_no}</div></div>'
    f'<div class="rc-chip"><div class="rc-chip-label">Draft Length</div><div class="rc-chip-val">{signals["words"]} words</div></div>'
    f'<div class="rc-chip"><div class="rc-chip-label">Pre-Scan Signal</div><div class="rc-chip-val">{signals["signal"]}</div></div>'
    f'</div>',
    unsafe_allow_html=True,
)

# --- Presets ---
st.markdown('<div class="rc-section-head">⚡ Quick Simulation Presets</div>', unsafe_allow_html=True)
d1, d2, d3 = st.columns(3)
with d1:
    if st.button("🔴 Faulty SOP (High Risk)", use_container_width=True):
        st.session_state.sop_text = FAULTY_SOP
        st.session_state.last_report = None
        st.rerun()
with d2:
    if st.button("🟠 Partial SOP (Medium Risk)", use_container_width=True):
        st.session_state.sop_text = PARTIAL_SOP
        st.session_state.last_report = None
        st.rerun()
with d3:
    if st.button("🟢 Compliant SOP (Audit Ready)", use_container_width=True):
        st.session_state.sop_text = COMPLIANT_SOP
        st.session_state.last_report = None
        st.rerun()

# --- Ingestion ---
st.markdown('<div class="rc-section-head">📡 SOP Ingestion Console</div>', unsafe_allow_html=True)
uploaded_pdf = st.file_uploader("Upload SOP / BMR / Checklist (PDF)", type=["pdf"])
if uploaded_pdf is not None:
    try:
        extracted = extract_pdf_text(uploaded_pdf)
        if extracted:
            st.session_state.sop_text = extracted
            st.success(f"Extracted {len(extracted)} characters from {uploaded_pdf.name}")
        else:
            st.warning("PDF mein selectable text nahi mila (scanned PDF ho sakta hai). Kripya text paste karein.")
    except Exception as exc:
        st.error(f"PDF read error: {exc}")

sop_text_input = st.text_area("Active SOP / Document Payload", key="sop_text", height=175)

if st.button("🚀 INITIATE AI COMPLIANCE SCAN", type="primary", use_container_width=True):
    resolved_key = get_api_key(api_key_override)
    if not resolved_key:
        st.error("Gemini API Key missing hai. Sidebar mein key paste karein ya Streamlit Secrets mein GEMINI_API_KEY set karein.")
    elif not sop_text_input.strip():
        st.warning("Scan launch karne ke liye SOP / Document text enter karein ya PDF upload karein.")
    else:
        status_slot = st.empty()
        status_slot.markdown(render_scan_hud(selected_model, sop_no), unsafe_allow_html=True)
        try:
            scanned = run_compliance_scan(
                api_key=resolved_key,
                model_name=selected_model,
                facility_name=facility_name,
                sop_no=sop_no,
                scope=scope,
                document_text=sop_text_input,
            )
            st.session_state.last_report = scanned
            peak_rpn = max(
                (g.severity * g.occurrence * g.detection for g in scanned.findings),
                default=0,
            )
            if authed_db is not None:
                ok, msg = save_audit_record(
                    authed_db=authed_db,
                    user_id=current_user.id,
                    facility=facility_name,
                    doc_id=sop_no,
                    scope_val=scope,
                    report_obj=scanned,
                    max_rpn=peak_rpn,
                )
                if ok:
                    st.toast("Audit saved to your private vault.")
                else:
                    st.warning(f"Scan complete, par vault save error: {msg}")
        except Exception as exc:
            st.error(f"Error aaya: {exc}")
        finally:
            status_slot.empty()

# --- Audit Results ---
report: ComplianceReport | None = st.session_state.last_report
if report is not None:
    rpn_rows = []
    for f in report.findings:
        rpn = f.severity * f.occurrence * f.detection
        tier = "Critical" if rpn >= 200 else ("Moderate" if rpn >= 80 else "Low")
        sla, owner = sla_and_owner(rpn, f.clause_ref)
        rpn_rows.append({
            "Tier": tier, "SLA": sla, "Owner": owner, "Clause": f.clause_ref,
            "Gap Observation": f.observation, "S": f.severity, "O": f.occurrence, "D": f.detection,
            "RPN": rpn, "CAPA Recommendation": f.capa_recommendation,
        })

    df_gaps = pd.DataFrame(rpn_rows) if rpn_rows else pd.DataFrame()
    max_rpn = max((r["RPN"] for r in rpn_rows), default=0)
    crit_count = sum(1 for r in rpn_rows if r["RPN"] >= 200)

    if report.overall_compliance_score < 55 or crit_count > 0:
        v_cls, v_title, v_msg = "", "DISPOSITION: HOLD / NON-COMPLIANT", "Quarantine & CAPA closure required before GMP release or CDSCO inspection sign-off."
    elif report.overall_compliance_score < 80:
        v_cls, v_title, v_msg = "warn", "DISPOSITION: CONDITIONAL READINESS", "Core controls exist, but moderate gaps need scheduled CAPA before audit."
    else:
        v_cls, v_title, v_msg = "ok", "DISPOSITION: AUDIT READY", "SOP aligns with Revised Schedule M target controls; maintain periodic monitoring."

    st.markdown(
        f'<div class="rc-verdict {v_cls}"><div class="rc-verdict-title">{v_title}</div>'
        f'<div class="rc-verdict-sub">{v_msg}</div></div>',
        unsafe_allow_html=True,
    )

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Compliance Score", f"{report.overall_compliance_score}%")
    m2.metric("Risk Level", report.risk_classification)
    m3.metric("Peak RPN", str(max_rpn))
    m4.metric("24h Holds", str(crit_count))

    tab_triage, tab_matrix, tab_queue = st.tabs(["🎯 Gap Triage", "📋 CAPA Matrix", "⏱️ Action Queue"])

    with tab_triage:
        st.markdown('<div class="rc-panel"><strong>Executive Summary</strong><p style="margin:6px 0 0;color:#E2CECA;">' + report.executive_summary + "</p></div>", unsafe_allow_html=True)
        if rpn_rows:
            st.plotly_chart(build_rpn_bar_chart(rpn_rows), use_container_width=True, config={"displayModeBar": False, "scrollZoom": False})
        st.markdown('<div class="rc-section-head">📉 Lowest Pillars First (vs 80% GMP Target)</div>', unsafe_allow_html=True)
        render_ranked_pillars({
            "QMS & ICH Q9": report.pillar_scores.quality_management_qrm,
            "Premises & Contamination": report.pillar_scores.premises_contamination_control,
            "Storage & Warehouse": report.pillar_scores.storage_warehouse_controls,
            "Equipment & Calibration": report.pillar_scores.equipment_calibration,
            "Documentation (ALCOA+)": report.pillar_scores.documentation_data_integrity,
            "Personnel & IPM": report.pillar_scores.personnel_hygiene_pest_control,
        })

    with tab_matrix:
        if not df_gaps.empty:
            tier_filter = st.multiselect("Filter by Tier", ["Critical", "Moderate", "Low"], default=["Critical", "Moderate", "Low"])
            filtered_df = df_gaps[df_gaps["Tier"].isin(tier_filter)] if tier_filter else df_gaps
            st.dataframe(filtered_df, use_container_width=True, hide_index=True)
            st.download_button(
                "📊 Export CAPA Register (CSV)",
                filtered_df.to_csv(index=False).encode("utf-8"),
                "RegiComp_CAPA_Register.csv", "text/csv", use_container_width=True,
            )
        else:
            st.success("No GMP gaps identified.")

    with tab_queue:
        if rpn_rows:
            for idx, item in enumerate(sorted(rpn_rows, key=lambda x: x["RPN"], reverse=True), start=1):
                rpn = item["RPN"]
                badge_cls, tier_txt = ("rc-badge-crit", "CRITICAL") if rpn >= 200 else (("rc-badge-med", "MODERATE") if rpn >= 80 else ("rc-badge-low", "LOW"))
                st.markdown(
                    f'<div class="rc-finding-card">'
                    f'<div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;">'
                    f'<strong>#{idx} • {item["Clause"]}</strong><span class="{badge_cls}">{tier_txt} • RPN {rpn}</span></div>'
                    f'<div><span class="rc-meta-pill">SLA: {item["SLA"]}</span><span class="rc-meta-pill">Owner: {item["Owner"]}</span>'
                    f'<span class="rc-meta-pill">S:{item["S"]} × O:{item["O"]} × D:{item["D"]}</span></div>'
                    f'<p style="margin:8px 0 6px;color:#FFF5F5;"><strong>Gap:</strong> {item["Gap Observation"]}</p>'
                    f'<p style="margin:0;color:#FDA4AF;"><strong>CAPA:</strong> {item["CAPA Recommendation"]}</p></div>',
                    unsafe_allow_html=True,
                )
        else:
            st.success("No GMP gaps identified.")

    pdf_bytes = build_pdf_report(report, facility_name, sop_no, scope)
    st.download_button(
        "📄 Download Boardroom Audit Report (PDF)",
        pdf_bytes, "RegiComp_Audit_Report.pdf", "application/pdf", use_container_width=True,
    )

# --- Private Saved Audits Vault (Per-User RLS) ---
st.markdown('<div class="rc-section-head">🗄️ My Private Saved Audits</div>', unsafe_allow_html=True)
saved_records = load_my_audit_records(authed_db) if authed_db is not None else []
if not saved_records:
    st.caption("Abhi tak koi private audit save nahi hua. Upar scan run karte hi automatically save ho jayega.")
else:
    vault_rows = [
        {
            "Facility": r.get("facility_name", ""),
            "Document": r.get("document_id", ""),
            "Risk": r.get("risk_level", ""),
            "Peak RPN": r.get("rpn_score", 0),
            "Score": (r.get("summary_json") or {}).get("score", "-"),
            "Saved At": str(r.get("created_at", ""))[:19],
        }
        for r in saved_records
    ]
    st.dataframe(pd.DataFrame(vault_rows), use_container_width=True, hide_index=True)

    options = {
        f"{r.get('document_id', 'DOC')} • {str(r.get('created_at', ''))[:16]}": r
        for r in saved_records
        if r.get("id")
    }
    if options:
        picked_label = st.selectbox("Open or Delete a Saved Audit", list(options.keys()))
        picked_rec = options[picked_label]
        c_open, c_del = st.columns(2)
        with c_open:
            if st.button("📂 Load Into Report View", use_container_width=True):
                payload = (picked_rec.get("summary_json") or {}).get("report")
                if payload:
                    st.session_state.last_report = ComplianceReport.model_validate(payload)
                    st.rerun()
        with c_del:
            if st.button("🗑️ Delete Record", use_container_width=True):
                ok, msg = delete_audit_record(authed_db, picked_rec["id"])
                if ok:
                    st.rerun()
                else:
                    st.error(msg)
