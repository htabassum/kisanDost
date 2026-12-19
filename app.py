import os
import json
import streamlit as st
from tools import PUNJAB_DISTRICTS, weather_function_tool, get_all_knowledge_chunks
from workflow import (
    transcribe_voice_note,
    analyze_crop_photo,
    offline_fallback,
    run_5_stage_workflow,
)

# 1. PAGE CONFIG & CLEAN CSS
st.set_page_config(
    page_title="Kisan-Dost | کسان دوست",
    page_icon="🌾",
    layout="wide",
    initial_sidebar_state="expanded",
)

if os.path.exists("styles.css"):
    with open("styles.css", "r", encoding="utf-8") as css_file:
        st.markdown(f"<style>{css_file.read()}</style>", unsafe_allow_html=True)

# 2. BILINGUAL UI LABELS (ENGLISH / URDU FOR LOCAL KISAN)
UI = {
    "English": {
        "title": "Kisan-Dost (کسان دوست)",
        "subtitle": "Grounded Punjab Agriculture Extension & Post-Harvest Advisor • Zero-Hallucination CRAG",
        "lang": "🌐 Select Language / زبان منتخب کریں",
        "district": "📍 Select Punjab District / Zone",
        "step1": "Step 1: Choose Input Method (Text, Voice, Photo, or Preset)",
        "btn_text": "⌨️ Write Text",
        "btn_voice": "🎙️ Speak Voice Note",
        "btn_photo": "📸 Upload Crop Photo",
        "btn_preset": "⚡ Quick Crop Presets",
        "step2": "Step 2: Review & Run Grounded AI Diagnosis",
        "run_btn": "🚀 Get Weather-Aware Crop Advisory",
        "clarify_head": "⚠️ Stage 1 Ambiguity Gate: Please Answer 2–3 Quick Questions First",
        "clarify_sub": "Your original message is saved. Answer below to complete the diagnosis:",
        "reply_btn": "🔄 Submit Answers & Complete Diagnosis",
        "brief_head": "📋 Agronomist Brief (English)",
        "urdu_head": "🇵🇰 Kisan Action Plan (اردو & Roman Urdu)",
        "slip_head": "🧾 Khad-Shop Generic Salt Buying Slip (Stop Dealer Markups)",
    },
    "اردو (Urdu)": {
        "title": "کسان دوست (Kisan-Dost)",
        "subtitle": "پنجاب محکمہ زراعت اور بعد از برداشت مشاورتی ایجنٹ • مستند اور محفوظ رہنمائی",
        "lang": "🌐 زبان منتخب کریں / Select Language",
        "district": "📍 اپنا ضلع / زرعی زون منتخب کریں",
        "step1": "پہلا مرحلہ: فصل کا مسئلہ بتانے کا طریقہ منتخب کریں",
        "btn_text": "⌨️ لکھ کر بتائیں",
        "btn_voice": "🎙️ آواز ریکارڈ کریں",
        "btn_photo": "📸 پتے یا فصل کی تصویر لگائیں",
        "btn_preset": "⚡ فوری نمونہ منتخب کریں",
        "step2": "دوسرا مرحلہ: تفصیل چیک کریں اور مشورہ حاصل کریں",
        "run_btn": "🚀 موسم کے مطابق زرعی مشورہ حاصل کریں",
        "clarify_head": "⚠️ وضاحت درکار ہے: غلط اسپرے سے بچنے کے لیے ان سوالات کے جواب دیں",
        "clarify_sub": "آپ کی پچھلی معلومات محفوظ ہیں۔ نیچے جواب لکھ کر دوبارہ بٹن دبائیں:",
        "reply_btn": "🔄 جواب جمع کریں اور مکمل مشورہ دیکھیں",
        "brief_head": "📋 زرعی ماہر کی رپورٹ (English)",
        "urdu_head": "🇵🇰 کسان کے لیے عملی ہدایات (اردو / Roman Urdu)",
        "slip_head": "🧾 کھاد اور زرعی ادویات کی پرچی (اصل سالٹ کا نام)",
    },
}

# 3. SESSION STATE
for key, val in {
    "ui_lang": "English",
    "active_mode": "text",
    "query_text": "",
    "workflow_out": None,
}.items():
    if key not in st.session_state:
        st.session_state[key] = val

