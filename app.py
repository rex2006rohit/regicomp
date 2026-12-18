import base64
import io
import os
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

# --- Custom Styling matching Android RegiComp Theme ---
st.markdown(
    """
    <style>
    .stApp {
        background-color: #0D0A0C;
        color: #FFF5F5;
    }
    .hero-card {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 18px;
        background: linear-gradient(135deg, #191216 0%, #241119 100%);
        border: 1px solid #3F1D2B;
        border-radius: 16px;
        padding: 20px 24px;
        margin-bottom: 18px;
    }
    .hero-copy {
        flex: 1 1 auto;
        min-width: 0;
    }
    .hero-pill {
        display: inline-block;
        background: rgba(251, 113, 133, 0.15);
        border: 1px solid #FB7185;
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
        background: radial-gradient(circle, rgba(251,113,133,0.22) 0%, #120B0E 75%);
        box-shadow: 0 0 24px rgba(251, 113, 133, 0.34);
        padding: 0;
        align-self: center;
    }
    .hero-photo img {
        width: 100%;
        height: 100%;
        object-fit: cover;
        border-radius: 999px;
        display: block;
    }
    @media (max-width: 640px) {
        .hero-card {
            padding: 16px;
            gap: 12px;
        }
        .hero-copy {
            flex: 1 1 auto;
            min-width: 0;
        }
        .hero-photo {
            flex: 0 0 120px;
            width: 120px;
            height: 120px;
            padding: 0;
        }
        .hero-card h2 {
            font-size: 21px !important;
            line-height: 1.22 !important;
        }
    }
    .metric-card {
        background: #191216;
        border: 1px solid #2D1A22;
        border-radius: 12px;
        padding: 14px 16px;
        text-align: center;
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
            fillcolor="rgba(251, 113, 133, 0.25)",
            line=dict(color="#FB7185", width=2.5),
            name="Audit Score",
        )
    )
    fig.update_layout(
        polar=dict(
            bgcolor="#191216",
            radialaxis=dict(visible=True, range=[0, 100], gridcolor="#3F1D2B", tickfont=dict(color="#CBB5B0")),
            angularaxis=dict(gridcolor="#3F1D2B", tickfont=dict(color="#FFF5F5", size=11)),
        ),
        paper_bgcolor="#0D0A0C",
        font=dict(color="#FFF5F5"),
        showlegend=False,
        margin=dict(l=40, r=40, t=30, b=30),
        height=380,
    )
    return fig


def build_pdf_report(
    report: ComplianceReport,
    facility_name: str,
    sop_no: str,
    scope: str,
) -> bytes:
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 10, "RegiComp - Revised Schedule M & ICH Q9 Audit Report", ln=True)
    pdf.set_font("Helvetica", "", 10)
    pdf.cell(0, 6, f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}", ln=True)
    pdf.cell(0, 6, f"Facility: {facility_name}", ln=True)
    pdf.cell(0, 6, f"Document / SOP No.: {sop_no}", ln=True)
    pdf.cell(0, 6, f"Scope: {scope}", ln=True)
    pdf.ln(4)

    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(
        0,
        8,
        f"Overall Compliance Score: {report.overall_compliance_score}/100 ({report.risk_classification})",
        ln=True,
    )
    pdf.set_font("Helvetica", "", 10)
    pdf.multi_cell(0, 6, report.executive_summary)
    pdf.ln(4)

    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, "GMP Gap Findings & ICH Q9 RPN Assessment", ln=True)
    for idx, gap in enumerate(report.findings, start=1):
        rpn = gap.severity * gap.occurrence * gap.detection
        pdf.set_font("Helvetica", "B", 10)
        pdf.multi_cell(0, 6, f"{idx}. [{gap.clause_ref}] RPN={rpn} (S:{gap.severity} x O:{gap.occurrence} x D:{gap.detection})")
        pdf.set_font("Helvetica", "", 10)
        pdf.multi_cell(0, 5, f"Gap: {gap.observation}")
        pdf.multi_cell(0, 5, f"CAPA: {gap.capa_recommendation}")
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

if st.session_state.show_intro:
    st.info("Welcome to RegiComp — upload a PDF SOP/BMR or load a demo SOP from the sidebar, then tap Launch AI Compliance Scan.")
    if st.button("Dismiss Intro"):
        st.session_state.show_intro = False
        st.rerun()

# --- Inputs ---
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
        rpn_rows.append(
            {
                "Clause": f.clause_ref,
                "Gap Observation": f.observation,
                "S": f.severity,
                "O": f.occurrence,
                "D": f.detection,
                "RPN": rpn,
                "CAPA Recommendation": f.capa_recommendation,
            }
        )

    max_rpn = max((row["RPN"] for row in rpn_rows), default=0)

    c1, c2, c3 = st.columns(3)
    with c1:
        st.metric("Compliance Score", f"{report.overall_compliance_score}%")
    with c2:
        st.metric("Risk Classification", report.risk_classification)
    with c3:
        st.metric("Peak ICH Q9 RPN", str(max_rpn))

    st.subheader("Executive Audit Summary")
    st.write(report.executive_summary)

    st.subheader("6-Pillar Schedule M Radar Analytics")
    st.plotly_chart(build_radar_chart(report.pillar_scores), use_container_width=True)

    st.subheader("ICH Q9 RPN Risk Engine & CAPA Register")
    if rpn_rows:
        st.dataframe(pd.DataFrame(rpn_rows), use_container_width=True, hide_index=True)
    else:
        st.success("No GMP gaps identified.")

    pdf_bytes = build_pdf_report(report, facility_name, sop_no, scope)
    st.download_button(
        label="📄 Download Boardroom Audit Report (PDF)",
        data=pdf_bytes,
        file_name="RegiComp_Audit_Report.pdf",
        mime="application/pdf",
        use_container_width=True,
    )import base64
import io
import os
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

# --- Custom Styling matching Android RegiComp Theme ---
st.markdown(
    """
    <style>
    .stApp {
        background-color: #0D0A0C;
        color: #FFF5F5;
    }
    .hero-card {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 18px;
        background: linear-gradient(135deg, #191216 0%, #241119 100%);
        border: 1px solid #3F1D2B;
        border-radius: 16px;
        padding: 20px 24px;
        margin-bottom: 18px;
    }
    .hero-copy {
        flex: 1 1 auto;
        min-width: 0;
    }
    .hero-pill {
        display: inline-block;
        background: rgba(251, 113, 133, 0.15);
        border: 1px solid #FB7185;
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
        background: radial-gradient(circle, rgba(251,113,133,0.22) 0%, #120B0E 75%);
        box-shadow: 0 0 24px rgba(251, 113, 133, 0.34);
        padding: 0;
        align-self: center;
    }
    .hero-photo img {
        width: 100%;
        height: 100%;
        object-fit: cover;
        border-radius: 999px;
        display: block;
    }
    @media (max-width: 640px) {
        .hero-card {
            padding: 16px;
            gap: 12px;
        }
        .hero-copy {
            flex: 1 1 auto;
            min-width: 0;
        }
        .hero-photo {
            flex: 0 0 120px;
            width: 120px;
            height: 120px;
            padding: 0;
        }
        .hero-card h2 {
            font-size: 21px !important;
            line-height: 1.22 !important;
        }
    }
    .metric-card {
        background: #191216;
        border: 1px solid #2D1A22;
        border-radius: 12px;
        padding: 14px 16px;
        text-align: center;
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
            fillcolor="rgba(251, 113, 133, 0.25)",
            line=dict(color="#FB7185", width=2.5),
            name="Audit Score",
        )
    )
    fig.update_layout(
        polar=dict(
            bgcolor="#191216",
            radialaxis=dict(visible=True, range=[0, 100], gridcolor="#3F1D2B", tickfont=dict(color="#CBB5B0")),
            angularaxis=dict(gridcolor="#3F1D2B", tickfont=dict(color="#FFF5F5", size=11)),
        ),
        paper_bgcolor="#0D0A0C",
        font=dict(color="#FFF5F5"),
        showlegend=False,
        margin=dict(l=40, r=40, t=30, b=30),
        height=380,
    )
    return fig


def build_pdf_report(
    report: ComplianceReport,
    facility_name: str,
    sop_no: str,
    scope: str,
) -> bytes:
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 10, "RegiComp - Revised Schedule M & ICH Q9 Audit Report", ln=True)
    pdf.set_font("Helvetica", "", 10)
    pdf.cell(0, 6, f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}", ln=True)
    pdf.cell(0, 6, f"Facility: {facility_name}", ln=True)
    pdf.cell(0, 6, f"Document / SOP No.: {sop_no}", ln=True)
    pdf.cell(0, 6, f"Scope: {scope}", ln=True)
    pdf.ln(4)

    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(
        0,
        8,
        f"Overall Compliance Score: {report.overall_compliance_score}/100 ({report.risk_classification})",
        ln=True,
    )
    pdf.set_font("Helvetica", "", 10)
    pdf.multi_cell(0, 6, report.executive_summary)
    pdf.ln(4)

    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, "GMP Gap Findings & ICH Q9 RPN Assessment", ln=True)
    for idx, gap in enumerate(report.findings, start=1):
        rpn = gap.severity * gap.occurrence * gap.detection
        pdf.set_font("Helvetica", "B", 10)
        pdf.multi_cell(0, 6, f"{idx}. [{gap.clause_ref}] RPN={rpn} (S:{gap.severity} x O:{gap.occurrence} x D:{gap.detection})")
        pdf.set_font("Helvetica", "", 10)
        pdf.multi_cell(0, 5, f"Gap: {gap.observation}")
        pdf.multi_cell(0, 5, f"CAPA: {gap.capa_recommendation}")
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

