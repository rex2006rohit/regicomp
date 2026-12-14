import json
import os
import random
import streamlit as st
from google import genai

st.set_page_config(
    page_title="RegiComp — CDSCO Schedule M Compliance",
    page_icon="🛡️",
    layout="wide",
)

# --- Session State Initialization ---
if "audit_data" not in st.session_state:
    st.session_state.audit_data = None
if "audited_doc" not in st.session_state:
    st.session_state.audited_doc = ""
if "report_id" not in st.session_state:
    st.session_state.report_id = f"RC-2026-{random.randint(1000, 9999)}"
if "inspector_chat" not in st.session_state:
    st.session_state.inspector_chat = []


def resolve_api_key(user_input_key: str = "") -> str:
    """Resolve Gemini API key from sidebar input, Streamlit Secrets, or environment."""
    if user_input_key and user_input_key.strip():
        return user_input_key.strip()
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


def get_gemini_client(user_input_key: str = "") -> genai.Client:
    key = resolve_api_key(user_input_key)
    if not key:
        st.error("API key nahi mili. Streamlit Cloud Secrets mein GEMINI_API_KEY set karein.")
        st.stop()
    return genai.Client(api_key=key)


# --- Sidebar ---
with st.sidebar:
    st.title("🛡️ RegiComp")
    st.caption("Revised Schedule M & ICH Q9 Audit Suite")
    module = st.selectbox(
        "Audit Scope / Module",
        [
            "Pharmaceutical Quality System (PQS)",
            "Quality Risk Management (QRM)",
            "Production & Process Controls",
            "Quality Control & Data Integrity (ALCOA+)",
            "Premises, HVAC & Storage",
        ],
    )
    facility_name = st.text_input("Facility Name", value="Pharma Manufacturing Unit")
    doc_title = st.text_input("Document / SOP Title", value="Standard Operating Procedure")
    # Optional fallback key field (kept empty by default so st.secrets works automatically)
    manual_api_key = st.text_input("Optional Gemini API Key override", type="password", value="")


# --- Main Header ---
st.markdown("## RegiComp — AI Regulatory Compliance & SOP Auditor")
st.caption("CDSCO Revised Schedule M readiness check, CAPA gap analysis, compliant SOP rewrite & Inspector Q&A.")

sample_sop = (
    "SOP Title: Batch Manufacturing & Cleaning Verification\n"
    "1. Equipment cleaning is performed between batches.\n"
    "2. Deviations are noted informally by operators.\n"
    "3. Raw data logs are stored locally without periodic backup review."
)

doc_text = st.text_area(
    "Paste SOP / Quality Document for Audit",
    value=st.session_state.audited_doc or sample_sop,
    height=220,
)

run_audit = st.button("🚀 Run Regulatory Audit", type="primary")

if run_audit:
    if not doc_text.strip():
        st.warning("Kripya audit karne ke liye SOP ya document text daalein.")
        st.stop()

    st.session_state.audited_doc = doc_text.strip()
    st.session_state.report_id = f"RC-2026-{random.randint(1000, 9999)}"

    scan_box = st.empty()
    scan_box.markdown(
        """
        <div style="background:#0f172a; border:1px solid #14b8a6; border-radius:12px; padding:16px; color:#5eead4;">
            <b>⚡ RegiComp Neural Scanner Active...</b> Mapping clauses against CDSCO Revised Schedule M &amp; ICH Q9 Risk Matrix...
        </div>
        """,
        unsafe_allow_html=True,
    )

    try:
        client = get_gemini_client(manual_api_key)
        prompt = f"""You are a Chief CDSCO Regulatory Auditor in India, expert in Revised Schedule M and ICH Q9.
Audit the document strictly (Scope: {module}). Facility: {facility_name}. Document Title: {doc_title}.
Return ONLY valid JSON (no markdown fences) in this exact schema:
{{
  "compliance_status": "Compliant | Partially Compliant | Non-Compliant",
  "compliance_score": 0,
  "inspection_readiness": "CDSCO Inspection Ready | Conditional Approval (CAPA Required) | Critical Regulatory Hold (High Risk)",
  "summary": "<concise executive QA summary>",
  "pillar_scores": {{
    "Pharmaceutical Quality System (PQS)": 0,
    "Quality Risk Management (QRM)": 0,
    "Data Integrity (ALCOA+)": 0,
    "Premises, HVAC & Storage": 0,
    "Computerised Systems & Audit Trail": 0,
    "Documentation & Record Control": 0
  }},
  "gaps": [
    {{
      "clause": "<Schedule M Clause>",
      "gap": "<Clear observation>",
      "risk": "High | Medium | Low",
      "rpn": 1,
      "owner": "<QA | Production | Warehouse | Engineering>",
      "timeline": "<Immediate (0-7 Days) | Short-Term (30 Days) | Long-Term (90 Days)>",
      "capa": "<Actionable CAPA>"
    }}
  ],
  "revised_sop": "<Rewrite entire document into a compliant SOP>"
}}

Document:
{st.session_state.audited_doc[:15000]}
"""
        resp = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=prompt,
        )
        raw = (resp.text or "").strip()
        if raw.startswith("```"):
            parts = raw.split("```")
            if len(parts) > 1:
                raw = parts[1]
            if raw.startswith("json"):
                raw = raw[4:]
        st.session_state.audit_data = json.loads(raw.strip())
        scan_box.empty()
        st.success(f"Audit Complete — Official Report ID: {st.session_state.report_id}")
    except Exception as e:
        scan_box.empty()
        st.error(f"Error aaya: {e}")