# 4. SIDEBAR (LANGUAGE, GROQ API KEY, MODEL NAME INPUT, DISTRICT, PDF & OFFLINE HTML)
with st.sidebar:
    st.session_state.ui_lang = st.radio(
        UI[st.session_state.ui_lang]["lang"],
        ["English", "اردو (Urdu)"],
        horizontal=True,
    )
    T = UI[st.session_state.ui_lang]

    st.divider()
    st.header("⚙️ Groq & Model Configuration")
    default_key = st.secrets.get("GROQ_API_KEY", "") if hasattr(st, "secrets") else ""
    groq_api_key = st.text_input(
        "🔑 Groq API Key",
        value=default_key,
        type="password",
        placeholder="gsk_...",
    )

    model_choice = st.selectbox(
        "🧠 Select Reasoning Model",
        [
            "llama-3.3-70b-versatile",
            "llama-3.1-8b-instant",
            "mixtral-8x7b-32768",
            "Custom Model Name...",
        ],
    )
    if model_choice == "Custom Model Name...":
        selected_model = st.text_input("✏️ Type Groq Model Name", value="llama-3.3-70b-versatile")
    else:
        selected_model = model_choice

    vision_model = st.text_input("👁️ Vision Model Name", value="meta-llama/llama-4-scout-17b-16e-instruct")
    stt_model = st.text_input("🎙️ Voice STT Model Name", value="whisper-large-v3")

    st.divider()
    district = st.selectbox(T["district"], list(PUNJAB_DISTRICTS.keys()))
    force_offline = st.toggle("📡 Village Offline Mode (No Internet)", value=False)

    st.divider()
    st.subheader("📄 Live Govt PDF Expansion")
    govt_pdfs = st.file_uploader(
        "Upload Punjab / AARI Crop PDFs",
        type=["pdf"],
        accept_multiple_files=True,
    )

    # 1-Click Offline HTML Pocket App
    kb_chunks = get_all_knowledge_chunks(govt_pdfs)
    offline_html = f"""<!DOCTYPE html>
<html lang="ur">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Kisan-Dost Offline Pocket App</title>
<style>
body {{ font-family: sans-serif; background: #061814; color: #f8fafc; padding: 18px; }}
h2 {{ color: #34d399; }}
input {{ width: 100%; box-sizing: border-box; padding: 12px; border-radius: 10px; border: 1px solid #34d399; font-size: 16px; margin-bottom: 14px; background: #0f172a; color: #fff; }}
.card {{ background: #0f172a; border: 1px solid #334155; border-radius: 10px; padding: 14px; margin-bottom: 12px; white-space: pre-wrap; line-height: 1.6; }}
</style>
</head>
<body>
<h2>🌾 Kisan-Dost (کسان دوست) — Offline Village Guide</h2>
<p>Punjab Agriculture Helpline: <strong>0800-17000</strong></p>
<input type="text" id="q" onkeyup="f()" placeholder="Search crop / فصل تلاش کریں (Wheat, Cotton, Rice, Post-Harvest)...">
<div id="out"></div>
<script>
const data = {json.dumps(kb_chunks)};
function render(list) {{ document.getElementById('out').innerHTML = list.map(x => `<div class="card">${{x}}</div>`).join(''); }}
function f() {{ const v = document.getElementById('q').value.toLowerCase(); render(data.filter(x => x.toLowerCase().includes(v))); }}
render(data);
</script>
</body>
</html>"""
    st.download_button(
        "📥 Download Offline HTML App",
        data=offline_html,
        file_name="Kisan_Dost_Offline_Pocket.html",
        mime="text/html",
    )

# 5. HERO BANNER & LIVE 72H WEATHER CARD
st.markdown(
    f"""
    <div class="hero-box">
        <div class="hero-title">🌾 {T["title"]} <span class="hero-gold">• Punjab Agri & Post-Harvest AI</span></div>
        <div class="hero-sub">{T["subtitle"]}</div>
    </div>
    """,
    unsafe_allow_html=True,
)

weather_info = weather_function_tool(district, offline=force_offline)
st.markdown(
    f"""
    <div class="weather-card">
        <div class="weather-title">🌦️ Live 72h Forecast — {district}: {weather_info["summary"]}</div>
        <div class="weather-alerts">{" &nbsp;|&nbsp; ".join(weather_info["alerts"])}</div>
    </div>
    """,
    unsafe_allow_html=True,
)

