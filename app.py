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

# --- Custom Styling matching Android RegiComp Theme (Rerun-Safe) ---
st.markdown(
    """
    <style>
    @keyframes auraBreathing {
        0%, 100% { transform: scale(1); }
        50% { transform: scale(1.03); }
    }
    .stApp {
        background-color: #0D0A0C;
        background-image:
            radial-gradient(circle at 86% 6%, rgba(251, 113, 133, 0.16), transparent 36%),
            radial-gradient(circle at 10% 22%, rgba(190, 24, 93, 0.12), transparent 44%),
            linear-gradient(180deg, #0D0A0C 0%, #11090D 100%);
        color: #FFF5F5;
    }
    .block-container {
        padding-top: 1.4rem;
        padding-bottom: 3rem;
    }
    .rc-topbar {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        justify-content: space-between;
        gap: 10px;
        padding: 8px 14px;
        margin-bottom: 14px;
        border-radius: 12px;
        background: rgba(25, 18, 22, 0.85);
        border: 1px solid rgba(251, 113, 133, 0.22);
        font-size: 12px;
        color: #E2CECA;
    }
    .rc-dot {
        display: inline-block;
        width: 8px;
        height: 8px;
        border-radius: 999px;
        background: #FB7185;
        box-shadow: 0 0 10px #FB7185;
        margin-right: 7px;
    }
    .hero-card {
        position: relative;
        overflow: hidden;
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 20px;
        background: linear-gradient(135deg, #1B1117 0%, #2B121D 52%, #150B10 100%);
        border: 1px solid rgba(251, 113, 133, 0.38);
        border-radius: 18px;
        padding: 22px 26px;
        margin-bottom: 18px;
        box-shadow: 0 18px 40px rgba(0, 0, 0, 0.52);
    }
    .hero-card::before {
        content: "";
        position: absolute;
        inset: 0 0 auto 0;
        height: 2.5px;
        background: linear-gradient(90deg, transparent, #FB7185, #FDA4AF, #E11D48, transparent);
    }
    .hero-copy {
        flex: 1 1 auto;
        min-width: 0;
    }
    .hero-pill {
        display: inline-block;
        background: rgba(251, 113, 133, 0.16);
        border: 1px solid rgba(251, 113, 133, 0.85);
        color: #FDA4AF;
        font-size: 11px;
        font-weight: 700;
        letter-spacing: 0.08em;
        padding: 4px 12px;
        border-radius: 999px;
        margin-bottom: 10px;
    }
    .hero-photo {
        flex: 0 0 148px;
        width: 148px;
        height: 148px;
        border-radius: 999px;
        overflow: hidden;
        border: 2px solid #FB7185;
        background: radial-gradient(circle, rgba(251,113,133,0.25) 0%, #120B0E 75%);
        box-shadow: 0 0 24px rgba(251, 113, 133, 0.36);
        padding: 0;
        align-self: center;
        will-change: transform;
        animation: auraBreathing 3.8s ease-in-out infinite;
    }
    .hero-photo img {
        width: 100%;
        height: 100%;
        object-fit: cover;
        border-radius: 999px;
        display: block;
    }
    .rc-strip {
        display: grid;
        grid-template-columns: repeat(3, minmax(0, 1fr));
        gap: 10px;
        margin-bottom: 16px;
    }
    .rc-chip {
        background: #170F14;
        border: 1px solid #351926;
        border-radius: 13px;
        padding: 11px 14px;
    }
    .rc-chip-label {
        font-size: 11px;
        text-transform: uppercase;
        letter-spacing: 0.06em;
        color: #CBB5B0;
    }
    .rc-chip-val {
        font-size: 15px;
        font-weight: 700;
        color: #FFF5F5;
        margin-top: 3px;
        white-space: nowrap;
        overflow: hidden;
        text-overflow: ellipsis;
    }
    .rc-panel {
        background: #160E13;
        border: 1px solid #321824;
        border-radius: 16px;
        padding: 16px 18px;
        margin-bottom: 14px;
    }
    .rc-finding-card {
        background: linear-gradient(180deg, #1B1117 0%, #140C10 100%);
        border: 1px solid #3B1A29;
        border-left: 4px solid #FB7185;
        border-radius: 14px;
        padding: 14px 16px;
        margin-bottom: 10px;
    }
    .rc-badge-crit {
        display: inline-block;
        padding: 2px 9px;
        border-radius: 999px;
        font-size: 11px;
        font-weight: 700;
        background: rgba(225, 29, 72, 0.24);
        border: 1px solid #FB7185;
        color: #FDA4AF;
    }
    .rc-badge-med {
        display: inline-block;
        padding: 2px 9px;
        border-radius: 999px;
        font-size: 11px;
        font-weight: 700;
        background: rgba(245, 158, 11, 0.16);
        border: 1px solid #F59E0B;
        color: #FCD34D;
    }
    .rc-badge-low {
        display: inline-block;
        padding: 2px 9px;
        border-radius: 999px;
        font-size: 11px;
        font-weight: 700;
        background: rgba(16, 185, 129, 0.16);
        border: 1px solid #34D399;
        color: #6EE7B7;
    }
    [data-testid="stFileUploaderDropzone"] {
        background: linear-gradient(180deg, #181015 0%, #120B0E 100%) !important;
        border: 1.5px dashed rgba(251, 113, 133, 0.45) !important;
        border-radius: 14px !important;
        transition: border-color 0.2s ease, box-shadow 0.2s ease;
    }
    [data-testid="stFileUploaderDropzone"]:hover {
        border-color: #FB7185 !important;
        box-shadow: 0 0 18px rgba(251, 113, 133, 0.18);
    }
    .stTextArea textarea {
        background-color: #140D11 !important;
        border: 1px solid #3A1B28 !important;
        border-radius: 14px !important;
        transition: border-color 0.2s ease, box-shadow 0.2s ease;
    }
    .stTextArea textarea:focus {
        border-color: #FB7185 !important;
        box-shadow: 0 0 0 2px rgba(251, 113, 133, 0.25) !important;
    }
    .stButton > button[kind="primary"] {
        background: linear-gradient(135deg, #BE123C 0%, #E11D48 52%, #FB7185 100%) !important;
        color: #FFF5F5 !important;
        border: 1px solid rgba(255, 245, 245, 0.2) !important;
        border-radius: 14px !important;
        font-weight: 700 !important;
        padding: 0.65rem 1.2rem !important;
        box-shadow: 0 12px 26px rgba(225, 29, 72, 0.36) !important;
        transition: box-shadow 0.2s ease, filter 0.2s ease;
    }
    .stButton > button[kind="primary"]:hover {
        filter: brightness(1.08);
        box-shadow: 0 14px 30px rgba(251, 113, 133, 0.48) !important;
    }
    div[data-testid="stMetric"] {
        background: #191216;
        border: 1px solid #351926;
        border-radius: 14px;
        padding: 14px 16px;
    }
    @media (max-width: 640px) {
        .hero-card {
            padding: 16px;
            gap: 12px;
        }
        .hero-photo {
            flex: 0 0 120px;
            width: 120px;
            height: 120px;
        }
        .hero-card h2 {
            font-size: 21px !important;
            line-height: 1.22 !important;
        }
        .rc-strip {
            grid-template-columns: 1fr;
        }
    }
    @media (prefers-reduced-motion: reduce) {
        .hero-photo {
            animation: none !important;
            transition: none !important;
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
        signal = "High-Risk Cues"
    elif control_hits >= 3:
        signal = "Strong Controls"
    else:
        signal = "Mixed / Review"
    return {"words": words, "signal": signal}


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


def build_radar_chart(scores: PillarScores) -> go.Figure:
    categories = [
        "QMS & ICH Q9",
        "Premises & Contamination",
        "Storage & Warehouse",
        "Equipment & Calibration",
        "Documentation (ALCOA+)",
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
        paper_bgcolor="#160E13",
        font=dict(color="#FFF5F5"),
        showlegend=False,
        margin=dict(l=46, r=46, t=34, b=34),
        height=390,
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
if "show_intro" not in st.session_state:
    st.session_state.show_intro = False
if "last_report" not in st.session_state:
    st.session_state.last_report = None

# --- Sidebar: Audit Control Panel ---
with st.sidebar:
    if st.button("🏠 Replay Intro Screen", use_container_width=True):
        st.session_state.show_intro = True

    st.divider()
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

    st.divider()
    st.subheader("⚡ 1-Click Competition Demos")
    if st.button("🔴 Load Faulty SOP (High Risk)", use_container_width=True):
        st.session_state.sop_text = FAULTY_SOP
        st.session_state.last_report = None
    if st.button("🟠 Load Partial SOP (Medium Risk)", use_container_width=True):
        st.session_state.sop_text = PARTIAL_SOP
        st.session_state.last_report = None
    if st.button("🟢 Load Compliant SOP (Audit Ready)", use_container_width=True):
        st.session_state.sop_text = COMPLIANT_SOP
        st.session_state.last_report = None

# --- Top Status Strip ---
st.markdown(
    f"""
    <div class="rc-topbar">
        <div><span class="rc-dot"></span><strong>REGICOMP GMP ENGINE</strong> • CDSCO Revised Schedule M &amp; ICH Q9</div>
        <div>Model: <strong>{selected_model}</strong></div>
    </div>
    """,
    unsafe_allow_html=True,
)

# --- Main Hero Header ---
hero_img_uri = load_hero_image_data_uri("images_1.jpg")
hero_photo_html = (
    f'<div class="hero-photo"><img src="{hero_img_uri}" alt="RegiComp Compliance Visual" /></div>'
    if hero_img_uri
    else ""
)

st.markdown(
    f"""
    <div class="hero-card">
        <div class="hero-copy">
            <div class="hero-pill">LIVE REGULATORY ENGINE • REVISED SCHEDULE M (2023) &amp; ICH Q9</div>
            <h2 style="margin:0;color:#FFF5F5;">RegiComp — Pharmaceutical Compliance Suite</h2>
            <p style="margin:8px 0 0;color:#E2CECA;font-size:14px;">
                Autonomous GMP Gap Detection, ICH Q9 RPN Risk Engine, 6-Pillar Radar Analytics &amp; Boardroom Audit Reporting
            </p>
        </div>
        {hero_photo_html}
    </div>
    """,
    unsafe_allow_html=True,
)

# --- Context Strip ---
signals = estimate_sop_signals(st.session_state.sop_text)
st.markdown(
    f"""
    <div class="rc-strip">
        <div class="rc-chip">
            <div class="rc-chip-label">Active Facility</div>
            <div class="rc-chip-val">{facility_name}</div>
        </div>
        <div class="rc-chip">
            <div class="rc-chip-label">Document / SOP</div>
            <div class="rc-chip-val">{sop_no}</div>
        </div>
        <div class="rc-chip">
            <div class="rc-chip-label">Draft Telemetry</div>
            <div class="rc-chip-val">{signals["words"]} words • {signals["signal"]}</div>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

if st.session_state.show_intro:
    st.info("Welcome to RegiComp — upload a PDF SOP/BMR or load a demo SOP from the sidebar, then tap Launch AI Compliance Scan.")
    if st.button("Dismiss Intro"):
        st.session_state.show_intro = False
        st.rerun()

# --- Inputs ---
with st.container():
    uploaded_pdf = st.file_uploader("📁 Upload SOP / BMR / Checklist (PDF)", type=["pdf"])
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
        "✍️ SOP / Document Text (ya sidebar se Demo load karo):",
        key="sop_text",
        height=180,
    )

    if st.button("🚀 Launch AI Compliance Scan", type="primary", use_container_width=True):
        resolved_key = get_api_key(api_key_override)
        if not resolved_key:
            st.error("Gemini API Key missing hai. Sidebar mein key paste karein ya Streamlit Secrets mein GEMINI_API_KEY set karein.")
        elif not sop_text_input.strip():
            st.warning("Scan launch karne ke liye SOP / Document text enter karein ya PDF upload karein.")
        else:
            with st.spinner(f"Running {selected_model} Revised Schedule M & ICH Q9 audit..."):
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

