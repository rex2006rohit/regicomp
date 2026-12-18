import base64
import io
import os
import re
from datetime import datetime
from pathlib import Path
from typing import List

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch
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

LANGUAGES = {
    "English": {
        "lang_label": "🌐 Language Centre",
        "auth_title": "RegiComp Sign In",
        "auth_sub": "Each user's audit history and CAPA records are stored privately with Row Level Security.",
        "login_tab": "🔐 Login",
        "signup_tab": "✨ Create Account",
        "email_label": "Email",
        "password_label": "Password",
        "password_new_label": "Password (min 6 characters)",
        "sign_in_btn": "Sign In",
        "create_acc_btn": "Create Private Account",
        "signup_success": "Account created successfully. Please verify your email and sign in from the Login tab.",
        "login_failed": "Login failed",
        "signup_failed": "Sign up failed",
        "missing_supabase": "Supabase secrets are missing. Set SUPABASE_URL and SUPABASE_ANON_KEY in Streamlit Cloud Secrets.",
        "logout_btn": "🚪 Logout",
        "control_panel": "⚙️ Audit Control Panel",
        "api_key_label": "🔑 Gemini API Key (Optional override)",
        "model_label": "🤖 Gemini Model",
        "facility_label": "🏭 Facility Name",
        "doc_label": "📄 Document / SOP No.",
        "scope_label": "📋 Schedule M Scope",
        "hero_sub": "Actionable Schedule M gap triage, ranked pillar deficits, RPN SLA queues & boardroom exports.",
        "presets_head": "⚡ Quick Simulation Presets",
        "preset_faulty": "🔴 Faulty SOP (High Risk)",
        "preset_partial": "🟠 Partial SOP (Medium Risk)",
        "preset_compliant": "🟢 Compliant SOP (Audit Ready)",
        "ingestion_head": "📡 SOP Ingestion Console",
        "upload_label": "Upload SOP / BMR / Checklist (PDF)",
        "pdf_extracted": "Extracted {count} characters from {name}",
        "pdf_no_text": "No selectable text found in the PDF. Please paste the text manually.",
        "pdf_error": "PDF read error",
        "sop_area_label": "Active SOP / Document Payload",
        "scan_btn": "🚀 INITIATE AI COMPLIANCE SCAN",
        "missing_gemini": "Gemini API key is missing. Set GEMINI_API_KEY in Streamlit Secrets or sidebar.",
        "empty_sop": "Enter SOP text or upload a PDF to initiate the scan.",
        "saved_toast": "Audit saved to your private vault.",
        "save_error": "Scan completed, but failed to save to vault",
        "scan_error": "Scan error",
        "no_gaps": "No GMP gaps identified.",
        "download_pdf": "📄 Download Boardroom Audit Report (PDF)",
        "download_summary_md": "📝 Download Final Summary Report (Markdown)",
        "summary_head": "📌 Final Summary Report",
        "inspector_head": "🕵️ AI CDSCO Inspector (Live Q&A)",
        "inspector_sub": "Ask questions on Revised Schedule M (2023), ICH Q9, ALCOA+, or your active audit report.",
        "inspector_mode_label": "Inspector Reply Language",
        "inspector_placeholder": "Ask in English, Hindi, or Hinglish (e.g., Quarantine cage rules kya hain?)",
        "history_head": "🕒 Past Audits History",
        "history_empty": "No past audits found yet. Complete a scan above to build your history.",
        "history_search": "Filter by Facility or Document ID",
        "history_risk": "Filter by Risk Level",
        "history_select": "Select an Audit Record",
        "history_load": "📂 Load Into Report View",
        "history_delete": "🗑️ Delete Record",
        "scan_progress": "NEURAL GMP AUDIT IN PROGRESS",
        "scan_eval": "Evaluating <strong>{sop}</strong> against Revised Schedule M (2023) &amp; ICH Q9...",
    },
    "हिन्दी (Hindi)": {
        "lang_label": "🌐 भाषा केंद्र",
        "auth_title": "RegiComp लॉगिन",
        "auth_sub": "प्रत्येक उपयोगकर्ता का ऑडिट इतिहास और CAPA डेटा Row Level Security के साथ सुरक्षित रहता है।",
        "login_tab": "🔐 लॉगिन",
        "signup_tab": "✨ नया खाता बनाएं",
        "email_label": "ईमेल",
        "password_label": "पासवर्ड",
        "password_new_label": "पासवर्ड (न्यूनतम 6 अक्षर)",
        "sign_in_btn": "साइन इन करें",
        "create_acc_btn": "निजी खाता बनाएं",
        "signup_success": "खाता बन गया है। ईमेल सत्यापित करके लॉगिन करें।",
        "login_failed": "लॉगिन विफल",
        "signup_failed": "साइन अप विफल",
        "missing_supabase": "Supabase सीक्रेट्स उपलब्ध नहीं हैं।",
        "logout_btn": "🚪 लॉगआउट",
        "control_panel": "⚙️ ऑडिट कंट्रोल पैनल",
        "api_key_label": "🔑 Gemini API कुंजी (वैकल्पिक)",
        "model_label": "🤖 Gemini मॉडल",
        "facility_label": "🏭 सुविधा का नाम",
        "doc_label": "📄 दस्तावेज़ / SOP क्रमांक",
        "scope_label": "📋 शेड्यूल M दायरा",
        "hero_sub": "शेड्यूल M गैप विश्लेषण, प्राथमिकता पिलर्स, RPN SLA कतार और बोर्डरूम PDF रिपोर्ट।",
        "presets_head": "⚡ त्वरित सिमुलेशन प्रीसेट",
        "preset_faulty": "🔴 त्रुटिपूर्ण SOP (उच्च जोखिम)",
        "preset_partial": "🟠 आंशिक SOP (मध्यम जोखिम)",
        "preset_compliant": "🟢 अनुपालन SOP (ऑडिट के लिए तैयार)",
        "ingestion_head": "📡 SOP इनजेशन कंसोल",
        "upload_label": "SOP / BMR / चेकलिस्ट अपलोड करें (PDF)",
        "pdf_extracted": "{name} से {count} अक्षर निकाले गए",
        "pdf_no_text": "PDF में चयन योग्य टेक्स्ट नहीं मिला।",
        "pdf_error": "PDF पढ़ने में त्रुटि",
        "sop_area_label": "सक्रिय SOP / दस्तावेज़ टेक्स्ट",
        "scan_btn": "🚀 AI अनुपालन स्कैन शुरू करें",
        "missing_gemini": "Gemini API कुंजी उपलब्ध नहीं है।",
        "empty_sop": "स्कैन शुरू करने के लिए SOP टेक्स्ट दर्ज करें या PDF अपलोड करें।",
        "saved_toast": "ऑडिट आपके निजी वॉल्ट में सहेजा गया।",
        "save_error": "स्कैन पूरा हुआ, लेकिन वॉल्ट में सहेजने में त्रुटि हुई",
        "scan_error": "स्कैन त्रुटि",
        "no_gaps": "कोई GMP कमी नहीं मिली।",
        "download_pdf": "📄 बोर्डरूम ऑडिट रिपोर्ट डाउनलोड करें (PDF)",
        "download_summary_md": "📝 अंतिम सारांश रिपोर्ट डाउनलोड करें (Markdown)",
        "summary_head": "📌 अंतिम सारांश रिपोर्ट",
        "inspector_head": "🕵️ AI CDSCO इंस्पेक्टर (लाइव प्रश्नोत्तरी)",
        "inspector_sub": "संशोधित शेड्यूल M (2023), ICH Q9, ALCOA+ या अपनी वर्तमान ऑडिट रिपोर्ट के बारे में पूछें।",
        "inspector_mode_label": "इंस्पेक्टर की उत्तर भाषा",
        "inspector_placeholder": "English, Hindi या Hinglish में पूछें (जैसे: Quarantine cage rules kya hain?)",
        "history_head": "🕒 पिछले ऑडिट का इतिहास",
        "history_empty": "अभी तक कोई पिछला ऑडिट नहीं मिला है।",
        "history_search": "सुविधा या दस्तावेज़ ID से खोजें",
        "history_risk": "जोखिम स्तर से फ़िल्टर करें",
        "history_select": "ऑडिट रिकॉर्ड चुनें",
        "history_load": "📂 रिपोर्ट व्यू में लोड करें",
        "history_delete": "🗑️ रिकॉर्ड हटाएं",
        "scan_progress": "AI GMP ऑडिट प्रगति पर है",
        "scan_eval": "संशोधित शेड्यूल M (2023) और ICH Q9 के विरुद्ध <strong>{sop}</strong> का मूल्यांकन हो रहा है...",
    },
    "मराठी (Marathi)": {
        "lang_label": "🌐 भाषा केंद्र",
        "auth_title": "RegiComp लॉगिन",
        "auth_sub": "प्रत्येक वापरकर्त्याचा ऑडिट इतिहास आणि CAPA नोंदी Row Level Security सह खाजगी राहतात.",
        "login_tab": "🔐 लॉगिन",
        "signup_tab": "✨ नवीन खाते तयार करा",
        "email_label": "ईमेल",
        "password_label": "पासवर्ड",
        "password_new_label": "पासवर्ड (किमान 6 अक्षरे)",
        "sign_in_btn": "साइन इन करा",
        "create_acc_btn": "खाजगी खाते तयार करा",
        "signup_success": "खाते तयार झाले आहे. ईमेल सत्यापित करून लॉगिन करा.",
        "login_failed": "लॉगिन अयशस्वी",
        "signup_failed": "साइन अप अयशस्वी",
        "missing_supabase": "Supabase सीक्रेट्स नाहीत.",
        "logout_btn": "🚪 लॉगआउट",
        "control_panel": "⚙️ ऑडिट कंट्रोल पॅनेल",
        "api_key_label": "🔑 Gemini API की (पर्यायी)",
        "model_label": "🤖 Gemini मॉडेल",
        "facility_label": "🏭 सुविधेचे नाव",
        "doc_label": "📄 दस्तऐवज / SOP क्रमांक",
        "scope_label": "📋 शेड्यूल M व्याप्ती",
        "hero_sub": "शेड्यूल M गॅप विश्लेषण, रँक केलेले पिलर्स, RPN SLA रांगा आणि PDF अहवाल.",
        "presets_head": "⚡ जलद सिम्युलेशन प्रीसेट",
        "preset_faulty": "🔴 सदोष SOP (उच्च धोका)",
        "preset_partial": "🟠 आंशिक SOP (मध्यम धोका)",
        "preset_compliant": "🟢 सुसंगत SOP (ऑडिटसाठी तयार)",
        "ingestion_head": "📡 SOP इनजेशन कंसोल",
        "upload_label": "SOP / BMR / चेकलिस्ट अपलोड करा (PDF)",
        "pdf_extracted": "{name} मधून {count} अक्षरे काढली गेली",
        "pdf_no_text": "PDF मध्ये निवडता येणारा मजकूर आढळला नाही.",
        "pdf_error": "PDF वाचताना त्रुटी",
        "sop_area_label": "सक्रिय SOP / दस्तऐवज मजकूर",
        "scan_btn": "🚀 AI अनुपालन स्कॅन सुरू करा",
        "missing_gemini": "Gemini API की नाही.",
        "empty_sop": "स्कॅन सुरू करण्यासाठी SOP मजकूर टाका किंवा PDF अपलोड करा.",
        "saved_toast": "ऑडिट खाजगी वॉल्टमध्ये सेव्ह झाले.",
        "save_error": "स्कॅन पूर्ण झाले, पण वॉल्टमध्ये सेव्ह करता आले नाही",
        "scan_error": "स्कॅन त्रुटी",
        "no_gaps": "कोणतीही GMP त्रुटी आढळली नाही.",
        "download_pdf": "📄 बोर्डरूम ऑडिट अहवाल डाउनलोड करा (PDF)",
        "download_summary_md": "📝 अंतिम सारांश अहवाल डाउनलोड करा (Markdown)",
        "summary_head": "📌 अंतिम सारांश अहवाल",
        "inspector_head": "🕵️ AI CDSCO निरीक्षक (थेट प्रश्नोत्तरी)",
        "inspector_sub": "सुधारित शेड्यूल M (2023), ICH Q9, ALCOA+ किंवा तुमच्या ऑडिट अहवालाबाबत विचारा.",
        "inspector_mode_label": "निरीक्षकाची उत्तर भाषा",
        "inspector_placeholder": "English, Hindi किंवा Hinglish मध्ये विचारा (उदा: Quarantine cage rules kya hain?)",
        "history_head": "🕒 मागील ऑडिट इतिहास",
        "history_empty": "अद्याप कोणतेही मागील ऑडिट आढळलेले नाही.",
        "history_search": "सुविधा किंवा दस्तऐवज ID शोधा",
        "history_risk": "जोखीम स्तरानुसार फिल्टर करा",
        "history_select": "ऑडिट रेकॉर्ड निवडा",
        "history_load": "📂 अहवालामध्ये लोड करा",
        "history_delete": "🗑️ रेकॉर्ड हटवा",
        "scan_progress": "AI GMP ऑडिट सुरू आहे",
        "scan_eval": "सुधारित शेड्यूल M (2023) आणि ICH Q9 नुसार <strong>{sop}</strong> तपासले जात आहे...",
    },
}