# 6. FUNCTIONAL INPUT BUTTONS (TEXT, VOICE, PHOTO, PRESETS)
st.subheader(T["step1"])
c1, c2, c3, c4 = st.columns(4)
with c1:
    if st.button(T["btn_text"]):
        st.session_state.active_mode = "text"
with c2:
    if st.button(T["btn_voice"]):
        st.session_state.active_mode = "voice"
with c3:
    if st.button(T["btn_photo"]):
        st.session_state.active_mode = "photo"
with c4:
    if st.button(T["btn_preset"]):
        st.session_state.active_mode = "preset"

if st.session_state.active_mode == "voice":
    st.info("🎙️ Tap the microphone below to speak in Urdu, Punjabi, or English.")
    audio_note = st.audio_input("Record Farmer Voice Note")
    if audio_note is not None and st.button("🎧 Transcribe Voice Note"):
        if force_offline or not groq_api_key:
            st.warning("Voice transcription requires internet + Groq API Key.")
        else:
            with st.spinner("Transcribing with Groq Whisper..."):
                try:
                    stt_res = transcribe_voice_note(groq_api_key, audio_note.getvalue(), stt_model=stt_model)
                    st.session_state.query_text = stt_res["transcribed_text"]
                    st.session_state.workflow_out = None
                    st.success(f"Transcribed: {st.session_state.query_text}")
                except Exception as e:
                    st.error(f"Voice error: {e}")

elif st.session_state.active_mode == "photo":
    st.info("📸 Upload or take a photo of the affected leaf, stem, or harvested produce.")
    photo_file = st.file_uploader("Upload Crop / Leaf Photo", type=["jpg", "jpeg", "png", "webp"])
    if photo_file is not None:
        p_col1, p_col2 = st.columns([1, 2])
        with p_col1:
            st.image(photo_file, caption="Uploaded Field Photo", use_container_width=True)
        with p_col2:
            if force_offline or not groq_api_key:
                st.warning("Photo inspection requires internet + Groq API Key.")
            elif st.button("🔍 Extract Symptoms from Photo"):
                with st.spinner("Inspecting photo with Groq Vision..."):
                    try:
                        vis_obs = analyze_crop_photo(groq_api_key, photo_file.getvalue(), vision_model=vision_model)
                        if "UNCLEAR_IMAGE" in vis_obs:
                            st.warning("Photo is unclear or not a crop/produce. Please upload a closer leaf photo.")
                        else:
                            st.session_state.query_text = f"[Photo Observation]: {vis_obs}"
                            st.session_state.workflow_out = None
                            st.success("Visual symptoms added below!")
                    except Exception as e:
                        st.error(f"Vision error: {e}")

elif st.session_state.active_mode == "preset":
    presets = {
        "Demo 1: Vague Symptom (Triggers Ambiguity Gate)": "Meri fasal ke pattay ajeeb ho rahe hain.",
        "Demo 2: Wheat Yellow Rust (Gandum Peela Kungi)": "Meri gandum ki fasal ke patton par peela powder aur dhariyan ban rahi hain.",
        "Demo 3: Cotton Leaf Curl + Whitefly (Kapas Maror Rog)": "Kapas ke pattay upar ko mur rahe hain aur sufaid makhi bohat hai.",
        "Demo 4: Post-Harvest Fruit/Veg Spoilage in Heat": "Garmi bohat zyada hai, tamatar aur aam mandi le jatay huay kharab ho rahe hain.",
    }
    picked = st.selectbox("Select a demo scenario:", list(presets.keys()))
    if st.button("📥 Load Scenario"):
        st.session_state.query_text = presets[picked]
        st.session_state.workflow_out = None

# 7. STEP 2: EDITABLE QUERY BOX & WORKFLOW EXECUTION
st.subheader(T["step2"])
edited_query = st.text_area(
    "Farmer Report (Urdu / Roman Urdu / English):",
    value=st.session_state.query_text,
    height=95,
    placeholder="Example: Meri gandum ke patton par peeli dhariyan hain...",
)

