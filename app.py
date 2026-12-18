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

st.set_page_config(
    page_title="RegiComp | Schedule M Intelligence",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# --- Futuristic Cyber-Pharma Command Center Theme (WebView-Safe) ---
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
    .block-container {
        padding-top: 2.2rem;
        padding-bottom: 3rem;
        max-width: 1180px;
    }
    header[data-testid="stHeader"] {
        background: transparent;
    }

    /* Top HUD Telemetry Bar */
    .rc-hud-bar {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        justify-content: space-between;
        gap: 10px;
        padding: 9px 16px;
        margin-bottom: 14px;
        border-radius: 12px;
        background: rgba(20, 12, 16, 0.88);
        border: 1px solid rgba(251, 113, 133, 0.28);
        box-shadow: 0 8px 24px rgba(0, 0, 0, 0.4);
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
    .rc-hud-tag {
        padding: 3px 10px;
        border-radius: 999px;
        background: rgba(225, 29, 72, 0.16);
        border: 1px solid rgba(251, 113, 133, 0.45);
        color: #FDA4AF;
        font-weight: 700;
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
        box-shadow: 0 20px 50px rgba(0, 0, 0, 0.6), inset 0 1px 0 rgba(255, 245, 245, 0.08);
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
        word-break: normal;
        overflow-wrap: break-word;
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

    /* Section & Panels */
    .rc-section-head {
        display: flex;
        align-items: center;
        gap: 8px;
        font-size: 12.5px;
        font-weight: 700;
        letter-spacing: 0.08em;
        text-transform: uppercase;
        color: #FDA4AF;
        margin: 12px 0 8px;
    }
    .rc-panel {
        background: linear-gradient(180deg, rgba(26, 16, 22, 0.9) 0%, rgba(18, 10, 14, 0.94) 100%);
        border: 1px solid rgba(251, 113, 133, 0.24);
        border-radius: 16px;
        padding: 16px 20px;
        margin-bottom: 14px;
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
        box-shadow: 0 0 28px rgba(225, 29, 72, 0.26), inset 0 1px 0 rgba(255, 245, 245, 0.1);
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
        letter-spacing: 0.06em;
        color: #FFF5F5;
    }
    .rc-scan-ring {
        width: 16px;
        height: 16px;
        border-radius: 999px;
        border: 2.5px solid rgba(253, 164, 175, 0.25);
        border-top-color: #FB7185;
        animation: haloSpin 0.85s linear infinite;
        flex-shrink: 0;
    }
    .rc-scan-model {
        font-size: 10.5px;
        font-weight: 700;
        letter-spacing: 0.08em;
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
        letter-spacing: 0.06em;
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
    div[data-testid="stSpinner"] {
        background: rgba(24, 13, 19, 0.9) !important;
        border: 1px solid rgba(251, 113, 133, 0.35) !important;
        border-radius: 12px !important;
        padding: 10px 14px !important;
        color: #FDA4AF !important;
    }

    /* Custom Neon Pillar Telemetry Grid */
    .rc-pillar-grid {
        display: grid;
        grid-template-columns: repeat(2, minmax(0, 1fr));
        gap: 12px;
        margin-top: 8px;
    }
    .rc-pillar-card {
        background: linear-gradient(145deg, rgba(28, 15, 22, 0.96) 0%, rgba(15, 9, 13, 0.98) 100%);
        border: 1px solid rgba(251, 113, 133, 0.25);
        border-radius: 14px;
        padding: 13px 15px;
        box-shadow: 0 8px 20px rgba(0, 0, 0, 0.32);
    }
    .rc-pillar-top {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 8px;
        margin-bottom: 8px;
    }
    .rc-pillar-name {
        font-size: 12.5px;
        font-weight: 700;
        color: #FFF5F5;
    }
    .rc-pillar-meta {
        display: flex;
        align-items: center;
        gap: 7px;
        flex-shrink: 0;
    }
    .rc-pillar-score {
        font-size: 12.5px;
        font-weight: 800;
        color: #FDA4AF;
        font-variant-numeric: tabular-nums;
    }
    .rc-tag-crit, .rc-tag-warn, .rc-tag-ok {
        font-size: 9.5px;
        font-weight: 800;
        letter-spacing: 0.07em;
        padding: 2px 7px;
        border-radius: 999px;
    }
    .rc-tag-crit {
        color: #FDA4AF;
        background: rgba(225, 29, 72, 0.24);
        border: 1px solid rgba(251, 113, 133, 0.65);
    }
    .rc-tag-warn {
        color: #FCD34D;
        background: rgba(245, 158, 11, 0.16);
        border: 1px solid rgba(245, 158, 11, 0.55);
    }
    .rc-tag-ok {
        color: #6EE7B7;
        background: rgba(16, 185, 129, 0.16);
        border: 1px solid rgba(52, 211, 153, 0.55);
    }
    .rc-track {
        position: relative;
        width: 100%;
        height: 9px;
        border-radius: 999px;
        background: rgba(255, 245, 245, 0.07);
        border: 1px solid rgba(251, 113, 133, 0.16);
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

    /* Finding Cards */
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
    .rc-badge-crit {
        background: rgba(225, 29, 72, 0.24);
        border: 1px solid #FB7185;
        color: #FDA4AF;
    }
    .rc-badge-med {
        background: rgba(245, 158, 11, 0.16);
        border: 1px solid #F59E0B;
        color: #FCD34D;
    }
    .rc-badge-low {
        background: rgba(16, 185, 129, 0.16);
        border: 1px solid #34D399;
        color: #6EE7B7;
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

    @media (max-width: 768px) {
        .hero-card {
            flex-direction: column-reverse;
            align-items: flex-start;
            padding: 18px;
            gap: 14px;
        }
        .hero-orbit-wrap {
            flex: 0 0 104px;
            width: 104px;
            height: 104px;
            align-self: center;
        }
        .hero-photo {
            width: 88px;
            height: 88px;
        }
        .rc-strip, .rc-pillar-grid {
            grid-template-columns: 1fr;
        }
    }
    @media (prefers-reduced-motion: reduce) {
        .hero-orbit-ring, .rc-status-dot, .rc-scan-ring, .rc-scan-sweep {
            animation: none !important;
        }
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


def get_api_key(override_key: str) -> str:
    if override_key and override_key.strip():
        return override_key.strip()
    try:
        secret_key = st.secrets.get("GEMINI_API_KEY", "")
        if secret_key:
            return str(secret_key).strip()
    except Exception:
        pass
    return os.environ.get("GEMINI_API_KEY", "").strip()


def extract_pdf_text(uploaded_file) -> str:
    reader = PdfReader(io.BytesIO(uploaded_file.getvalue()))
    pages = [page.extract_text() or "" for page in reader.pages]
    return "\n\n".join(p.strip() for p in pages if p.strip())


def estimate_sop_signals(text: str) -> dict:
    lowered = text.lower()
    words = len(re.findall(r"\b\w+\b", text))
    risk_hits = sum(
        kw in lowered
        for kw in [
            "rough notebook",
            "chalk mark",
            "no pest control",
            "open to all",
            "without sign-in",
            "manually",
        ]
    )
    control_hits = sum(
        kw in lowered
        for kw in [
            "alcoa+",
            "21 cfr part 11",
            "audit trail",
            "quarantine cage",
            "biometric",
            "calibrated",
            "24x7",
        ]
    )
    if risk_hits >= 2:
        signal = "HIGH RISK CUES"
    elif control_hits >= 3:
        signal = "STRONG CONTROLS"
    else:
        signal = "REVIEW REQUIRED"
    return {"words": words, "signal": signal}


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


def render_pillar_meters(pillar_map: dict) -> None:
    cards = []
    for label, raw_score in pillar_map.items():
        score = max(0, min(100, int(raw_score)))
        if score < 50:
            tag_cls, tag_txt, fill_cls = "rc-tag-crit", "CRITICAL", "rc-fill-crit"
        elif score < 80:
            tag_cls, tag_txt, fill_cls = "rc-tag-warn", "MODERATE", "rc-fill-warn"
        else:
            tag_cls, tag_txt, fill_cls = "rc-tag-ok", "READY", "rc-fill-ok"
        cards.append(
            f'<div class="rc-pillar-card">'
            f'<div class="rc-pillar-top">'
            f'<span class="rc-pillar-name">{label}</span>'
            f'<span class="rc-pillar-meta">'
            f'<span class="{tag_cls}">{tag_txt}</span>'
            f'<span class="rc-pillar-score">{score}/100</span>'
            f'</span></div>'
            f'<div class="rc-track"><div class="{fill_cls}" style="width: {score}%;"></div></div>'
            f'</div>'
        )
    st.markdown(f'<div class="rc-pillar-grid">{"".join(cards)}</div>', unsafe_allow_html=True)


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


def build_score_gauge(score: int) -> go.Figure:
    bar_color = "#34D399" if score >= 80 else ("#F59E0B" if score >= 55 else "#FB7185")
    fig = go.Figure(
        go.Indicator(
            mode="gauge+number",
            value=score,
            number={"suffix": "%", "font": {"color": "#FFF5F5", "size": 38}},
            title={"text": "GMP Readiness Index", "font": {"color": "#FDA4AF", "size": 14}},
            gauge={
                "axis": {"range": [0, 100], "tickcolor": "#CBB5B0", "tickfont": {"color": "#CBB5B0"}},
                "bar": {"color": bar_color, "thickness": 0.32},
                "bgcolor": "#191216",
                "borderwidth": 1,
                "bordercolor": "#3F1D2B",
                "steps": [
                    {"range": [0, 55], "color": "rgba(225, 29, 72, 0.22)"},
                    {"range": [55, 80], "color": "rgba(245, 158, 11, 0.18)"},
                    {"range": [80, 100], "color": "rgba(16, 185, 129, 0.18)"},
                ],
            },
        )
    )
    fig.update_layout(
        paper_bgcolor="#140C10",
        font={"color": "#FFF5F5"},
        margin=dict(l=24, r=24, t=42, b=18),
        height=310,
    )
    return fig


def build_radar_chart(scores: PillarScores) -> go.Figure:
    categories = [
        "QMS & ICH Q9",
        "Premises",
        "Warehouse",
        "Equipment",
        "ALCOA+",
        "Personnel & IPM",
    ]
    values = [
        scores.quality_management_qrm,
        scores.premises_contamination_control,
        scores.storage_warehouse_controls,
        scores.equipment_calibration,
        scores.documentation_data_integrity,
        scores.personnel_hygiene_pest_control,
    ]
    fig = go.Figure()
    fig.add_trace(
        go.Scatterpolar(
            r=values + [values[0]],
            theta=categories + [categories[0]],
            fill="toself",
            fillcolor="rgba(251, 113, 133, 0.28)",
            line=dict(color="#FB7185", width=2.8),
            marker=dict(size=6, color="#FDA4AF"),
            name="Audit Score",
        )
    )
    fig.update_layout(
        polar=dict(
            bgcolor="#191216",
            radialaxis=dict(visible=True, range=[0, 100], gridcolor="#3F1D2B", tickfont=dict(color="#CBB5B0")),
            angularaxis=dict(gridcolor="#3F1D2B", tickfont=dict(color="#FFF5F5", size=11)),
        ),
        paper_bgcolor="#140C10",
        font=dict(color="#FFF5F5"),
        showlegend=False,
        margin=dict(l=42, r=42, t=30, b=30),
        height=310,
    )
    return fig


def _pdf_safe_text(text: str) -> str:
    replacements = {
        "—": "-",
        "–": "-",
        "•": "*",
        "≥": ">=",
        "≤": "<=",
        "“": '"',
        "”": '"',
        "’": "'",
        "‘": "'",
    }
    cleaned = text or ""
    for src, dst in replacements.items():
        cleaned = cleaned.replace(src, dst)
    return cleaned.encode("latin-1", errors="replace").decode("latin-1")


def build_pdf_report(
    report: ComplianceReport,
    facility_name: str,
    sop_no: str,
    scope: str,
) -> bytes:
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
        line_h=7,
        bold=True,
        size=12,
    )
    write_block(report.executive_summary, line_h=6, size=10)
    pdf.ln(3)

    write_block("GMP Gap Findings & ICH Q9 RPN Assessment", line_h=7, bold=True, size=12)
    for idx, gap in enumerate(report.findings, start=1):
        rpn = gap.severity * gap.occurrence * gap.detection
        write_block(
            f"{idx}. [{gap.clause_ref}] RPN={rpn} (S:{gap.severity} x O:{gap.occurrence} x D:{gap.detection})",
            line_h=6,
            bold=True,
            size=10,
        )
        write_block(f"Gap: {gap.observation}", line_h=5.5, size=10)
        write_block(f"CAPA: {gap.capa_recommendation}", line_h=5.5, size=10)
        pdf.ln(2)

    return bytes(pdf.output())


# --- Session State Initialization ---
if "sop_text" not in st.session_state:
    st.session_state.sop_text = FAULTY_SOP
if "last_report" not in st.session_state:
    st.session_state.last_report = None

# --- Sidebar: Advanced Audit Configuration ---
with st.sidebar:
    st.subheader("⚙️ Audit Control Panel")
    api_key_override = st.text_input(
        "🔑 Gemini API Key (Optional override)",
        type="password",
        placeholder="Paste Gemini API key if not in secrets",
    )
    selected_model = st.selectbox("🤖 Gemini Model", MODEL_OPTIONS, index=0)
    facility_name = st.text_input(
        "🏭 Facility Name",
        value="Apex Pharma Formulations (Unit-II)",
    )
    sop_no = st.text_input(
        "📄 Document / SOP No.",
        value="SOP-WH-01 (Warehouse Storage)",
    )
    scope = st.selectbox("📋 Schedule M Scope", SCOPE_OPTIONS, index=0)

# --- Top Futuristic HUD Bar ---
st.markdown(
    f'<div class="rc-hud-bar">'
    f'<div><span class="rc-status-dot"></span><strong>REGICOMP // COMMAND CENTER</strong> • CDSCO REVISED SCHEDULE M (2023)</div>'
    f'<div class="rc-hud-tag">ENGINE: {selected_model.upper()}</div>'
    f'</div>',
    unsafe_allow_html=True,
)

# --- Main Hero Card with Orbital Badge ---
hero_img_uri = load_hero_image_data_uri("images_1.jpg")
hero_photo_html = (
    f'<div class="hero-orbit-wrap">'
    f'<div class="hero-orbit-ring"></div>'
    f'<div class="hero-photo"><img src="{hero_img_uri}" alt="RegiComp Audit Emblem" /></div>'
    f'</div>'
    if hero_img_uri
    else ""
)

st.markdown(
    f'<div class="hero-card">'
    f'<div class="hero-corner-tl"></div>'
    f'<div class="hero-corner-br"></div>'
    f'<div class="hero-copy">'
    f'<div class="hero-pill">AUTONOMOUS GMP INTELLIGENCE • ICH Q9 &amp; ALCOA+</div>'
    f'<h1 class="hero-title">RegiComp — Pharmaceutical Compliance Suite</h1>'
    f'<p class="hero-sub">AI-driven Schedule M gap detection, RPN risk telemetry, 6-pillar radar analytics &amp; boardroom-ready PDF/CSV audit exports.</p>'
    f'</div>'
    f'{hero_photo_html}'
    f'</div>',
    unsafe_allow_html=True,
)

# --- Live Telemetry Strip ---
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

# --- Inline 1-Click Demo Switcher ---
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

# --- Input Console ---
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

sop_text_input = st.text_area(
    "Active SOP / Document Payload",
    key="sop_text",
    height=175,
)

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
            st.session_state.last_report = run_compliance_scan(
                api_key=resolved_key,
                model_name=selected_model,
                facility_name=facility_name,
                sop_no=sop_no,
                scope=scope,
                document_text=sop_text_input,
            )
        except Exception as exc:
            st.error(f"Error aaya: {exc}")
        finally:
            status_slot.empty()

# --- Audit Results Console ---
report: ComplianceReport | None = st.session_state.last_report
if report is not None:
    rpn_rows = []
    for f in report.findings:
        rpn = f.severity * f.occurrence * f.detection
        tier = "Critical" if rpn >= 200 else ("Moderate" if rpn >= 80 else "Low")
        rpn_rows.append(
            {
                "Tier": tier,
                "Clause": f.clause_ref,
                "Gap Observation": f.observation,
                "S": f.severity,
                "O": f.occurrence,
                "D": f.detection,
                "RPN": rpn,
                "CAPA Recommendation": f.capa_recommendation,
            }
        )

    df_gaps = pd.DataFrame(rpn_rows) if rpn_rows else pd.DataFrame()
    max_rpn = max((row["RPN"] for row in rpn_rows), default=0)

    st.markdown('<div class="rc-section-head">🛡️ Live Audit Telemetry</div>', unsafe_allow_html=True)
    m1, m2, m3, m4 = st.columns(4)
    with m1:
        st.metric("Compliance Score", f"{report.overall_compliance_score}%")
    with m2:
        st.metric("Risk Classification", report.risk_classification)
    with m3:
        st.metric("Peak ICH Q9 RPN", str(max_rpn))
    with m4:
        st.metric("Open GMP Gaps", str(len(report.findings)))

    tab_overview, tab_matrix, tab_cards = st.tabs(
        ["📊 Command Overview", "📋 CAPA Matrix", "🔎 Clause Cards"]
    )

    with tab_overview:
        st.markdown('<div class="rc-panel">', unsafe_allow_html=True)
        st.subheader("Executive Audit Summary")
        st.write(report.executive_summary)
        st.markdown("</div>", unsafe_allow_html=True)

        g_col, r_col = st.columns(2)
        with g_col:
            st.plotly_chart(build_score_gauge(report.overall_compliance_score), use_container_width=True)
        with r_col:
            st.plotly_chart(build_radar_chart(report.pillar_scores), use_container_width=True)

        st.markdown('<div class="rc-section-head">🧬 6-Pillar Telemetry Bars</div>', unsafe_allow_html=True)
        pillar_map = {
            "QMS & ICH Q9": report.pillar_scores.quality_management_qrm,
            "Premises & Contamination": report.pillar_scores.premises_contamination_control,
            "Storage & Warehouse": report.pillar_scores.storage_warehouse_controls,
            "Equipment & Calibration": report.pillar_scores.equipment_calibration,
            "Documentation (ALCOA+)": report.pillar_scores.documentation_data_integrity,
            "Personnel & IPM": report.pillar_scores.personnel_hygiene_pest_control,
        }
        render_pillar_meters(pillar_map)

    with tab_matrix:
        if not df_gaps.empty:
            tier_filter = st.multiselect(
                "Filter by RPN Tier",
                options=["Critical", "Moderate", "Low"],
                default=["Critical", "Moderate", "Low"],
            )
            filtered_df = df_gaps[df_gaps["Tier"].isin(tier_filter)] if tier_filter else df_gaps
            st.dataframe(filtered_df, use_container_width=True, hide_index=True)
            st.download_button(
                label="📊 Export CAPA Register (CSV)",
                data=filtered_df.to_csv(index=False).encode("utf-8"),
                file_name="RegiComp_CAPA_Register.csv",
                mime="text/csv",
                use_container_width=True,
            )
        else:
            st.success("No GMP gaps identified.")

    with tab_cards:
        if report.findings:
            for idx, gap in enumerate(report.findings, start=1):
                rpn = gap.severity * gap.occurrence * gap.detection
                if rpn >= 200:
                    badge_cls, tier_txt = "rc-badge-crit", "CRITICAL RPN"
                elif rpn >= 80:
                    badge_cls, tier_txt = "rc-badge-med", "MODERATE RPN"
                else:
                    badge_cls, tier_txt = "rc-badge-low", "LOW RPN"
                st.markdown(
                    f'<div class="rc-finding-card">'
                    f'<div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;">'
                    f'<strong>#{idx} • {gap.clause_ref}</strong>'
                    f'<span class="{badge_cls}">{tier_txt}: {rpn}</span>'
                    f'</div>'
                    f'<div style="font-size:12px;color:#CBB5B0;margin-top:4px;">S: {gap.severity} × O: {gap.occurrence} × D: {gap.detection}</div>'
                    f'<p style="margin:8px 0 6px;color:#FFF5F5;"><strong>Gap:</strong> {gap.observation}</p>'
                    f'<p style="margin:0;color:#FDA4AF;"><strong>CAPA:</strong> {gap.capa_recommendation}</p>'
                    f'</div>',
                    unsafe_allow_html=True,
                )
        else:
            st.success("No GMP gaps identified.")

    pdf_bytes = build_pdf_report(report, facility_name, sop_no, scope)
    st.download_button(
        label="📄 Download Boardroom Audit Report (PDF)",
        data=pdf_bytes,
        file_name="RegiComp_Audit_Report.pdf",
        mime="application/pdf",
        use_container_width=True,
    )
