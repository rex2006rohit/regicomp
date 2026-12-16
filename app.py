import datetime
import json
import math
import os
import random
import textwrap
import time
from fpdf import FPDF
from google import genai
from pypdf import PdfReader
import streamlit as st

st.set_page_config(page_title="RegiComp | Schedule M Intelligence", page_icon="💊", layout="wide")

for key, default in [
    ("entered_app", False),
    ("sop_text", ""),
    ("audit_data", None),
    ("audited_doc", ""),
    ("inspector_chat", []),
    ("report_id", "")
]:
    if key not in st.session_state:
        st.session_state[key] = default


def resolve_gemini_api_key(manual_key: str = "") -> str:
    if manual_key and manual_key.strip():
        return manual_key.strip()
    try:
        secret_key = (
            st.secrets.get("GEMINI_API_KEY")
            or st.secrets.get("GOOGLE_API_KEY")
            or ""
        )
        if isinstance(secret_key, str) and secret_key.strip():
            return secret_key.strip()
    except Exception:
        pass
    return (os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY") or "").strip()


# Verified models only (avoids 404 on deprecated/unavailable models)
MODEL_CANDIDATES = [
    "gemini-3.5-flash-lite",
    "gemini-2.5-flash-lite",
]


def is_transient_error(exc: Exception) -> bool:
    msg = str(exc).upper()
    return any(
        code in msg
        for code in (
            "503",
            "UNAVAILABLE",
            "429",
            "RESOURCE_EXHAUSTED",
            "DEADLINE_EXCEEDED",
            "INTERNAL",
            "500",
            "502",
            "504",
        )
    )


def generate_content_resilient(client: genai.Client, contents: str, status_callback=None) -> str:
    last_exc = None
    for model_name in MODEL_CANDIDATES:
        for attempt in range(1, 4):
            try:
                if status_callback:
                    status_callback(model_name, attempt)
                resp = client.models.generate_content(model=model_name, contents=contents)
                text = (resp.text or "").strip()
                if text:
                    return text
                raise RuntimeError("Empty response received from model.")
            except Exception as exc:
                last_exc = exc
                if not is_transient_error(exc):
                    raise
                time.sleep(min(5.0, 1.2 * attempt))
    raise last_exc if last_exc else RuntimeError("Gemini models temporarily unavailable.")


def parse_and_normalize_audit(raw_text: str) -> dict:
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        parts = cleaned.split("```")
        cleaned = parts[1] if len(parts) > 1 else cleaned
        if cleaned.startswith("json"):
            cleaned = cleaned[4:]
    data = json.loads(cleaned.strip())

    score = max(0, min(100, int(data.get("compliance_score", 0))))
    data["compliance_score"] = score

    pillars = data.get("pillar_scores", {})
    if isinstance(pillars, dict):
        data["pillar_scores"] = {k: max(0, min(100, int(v))) for k, v in pillars.items()}
    else:
        data["pillar_scores"] = {}

    normalized_gaps = []
    for g in data.get("gaps", []) if isinstance(data.get("gaps"), list) else []:
        risk = str(g.get("risk", "Medium")).capitalize()
        if risk not in ("High", "Medium", "Low"):
            risk = "Medium"
        rpn = max(1, min(125, int(g.get("rpn", 45))))
        normalized_gaps.append({
            "clause": str(g.get("clause", "Revised Schedule M")),
            "gap": str(g.get("gap", "")),
            "risk": risk,
            "rpn": rpn,
            "owner": str(g.get("owner", "QA")),
            "timeline": str(g.get("timeline", "Short-Term (30 Days)")),
            "capa": str(g.get("capa", "")),
        })
    data["gaps"] = normalized_gaps
    return data


SOP_AUDIT_LENS_SVG = """<svg class="shield-svg" width="90" height="90" viewBox="0 0 48 48" fill="none"><path d="M10 6H25L32 13V37C32 38.6569 30.6569 40 29 40H10C8.34315 40 7 38.6569 7 37V9C7 7.34315 8.34315 6 10 6Z" fill="rgba(251, 113, 133, 0.16)" stroke="#fb7185" stroke-width="2.4" stroke-linejoin="round"/><path d="M25 6V13H32" stroke="#fb7185" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/><line x1="12" y1="16" x2="21" y2="16" stroke="#fde2dc" stroke-width="2" stroke-linecap="round"/><line x1="12" y1="21.5" x2="20" y2="21.5" stroke="#fde2dc" stroke-width="2" stroke-linecap="round"/><line x1="12" y1="27" x2="18" y2="27" stroke="#fde2dc" stroke-width="2" stroke-linecap="round"/><circle cx="30" cy="29" r="8.5" fill="#191115" stroke="#fda4af" stroke-width="2.4"/><circle cx="30" cy="29" r="8.5" fill="rgba(244, 63, 94, 0.22)"/><path d="M26.5 29.2L29 31.7L34 26.5" stroke="#fde2dc" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/><line x1="36.2" y1="35.2" x2="42" y2="41" stroke="#fda4af" stroke-width="2.8" stroke-linecap="round"/></svg>"""

st.markdown(textwrap.dedent("""
<style>
[data-testid="stAppViewContainer"] {
    background: radial-gradient(circle at top right, #241119 0%, #0D0A0C 58%, #080607 100%);
    color: #fff5f5;
}
[data-testid="stAppViewContainer"] .main .block-container {
    padding-top: 2.6rem !important;
}
[data-testid="collapsedControl"],
button[kind="headerNoPadding"],
[data-testid="stSidebarCollapseButton"] {
    top: 28px !important;
    margin-top: 8px !important;
    z-index: 99999 !important;
}
header[data-testid="stHeader"] {
    top: 8px !important;
    background: transparent !important;
}
[data-testid="stSidebar"] {
    background: #140C10 !important;
    border-right: 1px solid #3B232E !important;
}
[data-testid="stAlert"] {
    background: rgba(25, 17, 21, 0.94) !important;
    border: 1px solid rgba(251, 113, 133, 0.45) !important;
    border-left: 4px solid #fb7185 !important;
    color: #fff5f5 !important;
    border-radius: 12px !important;
}
[data-testid="stTextInput"] input,
[data-testid="stTextArea"] textarea,
[data-testid="stSelectbox"] > div > div,
[data-testid="stFileUploader"] section {
    background-color: #191115 !important;
    color: #fff5f5 !important;
    border-color: rgba(251, 113, 133, 0.28) !important;
    border-radius: 10px !important;
}
[data-testid="stTextInput"] input:focus,
[data-testid="stTextArea"] textarea:focus {
    border-color: #fb7185 !important;
    box-shadow: 0 0 0 1px rgba(251, 113, 133, 0.35) !important;
}
[data-testid="stTabs"] [data-baseweb="tab-list"] {
    gap: 8px;
    border-bottom: 1px solid rgba(251, 113, 133, 0.22);
}
[data-testid="stTabs"] [data-baseweb="tab"] {
    background-color: #191115 !important;
    color: #cbb5b0 !important;
    border-radius: 10px 10px 0 0 !important;
    border: 1px solid transparent !important;
    padding: 8px 16px !important;
    font-weight: 600 !important;
}
[data-testid="stTabs"] [aria-selected="true"] {
    background-color: #241119 !important;
    color: #fda4af !important;
    border-color: rgba(251, 113, 133, 0.45) !important;
    border-bottom-color: #241119 !important;
}
[data-testid="stTabs"] [data-baseweb="tab-highlight"] {
    background-color: #fb7185 !important;
}
button[kind="primary"] {
    background: linear-gradient(90deg, #e11d48, #fb7185) !important;
    border: none !important;
    color: #ffffff !important;
    font-weight: 700 !important;
    border-radius: 10px !important;
    transition: box-shadow 0.25s ease !important;
}
button[kind="primary"]:hover {
    box-shadow: 0 6px 20px rgba(251, 113, 133, 0.32) !important;
}
button[kind="secondary"] {
    background-color: #191115 !important;
    color: #fff5f5 !important;
    border: 1px solid rgba(251, 113, 133, 0.3) !important;
    border-radius: 10px !important;
}
button[kind="secondary"]:hover {
    border-color: #fb7185 !important;
    color: #fda4af !important;
}
::-webkit-scrollbar {
    width: 6px;
    height: 6px;
}
::-webkit-scrollbar-track {
    background: #0D0A0C;
}
::-webkit-scrollbar-thumb {
    background: #3B232E;
    border-radius: 999px;
}
::-webkit-scrollbar-thumb:hover {
    background: #fb7185;
}
@keyframes gradientMove {
    0% { background-position: 0% 50%; }
    50% { background-position: 100% 50%; }
    100% { background-position: 0% 50%; }
}
@keyframes pulseDot {
    0% { transform: scale(0.92); box-shadow: 0 0 0 0 rgba(251, 113, 133, 0.7); }
    70% { transform: scale(1.08); box-shadow: 0 0 0 8px rgba(251, 113, 133, 0); }
    100% { transform: scale(0.92); box-shadow: 0 0 0 0 rgba(251, 113, 133, 0); }
}
@keyframes scanLine {
    0% { transform: translateX(-100%); }
    100% { transform: translateX(300%); }
}
@keyframes floatUp {
    0%, 100% { transform: translateY(0px); }
    50% { transform: translateY(-5px); }
}
@keyframes qaSlideIn {
    0% { opacity: 0; }
    100% { opacity: 1; }
}
@keyframes qaDrawCheck {
    0% { stroke-dashoffset: 60; }
    100% { stroke-dashoffset: 0; }
}
@keyframes qaRingSpin {
    0% { transform: rotate(0deg); }
    100% { transform: rotate(360deg); }
}
@keyframes pureSmoothFade {
    0% { opacity: 0; }
    100% { opacity: 1; }
}
.smooth-fade-in,
.smooth-fade-delay-1,
.smooth-fade-delay-2,
.smooth-fade-delay-3 {
    animation: pureSmoothFade 0.65s ease-out both;
}
.intro-container {
    background: linear-gradient(-45deg, #0D0A0C, #241119, #361623, #171014);
    background-size: 300% 300%;
    animation: gradientMove 12s ease infinite, pureSmoothFade 0.8s ease-out both;
    padding: 40px 36px;
    border-radius: 22px;
    border: 1px solid rgba(251, 113, 133, 0.35);
    box-shadow: 0 20px 50px rgba(0, 0, 0, 0.52);
    text-align: center;
    margin-top: 10px;
    margin-bottom: 24px;
    transition: opacity 0.25s ease, transform 0.25s ease;
}
.intro-badge-wrap {
    width: 112px;
    height: 112px;
    margin: 14px auto 12px auto;
    border-radius: 50%;
    background: #241119;
    border: 2px solid #fb7185;
    display: flex;
    align-items: center;
    justify-content: center;
    box-shadow: 0 0 26px rgba(251, 113, 133, 0.22);
}
.intro-title {
    font-size: 44px;
    font-weight: 900;
    margin: 10px 0 6px 0;
    letter-spacing: -1px;
    background: linear-gradient(90deg, #ffffff, #fb7185, #fde2dc);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
}
.intro-sub {
    font-size: 16px;
    color: #e7d8d5;
    max-width: 720px;
    margin: 0 auto 22px auto;
}
.intro-grid {
    display: flex;
    justify-content: center;
    gap: 16px;
    flex-wrap: wrap;
    margin-top: 20px;
}
.intro-pill {
    background: rgba(25, 17, 21, 0.9);
    border: 1px solid rgba(251, 113, 133, 0.32);
    border-radius: 12px;
    padding: 12px 18px;
    color: #fff5f5;
    font-size: 13px;
    font-weight: 600;
    min-width: 200px;
}
.hero-wrap {
    background: linear-gradient(-45deg, #0D0A0C, #241119, #361623, #171014);
    background-size: 300% 300%;
    animation: gradientMove 12s ease infinite;
    padding: 24px 30px;
    border-radius: 18px;
    color: white;
    margin-bottom: 20px;
    border: 1px solid rgba(251, 113, 133, 0.32);
    box-shadow: 0 10px 30px rgba(0, 0, 0, 0.42);
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 20px;
}
.live-pill {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    background: rgba(251, 113, 133, 0.16);
    border: 1px solid #fb7185;
    color: #fda4af;
    padding: 4px 12px;
    border-radius: 999px;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.8px;
    margin-bottom: 10px;
}
.live-dot {
    width: 8px;
    height: 8px;
    background: #fb7185;
    border-radius: 50%;
    animation: pulseDot 2s infinite;
}
.hero-title {
    font-size: 30px;
    font-weight: 900;
    margin: 0;
    letter-spacing: -0.6px;
    background: linear-gradient(90deg, #ffffff, #fb7185);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
}
.hero-sub { font-size: 14px; color: #e2ceca; margin-top: 6px; }
.shield-svg { animation: floatUp 4s ease-in-out infinite; flex-shrink: 0; }
.kpi-card {
    background: rgba(25, 17, 21, 0.9);
    backdrop-filter: blur(10px);
    border: 1px solid rgba(251, 113, 133, 0.24);
    border-radius: 14px;
    padding: 18px;
    text-align: center;
    color: white;
    height: 180px;
    display: flex;
    flex-direction: column;
    justify-content: center;
    transition: border-color 0.25s ease, box-shadow 0.25s ease;
    box-shadow: 0 4px 15px rgba(0,0,0,0.32);
}
.kpi-card:hover { border-color: #fb7185; box-shadow: 0 8px 25px rgba(251, 113, 133, 0.25); }
.kpi-label { font-size: 12px; color: #fda4af; text-transform: uppercase; letter-spacing: 0.8px; font-weight: 700; }
.kpi-value { font-size: 26px; font-weight: 900; margin-top: 6px; }
.kpi-sub { font-size: 11px; color: #cbb5b0; margin-top: 5px; }
.gap-card {
    background: linear-gradient(145deg, #191115, #241119);
    border: 1px solid #3B232E;
    border-left: 5px solid #fb7185;
    border-radius: 12px;
    padding: 16px 18px;
    margin-bottom: 12px;
    color: #fff5f5;
}
.gap-header {
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    gap: 10px;
    flex-wrap: wrap;
    margin-bottom: 8px;
}
.gap-badges {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    flex-wrap: wrap;
}
.badge-high { background:#e11d48; color:white; padding:3px 10px; border-radius:12px; font-size:11px; font-weight:700; white-space:nowrap; }
.badge-medium { background:#fb7185; color:#140c10; padding:3px 10px; border-radius:12px; font-size:11px; font-weight:700; white-space:nowrap; }
.badge-low { background:#f59e0b; color:#140c10; padding:3px 10px; border-radius:12px; font-size:11px; font-weight:700; white-space:nowrap; }
.badge-rpn { background:#140c10; border:1px solid #fb7185; color:#fda4af; padding:3px 10px; border-radius:12px; font-size:11px; font-weight:700; white-space:nowrap; }
.scanner-bar { width: 100%; height: 6px; background: #241119; border-radius: 10px; overflow: hidden; margin: 10px 0; }
.scanner-glow { width: 35%; height: 100%; background: linear-gradient(90deg, transparent, #fb7185, #fde2dc, transparent); animation: scanLine 1.3s linear infinite; }
.qa-verified-banner {
    display: flex; align-items: center; gap: 16px;
    background: linear-gradient(90deg, rgba(25,17,21,0.96), rgba(251,113,133,0.18));
    border: 1px solid #fb7185; border-left: 6px solid #fde2dc;
    border-radius: 12px; padding: 14px 20px; margin: 12px 0;
    animation: qaSlideIn 0.6s ease-out both;
    box-shadow: 0 0 20px rgba(251, 113, 133, 0.24);
}
.qa-ring { transform-origin: 24px 24px; animation: qaRingSpin 8s linear infinite; }
.qa-check { stroke-dasharray: 60; stroke-dashoffset: 60; animation: qaDrawCheck 0.7s ease-out 0.15s forwards; }
</style>
"""), unsafe_allow_html=True)

if not st.session_state.entered_app:
    st.markdown("<style>[data-testid='stSidebar'] {display: none;}</style>", unsafe_allow_html=True)

    intro_html = (
        '<div class="intro-container">'
        '<div class="live-pill"><span class="live-dot"></span> NATIONAL PHARMA INNOVATION SUITE • CDSCO REVISED SCHEDULE M (2023)</div>'
        f'<div class="intro-badge-wrap">{SOP_AUDIT_LENS_SVG}</div>'
        '<div class="intro-title">RegiComp</div>'
        '<div class="intro-sub">'
        'Next-Generation Autonomous Pharmaceutical Regulatory Compliance Engine.<br>'
        'Audit SOPs &amp; BMRs against <b>Revised Schedule M (2023)</b>, calculate <b>ICH Q9 RPN Risk Scores</b>, and generate <b>Boardroom QA Reports</b> in seconds.'
        '</div>'
        '<div class="intro-grid">'
        '<div class="intro-pill">📄 SOP &amp; BMR Clause Audit</div>'
        '<div class="intro-pill">🕸️ 6-Pillar Radar Analytics</div>'
        '<div class="intro-pill">🕵️ Live CDSCO Inspector AI</div>'
        '<div class="intro-pill">📥 Boardroom QA PDF Export</div>'
        '</div>'
        '</div>'
    )
    st.markdown(intro_html, unsafe_allow_html=True)

    if os.path.exists("promo.mp4"):
        _, v_col, _ = st.columns([1, 2.2, 1])
        with v_col:
            try:
                with open("promo.mp4", "rb") as f:
                    st.video(f.read(), autoplay=True, muted=True, loop=True)
            except TypeError:
                with open("promo.mp4", "rb") as f:
                    st.video(f.read())

    _, b_col, _ = st.columns([1.2, 1.6, 1.2])
    with b_col:
        if st.button("🚀 Enter RegiComp Workspace", type="primary", use_container_width=True):
            st.markdown(
                '<script>const intro = window.parent.document.querySelector(".intro-container");'
                'if (intro) { intro.style.opacity = "0"; intro.style.transform = "translateY(-6px)"; }</script>',
                unsafe_allow_html=True,
            )
            st.session_state.entered_app = True
            st.rerun()

    st.stop()

st.markdown('<div class="smooth-fade-in">', unsafe_allow_html=True)

hero_html = (
    '<div class="hero-wrap smooth-fade-delay-1">'
    '<div>'
    '<div class="live-pill"><span class="live-dot"></span> LIVE REGULATORY ENGINE • REVISED SCHEDULE M (2023) &amp; ICH Q9</div>'
    '<div class="hero-title">RegiComp — Pharmaceutical Compliance Suite</div>'
    '<div class="hero-sub">Autonomous GMP Gap Detection, ICH Q9 RPN Risk Engine, 6-Pillar Radar Analytics &amp; Boardroom Audit Reporting</div>'
    '</div>'
    f'{SOP_AUDIT_LENS_SVG}'
    '</div>'
)
st.markdown(hero_html, unsafe_allow_html=True)

DEMO_SOPS = {
    "faulty": """SOP: Raw Material Warehouse Storage (SOP-WH-01)
1. All raw materials shall be stored in the warehouse area.
2. Temperature will be checked once a week manually by the storekeeper and noted in a rough notebook.
3. If any material is rejected, it can be kept in the corner of the same rack with a handwritten chalk mark.
4. Access to the warehouse is open to all factory staff for easy material movement.
5. No pest control log is maintained as the building is new.""",

    "partial": """SOP: Equipment Cleaning & Logbook Maintenance (SOP-PR-04)
1. All manufacturing equipment shall be cleaned after every batch using purified water and approved detergent.
2. Cleaning status labels (Cleaned / To Be Cleaned) are affixed on the equipment with date and operator signature.
3. Equipment cleaning records are maintained in a bound logbook, but if an operator forgets to sign, the supervisor can sign on their behalf at the end of the week.
4. No formal cleaning validation study has been conducted for new products introduced this year.
5. Deviations during cleaning are verbally informed to the Production Manager without a written CAPA record.""",

    "compliant": """SOP: Electronic Data Integrity & Audit Trail Review (SOP-QA-12)
1. All computerized systems (HPLC, SCADA, eBMR) shall be validated as per Revised Schedule M (Part I) and GAMP 5 guidelines prior to routine use.
2. Every user shall have a unique, role-based login ID and password; shared logins are strictly prohibited.
3. All data entries must comply with ALCOA+ principles (Attributable, Legible, Contemporaneous, Original, Accurate, Complete, Consistent, Enduring, Available).
4. Audit trails shall remain enabled at all times and be reviewed by Quality Assurance before batch release, with documented QA sign-off.
5. Automated daily encrypted data backups shall be performed and stored off-site, with periodic restoration testing.
6. Any data integrity deviation or unauthorized access attempt shall be logged immediately in the QMS for root cause investigation and CAPA implementation."""
}


def clean_pdf_text(text):
    rep = {"\u2013": "-", "\u2014": "-", "\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"', "\u2022": "*"}
    s = str(text)
    for k, v in rep.items():
        s = s.replace(k, v)
    return s.encode("latin-1", "replace").decode("latin-1")


def render_gauge(score):
    score = max(0, min(100, int(score)))
    color = "#fb7185" if score >= 80 else ("#f59e0b" if score >= 50 else "#e11d48")
    circ = 2 * 3.14159 * 54
    offset = circ * (1 - score / 100)
    return (
        f'<div class="kpi-card">'
        f'<svg width="122" height="122" viewBox="0 0 140 140" style="margin:auto;">'
        f'<circle cx="70" cy="70" r="54" stroke="#3b232e" stroke-width="12" fill="none"/>'
        f'<circle cx="70" cy="70" r="54" stroke="{color}" stroke-width="12" fill="none"'
        f' stroke-dasharray="{circ}" stroke-dashoffset="{offset}"'
        f' stroke-linecap="round" transform="rotate(-90 70 70)"/>'
        f'<text x="70" y="76" text-anchor="middle" fill="white" font-size="26" font-weight="900">{score}%</text>'
        f'</svg>'
        f'<div class="kpi-label" style="margin-top:4px;">COMPLIANCE INDEX</div>'
        f'</div>'
    )


def render_radar_svg(pillars):
    labels = ["PQS", "QRM", "ALCOA+", "HVAC/Premises", "Comp. Sys", "Docs"]
    vals = list(pillars.values())[:6]
    while len(vals) < 6:
        vals.append(50)
    cx, cy, r_max = 150, 145, 95
    grid_svg = ""
    for ring in [0.25, 0.5, 0.75, 1.0]:
        pts = []
        for i in range(6):
            ang = math.radians(i * 60 - 90)
            pts.append(f"{cx + r_max * ring * math.cos(ang):.1f},{cy + r_max * ring * math.sin(ang):.1f}")
        grid_svg += f'<polygon points="{" ".join(pts)}" fill="none" stroke="#3b232e" stroke-width="1"/>'

    axes_svg, data_pts, dots_svg = "", [], ""
    for i, val in enumerate(vals):
        v = max(5, min(100, int(val))) / 100.0
        ang = math.radians(i * 60 - 90)
        x_end, y_end = cx + r_max * math.cos(ang), cy + r_max * math.sin(ang)
        axes_svg += f'<line x1="{cx}" y1="{cy}" x2="{x_end:.1f}" y2="{y_end:.1f}" stroke="#3b232e" stroke-width="1"/>'
        lx, ly = cx + (r_max + 22) * math.cos(ang), cy + (r_max + 18) * math.sin(ang)
        axes_svg += f'<text x="{lx:.1f}" y="{ly:.1f}" fill="#f3e5e2" font-size="11" font-weight="700" text-anchor="middle">{labels[i]} ({int(val)}%)</text>'
        px, py = cx + r_max * v * math.cos(ang), cy + r_max * v * math.sin(ang)
        data_pts.append(f"{px:.1f},{py:.1f}")
        dots_svg += f'<circle cx="{px:.1f}" cy="{py:.1f}" r="4.5" fill="#fb7185" stroke="#fff5f5" stroke-width="1.5"/>'

    return (
        f'<div style="background:#191115; border:1px solid #3b232e; border-radius:14px; padding:12px; text-align:center;">'
        f'<svg width="300" height="290" viewBox="0 0 300 290">'
        f'{grid_svg}'
        f'{axes_svg}'
        f'<polygon points="{" ".join(data_pts)}" fill="rgba(251, 113, 133, 0.28)" stroke="#fb7185" stroke-width="2.5"/>'
        f'{dots_svg}'
        f'</svg>'
        f'</div>'
    )


class AuditReportPDF(FPDF):
    def __init__(self, report_id, facility_name):
        super().__init__()
        self.report_id = report_id
        self.facility_name = facility_name

    def header(self):
        if self.page_no() > 1:
            self.set_font("Arial", "I", 8)
            self.set_text_color(120, 90, 95)
            self.cell(0, 6, clean_pdf_text(f"RegiComp | Audit Report ({self.report_id}) - {self.facility_name}"), ln=True, align="R")
            self.set_draw_color(225, 205, 205)
            self.line(10, 16, 200, 16)
            self.ln(4)

    def footer(self):
        self.set_y(-14)
        self.set_draw_color(225, 205, 205)
        self.line(10, self.get_y(), 200, self.get_y())
        self.set_font("Arial", "I", 8)
        self.set_text_color(120, 90, 95)
        self.cell(120, 8, "CONFIDENTIAL - PHARMACEUTICAL QUALITY ASSURANCE RECORD", ln=False)
        self.cell(0, 8, f"Page {self.page_no()} of {{nb}}", ln=False, align="R")


def create_boardroom_pdf(data, module_name, facility_name, doc_title, report_id):
    pdf = AuditReportPDF(report_id, facility_name)
    pdf.alias_nb_pages()
    pdf.add_page()
    pdf.set_auto_page_break(auto=True, margin=18)

    score = int(data.get("compliance_score", 0))
    status = data.get("compliance_status", "N/A")
    readiness = data.get("inspection_readiness", "Regulatory Review Required")

    pdf.set_fill_color(20, 12, 16)
    pdf.rect(0, 0, 210, 42, "F")
    pdf.set_fill_color(251, 113, 133)
    pdf.rect(0, 42, 210, 3, "F")

    pdf.set_y(10)
    pdf.set_text_color(253, 164, 175)
    pdf.set_font("Arial", "B", 9)
    pdf.cell(0, 5, "REGICOMP  |  CDSCO REVISED SCHEDULE M (2023) & ICH Q9 COMPLIANCE ENGINE", ln=True)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Arial", "B", 18)
    pdf.cell(0, 10, "PHARMACEUTICAL REGULATORY AUDIT REPORT", ln=True)
    pdf.set_font("Arial", "", 9)
    pdf.set_text_color(235, 215, 215)
    pdf.cell(0, 5, clean_pdf_text(f"Report ID: {report_id}   |   Date: {datetime.datetime.now().strftime('%d %b %Y, %H:%M IST')}"), ln=True)
    pdf.ln(10)

    pdf.set_text_color(20, 12, 16)
    pdf.set_fill_color(253, 244, 245)
    pdf.set_draw_color(225, 205, 205)
    pdf.set_font("Arial", "B", 9)
    pdf.cell(95, 7, clean_pdf_text(f"Facility: {facility_name}"), border=1, fill=True)
    pdf.cell(95, 7, clean_pdf_text(f"Document: {doc_title}"), border=1, fill=True, ln=True)
    pdf.set_font("Arial", "", 9)
    pdf.cell(95, 7, clean_pdf_text(f"Scope: {module_name}"), border=1)
    pdf.cell(95, 7, clean_pdf_text(f"Readiness: {readiness}"), border=1, ln=True)
    pdf.ln(6)

    r, g, b = (251, 113, 133) if score >= 80 else ((245, 158, 11) if score >= 50 else (225, 29, 72))
    pdf.set_fill_color(255, 250, 250)
    pdf.set_draw_color(r, g, b)
    yb = pdf.get_y()
    pdf.rect(10, yb, 190, 26, "DF")
    pdf.set_xy(14, yb + 4)
    pdf.set_font("Arial", "B", 11)
    pdf.set_text_color(20, 12, 16)
    pdf.cell(110, 6, clean_pdf_text(f"Overall Status: {status.upper()}"), ln=False)
    pdf.set_text_color(r, g, b)
    pdf.set_font("Arial", "B", 16)
    pdf.cell(72, 6, f"{score}% SCORE", ln=True, align="R")
    pdf.set_fill_color(240, 225, 228)
    pdf.rect(14, yb + 14, 182, 6, "F")
    pdf.set_fill_color(r, g, b)
    pdf.rect(14, yb + 14, max(2, 182 * (score / 100.0)), 6, "F")
    pdf.set_y(yb + 30)

    pdf.set_text_color(20, 12, 16)
    pdf.set_font("Arial", "B", 11)
    pdf.cell(0, 7, "1. EXECUTIVE AUDIT SUMMARY", ln=True)
    pdf.set_font("Arial", "", 9.5)
    pdf.set_text_color(75, 50, 56)
    pdf.multi_cell(0, 5.5, clean_pdf_text(data.get("summary", "")))
    pdf.ln(4)

    pillars = data.get("pillar_scores", {})
    if pillars:
        pdf.set_text_color(20, 12, 16)
        pdf.set_font("Arial", "B", 11)
        pdf.cell(0, 7, "2. REVISED SCHEDULE M 6-PILLAR SCORECARD", ln=True)
        for p_name, p_val in pillars.items():
            pv = max(0, min(100, int(p_val)))
            py = pdf.get_y()
            pdf.set_font("Arial", "B", 8.5)
            pdf.set_text_color(45, 28, 34)
            pdf.cell(68, 6, clean_pdf_text(p_name), ln=False)
            pdf.set_fill_color(240, 225, 228)
            pdf.rect(80, py + 1, 95, 4, "F")
            pr, pg, pb = (251, 113, 133) if pv >= 80 else ((245, 158, 11) if pv >= 50 else (225, 29, 72))
            pdf.set_fill_color(pr, pg, pb)
            pdf.rect(80, py + 1, max(1, 95 * (pv / 100.0)), 4, "F")
            pdf.set_xy(178, py)
            pdf.cell(20, 6, f"{pv}%", ln=True, align="R")
        pdf.ln(4)

    pdf.set_text_color(20, 12, 16)
    pdf.set_font("Arial", "B", 11)
    pdf.cell(0, 7, "3. IDENTIFIED GAPS, ICH Q9 RPN & CAPA ROADMAP", ln=True)
    for idx, item in enumerate(data.get("gaps", []), 1):
        if pdf.get_y() > 240:
            pdf.add_page()
        risk = item.get("risk", "Medium")
        br, bg, bb = (225, 29, 72) if risk == "High" else ((251, 113, 133) if risk == "Medium" else (245, 158, 11))
        pdf.set_fill_color(br, bg, bb)
        pdf.set_text_color(255, 255, 255)
        pdf.set_font("Arial", "B", 9)
        pdf.cell(0, 6.5, clean_pdf_text(f"FINDING #{idx} | {risk.upper()} RISK | RPN: {item.get('rpn', 0)}/125 | {item.get('timeline', '30 Days')}"), ln=True, fill=True)
        pdf.set_fill_color(255, 250, 250)
        pdf.set_text_color(20, 12, 16)
        pdf.multi_cell(0, 5.5, clean_pdf_text(f"Clause: {item.get('clause', '')} (Owner: {item.get('owner', 'QA')})"), border="LR", fill=True)
        pdf.set_font("Arial", "", 9)
        pdf.set_text_color(75, 50, 56)
        pdf.multi_cell(0, 5, clean_pdf_text(f"Gap: {item.get('gap', '')}"), border="LR", fill=True)
        pdf.set_text_color(190, 24, 93)
        pdf.set_font("Arial", "B", 9)
        pdf.multi_cell(0, 5.5, clean_pdf_text(f"CAPA: {item.get('capa', '')}"), border="LRB", fill=True)
        pdf.ln(3)

    if pdf.get_y() > 230:
        pdf.add_page()
    pdf.ln(4)
    ys = pdf.get_y()
    pdf.set_fill_color(253, 244, 245)
    pdf.set_draw_color(20, 12, 16)
    pdf.rect(10, ys, 190, 40, "DF")
    pdf.set_xy(14, ys + 3)
    pdf.set_text_color(20, 12, 16)
    pdf.set_font("Arial", "B", 10)
    pdf.cell(0, 6, "4. QA VERIFICATION & REGULATORY SIGN-OFF (HUMAN-IN-THE-LOOP)", ln=True)
    pdf.set_x(14)
    pdf.set_font("Arial", "I", 8)
    pdf.set_text_color(100, 70, 76)
    pdf.multi_cell(182, 4, "Disclaimer: AI-assisted audit based on CDSCO Revised Schedule M (2023) & ICH Q9. Final regulatory release requires authorized QA approval.")
    pdf.set_xy(14, ys + 24)
    pdf.set_text_color(20, 12, 16)
    pdf.set_font("Arial", "B", 9)
    pdf.cell(90, 6, "Audited By (QA Officer): ___________________", ln=False)
    pdf.cell(90, 6, "Approved By (Head - QA): ___________________", ln=True)
    return pdf.output(dest="S").encode("latin-1")


with st.sidebar:
    if st.button("🏠 Replay Intro Screen", use_container_width=True):
        st.session_state.entered_app = False
        st.rerun()
    st.divider()
    st.header("⚙️ Audit Control Panel")
    api_key = st.text_input("🔑 Gemini API Key (Optional override)", type="password", value="")
    facility_name = st.text_input("🏭 Facility Name", value="Apex Pharma Formulations (Unit-II)")
    doc_title = st.text_input("📄 Document / SOP No.", value="SOP-WH-01 (Warehouse Storage)")
    module = st.selectbox("📋 Schedule M Scope", [
        "All Key Revised Schedule M Modules",
        "Pharmaceutical Quality System (PQS) & CAPA",
        "Quality Risk Management (ICH Q9 / QRM)",
        "Documentation & Data Integrity (ALCOA+)",
        "Premises, HVAC & Utilities"
    ])
    st.divider()
    st.markdown("### ⚡ 1-Click Competition Demos")
    if st.button("🔴 Load Faulty SOP (High Risk)", use_container_width=True):
        st.session_state.sop_text = DEMO_SOPS["faulty"]
    if st.button("🟠 Load Partial SOP (Medium Risk)", use_container_width=True):
        st.session_state.sop_text = DEMO_SOPS["partial"]
    if st.button("🟢 Load Compliant SOP (Audit Ready)", use_container_width=True):
        st.session_state.sop_text = DEMO_SOPS["compliant"]

st.markdown('<div class="smooth-fade-delay-2">', unsafe_allow_html=True)
c1, c2 = st.columns([1, 1.6])
with c1:
    uploaded_file = st.file_uploader("📂 Upload SOP / BMR / Checklist (PDF)", type=["pdf"])
with c2:
    manual_text = st.text_area("✍️ SOP / Document Text (ya sidebar se Demo load karo):", value=st.session_state.sop_text, height=150)

if st.button("🚀 Launch AI Compliance Scan", type="primary", use_container_width=True):
    resolved_key = resolve_gemini_api_key(api_key)
    if not resolved_key:
        st.error("Gemini API Key nahi mili. Streamlit Cloud Secrets mein GEMINI_API_KEY set karein ya sidebar mein key daalein.")
        st.stop()

    doc_text = ""
    if uploaded_file is not None:
        reader = PdfReader(uploaded_file)
        for page in reader.pages:
            doc_text += page.extract_text() or ""
    elif manual_text.strip():
        doc_text = manual_text
    else:
        st.warning("Pehle PDF upload karo ya Demo SOP load karo.")
        st.stop()

    st.session_state.audited_doc = doc_text
    st.session_state.inspector_chat = []
    st.session_state.report_id = f"RC-2026-{random.randint(1000, 9999)}"

    scan_box = st.empty()

    def render_scan_status(active_model: str, attempt_num: int):
        scan_box.markdown(
            f'<div style="background:#191115; border:1px solid #fb7185; border-radius:12px; padding:16px; color:#fda4af;">'
            f'<b>⚡ RegiComp Neural Scanner Active...</b> Using <code>{active_model}</code> (Attempt {attempt_num}) • Mapping CDSCO Revised Schedule M (2023) &amp; ICH Q9...'
            f'<div class="scanner-bar"><div class="scanner-glow"></div></div>'
            f'</div>',
            unsafe_allow_html=True,
        )

    render_scan_status(MODEL_CANDIDATES[0], 1)

    try:
        client = genai.Client(api_key=resolved_key)
        prompt = f"""
        You are a Chief CDSCO Regulatory Auditor in India, expert in Revised Schedule M (2023) and ICH Q9.
        Audit the document strictly against exact Revised Schedule M (2023) and ICH Q9 requirements (Scope: {module}).
        Do not invent non-existent clauses; cite accurate Revised Schedule M / ICH Q9 / ALCOA+ principles and realistic RPN (1-125 = Severity x Probability x Detectability).
        Return ONLY valid JSON (no markdown fences) in this schema:
        {{
            "compliance_status": "Compliant" | "Partially Compliant" | "Non-Compliant",
            "compliance_score": <int 0-100>,
            "inspection_readiness": "CDSCO Inspection Ready" | "Conditional Approval (CAPA Required)" | "Critical Regulatory Hold (High Risk)",
            "summary": "<3-line executive QA summary>",
            "pillar_scores": {{
                "Pharmaceutical Quality System (PQS)": <int 0-100>,
                "Quality Risk Management (QRM)": <int 0-100>,
                "Data Integrity (ALCOA+)": <int 0-100>,
                "Premises, HVAC & Storage": <int 0-100>,
                "Computerised Systems & Audit Trail": <int 0-100>,
                "Documentation & Record Control": <int 0-100>
            }},
            "gaps": [
                {{
                    "clause": "<Revised Schedule M / ICH Q9 Clause>",
                    "gap": "<Clear observation grounded in document text>",
                    "risk": "High" | "Medium" | "Low",
                    "rpn": <int 1-125>,
                    "owner": "<QA / Production / Warehouse / Engineering>",
                    "timeline": "Immediate (0-7 Days)" | "Short-Term (30 Days)" | "Long-Term (90 Days)",
                    "capa": "<Actionable CAPA>"
                }}
            ],
            "revised_sop": "<Rewrite entire document into a 100% Revised Schedule M compliant SOP>"
        }}
        Document:
        {doc_text[:15000]}
        """
        raw = generate_content_resilient(client, prompt, status_callback=render_scan_status)
        st.session_state.audit_data = parse_and_normalize_audit(raw)
        scan_box.empty()
        st.markdown(
            f'<div class="qa-verified-banner">'
            f'<svg width="48" height="48" viewBox="0 0 48 48" fill="none">'
            f'<circle class="qa-ring" cx="24" cy="24" r="20" stroke="#fb7185" stroke-width="2" stroke-dasharray="6 4"/>'
            f'<circle cx="24" cy="24" r="15" fill="rgba(251,113,133,0.18)"/>'
            f'<path class="qa-check" d="M16 24.5L21.5 30L32.5 18" stroke="#fde2dc" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round"/>'
            f'</svg>'
            f'<div>'
            f'<div style="color:#fda4af; font-size:12px; font-weight:800; letter-spacing:1px;">GMP REGULATORY ENGINE • AUDIT VERIFIED</div>'
            f'<div style="color:#ffffff; font-size:16px; font-weight:700; margin-top:2px;">Revised Schedule M &amp; ICH Q9 Scan Complete</div>'
            f'<div style="color:#f5d0c5; font-size:12px;">Official Report ID: <b>{st.session_state.report_id}</b> | Ready for QA Head Sign-Off</div>'
            f'</div>'
            f'</div>',
            unsafe_allow_html=True,
        )
    except Exception as e:
        scan_box.empty()
        st.error(f"Error aaya: {e}")

st.markdown('</div>', unsafe_allow_html=True)

if st.session_state.audit_data:
    st.markdown('<div class="smooth-fade-delay-3">', unsafe_allow_html=True)
    data = st.session_state.audit_data
    gaps = data.get("gaps", [])
    total_gaps = len(gaps)
    score = int(data.get("compliance_score", 0))
    status = data.get("compliance_status", "N/A")
    readiness = data.get("inspection_readiness", "Review Required")
    high_count = sum(1 for g in gaps if g.get("risk") == "High")
    avg_rpn = int(sum(int(g.get("rpn", 0)) for g in gaps) / total_gaps) if total_gaps > 0 else 0

    st.divider()
    g_col, k1, k2, k3 = st.columns([1.2, 1.1, 1, 1])
    with g_col:
        st.markdown(render_gauge(score), unsafe_allow_html=True)
    with k1:
        sc = "#fb7185" if score >= 80 else ("#f59e0b" if score >= 50 else "#e11d48")
        st.markdown(f'<div class="kpi-card"><div class="kpi-label">CDSCO Readiness</div><div class="kpi-value" style="color:{sc}; font-size:18px;">{readiness}</div><div class="kpi-sub">Status: {status}</div></div>', unsafe_allow_html=True)
    with k2:
        st.markdown(f'<div class="kpi-card"><div class="kpi-label">Avg ICH Q9 RPN</div><div class="kpi-value" style="color:#fb7185;">{avg_rpn} <span style="font-size:14px; color:#cbb5b0;">/ 125</span></div><div class="kpi-sub">S × P × D Risk Index</div></div>', unsafe_allow_html=True)
    with k3:
        st.markdown(f'<div class="kpi-card"><div class="kpi-label">Critical Risks</div><div class="kpi-value" style="color:#e11d48;">{high_count} <span style="font-size:14px; color:#cbb5b0;">/ {total_gaps} Gaps</span></div><div class="kpi-sub">ID: {st.session_state.report_id}</div></div>', unsafe_allow_html=True)

    st.markdown("")
    st.info(f"**📋 Executive QA Summary:** {data.get('summary', '')}")

    tab1, tab2, tab3, tab4 = st.tabs([
        "🕸️ Radar Analytics & ICH Q9 Gaps",
        "⚖️ Before vs. After SOP",
        "🕵️ Live CDSCO Inspector",
        "📥 Boardroom PDF Report"
    ])

    with tab1:
        c_left, c_right = st.columns([1.1, 1.9])
        with c_left:
            st.markdown("#### 🕸️ 6-Pillar Schedule M Radar")
            st.markdown(render_radar_svg(data.get("pillar_scores", {})), unsafe_allow_html=True)
        with c_right:
            st.markdown("#### 🚨 ICH Q9 Risk Matrix & CAPA Roadmap")
            for idx, g in enumerate(gaps, 1):
                risk = g.get("risk", "Medium")
                bcls = "badge-high" if risk == "High" else ("badge-medium" if risk == "Medium" else "badge-low")
                st.markdown(
                    f'<div class="gap-card">'
                    f'<div class="gap-header">'
                    f'<strong>{idx}. {g.get("clause", "Schedule M")}</strong>'
                    f'<div class="gap-badges"><span class="{bcls}">{risk} Risk</span><span class="badge-rpn">RPN: {g.get("rpn", 0)}/125</span></div>'
                    f'</div>'
                    f'<div style="font-size:13.5px; color:#f3e5e2; margin-bottom:5px;"><b>Gap:</b> {g.get("gap", "")}</div>'
                    f'<div style="font-size:13.5px; color:#fda4af; margin-bottom:5px;"><b>CAPA:</b> {g.get("capa", "")}</div>'
                    f'<div style="font-size:12px; color:#fdba74;">👤 {g.get("owner", "QA")} &nbsp;|&nbsp; ⏱️ {g.get("timeline", "30 Days")}</div>'
                    f'</div>',
                    unsafe_allow_html=True,
                )

    with tab2:
        b_col, a_col = st.columns(2)
        with b_col:
            st.markdown("##### ❌ Original Document")
            st.text_area("Original:", value=st.session_state.audited_doc, height=350, disabled=True)
        with a_col:
            st.markdown("##### ✅ AI-Fixed 100% Compliant SOP")
            rev = data.get("revised_sop", "")
            st.text_area("Compliant SOP:", value=rev, height=350)
            st.download_button("📄 Download Compliant SOP (.txt)", data=rev, file_name=f"Compliant_SOP_{st.session_state.report_id}.txt", use_container_width=True)

    with tab3:
        st.markdown("#### 🕵️ Live CDSCO Inspector Q&A Simulator")
        for msg in st.session_state.inspector_chat:
            with st.chat_message(msg["role"]):
                st.markdown(msg["content"])
        user_q = st.chat_input("CDSCO Inspector se sawaal pucho...")
        if user_q:
            st.session_state.inspector_chat.append({"role": "user", "content": user_q})
            with st.chat_message("user"):
                st.markdown(user_q)
            with st.chat_message("assistant"):
                resolved_qa_key = resolve_gemini_api_key(api_key)
                if not resolved_qa_key:
                    st.error("Gemini API Key nahi mili. Streamlit Cloud Secrets mein GEMINI_API_KEY check karein.")
                    st.stop()
                client = genai.Client(api_key=resolved_qa_key)
                ans = generate_content_resilient(
                    client,
                    f"You are a Senior CDSCO Drug Inspector in India. Answer accurately and concisely based on Revised Schedule M (2023), ICH Q9, and this SOP:\n{st.session_state.audited_doc[:8000]}\nQuestion: {user_q}"
                )
                st.markdown(ans)
                st.session_state.inspector_chat.append({"role": "assistant", "content": ans})

    with tab4:
        st.markdown("#### 📥 Download Boardroom-Grade Official PDF Audit Report")
        pdf_bytes = create_boardroom_pdf(data, module, facility_name, doc_title, st.session_state.report_id)
        st.download_button("📥 Download Official Boardroom PDF", data=pdf_bytes, file_name=f"RegiComp_Audit_{st.session_state.report_id}.pdf", mime="application/pdf", type="primary")
    st.markdown('</div>', unsafe_allow_html=True)

st.markdown('</div>', unsafe_allow_html=True)