def trigger_pipeline(input_str: str):
    st.session_state.query_text = input_str
    if force_offline or not groq_api_key:
        st.session_state.workflow_out = offline_fallback(input_str, weather_info, uploaded_pdfs=govt_pdfs)
    else:
        progress = st.progress(5)
        with st.status("Running 5-Stage Agentic & Corrective RAG Workflow...", expanded=True) as status_box:
            out = run_5_stage_workflow(
                api_key=groq_api_key,
                query_text=input_str,
                district=district,
                weather_info=weather_info,
                status_box=status_box,
                progress_bar=progress,
                model_name=selected_model,
                govt_pdfs=govt_pdfs,
            )
            status_box.update(label="✅ Workflow Complete!", state="complete", expanded=False)
        st.session_state.workflow_out = out

if st.button(T["run_btn"]):
    if not edited_query.strip():
        st.warning("Please enter text, record a voice note, upload a photo, or select a preset first.")
    else:
        try:
            trigger_pipeline(edited_query.strip())
        except Exception as err:
            st.error(f"Execution error: {err}")

# 8. RENDER RESULTS OR SLIDE 6 CLARIFICATION RETURN LOOP
out = st.session_state.workflow_out
if out:
    if out.get("status") == "NEEDS_CLARIFICATION":
        st.warning(T["clarify_head"])
        st.caption(T["clarify_sub"])
        q_col1, q_col2 = st.columns(2)
        with q_col1:
            st.markdown("**Questions (Roman Urdu):**")
            for q in out.get("questions_roman", []):
                st.write(f"• {q}")
        with q_col2:
            st.markdown("**سوالات (اردو):**")
            urdu_list = "<br>".join([f"• {q}" for q in out.get("questions_urdu", [])])
            st.markdown(f"<div class='urdu-panel'>{urdu_list}</div>", unsafe_allow_html=True)

        user_reply = st.text_input(
            "Your Answer / آپ کا جواب:",
            placeholder="e.g., Gandum ki fasal hai aur patton par peela powder hai...",
        )
        if st.button(T["reply_btn"]):
            if user_reply.strip():
                merged = f"{st.session_state.query_text} | Clarification Answer: {user_reply.strip()}"
                trigger_pipeline(merged)
                st.rerun()
            else:
                st.warning("Please enter your answer above before submitting.")

    elif out.get("status") == "COMPLETE":
        grade = out.get("retrieval_grade", "CORRECT").upper()
        pill = "pill-correct" if grade == "CORRECT" else ("pill-ambiguous" if grade == "AMBIGUOUS" else "pill-incorrect")
        st.markdown(
            f"""
            <div class="result-card">
                <span class="{pill}">CRAG GRADE: {grade}</span> &nbsp;
                <span class="pill-ambiguous">SEVERITY: {out.get("severity_level", "MODERATE")}</span>
                <p style="margin-top:10px; margin-bottom:0;"><strong>CRAG Verification:</strong> {out.get("correction_note", "")}</p>
            </div>
            """,
            unsafe_allow_html=True,
        )

        left_col, right_col = st.columns(2)
        with left_col:
            st.subheader(T["brief_head"])
            st.markdown(f"<div class='result-card'>{out.get('extension_officer_brief_en', '')}</div>", unsafe_allow_html=True)

            st.markdown(
                f"""
                <div class="khad-slip">
                    <h4>{T["slip_head"]}</h4>
                    <p><strong>District:</strong> {district}</p>
                    <p><strong>Verified Generic Active Salt:</strong> {out.get("generic_salt", "Consult 0800-17000")}</p>
                    <p><strong>Weather & Spray Timing Rule:</strong> {out.get("dosage_note", "")}</p>
                    <p><strong>Official Helpline:</strong> 0800-17000 (Punjab Agriculture Dept)</p>
                </div>
                """,
                unsafe_allow_html=True,
            )

            with st.expander("📚 View Grounded VectorStore Evidence"):
                st.code(out.get("raw_docs", ""), language="text")

        with right_col:
            st.subheader(T["urdu_head"])
            st.markdown(f"<div class='urdu-panel'>{out.get('farmer_advice_urdu', '')}</div>", unsafe_allow_html=True)
            st.markdown(
                f"""
                <div class="result-card">
                    <strong style="color:#fbbf24;">Roman Urdu (آسان رومن اردو):</strong><br><br>
                    {out.get("farmer_advice_roman_urdu", "")}
                </div>
                """,
                unsafe_allow_html=True,
            )