# --- Audit Results ---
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

    st.divider()
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        st.metric("Compliance Score", f"{report.overall_compliance_score}%")
    with c2:
        st.metric("Risk Classification", report.risk_classification)
    with c3:
        st.metric("Peak ICH Q9 RPN", str(max_rpn))
    with c4:
        st.metric("Open GMP Gaps", str(len(report.findings)))

    tab_overview, tab_register, tab_cards = st.tabs(
        ["📊 Overview & Radar", "📋 CAPA Register", "🔎 Clause Cards"]
    )

    with tab_overview:
        st.markdown('<div class="rc-panel">', unsafe_allow_html=True)
        st.subheader("Executive Audit Summary")
        st.write(report.executive_summary)
        st.markdown("</div>", unsafe_allow_html=True)

        st.subheader("6-Pillar Schedule M Radar Analytics")
        st.plotly_chart(build_radar_chart(report.pillar_scores), use_container_width=True)

        pillar_map = {
            "QMS & ICH Q9": report.pillar_scores.quality_management_qrm,
            "Premises & Contamination": report.pillar_scores.premises_contamination_control,
            "Storage & Warehouse": report.pillar_scores.storage_warehouse_controls,
            "Equipment & Calibration": report.pillar_scores.equipment_calibration,
            "Documentation (ALCOA+)": report.pillar_scores.documentation_data_integrity,
            "Personnel & IPM": report.pillar_scores.personnel_hygiene_pest_control,
        }
        p_cols = st.columns(2)
        for idx, (label, score) in enumerate(pillar_map.items()):
            with p_cols[idx % 2]:
                st.caption(f"{label} — **{score}/100**")
                st.progress(max(0, min(100, int(score))))

    with tab_register:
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
                    f"""
                    <div class="rc-finding-card">
                        <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;">
                            <strong>#{idx} • {gap.clause_ref}</strong>
                            <span class="{badge_cls}">{tier_txt}: {rpn}</span>
                        </div>
                        <div style="font-size:12px;color:#CBB5B0;margin-top:4px;">
                            S: {gap.severity} × O: {gap.occurrence} × D: {gap.detection}
                        </div>
                        <p style="margin:8px 0 6px;color:#FFF5F5;"><strong>Gap:</strong> {gap.observation}</p>
                        <p style="margin:0;color:#FDA4AF;"><strong>CAPA:</strong> {gap.capa_recommendation}</p>
                    </div>
                    """,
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