if "ui_lang" not in st.session_state:
    st.session_state.ui_lang = "English"


def t(key: str, **kwargs) -> str:
    lang_dict = LANGUAGES.get(st.session_state.ui_lang, LANGUAGES["English"])
    template = lang_dict.get(key, LANGUAGES["English"].get(key, key))
    return template.format(**kwargs) if kwargs else template


st.markdown(
    """
    <style>
    @keyframes haloSpin { from { transform: rotate(0deg); } to { transform: rotate(360deg); } }
    @keyframes pulseDot { 0%, 100% { opacity: 1; transform: scale(1); } 50% { opacity: 0.45; transform: scale(0.85); } }
    @keyframes scanSweep { 0% { transform: translateX(-110%); } 100% { transform: translateX(260%); } }

    html, body, .stApp, [data-testid="stAppViewContainer"], .main, section.main {
        overscroll-behavior-y: contain !important;
        -webkit-overflow-scrolling: touch !important;
        touch-action: pan-y pinch-zoom !important;
        background-color: #090608 !important;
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
        padding-bottom: 4.5rem !important;
        max-width: 1180px;
    }
    div[data-testid="stPopover"] {
        position: fixed !important;
        top: 68px !important;
        right: 14px !important;
        bottom: auto !important;
        z-index: 100001 !important;
        width: auto !important;
    }
    div[data-testid="stPopover"] > button {
        border-radius: 999px !important;
        width: 44px !important;
        height: 44px !important;
        padding: 0 !important;
        background: rgba(24, 14, 20, 0.96) !important;
        border: 1.5px solid rgba(251, 113, 133, 0.85) !important;
        color: #FFF5F5 !important;
        box-shadow: 0 8px 24px rgba(0, 0, 0, 0.75) !important;
    }
    .rc-hud-bar { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px; padding: 9px 16px; margin-top: 4px; margin-bottom: 14px; border-radius: 12px; background: rgba(20, 12, 16, 0.9); border: 1px solid rgba(251, 113, 133, 0.28); font-size: 11.5px; letter-spacing: 0.07em; text-transform: uppercase; color: #E2CECA; }
    .rc-status-dot { display: inline-block; width: 8px; height: 8px; border-radius: 999px; background: #FB7185; box-shadow: 0 0 12px #FB7185; margin-right: 8px; animation: pulseDot 2s ease-in-out infinite; }
    .hero-card { position: relative; overflow: hidden; display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 20px; background: linear-gradient(135deg, rgba(24, 14, 20, 0.96) 0%, rgba(42, 14, 25, 0.94) 55%, rgba(15, 8, 12, 0.98) 100%); border: 1px solid rgba(251, 113, 133, 0.42); border-radius: 20px; padding: 22px 24px; margin-bottom: 16px; box-shadow: 0 20px 50px rgba(0, 0, 0, 0.6); }
    .hero-card::before { content: ""; position: absolute; top: 0; left: 0; right: 0; height: 2px; background: linear-gradient(90deg, transparent, #E11D48, #FDA4AF, #FB7185, transparent); }
    .hero-corner-tl, .hero-corner-br { position: absolute; width: 16px; height: 16px; pointer-events: none; }
    .hero-corner-tl { top: 10px; left: 10px; border-top: 2px solid #FB7185; border-left: 2px solid #FB7185; }
    .hero-corner-br { bottom: 10px; right: 10px; border-bottom: 2px solid #FB7185; border-right: 2px solid #FB7185; }
    .hero-copy { flex: 1 1 320px; min-width: 0; }
    .hero-pill { display: inline-block; background: rgba(251, 113, 133, 0.14); border: 1px solid rgba(251, 113, 133, 0.78); color: #FDA4AF; font-size: 10.5px; font-weight: 700; letter-spacing: 0.08em; padding: 4px 12px; border-radius: 999px; margin-bottom: 10px; }
    .hero-title { margin: 0; font-size: clamp(21px, 3.2vw, 32px); line-height: 1.2; font-weight: 800; background: linear-gradient(90deg, #FFFFFF 0%, #FFE4E6 55%, #FDA4AF 100%); -webkit-background-clip: text; -webkit-text-fill-color: transparent; }
    .hero-sub { margin: 9px 0 0; color: #E2CECA; font-size: 13.5px; line-height: 1.5; }
    .hero-orbit-wrap { position: relative; flex: 0 0 132px; width: 132px; height: 132px; display: flex; align-items: center; justify-content: center; }
    .hero-orbit-ring { position: absolute; inset: 0; border-radius: 999px; border: 2px dashed rgba(251, 113, 133, 0.65); animation: haloSpin 18s linear infinite; }
    .hero-photo { width: 114px; height: 114px; border-radius: 999px; overflow: hidden; border: 2px solid #FB7185; background: #120B0E; }
    .hero-photo img { width: 100%; height: 100%; object-fit: cover; border-radius: 999px; display: block; }
    .rc-strip { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; margin-bottom: 18px; }
    .rc-chip { background: linear-gradient(180deg, rgba(26, 16, 22, 0.94) 0%, rgba(16, 10, 13, 0.97) 100%); border: 1px solid rgba(251, 113, 133, 0.24); border-left: 3px solid #FB7185; border-radius: 12px; padding: 12px 14px; min-width: 0; }
    .rc-chip-label { font-size: 10.5px; text-transform: uppercase; letter-spacing: 0.06em; color: #CBB5B0; line-height: 1.25; }
    .rc-chip-val { font-size: 13.5px; font-weight: 700; color: #FFF5F5; margin-top: 5px; white-space: normal; overflow-wrap: anywhere; line-height: 1.35; }
    @media (min-width: 960px) { .rc-strip { grid-template-columns: repeat(4, minmax(0, 1fr)); } }
    .rc-section-head { display: flex; align-items: center; gap: 8px; font-size: 12.5px; font-weight: 700; letter-spacing: 0.08em; text-transform: uppercase; color: #FDA4AF; margin: 14px 0 8px; }
    .rc-verdict { border-radius: 16px; padding: 16px 20px; margin-bottom: 14px; border: 1px solid rgba(251, 113, 133, 0.45); background: linear-gradient(135deg, rgba(64, 14, 28, 0.92) 0%, rgba(20, 11, 16, 0.97) 100%); }
    .rc-verdict.warn { border-color: rgba(245, 158, 11, 0.55); background: linear-gradient(135deg, rgba(58, 36, 12, 0.88) 0%, rgba(20, 13, 14, 0.97) 100%); }
    .rc-verdict.ok { border-color: rgba(52, 211, 153, 0.55); background: linear-gradient(135deg, rgba(12, 54, 41, 0.88) 0%, rgba(14, 19, 17, 0.97) 100%); }
    .rc-verdict-title { font-size: 15px; font-weight: 800; letter-spacing: 0.05em; color: #FFF5F5; }
    .rc-verdict-sub { font-size: 13px; color: #E2CECA; margin-top: 5px; line-height: 1.45; }
    .rc-panel { background: linear-gradient(180deg, rgba(26, 16, 22, 0.9) 0%, rgba(18, 10, 14, 0.94) 100%); border: 1px solid rgba(251, 113, 133, 0.24); border-radius: 16px; padding: 16px 20px; margin-bottom: 14px; }
    .rc-summary-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px; margin: 10px 0 14px; }
    @media (max-width: 768px) { .rc-summary-grid { grid-template-columns: 1fr; } }
    .rc-summary-box { background: rgba(16, 9, 13, 0.94); border: 1px solid rgba(251, 113, 133, 0.28); border-radius: 12px; padding: 12px 14px; }
    .rc-auth-card { max-width: 480px; margin: 24px auto 14px auto; padding: 22px 24px; border-radius: 18px; background: linear-gradient(135deg, rgba(28, 14, 21, 0.97) 0%, rgba(15, 8, 12, 0.99) 100%); border: 1px solid rgba(251, 113, 133, 0.45); box-shadow: 0 20px 50px rgba(0, 0, 0, 0.65); text-align: center; }
    .rc-auth-title { margin: 8px 0 6px; font-size: clamp(20px, 4.2vw, 28px); font-weight: 800; letter-spacing: -0.015em; line-height: 1.2; color: #FFF5F5; white-space: nowrap; }
    .rc-auth-divider { width: 56px; height: 2px; margin: 8px auto 10px; border-radius: 999px; background: linear-gradient(90deg, transparent, #FB7185, transparent); }
    .rc-scan-hud { position: relative; overflow: hidden; margin-top: 12px; margin-bottom: 14px; padding: 15px 18px; border-radius: 15px; background: linear-gradient(135deg, rgba(34, 13, 22, 0.96) 0%, rgba(16, 9, 13, 0.98) 100%); border: 1px solid rgba(251, 113, 133, 0.55); }
    .rc-scan-top { display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap; }
    .rc-scan-title { display: flex; align-items: center; gap: 10px; font-size: 13px; font-weight: 800; color: #FFF5F5; }
    .rc-scan-ring { width: 16px; height: 16px; border-radius: 999px; border: 2.5px solid rgba(253, 164, 175, 0.25); border-top-color: #FB7185; animation: haloSpin 0.85s linear infinite; }
    .rc-scan-model { font-size: 10.5px; font-weight: 700; color: #FDA4AF; padding: 3px 10px; border-radius: 999px; background: rgba(225, 29, 72, 0.22); border: 1px solid rgba(251, 113, 133, 0.55); }
    .rc-scan-stages { display: flex; flex-wrap: wrap; gap: 7px; margin-top: 10px; }
    .rc-scan-stage { font-size: 10px; font-weight: 700; padding: 3px 9px; border-radius: 8px; color: #E2CECA; background: rgba(255, 245, 245, 0.05); border: 1px solid rgba(251, 113, 133, 0.22); }
    .rc-scan-stage.active { color: #FFF5F5; background: rgba(225, 29, 72, 0.28); border-color: #FB7185; }
    .rc-scan-track { position: relative; overflow: hidden; height: 5px; margin-top: 12px; border-radius: 999px; background: rgba(255, 245, 245, 0.08); }
    .rc-scan-sweep { position: absolute; top: 0; bottom: 0; width: 45%; border-radius: 999px; background: linear-gradient(90deg, transparent, #E11D48, #FB7185, #FDA4AF, transparent); animation: scanSweep 1.6s ease-in-out infinite; }
    .rc-pillar-list { display: flex; flex-direction: column; gap: 10px; }
    .rc-pillar-row { background: linear-gradient(145deg, rgba(28, 15, 22, 0.96) 0%, rgba(15, 9, 13, 0.98) 100%); border: 1px solid rgba(251, 113, 133, 0.24); border-radius: 14px; padding: 12px 15px; }
    .rc-pillar-head { display: flex; align-items: center; justify-content: space-between; gap: 8px; flex-wrap: wrap; margin-bottom: 7px; }
    .rc-pillar-name { font-size: 13px; font-weight: 700; color: #FFF5F5; }
    .rc-pillar-stats { display: flex; align-items: center; gap: 8px; font-size: 12px; font-variant-numeric: tabular-nums; }
    .rc-delta-neg { color: #FDA4AF; font-weight: 700; }
    .rc-delta-pos { color: #6EE7B7; font-weight: 700; }
    .rc-track { position: relative; width: 100%; height: 9px; border-radius: 999px; background: rgba(255, 245, 245, 0.08); overflow: hidden; }
    .rc-fill-crit { height: 100%; border-radius: 999px; background: linear-gradient(90deg, #9F1239 0%, #E11D48 55%, #FB7185 100%); }
    .rc-fill-warn { height: 100%; border-radius: 999px; background: linear-gradient(90deg, #B45309 0%, #F59E0B 65%, #FCD34D 100%); }
    .rc-fill-ok { height: 100%; border-radius: 999px; background: linear-gradient(90deg, #047857 0%, #10B981 65%, #6EE7B7 100%); }
    .rc-finding-card { background: linear-gradient(135deg, rgba(28, 16, 22, 0.95) 0%, rgba(17, 10, 14, 0.98) 100%); border: 1px solid rgba(251, 113, 133, 0.25); border-left: 4px solid #FB7185; border-radius: 14px; padding: 15px 18px; margin-bottom: 12px; }
    .rc-badge-crit, .rc-badge-med, .rc-badge-low { display: inline-block; padding: 3px 10px; border-radius: 999px; font-size: 10.5px; font-weight: 700; }
    .rc-badge-crit { background: rgba(225, 29, 72, 0.24); border: 1px solid #FB7185; color: #FDA4AF; }
    .rc-badge-med { background: rgba(245, 158, 11, 0.16); border: 1px solid #F59E0B; color: #FCD34D; }
    .rc-badge-low { background: rgba(16, 185, 129, 0.16); border: 1px solid #34D399; color: #6EE7B7; }
    .rc-meta-pill { display: inline-block; margin-top: 6px; margin-right: 6px; padding: 2px 8px; border-radius: 7px; font-size: 11px; color: #E2CECA; background: rgba(255, 245, 245, 0.06); border: 1px solid rgba(251, 113, 133, 0.22); }
    [data-testid="stFileUploaderDropzone"] { background: linear-gradient(180deg, #191016 0%, #120B0E 100%) !important; border: 1.5px dashed rgba(251, 113, 133, 0.48) !important; border-radius: 14px !important; }
    .stTextArea textarea { background-color: #130B10 !important; border: 1px solid rgba(251, 113, 133, 0.28) !important; border-radius: 14px !important; color: #FFF5F5 !important; }
    .stButton > button { border-radius: 12px !important; border: 1px solid rgba(251, 113, 133, 0.3) !important; background: rgba(28, 17, 23, 0.9) !important; color: #FFF5F5 !important; font-weight: 600 !important; }
    .stButton > button[kind="primary"] { background: linear-gradient(135deg, #BE123C 0%, #E11D48 52%, #FB7185 100%) !important; color: #FFF5F5 !important; border: 1px solid rgba(255, 245, 245, 0.22) !important; border-radius: 14px !important; font-weight: 700 !important; padding: 0.72rem 1.2rem !important; }
    div[data-testid="stMetric"] { background: linear-gradient(180deg, #1B1117 0%, #130B10 100%); border: 1px solid rgba(251, 113, 133, 0.28); border-radius: 14px; padding: 14px 16px; }
    </style>
    """,
    unsafe_allow_html=True,
)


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


