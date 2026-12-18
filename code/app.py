import os
import streamlit as st
from tools import PUNJAB_DISTRICTS, weather_function_tool
from workflow import transcribe_voice_note, analyze_crop_photo, run_5_stage_workflow, offline_fallback

st.set_page_config(page_title="Kisan-Dost | Grounded Punjab Agri Advisor", page_icon="🌾", layout="wide")

if os.path.exists("styles.css"):
    with open("styles.css", "r", encoding="utf-8") as f:
        st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)

if "verified_text" not in st.session_state:
    st.session_state.verified_text = ""

st.markdown("""
<div class="hero-banner">
    <div class="hero-title">🌾 Kisan-Dost (کسان دوست) — Grounded Punjab Agri & Post-Harvest Advisor</div>
    <div class="hero-subtitle">
        5-Stage Agentic & Corrective RAG • Govt PDF Updater • Live District Weather • Offline Village Mode
    </div>
</div>
""", unsafe_allow_html=True)

with st.sidebar:
    st.header("⚙️ Configuration")
    default_key = st.secrets.get("GROQ_API_KEY", "") if hasattr(st, "secrets") else ""
    api_key = st.text_input("Groq API Key", value=default_key, type="password", help="Free key from https://groq.com")
    district = st.selectbox("📍 Punjab District / Zone", list(PUNJAB_DISTRICTS.keys()))
    force_offline = st.toggle("📡 Simulate Village Offline Mode", value=False)
    st.divider()

    st.subheader("📂 Govt Bulletin Updater (Admin)")
    govt_pdfs = st.file_uploader(
        "Upload Official Punjab Agri PDFs",
        type=["pdf"],
        accept_multiple_files=True,
        help="Updates RAG knowledge base live with official government PDF advisories"
    )
    st.divider()

    preset = st.selectbox(
        "🧪 Load Quick Test Case:",
        [
            "Custom Input",
            "Wheat Rust: Meri gandum ke patton par peela powder aur dhariyan ban rahi hain.",
            "Smart Irrigation & Fertilizer: Kya aaj gandum ko urea khad aur pani dena munasib hai?",
            "Post-Harvest Storage: Tamatar aur aam ko mandi bhejne se pehle kharab honay se kaisay bachayein?",
            "Out-of-Scope Crop (Tests CRAG): Mere khajoor ke darakht par keera lag gaya hai.",
            "Vague Input (Tests Questions): Meri fasal kharab ho rahi hai."
        ]
    )
    st.divider()

    with open("crop_advisory.txt", "r", encoding="utf-8") as f:
        offline_guide_text = f.read()
    standalone_html = f"""<!DOCTYPE html><html lang="ur"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Kisan-Dost Offline</title><style>body{{font-family:sans-serif;background:#0f172a;color:#f8fafc;padding:20px}}input{{width:100%;padding:12px;border-radius:8px;margin-bottom:14px;font-size:16px}}pre{{white-space:pre-wrap;background:#1e293b;padding:16px;border-radius:10px}}</style></head><body><h2>🌾 Kisan-Dost Offline Village Guide (Helpline: 0800-17000)</h2><input type="text" id="q" onkeyup="f()" placeholder="Search (Wheat, Cotton, Rice, Fertilizer, Post-Harvest)..."><pre id="c">{offline_guide_text}</pre><script>const full=document.getElementById('c').innerText;function f(){{const v=document.getElementById('q').value.toLowerCase();document.getElementById('c').innerText=full.split('ADVISORY ').filter(x=>x.toLowerCase().includes(v)).join('\\nADVISORY ');}}</script></body></html>"""
    st.download_button("📥 Download Offline Phone App (.html)", data=standalone_html, file_name="Kisan_Dost_Offline.html", mime="text/html")

# LIVE WEATHER BANNER
weather_info = weather_function_tool(district, offline=force_offline)
st.markdown(f"""
<div class="glass-card">
    <strong>🌦️ Live District Forecast ({district}):</strong> {weather_info['summary']}<br>
    <span style="color:#fbbf24;">{' | '.join(weather_info['alerts'])}</span>
</div>
""", unsafe_allow_html=True)

# 4 INPUT TABS
st.subheader("👆 Step 1: Select Input Method (Routine Planning or Crop Rescue)")
tab_tap, tab_photo, tab_voice, tab_text = st.tabs([
    "👆 Quick Tap Buttons (Offline-Ready)",
    "📷 Leaf / Produce Photo",
    "🎙️ Urdu Voice Note",
    "⌨️ Short Text"
])

with tab_tap:
    c_left, c_right = st.columns(2)
    with c_left:
        crop_choice = st.radio(
            "1️⃣ Select Crop or Stage:",
            [
                "🌾 Wheat (گندم)",
                "☁️ Cotton (کپاس)",
                "🌱 Rice (چاول)",
                "💧 Routine Irrigation & Fertilizer (آبپاشی اور کھاد)",
                "🧺 Post-Harvest Fruit & Veg Storage (پھل اور سبزی کی حفاظت)"
            ]
        )
    with c_right:
        issue_choice = st.radio(
            "2️⃣ Select Situation:",
            [
                "Yellow powder/stripes on leaves (پتوں پر پیلا پاؤڈر یا دھاریاں)",
                "Leaves curling upward + whiteflies (پتے مڑ رہے ہیں اور سفید مکھی)",
                "Drying central shoot / stem borer (درمیانی شاخ سوکھ رہی ہے)",
                "Best time to irrigate or apply urea today (آج کھاد یا پانی دینے کا صحیح وقت)",
                "Prevent rotting/bruising during harvest & mandi transport (منڈی لے جاتے وقت گلنے سڑنے سے بچاؤ)"
            ]
        )
    if st.button("✅ Load Selected Option"):
        st.session_state.verified_text = f"{crop_choice} — {issue_choice}"