if st.session_state.show_intro:
    st.info("Welcome to RegiComp — upload a PDF SOP/BMR or load a demo SOP from the sidebar, then tap Launch AI Compliance Scan.")
    if st.button("Dismiss Intro"):
        st.session_state.show_intro = False
        st.rerun()

# --- Inputs ---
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
        rpn_rows.append(
            {
                "Clause": f.clause_ref,
                "Gap Observation": f.observation,
                "S": f.severity,
                "O": f.occurrence,
                "D": f.detection,
                "RPN": rpn,
                "CAPA Recommendation": f.capa_recommendation,
            }
        )

    max_rpn = max((row["RPN"] for row in rpn_rows), default=0)

    c1, c2, c3 = st.columns(3)
    with c1:
        st.metric("Compliance Score", f"{report.overall_compliance_score}%")
    with c2:
        st.metric("Risk Classification", report.risk_classification)
    with c3:
        st.metric("Peak ICH Q9 RPN", str(max_rpn))

    st.subheader("Executive Audit Summary")
    st.write(report.executive_summary)

    st.subheader("6-Pillar Schedule M Radar Analytics")
    st.plotly_chart(build_radar_chart(report.pillar_scores), use_container_width=True)

    st.subheader("ICH Q9 RPN Risk Engine & CAPA Register")
    if rpn_rows:
        st.dataframe(pd.DataFrame(rpn_rows), use_container_width=True, hide_index=True)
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