def render_language_selector(key_suffix: str = "corner"):
    lang_keys = list(LANGUAGES.keys())
    idx = lang_keys.index(st.session_state.ui_lang) if st.session_state.ui_lang in lang_keys else 0
    with st.popover("🌐", help=t("lang_label")):
        chosen = st.selectbox(t("lang_label"), lang_keys, index=idx, key=f"lang_select_{key_suffix}")
        if chosen != st.session_state.ui_lang:
            st.session_state.ui_lang = chosen
            st.rerun()


def render_auth_gate():
    st.markdown(
        f"""
        <div class="rc-auth-card">
            <div class="hero-pill">REGICOMP • PRIVATE VAULT</div>
            <h2 class="rc-auth-title">{t("auth_title")}</h2>
            <div class="rc-auth-divider"></div>
            <p style="margin:0;color:#D6C1BD;font-size:13px;line-height:1.5;">{t("auth_sub")}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    client = get_supabase_client()
    if client is None:
        st.error(t("missing_supabase"))
        render_language_selector("auth_err")
        st.stop()

    _, center, _ = st.columns([1, 1.8, 1])
    with center:
        tab_login, tab_signup = st.tabs([t("login_tab"), t("signup_tab")])
        with tab_login:
            with st.form("rc_login_form"):
                email = st.text_input(t("email_label"), placeholder="auditor@company.com")
                password = st.text_input(t("password_label"), type="password", placeholder="••••••••")
                if st.form_submit_button(t("sign_in_btn"), type="primary", width="stretch"):
                    try:
                        res = client.auth.sign_in_with_password({"email": email.strip(), "password": password})
                        st.session_state.auth_session = res.session
                        st.session_state.last_report = None
                        st.rerun()
                    except Exception as exc:
                        st.error(f"{t('login_failed')}: {exc}")
        with tab_signup:
            with st.form("rc_signup_form"):
                su_email = st.text_input(t("email_label"), key="rc_su_email", placeholder="newuser@company.com")
                su_pass = st.text_input(t("password_new_label"), type="password", key="rc_su_pass")
                if st.form_submit_button(t("create_acc_btn"), width="stretch"):
                    try:
                        res = client.auth.sign_up({"email": su_email.strip(), "password": su_pass})
                        if res.session:
                            st.session_state.auth_session = res.session
                            st.session_state.last_report = None
                            st.rerun()
                        st.success(t("signup_success"))
                    except Exception as exc:
                        st.error(f"{t('signup_failed')}: {exc}")
    render_language_selector("auth")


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
        authed_db.table("audit_records").insert(
            {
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
            }
        ).execute()
        return True, t("saved_toast")
    except Exception as exc:
        return False, str(exc)


def load_my_audit_records(authed_db) -> list[dict]:
    try:
        resp = (
            authed_db.table("audit_records")
            .select("id, facility_name, document_id, risk_level, rpn_score, summary_json, created_at")
            .order("created_at", desc=True)
            .limit(100)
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
        f'<div class="rc-scan-top"><div class="rc-scan-title"><span class="rc-scan-ring"></span><span>{t("scan_progress")}</span></div>'
        f'<span class="rc-scan-model">{model_name.upper()}</span></div>'
        f'<div style="font-size:12px;color:#E2CECA;margin-top:6px;">{t("scan_eval", sop=sop_label)}</div>'
        f'<div class="rc-scan-stages"><span class="rc-scan-stage active">01 PARSING SOP</span><span class="rc-scan-stage active">02 ICH Q9 RPN</span><span class="rc-scan-stage">03 CAPA MATRIX</span></div>'
        f'<div class="rc-scan-track"><div class="rc-scan-sweep"></div></div></div>'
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
            f'<div class="rc-pillar-row"><div class="rc-pillar-head"><span class="rc-pillar-name">{label}</span>'
            f'<span class="rc-pillar-stats">{delta_html}<strong>{score}/100</strong><span class="{badge_cls}">{badge_txt}</span></span></div>'
            f'<div class="rc-track"><div class="{fill_cls}" style="width: {score}%;"></div></div></div>'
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


def ask_cdsco_inspector(
    api_key: str,
    model_name: str,
    question: str,
    ui_lang: str,
    reply_mode: str,
    facility_name: str,
    sop_no: str,
    report_obj: ComplianceReport | None = None,
) -> str:
    client = genai.Client(api_key=api_key)
    report_context = "No active scan report loaded yet."
    if report_obj is not None:
        gap_lines = [
            f"- [{g.clause_ref}] RPN={g.severity * g.occurrence * g.detection}: {g.observation}"
            for g in report_obj.findings[:6]
        ]
        report_context = (
            f"Active Audit Score: {report_obj.overall_compliance_score}/100 ({report_obj.risk_classification})\n"
            f"Summary: {report_obj.executive_summary}\n"
            f"Key Gaps:\n" + ("\n".join(gap_lines) if gap_lines else "None")
        )

    if reply_mode.startswith("Auto"):
        lang_rule = (
            "Detect the user's language and script from their latest query and reply in the EXACT same style:\n"
            "- Romanized Hindi/Urdu words mixed with English (e.g. 'kya hai', 'kaise karein', 'rules batao') -> reply in Hinglish (Latin script).\n"
            "- Devanagari Hindi -> reply in Hindi (Devanagari).\n"
            "- English -> reply in English.\n"
            f"If the query is ambiguous or short, default to {ui_lang}."
        )
    elif reply_mode == "Hinglish":
        lang_rule = (
            "Reply strictly in natural Hinglish (Roman/Latin script, conversational Indian pharma tone, "
            "keeping technical terms like SOP, CAPA, RPN, ALCOA+, Quarantine in English)."
        )
    else:
        lang_rule = f"Reply strictly in {reply_mode}."

    prompt = f"""You are a senior CDSCO Drug Inspector and Revised Schedule M (2023) / ICH Q9 / ALCOA+ GMP expert in India.
{lang_rule}
Be clear, practical, structured, and direct. Do not invent exact clause numbers if uncertain.

Facility: {facility_name}
Document / SOP No.: {sop_no}
Audit Context:
{report_context}

User Query:
{question}
"""
    response = client.models.generate_content(
        model=model_name,
        contents=prompt,
        config=types.GenerateContentConfig(temperature=0.3),
    )
    return response.text or "No response generated."


def build_summary_markdown(
    report: ComplianceReport,
    facility_name: str,
    sop_no: str,
    scope: str,
    rpn_rows: list,
) -> str:
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    peak_rpn = max((r["RPN"] for r in rpn_rows), default=0)
    crit_count = sum(1 for r in rpn_rows if r["RPN"] >= 200)
    mod_count = sum(1 for r in rpn_rows if 80 <= r["RPN"] < 200)
    low_count = sum(1 for r in rpn_rows if r["RPN"] < 80)

    pillars_table = "\n".join(
        [
            f"| {name} | {score}/100 | {'PASS' if score >= 80 else ('IMPROVE' if score >= 50 else 'HOLD')} |"
            for name, score in [
                ("QMS & ICH Q9", report.pillar_scores.quality_management_qrm),
                ("Premises & Contamination", report.pillar_scores.premises_contamination_control),
                ("Storage & Warehouse", report.pillar_scores.storage_warehouse_controls),
                ("Equipment & Calibration", report.pillar_scores.equipment_calibration),
                ("Documentation (ALCOA+)", report.pillar_scores.documentation_data_integrity),
                ("Personnel & IPM", report.pillar_scores.personnel_hygiene_pest_control),
            ]
        ]
    )

    top_actions = "\n".join(
        [
            f"- **{row['Clause']}** (RPN {row['RPN']} | {row['SLA']} | {row['Owner']}): {row['CAPA Recommendation']}"
            for row in sorted(rpn_rows, key=lambda x: x["RPN"], reverse=True)[:5]
        ]
    ) or "- No critical CAPA items identified."

    return f"""# RegiComp Final Summary Report

- **Facility:** {facility_name}
- **Document / SOP:** {sop_no}
- **Scope:** {scope}
- **Generated:** {timestamp}
- **Compliance Score:** {report.overall_compliance_score}%
- **Risk Classification:** {report.risk_classification}
- **Peak RPN:** {peak_rpn} (Critical: {crit_count}, Moderate: {mod_count}, Low: {low_count})

## Executive Summary
{report.executive_summary}

## Pillar Readiness Table
| Regulatory Pillar | Score | Status |
| --- | --- | --- |
{pillars_table}

## Immediate CAPA Priorities
{top_actions}
"""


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


def _build_pdf_charts(report: ComplianceReport, rpn_rows: list) -> tuple[bytes, bytes]:
    pillars = [
        ("QMS & ICH Q9", report.pillar_scores.quality_management_qrm),
        ("Premises & Contam.", report.pillar_scores.premises_contamination_control),
        ("Storage & WH", report.pillar_scores.storage_warehouse_controls),
        ("Equipment & Cal.", report.pillar_scores.equipment_calibration),
        ("Docs (ALCOA+)", report.pillar_scores.documentation_data_integrity),
        ("Personnel & IPM", report.pillar_scores.personnel_hygiene_pest_control),
    ]
    labels = [p[0] for p in pillars][::-1]
    scores = [p[1] for p in pillars][::-1]
    colors = ["#E11D48" if s < 50 else ("#F59E0B" if s < 80 else "#10B981") for s in scores]

    fig, ax = plt.subplots(figsize=(6.4, 2.4), dpi=180)
    fig.patch.set_facecolor("#120A0E")
    ax.set_facecolor("#1B1016")
    bars = ax.barh(labels, scores, color=colors, height=0.58)
    ax.axvline(80, color="#FDA4AF", linestyle="--", linewidth=1.1, label="80% GMP Target")
    ax.set_xlim(0, 108)
    ax.tick_params(colors="#FFF5F5", labelsize=8)
    for sp in ["top", "right"]:
        ax.spines[sp].set_visible(False)
    for sp in ["bottom", "left"]:
        ax.spines[sp].set_color("#4A2230")
    for bar, val in zip(bars, scores):
        ax.text(
            val + 2,
            bar.get_y() + bar.get_height() / 2,
            f"{val}%",
            va="center",
            color="#FFF5F5",
            fontsize=8,
            fontweight="bold",
        )
    ax.set_title("Schedule M Pillar Readiness vs Target", color="#FDA4AF", fontsize=10, fontweight="bold", loc="left")
    ax.legend(
        loc="lower right",
        facecolor="#120A0E",
        edgecolor="#4A2230",
        labelcolor="#FFF5F5",
        fontsize=7.5,
    )
    plt.tight_layout()
    buf_p = io.BytesIO()
    fig.savefig(buf_p, format="png", facecolor=fig.get_facecolor())
    plt.close(fig)

    top_rpn = sorted(rpn_rows, key=lambda x: x["RPN"], reverse=True)[:5] if rpn_rows else []
    r_labels = [r["Clause"][:20] for r in top_rpn][::-1] or ["No Gaps"]
    r_vals = [r["RPN"] for r in top_rpn][::-1] or [0]
    r_colors = ["#E11D48" if v >= 200 else ("#F59E0B" if v >= 80 else "#10B981") for v in r_vals]

    fig2, ax2 = plt.subplots(figsize=(6.4, 2.1), dpi=180)
    fig2.patch.set_facecolor("#120A0E")
    ax2.set_facecolor("#1B1016")
    bars2 = ax2.barh(r_labels, r_vals, color=r_colors, height=0.55)
    ax2.set_xlim(0, max(r_vals + [100]) * 1.2)
    ax2.tick_params(colors="#FFF5F5", labelsize=8)
    for sp in ["top", "right"]:
        ax2.spines[sp].set_visible(False)
    for sp in ["bottom", "left"]:
        ax2.spines[sp].set_color("#4A2230")
    for bar, val in zip(bars2, r_vals):
        ax2.text(
            val + max(r_vals + [10]) * 0.02,
            bar.get_y() + bar.get_height() / 2,
            f"{val}",
            va="center",
            color="#FFF5F5",
            fontsize=8,
            fontweight="bold",
        )
    ax2.set_title(
        "Highest ICH Q9 Risk Priority Numbers (S x O x D)",
        color="#FDA4AF",
        fontsize=10,
        fontweight="bold",
        loc="left",
    )
    plt.tight_layout()
    buf_r = io.BytesIO()
    fig2.savefig(buf_r, format="png", facecolor=fig2.get_facecolor())
    plt.close(fig2)
    return buf_p.getvalue(), buf_r.getvalue()


def _draw_capa_flowchart(pdf: FPDF) -> None:
    pdf.set_font("Helvetica", "B", 11)
    pdf.set_text_color(159, 18, 57)
    pdf.cell(0, 7, "CAPA & CDSCO Remediation Workflow", new_x="LMARGIN", new_y="NEXT")

    fig, ax = plt.subplots(figsize=(7.6, 1.3), dpi=180)
    fig.patch.set_facecolor("#FFFFFF")
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 2)
    ax.axis("off")

    steps = [
        ("1. Quarantine", "#9F1239"),
        ("2. Root Cause", "#BE123C"),
        ("3. CAPA Plan", "#D97706"),
        ("4. Verification", "#0F766E"),
        ("5. QA Release", "#047857"),
    ]
    xs = [0.2, 2.2, 4.2, 6.2, 8.2]
    for i, ((label, col), x) in enumerate(zip(steps, xs)):
        ax.add_patch(
            FancyBboxPatch(
                (x, 0.4),
                1.55,
                1.1,
                boxstyle="round,pad=0.08,rounding_size=0.18",
                facecolor=col,
                edgecolor="none",
            )
        )
        ax.text(x + 0.775, 0.95, label, ha="center", va="center", color="#FFFFFF", fontsize=8, fontweight="bold")
        if i < len(steps) - 1:
            ax.add_patch(
                FancyArrowPatch(
                    (x + 1.62, 0.95),
                    (xs[i + 1] - 0.06, 0.95),
                    arrowstyle="->",
                    mutation_scale=12,
                    color="#334155",
                    lw=1.4,
                )
            )

    buf = io.BytesIO()
    fig.savefig(buf, format="png", bbox_inches="tight", pad_inches=0.04)
    plt.close(fig)
    pdf.image(io.BytesIO(buf.getvalue()), x=pdf.l_margin, w=pdf.epw)
    pdf.ln(3)


def build_pdf_report(report: ComplianceReport, facility_name: str, sop_no: str, scope: str) -> bytes:
    rpn_rows = []
    for g in report.findings:
        rpn = g.severity * g.occurrence * g.detection
        sla, owner = sla_and_owner(rpn, g.clause_ref)
        rpn_rows.append(
            {
                "Clause": g.clause_ref,
                "RPN": rpn,
                "SLA": sla,
                "Owner": owner,
                "Gap": g.observation,
                "CAPA": g.capa_recommendation,
            }
        )

    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=14)
    pdf.add_page()

    pdf.set_fill_color(24, 12, 18)
    pdf.rect(0, 0, 210, 38, style="F")
    pdf.set_xy(14, 9)
    pdf.set_font("Helvetica", "B", 16)
    pdf.set_text_color(255, 245, 245)
    pdf.cell(0, 8, "REGICOMP // BOARDROOM GMP AUDIT REPORT", new_x="LMARGIN", new_y="NEXT")
    pdf.set_x(14)
    pdf.set_font("Helvetica", "", 9.5)
    pdf.set_text_color(253, 164, 175)
    pdf.cell(
        0,
        6,
        f"Facility: {_pdf_safe_text(facility_name)}  |  SOP: {_pdf_safe_text(sop_no)}  |  {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        new_x="LMARGIN",
        new_y="NEXT",
    )
    pdf.set_y(44)

    peak_rpn = max((r["RPN"] for r in rpn_rows), default=0)
    holds_24h = sum(1 for r in rpn_rows if r["RPN"] >= 200)
    kpis = [
        ("COMPLIANCE SCORE", f"{report.overall_compliance_score}%"),
        ("RISK LEVEL", report.risk_classification),
        ("PEAK RPN", str(peak_rpn)),
        ("24H HOLDS", str(holds_24h)),
    ]
    col_w = pdf.epw / 4
    for label, val in kpis:
        pdf.set_fill_color(248, 250, 252)
        pdf.set_draw_color(203, 213, 225)
        pdf.cell(col_w, 14, f"{label}: {_pdf_safe_text(val)}", border=1, fill=True, align="C")
    pdf.ln(20)

    pdf.set_font("Helvetica", "B", 11)
    pdf.set_text_color(159, 18, 57)
    pdf.cell(0, 7, "Executive Summary & Scope", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 9.5)
    pdf.set_text_color(30, 41, 59)
    pdf.multi_cell(
        pdf.epw,
        5.2,
        _pdf_safe_text(f"Scope: {scope}\n{report.executive_summary}"),
        new_x="LMARGIN",
        new_y="NEXT",
    )
    pdf.ln(3)

    _draw_capa_flowchart(pdf)

    pillar_png, rpn_png = _build_pdf_charts(report, rpn_rows)
    pdf.image(io.BytesIO(pillar_png), x=pdf.l_margin, w=pdf.epw)
    pdf.ln(2)
    pdf.image(io.BytesIO(rpn_png), x=pdf.l_margin, w=pdf.epw)
    pdf.ln(4)

    pdf.set_font("Helvetica", "B", 11)
    pdf.set_text_color(159, 18, 57)
    pdf.cell(0, 7, "Priority CAPA Matrix Table", new_x="LMARGIN", new_y="NEXT")

    widths = [34, 16, 26, 30, 42, 44]
    headers = ["Clause", "RPN", "SLA", "Owner", "Gap Observation", "CAPA Action"]
    pdf.set_fill_color(159, 18, 57)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 8)
    for w, h in zip(widths, headers):
        pdf.cell(w, 7, h, border=1, fill=True, align="C")
    pdf.ln()

    pdf.set_font("Helvetica", "", 7.8)
    pdf.set_text_color(15, 23, 42)
    for row in sorted(rpn_rows, key=lambda x: x["RPN"], reverse=True):
        vals = [
            _pdf_safe_text(row["Clause"])[:26],
            str(row["RPN"]),
            _pdf_safe_text(row["SLA"]),
            _pdf_safe_text(row["Owner"]),
            _pdf_safe_text(row["Gap"])[:85],
            _pdf_safe_text(row["CAPA"])[:90],
        ]
        row_h = 12
        if pdf.get_y() + row_h > pdf.page_break_trigger:
            pdf.add_page()
        x0, y0 = pdf.get_x(), pdf.get_y()
        for w, v in zip(widths, vals):
            pdf.set_xy(x0, y0)
            pdf.multi_cell(w, row_h / 2, v, border=1)
            x0 += w
        pdf.set_xy(pdf.l_margin, y0 + row_h)

    return bytes(pdf.output())


if "auth_session" not in st.session_state:
    st.session_state.auth_session = None
if "sop_text" not in st.session_state:
    st.session_state.sop_text = FAULTY_SOP
if "last_report" not in st.session_state:
    st.session_state.last_report = None
if "inspector_chat" not in st.session_state:
    st.session_state.inspector_chat = []

if not st.session_state.auth_session:
    render_auth_gate()
    st.stop()

current_user = st.session_state.auth_session.user
authed_db = get_authed_db()

with st.sidebar:
    st.caption(f"👤 {getattr(current_user, 'email', 'Authenticated User')}")
    if st.button(t("logout_btn"), width="stretch"):
        try:
            sb = get_supabase_client()
            if sb:
                sb.auth.sign_out()
        except Exception:
            pass
        st.session_state.auth_session = None
        st.session_state.last_report = None
        st.rerun()
    if st.button("🔄 Reload App", width="stretch"):
        st.rerun()
    st.divider()
    st.subheader(t("control_panel"))
    api_key_override = st.text_input(t("api_key_label"), type="password")
    selected_model = st.selectbox(t("model_label"), MODEL_OPTIONS, index=0)
    facility_name = st.text_input(t("facility_label"), value="Apex Pharma Formulations (Unit-II)")
    sop_no = st.text_input(t("doc_label"), value="SOP-WH-01 (Warehouse Storage)")
    scope = st.selectbox(t("scope_label"), SCOPE_OPTIONS, index=0)

render_language_selector("main_corner")

st.markdown(
    '<div class="rc-hud-bar">'
    '<div><span class="rc-status-dot"></span><strong>REGICOMP // COMMAND CENTER</strong> • CDSCO REVISED SCHEDULE M (2023)</div>'
    f'<div>VAULT: {getattr(current_user, "email", "PRIVATE")}</div>'
    '</div>',
    unsafe_allow_html=True,
)

hero_img_uri = load_hero_image_data_uri("images_1.jpg")
hero_photo_html = (
    f'<div class="hero-orbit-wrap"><div class="hero-orbit-ring"></div>'
    f'<div class="hero-photo"><img src="{hero_img_uri}" alt="RegiComp Audit Emblem" /></div></div>'
    if hero_img_uri
    else ""
)
st.markdown(
    f'<div class="hero-card"><div class="hero-corner-tl"></div><div class="hero-corner-br"></div>'
    f'<div class="hero-copy"><div class="hero-pill">AUTONOMOUS GMP INTELLIGENCE • ICH Q9 &amp; ALCOA+</div>'
    f'<h1 class="hero-title">RegiComp — Pharmaceutical Compliance Suite</h1>'
    f'<p class="hero-sub">{t("hero_sub")}</p></div>'
    f"{hero_photo_html}</div>",
    unsafe_allow_html=True,
)

signals = estimate_sop_signals(st.session_state.sop_text)
st.markdown(
    f'<div class="rc-strip">'
    f'<div class="rc-chip"><div class="rc-chip-label">Facility</div><div class="rc-chip-val">{facility_name}</div></div>'
    f'<div class="rc-chip"><div class="rc-chip-label">SOP / Doc</div><div class="rc-chip-val">{sop_no}</div></div>'
    f'<div class="rc-chip"><div class="rc-chip-label">Draft Size</div><div class="rc-chip-val">{signals["words"]} words</div></div>'
    f'<div class="rc-chip"><div class="rc-chip-label">Risk Cue</div><div class="rc-chip-val">{signals["signal"]}</div></div>'
    f"</div>",
    unsafe_allow_html=True,
)

st.markdown(f'<div class="rc-section-head">{t("presets_head")}</div>', unsafe_allow_html=True)
d1, d2, d3 = st.columns(3)
with d1:
    if st.button(t("preset_faulty"), width="stretch"):
        st.session_state.sop_text = FAULTY_SOP
        st.session_state.last_report = None
        st.rerun()
with d2:
    if st.button(t("preset_partial"), width="stretch"):
        st.session_state.sop_text = PARTIAL_SOP
        st.session_state.last_report = None
        st.rerun()
with d3:
    if st.button(t("preset_compliant"), width="stretch"):
        st.session_state.sop_text = COMPLIANT_SOP
        st.session_state.last_report = None
        st.rerun()

st.markdown(f'<div class="rc-section-head">{t("ingestion_head")}</div>', unsafe_allow_html=True)
uploaded_pdf = st.file_uploader(t("upload_label"), type=["pdf"])
if uploaded_pdf is not None:
    try:
        extracted = extract_pdf_text(uploaded_pdf)
        if extracted:
            st.session_state.sop_text = extracted
            st.success(t("pdf_extracted", count=len(extracted), name=uploaded_pdf.name))
        else:
            st.warning(t("pdf_no_text"))
    except Exception as exc:
        st.error(f"{t('pdf_error')}: {exc}")

sop_text_input = st.text_area(t("sop_area_label"), key="sop_text", height=175)

if st.button(t("scan_btn"), type="primary", width="stretch"):
    resolved_key = get_api_key(api_key_override)
    if not resolved_key:
        st.error(t("missing_gemini"))
    elif not sop_text_input.strip():
        st.warning(t("empty_sop"))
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
            peak_rpn = max((g.severity * g.occurrence * g.detection for g in scanned.findings), default=0)
            if authed_db is not None:
                ok, msg = save_audit_record(
                    authed_db,
                    current_user.id,
                    facility_name,
                    sop_no,
                    scope,
                    scanned,
                    peak_rpn,
                )
                if ok:
                    st.toast(t("saved_toast"))
                else:
                    st.warning(f"{t('save_error')}: {msg}")
        except Exception as exc:
            st.error(f"{t('scan_error')}: {exc}")
        finally:
            status_slot.empty()

report: ComplianceReport | None = st.session_state.last_report
if report is not None:
    rpn_rows = []
    for f in report.findings:
        rpn = f.severity * f.occurrence * f.detection
        tier = "Critical" if rpn >= 200 else ("Moderate" if rpn >= 80 else "Low")
        sla, owner = sla_and_owner(rpn, f.clause_ref)
        rpn_rows.append(
            {
                "Tier": tier,
                "SLA": sla,
                "Owner": owner,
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
    max_rpn = max((r["RPN"] for r in rpn_rows), default=0)
    crit_count = sum(1 for r in rpn_rows if r["RPN"] >= 200)

    if report.overall_compliance_score < 55 or crit_count > 0:
        v_cls, v_title, v_msg = (
            "",
            "DISPOSITION: HOLD / NON-COMPLIANT",
            "Quarantine & CAPA closure required before GMP release or CDSCO inspection sign-off.",
        )
    elif report.overall_compliance_score < 80:
        v_cls, v_title, v_msg = (
            "warn",
            "DISPOSITION: CONDITIONAL READINESS",
            "Core controls exist, but moderate gaps need scheduled CAPA before audit.",
        )
    else:
        v_cls, v_title, v_msg = (
            "ok",
            "DISPOSITION: AUDIT READY",
            "SOP aligns with Revised Schedule M target controls; maintain periodic monitoring.",
        )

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

    tab_triage, tab_matrix, tab_inspector, tab_queue, tab_summary = st.tabs(
        [
            "🎯 Gap Triage",
            "📋 CAPA Matrix",
            "🕵️ CDSCO Inspector",
            "⏱️ Action Queue",
            "📌 Final Summary",
        ]
    )

    with tab_triage:
        st.markdown(
            '<div class="rc-panel"><strong>Executive Summary</strong><p style="margin:6px 0 0;color:#E2CECA;">'
            + report.executive_summary
            + "</p></div>",
            unsafe_allow_html=True,
        )
        if rpn_rows:
            st.plotly_chart(
                build_rpn_bar_chart(rpn_rows),
                width="stretch",
                config={"displayModeBar": False, "scrollZoom": False},
            )
        st.markdown('<div class="rc-section-head">📉 Lowest Pillars First (vs 80% GMP Target)</div>', unsafe_allow_html=True)
        render_ranked_pillars(
            {
                "QMS & ICH Q9": report.pillar_scores.quality_management_qrm,
                "Premises & Contamination": report.pillar_scores.premises_contamination_control,
                "Storage & Warehouse": report.pillar_scores.storage_warehouse_controls,
                "Equipment & Calibration": report.pillar_scores.equipment_calibration,
                "Documentation (ALCOA+)": report.pillar_scores.documentation_data_integrity,
                "Personnel & IPM": report.pillar_scores.personnel_hygiene_pest_control,
            }
        )

    with tab_matrix:
        if not df_gaps.empty:
            tier_filter = st.multiselect(
                "Filter by Tier",
                ["Critical", "Moderate", "Low"],
                default=["Critical", "Moderate", "Low"],
            )
            filtered_df = df_gaps[df_gaps["Tier"].isin(tier_filter)] if tier_filter else df_gaps
            st.dataframe(filtered_df, width="stretch", hide_index=True)
            st.download_button(
                "📊 Export CAPA Register (CSV)",
                filtered_df.to_csv(index=False).encode("utf-8"),
                "RegiComp_CAPA_Register.csv",
                "text/csv",
                width="stretch",
            )
        else:
            st.success(t("no_gaps"))

    with tab_inspector:
        st.markdown(f'<div class="rc-section-head">{t("inspector_head")}</div>', unsafe_allow_html=True)
        st.caption(t("inspector_sub"))
        reply_mode = st.selectbox(
            t("inspector_mode_label"),
            [
                "Auto (Match User: EN / HI / Hinglish)",
                "Hinglish",
                "हिन्दी (Hindi)",
                "English",
            ],
            index=0,
            key="inspector_reply_mode",
        )
        q1, q2, q3 = st.columns(3)
        quick_q = None
        with q1:
            if st.button("🔒 Quarantine Cage Rules", width="stretch"):
                quick_q = "Quarantine cage aur rejected raw material segregation ke Schedule M rules Hinglish mein samjhao."
        with q2:
            if st.button("📝 ALCOA+ Data Integrity", width="stretch"):
                quick_q = "Rough notebook mein temperature likhna ALCOA+ violation kyu hai?"
        with q3:
            if st.button("🧹 Clear Chat", width="stretch"):
                st.session_state.inspector_chat = []
                st.rerun()

        for msg in st.session_state.inspector_chat:
            with st.chat_message(msg["role"], avatar="🕵️" if msg["role"] == "assistant" else "👤"):
                st.markdown(msg["content"])

        user_query = st.chat_input(t("inspector_placeholder")) or quick_q
        if user_query:
            resolved_key = get_api_key(api_key_override)
            if not resolved_key:
                st.error(t("missing_gemini"))
            else:
                st.session_state.inspector_chat.append({"role": "user", "content": user_query})
                with st.chat_message("user", avatar="👤"):
                    st.markdown(user_query)
                with st.chat_message("assistant", avatar="🕵️"):
                    with st.spinner("Consulting Revised Schedule M guidelines..."):
                        try:
                            reply = ask_cdsco_inspector(
                                api_key=resolved_key,
                                model_name=selected_model,
                                question=user_query,
                                ui_lang=st.session_state.ui_lang,
                                reply_mode=reply_mode,
                                facility_name=facility_name,
                                sop_no=sop_no,
                                report_obj=report,
                            )
                        except Exception as exc:
                            reply = f"Inspector error: {exc}"
                        st.markdown(reply)
                st.session_state.inspector_chat.append({"role": "assistant", "content": reply})

    with tab_queue:
        if rpn_rows:
            for idx, item in enumerate(sorted(rpn_rows, key=lambda x: x["RPN"], reverse=True), start=1):
                rpn = item["RPN"]
                badge_cls, tier_txt = (
                    ("rc-badge-crit", "CRITICAL")
                    if rpn >= 200
                    else (("rc-badge-med", "MODERATE") if rpn >= 80 else ("rc-badge-low", "LOW"))
                )
                st.markdown(
                    f'<div class="rc-finding-card"><div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;">'
                    f'<strong>#{idx} • {item["Clause"]}</strong><span class="{badge_cls}">{tier_txt} • RPN {rpn}</span></div>'
                    f'<div><span class="rc-meta-pill">SLA: {item["SLA"]}</span><span class="rc-meta-pill">Owner: {item["Owner"]}</span>'
                    f'<span class="rc-meta-pill">S:{item["S"]} × O:{item["O"]} × D:{item["D"]}</span></div>'
                    f'<p style="margin:8px 0 6px;color:#FFF5F5;"><strong>Gap:</strong> {item["Gap Observation"]}</p>'
                    f'<p style="margin:0;color:#FDA4AF;"><strong>CAPA:</strong> {item["CAPA Recommendation"]}</p></div>',
                    unsafe_allow_html=True,
                )
        else:
            st.success(t("no_gaps"))

    with tab_summary:
        st.markdown(f'<div class="rc-section-head">{t("summary_head")}</div>', unsafe_allow_html=True)
        mod_count = sum(1 for r in rpn_rows if 80 <= r["RPN"] < 200)
        low_count = sum(1 for r in rpn_rows if r["RPN"] < 80)
        st.markdown(
            f'<div class="rc-panel">'
            f'<strong>{facility_name}</strong> • <span>{sop_no}</span>'
            f'<div class="rc-summary-grid">'
            f'<div class="rc-summary-box"><div class="rc-chip-label">Critical (24h)</div><div class="rc-chip-val">{crit_count}</div></div>'
            f'<div class="rc-summary-box"><div class="rc-chip-label">Moderate (7d)</div><div class="rc-chip-val">{mod_count}</div></div>'
            f'<div class="rc-summary-box"><div class="rc-chip-label">Low (30d)</div><div class="rc-chip-val">{low_count}</div></div>'
            f"</div>"
            f'<p style="margin:0;color:#E2CECA;">{report.executive_summary}</p>'
            f"</div>",
            unsafe_allow_html=True,
        )
        summary_md = build_summary_markdown(report, facility_name, sop_no, scope, rpn_rows)
        st.markdown(summary_md)
        pdf_bytes = build_pdf_report(report, facility_name, sop_no, scope)
        dl1, dl2 = st.columns(2)
        with dl1:
            st.download_button(
                t("download_pdf"),
                pdf_bytes,
                "RegiComp_Audit_Report.pdf",
                "application/pdf",
                width="stretch",
            )
        with dl2:
            st.download_button(
                t("download_summary_md"),
                summary_md.encode("utf-8"),
                "RegiComp_Final_Summary.md",
                "text/markdown",
                width="stretch",
            )

# --- Past Audits History ---
st.markdown(f'<div class="rc-section-head">{t("history_head")}</div>', unsafe_allow_html=True)
saved_records = load_my_audit_records(authed_db) if authed_db is not None else []
if not saved_records:
    st.caption(t("history_empty"))
else:
    f_col1, f_col2 = st.columns([2, 1])
    with f_col1:
        search_q = st.text_input(t("history_search"), placeholder="SOP-WH-01 or Apex").strip().lower()
    with f_col2:
        risk_options = sorted({str(r.get("risk_level", "")) for r in saved_records if r.get("risk_level")})
        risk_filter = st.multiselect(t("history_risk"), risk_options, default=risk_options)

    filtered_records = [
        r
        for r in saved_records
        if (not risk_filter or str(r.get("risk_level", "")) in risk_filter)
        and (
            not search_q
            or search_q in str(r.get("facility_name", "")).lower()
            or search_q in str(r.get("document_id", "")).lower()
        )
    ]

    if not filtered_records:
        st.caption(t("history_empty"))
    else:
        history_rows = [
            {
                "Date": str(r.get("created_at", ""))[:19],
                "Facility": r.get("facility_name", ""),
                "Document": r.get("document_id", ""),
                "Risk": r.get("risk_level", ""),
                "Peak RPN": r.get("rpn_score", 0),
                "Score": f"{(r.get('summary_json') or {}).get('score', '-')}%"
                if (r.get("summary_json") or {}).get("score") is not None
                else "-",
            }
            for r in filtered_records
        ]
        st.dataframe(pd.DataFrame(history_rows), width="stretch", hide_index=True)

        options = {
            f"{str(r.get('created_at', ''))[:16]} • {r.get('document_id', 'DOC')} ({r.get('risk_level', '')})": r
            for r in filtered_records
            if r.get("id")
        }
        picked_label = st.selectbox(t("history_select"), list(options.keys()))
        picked_rec = options[picked_label]
        summary_data = picked_rec.get("summary_json") or {}
        if summary_data.get("executive_summary"):
            st.markdown(
                f'<div class="rc-panel"><strong>{picked_rec.get("document_id", "")}</strong> • {picked_rec.get("facility_name", "")}'
                f'<p style="margin:6px 0 0;color:#E2CECA;">{summary_data.get("executive_summary")}</p></div>',
                unsafe_allow_html=True,
            )

        c_open, c_del = st.columns(2)
        with c_open:
            if st.button(t("history_load"), width="stretch"):
                payload = summary_data.get("report")
                if payload:
                    st.session_state.last_report = ComplianceReport.model_validate(payload)
                    st.rerun()
        with c_del:
            if st.button(t("history_delete"), width="stretch"):
                ok, msg = delete_audit_record(authed_db, picked_rec["id"])
                if ok:
                    st.rerun()
                else:
                    st.error(msg)