with tab_photo:
    uploaded_img = st.file_uploader("Upload Leaf or Fruit/Veg Photo", type=["jpg", "jpeg", "png"])
    if uploaded_img is not None:
        st.image(uploaded_img, width=250)
        if st.button("🔍 Analyze Photo"):
            if not api_key or force_offline:
                st.warning("Photo vision requires internet + Groq API key.")
            else:
                with st.spinner("Analyzing photo..."):
                    desc = analyze_crop_photo(api_key, uploaded_img.read())
                    if "UNCLEAR_IMAGE" in desc:
                        st.warning("⚠️ Blurry or non-crop photo. Please upload a clearer image.")
                    else:
                        st.session_state.verified_text = f"[Photo Observation]: {desc}"

with tab_voice:
    audio_file = st.audio_input("Record Voice Note (Urdu / Punjabi / English)")
    if audio_file is not None and st.button("🎧 Transcribe Voice"):
        if api_key and not force_offline:
            chk = transcribe_voice_note(api_key, audio_file.read())
            st.session_state.verified_text = chk["transcribed_text"]
        else:
            st.warning("Voice requires internet + Groq API key.")

with tab_text:
    if preset != "Custom Input":
        st.session_state.verified_text = preset.split(": ", 1)[1]

confirmed_input = st.text_area("✅ Step 2: Verify Query Before Running:", value=st.session_state.verified_text, height=85)
run_btn = st.button("🚀 Execute 5-Stage Grounded AI Workflow")

if run_btn:
    if not confirmed_input.strip():
        st.warning("Please select or enter a crop query first.")
        st.stop()

    if force_offline or not api_key:
        out = offline_fallback(confirmed_input, weather_info, uploaded_pdfs=govt_pdfs)
    else:
        try:
            progress_bar = st.progress(0)
            status_box = st.status("⚙️ AI Workflow Execution (5 Stages)...", expanded=True)
            out = run_5_stage_workflow(api_key, confirmed_input, district, weather_info, status_box, progress_bar, govt_pdfs=govt_pdfs)
            if out["status"] == "NEEDS_CLARIFICATION":
                status_box.update(label="⚠️ Stage 1 Halted: Clarification Needed", state="complete")
                st.warning("🌾 **Please Clarify Crop & Symptoms First:**")
                for q_r, q_u in zip(out["questions_roman"], out["questions_urdu"]):
                    st.write(f"• {q_r} — **{q_u}**")
                st.stop()
            status_box.update(label="✅ 5-Stage Grounded AI Workflow Complete!", state="complete", expanded=False)
        except Exception:
            out = offline_fallback(confirmed_input, weather_info, uploaded_pdfs=govt_pdfs)

    badge = "badge-emergency" if "HIGH" in out["severity_level"] else "badge-routine"
    st.markdown(f"""
    <div class="glass-card">
        <span class="{badge}">STATUS: {out['severity_level']}</span>
        <span class="badge-routine" style="margin-left:8px;">CRAG EVALUATOR: {out['retrieval_grade']}</span>
    </div>
    """, unsafe_allow_html=True)

    c1, c2 = st.columns(2)
    with c1:
        st.subheader("📋 Agri-Officer Technical Brief (English)")
        st.markdown(f"<div class='glass-card'>{out['extension_officer_brief_en']}</div>", unsafe_allow_html=True)
        with st.expander("📄 Inspect Verified Punjab Government Source"):
            st.code(out["raw_docs"], language="text")
    with c2:
        st.subheader("🇵🇰 Farmer Action Plan (اردو / Roman Urdu)")
        st.markdown(f"""
        <div class="urdu-card">{out['farmer_advice_urdu']}</div>
        <div class="glass-card" style="margin-top:12px;"><strong>Roman Urdu:</strong><br>{out['farmer_advice_roman_urdu']}</div>
        """, unsafe_allow_html=True)

    st.divider()
    st.subheader("⚡ Action Taken (Closing the Loop)")
    act1, act2 = st.columns(2)
    with act1:
        shop_slip = (
            f"🌾 KISAN-DOST VERIFIED SLIP ({district})\n"
            f"Status: {out['severity_level']}\nQuery: {confirmed_input}\n\n"
            f"Urdu Instructions:\n{out['farmer_advice_urdu']}\n\n"
            f"Officer Note:\n{out['extension_officer_brief_en']}"
        )
        st.download_button("📲 Download Generic-Salt / Storage Slip (.txt)", data=shop_slip, file_name="Kisan_Dost_Slip.txt")
    with act2:
        if "outbreak_log" not in st.session_state:
            st.session_state.outbreak_log = []
        if st.button("🚨 Escalate to District Agri-Officer Dashboard"):
            st.session_state.outbreak_log.append({
                "District": district,
                "Query": confirmed_input,
                "Severity": out["severity_level"],
                "CRAG_Grade": out["retrieval_grade"],
            })
            st.success(f"Logged to {district} Extension Officer Dashboard!")


    if st.session_state.get("outbreak_log"):
        st.write("Live District Agri-Officer Monitoring Board (Provincial View)")
        st.table(st.session_state.outbreak_log)