# --- Audit Results & Tabs ---
data = st.session_state.audit_data
if data:
    tab1, tab2, tab3, tab4 = st.tabs(
        [
            "📊 Audit Overview & Gaps",
            "🛠️ Compliant SOP Rewrite",
            "🕵️ Live CDSCO Inspector Q&A",
            "📄 Export Summary",
        ]
    )

    with tab1:
        c1, c2, c3 = st.columns(3)
        c1.metric("Compliance Status", data.get("compliance_status", "N/A"))
        c2.metric("Compliance Score", f"{data.get('compliance_score', 0)}/100")
        c3.metric("Readiness", data.get("inspection_readiness", "N/A"))

        st.markdown("### Executive QA Summary")
        st.write(data.get("summary", ""))

        st.markdown("### Pillar Scores")
        pillars = data.get("pillar_scores", {})
        if isinstance(pillars, dict) and pillars:
            st.dataframe(
                [{"Pillar": k, "Score": v} for k, v in pillars.items()],
                use_container_width=True,
                hide_index=True,
            )

        st.markdown("### Identified Gaps & CAPA")
        gaps = data.get("gaps", [])
        if isinstance(gaps, list) and gaps:
            st.dataframe(gaps, use_container_width=True, hide_index=True)
        else:
            st.info("Koi major gap list nahi hua.")

    with tab2:
        b_col, a_col = st.columns(2)
        with b_col:
            st.markdown("##### ❌ Original Document")
            st.text_area(
                "Original:",
                value=st.session_state.audited_doc,
                height=350,
                disabled=True,
            )
        with a_col:
            st.markdown("##### ✅ AI-Fixed Compliant SOP")
            rev = data.get("revised_sop", "")
            st.text_area("Compliant SOP:", value=rev, height=350)
            st.download_button(
                "📥 Download Compliant SOP (.txt)",
                data=rev,
                file_name=f"Compliant_SOP_{st.session_state.report_id}.txt",
                use_container_width=True,
            )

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
                try:
                    client = get_gemini_client(manual_api_key)
                    qa_prompt = (
                        "You are a Senior CDSCO Drug Inspector in India. "
                        "Answer based on this SOP and audit findings.\n"
                        f"SOP:\n{st.session_state.audited_doc[:8000]}\n"
                        f"Question: {user_q}"
                    )
                    ans = client.models.generate_content(
                        model="gemini-3.5-flash-lite",
                        contents=qa_prompt,
                    ).text
                    st.markdown(ans)
                    st.session_state.inspector_chat.append(
                        {"role": "assistant", "content": ans}
                    )
                except Exception as e:
                    err_msg = f"Inspector Q&A error: {e}"
                    st.error(err_msg)
                    st.session_state.inspector_chat.append(
                        {"role": "assistant", "content": err_msg}
                    )

    with tab4:
        st.markdown("#### 📄 Export Audit Report")
        report_payload = json.dumps(
            {
                "report_id": st.session_state.report_id,
                "facility_name": facility_name,
                "doc_title": doc_title,
                "module": module,
                "audit": data,
            },
            indent=2,
        )
        st.download_button(
            "📥 Download Audit JSON Report",
            data=report_payload,
            file_name=f"RegiComp_Audit_{st.session_state.report_id}.json",
            mime="application/json",
        )
