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
    page_title="کسان دوست | Kisan-Dost",
    page_icon="🌾",
    layout="wide",
    initial_sidebar_state="expanded",
)

if os.path.exists("styles.css"):
    with open("styles.css", "r", encoding="utf-8") as css_file:
        st.markdown(f"<style>{css_file.read()}</style>", unsafe_allow_html=True)

# 2. SEPARATE URDU & ENGLISH UI TEXT (ZERO MIXING)
UI = {
    "Urdu": {
        "title": "کسان دوست",
        "subtitle": "پنجاب محکمہ زراعت اور بعد از برداشت مشاورتی ایجنٹ • مستند اور محفوظ رہنمائی",
        "wind_lbl": "تیز ہوا",
        "rain_lbl": "متوقع بارش",
        "temp_lbl": "زیادہ درجہ حرارت",
        "step1_num": "١",
        "crop_col_head": "فصل منتخب کریں",
        "step2_num": "٢",
        "issue_col_head": "اس فصل کا مسئلہ منتخب کریں",
        "input_sec": "یا اپنا مسئلہ خود بتائیں",
        "btn_text": "⌨️ لکھ کر بتائیں",
        "btn_voice": "🎙️ اردو / پنجابی آواز",
        "btn_photo": "📸 پتے / فصل کی تصویر",
        "query_lbl": "منتخب کردہ یا لکھا ہوا مسئلہ:",
        "query_ph": "اوپر سے فصل اور مسئلہ منتخب کریں یا اپنا سوال یہاں لکھیں...",
        "run_btn": "🌾 زرعی مشورہ حاصل کریں",
        "spinner": "موسم اور سرکاری ہدایات کے مطابق مشورہ تیار ہو رہا ہے...",
        "clarify_head": "⚠️ وضاحت درکار ہے: غلط اسپرے سے بچنے کے لیے ان سوالات کے جواب دیں",
        "clarify_sub": "آپ کی پچھلی معلومات محفوظ ہیں۔ نیچے جواب لکھ کر دوبارہ بٹن دبائیں:",
        "reply_btn": "🔄 جواب جمع کریں اور مشورہ دیکھیں",
        "brief_head": "📋 زرعی ماہر کی رپورٹ (English)",
        "urdu_head": "🇵🇰 کسان کے لیے عملی ہدایات (اردو / Roman Urdu)",
        "slip_head": "🧾 کھاد اور زرعی ادویات کی پرچی (اصل سالٹ کا نام)",
        "no_chem_head": "✅ دوائی یا اسپرے خریدنے کی ضرورت نہیں",
        "vague_btn": "🧪 مبہم سوال ٹیسٹ (صرف ججز کے لیے)",
    },
    "English": {
        "title": "Kisan-Dost",
        "subtitle": "Grounded Punjab Agriculture Extension & Post-Harvest Advisor • Zero-Hallucination CRAG",
        "wind_lbl": "Max Wind (72h)",
        "rain_lbl": "Expected Rain",
        "temp_lbl": "Max Temp (72h)",
        "step1_num": "1",
        "crop_col_head": "Select Crop",
        "step2_num": "2",
        "issue_col_head": "Select Issue for This Crop",
        "input_sec": "Or Describe Your Problem",
        "btn_text": "⌨️ Write Text",
        "btn_voice": "🎙️ Speak Voice Note",
        "btn_photo": "📸 Upload Crop Photo",
        "query_lbl": "Selected or Typed Crop Problem:",
        "query_ph": "Select a crop and issue above or type your question here...",
        "run_btn": "🌾 Get Crop & Weather Advice",
        "spinner": "Preparing weather-aware advice from verified Punjab Agriculture guidelines...",
        "clarify_head": "⚠️ Quick Clarification Needed: Answer 2–3 Questions First",
        "clarify_sub": "Your previous message is saved. Answer below to get exact advice:",
        "reply_btn": "🔄 Submit Answers & Get Advice",
        "brief_head": "📋 Agronomist Brief (English)",
        "urdu_head": "🇵🇰 Kisan Action Plan (Urdu & Roman Urdu)",
        "slip_head": "🧾 Khad-Shop Generic Salt Buying Slip (Stop Dealer Markups)",
        "no_chem_head": "✅ No Chemical Spray Needed (Save Your Money)",
        "vague_btn": "🧪 Vague Query Test (For Judges Only)",
    },
}

# SEPARATE URDU & ENGLISH CROP CATALOGS (4 ISSUES PER CROP)
CROP_CATALOG = {
    "Urdu": {
        "🌾 گندم": {
            "١. پیلا کنگی (پتوں پر پیلی دھاریاں)": "Meri gandum ki fasal ke patton par peela powder aur dhariyan ban rahi hain.",
            "٢. گندم کا تیلا (سِٹوں پر کیڑا)": "Gandum ke sitton aur patton par sabz tela (aphid) lag gaya hai.",
            "٣. کانگیاری (کالا سِٹہ)": "Gandum ke kuch sitte kale powder mein badal gaye hain (loose smut).",
            "٤. یوریا کھاد اور آبپاشی کا وقت": "Gandum ki fasal mein urea khad aur pani lagane ka sahi waqt aur mausam bata dein.",
        },
        "🌿 کپاس": {
            "١. سفید مکھی کا حملہ (پتوں کے نیچے)": "Kapas ke patton ke neeche sufaid makhi bohat zyada ho gayi hai.",
            "٢. مروڑ روگ (پتے اوپر مڑنا)": "Kapas ke pattay upar ko mur rahe hain aur ragen moti ho rahi hain.",
            "٣. گلابی سنڈی (ٹینڈے کی سنڈی)": "Kapas ke phool aur tindon mein gulabi sundi lag gayi hai.",
            "٤. بارش سے ٹینڈوں کا گلنا": "Barish aur nami ki wajah se kapas ke tinde gal rahe hain aur gir rahe hain.",
        },
        "🍚 چاول": {
            "١. دھان کی سنڈی (کونپل سوکھنا)": "Dhan (chawal) ke podon ki darmiyani konpal sookh rahi hai aur sundi lagi hai.",
            "٢. پتا لپیٹ سنڈی": "Chawal ke pattay mure huay hain aur andar se sabz madah khaya hua hai.",
            "٣. پتوں کا جھلساؤ": "Chawal ke pattay kinaron se peele aur khushk ho kar jhulsa rahe hain.",
            "٤. بارش سے پہلے کٹائی اور حفاظت": "Agle 2 din mein barish ka imkan hai, chawal ki katai aur safai kaise karein?",
        },
        "🥭 پھل و سبزیاں": {
            "١. شدید گرمی میں پھل اور سبزی کی حفاظت": "Garmi bohat zyada hai, tamatar aur aam mandi le jatay huay kharab ho rahe hain.",
            "٢. پھل کی مکھی (آم، امرود، کریلا)": "Phalon aur sabziyon mein phal ki makhi (fruit fly) ke surakh aur keere par rahe hain.",
            "٣. آم کا انتھراکنوز (بیماری)": "Multan ke Chaunsa aam ke bagh mein anthracnose aur fruit fly ka masla hai.",
            "٤. فصل کی بعد از برداشت پیکنگ": "Phal aur sabziyon ko mandi le jane ke liye kharab hone se kaise bachaya jaye?",
        },
    },
    "English": {
        "🌾 Wheat": {
            "1. Yellow Rust (Yellow Stripes on Leaves)": "Meri gandum ki fasal ke patton par peela powder aur dhariyan ban rahi hain.",
            "2. Wheat Aphid (Green Insects on Ears)": "Gandum ke sitton aur patton par sabz tela (aphid) lag gaya hai.",
            "3. Loose Smut (Black Powdery Ears)": "Gandum ke kuch sitte kale powder mein badal gaye hain (loose smut).",
            "4. Urea Fertilizer & Irrigation Timing": "Gandum ki fasal mein urea khad aur pani lagane ka sahi waqt aur mausam bata dein.",
        },
        "🌿 Cotton": {
            "1. Whitefly Attack (Under Leaves)": "Kapas ke patton ke neeche sufaid makhi bohat zyada ho gayi hai.",
            "2. Cotton Leaf Curl Virus (Upward Curling)": "Kapas ke pattay upar ko mur rahe hain aur ragen moti ho rahi hain.",
            "3. Pink Bollworm (Damaged Bolls)": "Kapas ke phool aur tindon mein gulabi sundi lag gayi hai.",
            "4. Boll Rot & Rain Management": "Barish aur nami ki wajah se kapas ke tinde gal rahe hain aur gir rahe hain.",
        },
        "🍚 Rice": {
            "1. Rice Stem Borer (Dead Heart Shoot)": "Dhan (chawal) ke podon ki darmiyani konpal sookh rahi hai aur sundi lagi hai.",
            "2. Rice Leaf Folder": "Chawal ke pattay mure huay hain aur andar se sabz madah khaya hua hai.",
            "3. Bacterial Leaf Blight": "Chawal ke pattay kinaron se peele aur khushk ho kar jhulsa rahe hain.",
            "4. Pre-Rain Harvesting & Grain Safety": "Agle 2 din mein barish ka imkan hai, chawal ki katai aur safai kaise karein?",
        },
        "🥭 Fruits & Vegetables": {
            "1. Heatwave Post-Harvest Spoilage Protection": "Garmi bohat zyada hai, tamatar aur aam mandi le jatay huay kharab ho rahe hain.",
            "2. Fruit Fly Control (Mango, Guava, Gourds)": "Phalon aur sabziyon mein phal ki makhi (fruit fly) ke surakh aur keere par rahe hain.",
            "3. Mango Anthracnose (Govt PDF Test)": "Multan ke Chaunsa aam ke bagh mein anthracnose aur fruit fly ka masla hai.",
            "4. Ventilated Crate Packing for Mandi": "Phal aur sabziyon ko mandi le jane ke liye kharab hone se kaise bachaya jaye?",
        },
    },
}

# 3. SESSION STATE (DEFAULT LANGUAGE = URDU)
for key, val in {
    "ui_lang": "Urdu",
    "crop_idx": 0,
    "active_mode": "text",
    "query_text": "",
    "workflow_out": None,
}.items():
    if key not in st.session_state:
        st.session_state[key] = val

# 4. SIDEBAR
with st.sidebar:
    st.header("⚙️ Settings / ترتیبات")
    default_key = st.secrets.get("GROQ_API_KEY", "") if hasattr(st, "secrets") else ""
    groq_api_key = st.text_input(
        "🔑 Groq API Key",
        value=default_key,
        type="password",
        placeholder="gsk_...",
    )

    model_choice = st.selectbox(
        "🧠 Select AI Model",
        [
            "openai/gpt-oss-120b",
            "openai/gpt-oss-20b",
            "qwen/qwen3.8-27b",
            "Custom Model Name...",
        ],
    )
    if model_choice == "Custom Model Name...":
        selected_model = st.text_input("✏️ Type Model Name", value="openai/gpt-oss-120b")
    else:
        selected_model = model_choice

    vision_model = st.text_input("👁️ Vision Model", value="qwen/qwen3.8-27b")
    stt_model = st.text_input("🎙️ Voice Model", value="whisper-large-v3")

    st.divider()
    district = st.selectbox("📍 Select District / ضلع", list(PUNJAB_DISTRICTS.keys()))
    force_offline = st.toggle("📡 Village Offline Mode (No Internet)", value=False)
    judge_mode = st.toggle("👨‍⚖️ Judge Demo Mode (Technical RAG & Tests)", value=False)

    st.divider()
    st.subheader("📄 Upload Govt Crop PDF")
    govt_pdfs = st.file_uploader(
        "Upload Punjab / AARI Crop PDFs",
        type=["pdf"],
        accept_multiple_files=True,
    )

    kb_chunks = get_all_knowledge_chunks(govt_pdfs)
    offline_html = f"""<!DOCTYPE html>
<html lang="ur">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Kisan-Dost Offline Pocket App</title>
<style>
body {{ font-family: sans-serif; background: #f6f3eb; color: #1b2e23; padding: 18px; }}
h2 {{ color: #065f46; }}
input {{ width: 100%; box-sizing: border-box; padding: 12px; border-radius: 10px; border: 2px solid #047857; font-size: 16px; margin-bottom: 14px; background: #ffffff; color: #1b2e23; }}
.card {{ background: #ffffff; border: 1.5px solid #cbd5e1; border-radius: 10px; padding: 14px; margin-bottom: 12px; white-space: pre-wrap; line-height: 1.6; }}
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

# 5. TOP LANGUAGE PILL BUTTONS ("اردو" & "English")
lang_col1, lang_col2 = st.columns(2)
with lang_col1:
    if st.button(
        "اردو",
        type="primary" if st.session_state.ui_lang == "Urdu" else "secondary",
        use_container_width=True,
    ):
        st.session_state.ui_lang = "Urdu"
        st.rerun()
with lang_col2:
    if st.button(
        "English",
        type="primary" if st.session_state.ui_lang == "English" else "secondary",
        use_container_width=True,
    ):
        st.session_state.ui_lang = "English"
        st.rerun()

lang = st.session_state.ui_lang
T = UI[lang]

# 6. HERO BANNER
st.markdown(
    f"""
    <div class="hero-box">
        <div class="hero-title">🌾 {T["title"]} <span class="hero-gold">• {district}</span></div>
        <div class="hero-sub">{T["subtitle"]}</div>
    </div>
    """,
    unsafe_allow_html=True,
)

# 7. 3-BLOCK WEATHER METRIC CARD + ADVISORY BANNER
weather_info = weather_function_tool(district, offline=force_offline)
if lang == "Urdu":
    alert_html = f"<div class='weather-advisory-ur'>⚠️ موسمی انتباہ: {' | '.join(weather_info['alerts_ur'])}</div>"
else:
    alert_html = f"<div class='weather-advisory-en'>⚠️ Weather Advisory: {' | '.join(weather_info['alerts_en'])}</div>"

st.markdown(
    f"""
    <div class="weather-wrapper">
        <div class="weather-grid">
            <div class="weather-tile">
                <div class="weather-label">{T["wind_lbl"]}</div>
                <div class="weather-val">{weather_info["max_wind"]}</div>
            </div>
            <div class="weather-tile">
                <div class="weather-label">{T["rain_lbl"]}</div>
                <div class="weather-val">{weather_info["total_rain"]}</div>
            </div>
            <div class="weather-tile">
                <div class="weather-label">{T["temp_lbl"]}</div>
                <div class="weather-val">{weather_info["max_temp"]}</div>
            </div>
        </div>
        {alert_html}
    </div>
    """,
    unsafe_allow_html=True,
)

# 8. SIDE-BY-SIDE CROP (RIGHT) & 4 ISSUES (LEFT) WITH MATCHING EMERALD & GOLD BADGES
current_catalog = CROP_CATALOG[lang]
crop_names = list(current_catalog.keys())
active_crop_name = crop_names[st.session_state.crop_idx]

left_issues_col, right_crops_col = st.columns([1.35, 1])

with right_crops_col:
    st.markdown(
        f"""
        <div style="display:flex; align-items:center; gap:10px; margin-bottom:10px; justify-content:{'flex-end' if lang=='Urdu' else 'flex-start'};">
            <span style="background:#047857; color:#ffffff; font-weight:800; padding:3px 11px; border-radius:8px; font-size:1.05rem;">{T['step1_num']}</span>
            <span style="font-size:1.25rem; font-weight:800; color:#065f46;">{T['crop_col_head']}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )
    for idx, c_name in enumerate(crop_names):
        if st.button(
            c_name,
            key=f"crop_btn_{lang}_{idx}",
            type="primary" if st.session_state.crop_idx == idx else "secondary",
            use_container_width=True,
        ):
            st.session_state.crop_idx = idx
            st.rerun()

with left_issues_col:
    st.markdown(
        f"""
        <div style="display:flex; align-items:center; gap:10px; margin-bottom:10px; justify-content:{'flex-end' if lang=='Urdu' else 'flex-start'};">
            <span style="background:#b45309; color:#ffffff; font-weight:800; padding:3px 11px; border-radius:8px; font-size:1.05rem;">{T['step2_num']}</span>
            <span style="font-size:1.25rem; font-weight:800; color:#78350f;">{T['issue_col_head']} ({active_crop_name})</span>
        </div>
        """,
        unsafe_allow_html=True,
    )
    diseases = current_catalog[active_crop_name]
    for idx, (d_label, d_prompt) in enumerate(diseases.items()):
        if st.button(d_label, key=f"dis_{lang}_{st.session_state.crop_idx}_{idx}", use_container_width=True):
            st.session_state.query_text = d_prompt
            st.session_state.workflow_out = None
            st.rerun()

    # Vague Question Test button shown ONLY when Judge Demo Mode is enabled in sidebar
    if judge_mode:
        if st.button(T["vague_btn"], key="judge_vague_btn", use_container_width=True):
            st.session_state.query_text = "Meri fasal ke pattay ajeeb ho rahe hain."
            st.session_state.workflow_out = None
            st.rerun()

st.markdown("---")

# 9. ALTERNATIVE INPUT METHODS (TEXT, VOICE, PHOTO)
st.subheader(T["input_sec"])
m1, m2, m3 = st.columns(3)
with m1:
    if st.button(
        T["btn_text"],
        type="primary" if st.session_state.active_mode == "text" else "secondary",
        use_container_width=True,
    ):
        st.session_state.active_mode = "text"
        st.rerun()
with m2:
    if st.button(
        T["btn_voice"],
        type="primary" if st.session_state.active_mode == "voice" else "secondary",
        use_container_width=True,
    ):
        st.session_state.active_mode = "voice"
        st.rerun()
with m3:
    if st.button(
        T["btn_photo"],
        type="primary" if st.session_state.active_mode == "photo" else "secondary",
        use_container_width=True,
    ):
        st.session_state.active_mode = "photo"
        st.rerun()

if st.session_state.active_mode == "voice":
    st.info("🎙️ مائیکروفون بٹن دبا کر اردو، پنجابی یا انگریزی میں بولیں" if lang == "Urdu" else "🎙️ Tap the microphone below to speak in Urdu, Punjabi, or English:")
    audio_note = st.audio_input("Record Voice Note")
    if audio_note is not None and st.button("🎧 آواز کو تحریر میں بدلیں" if lang == "Urdu" else "🎧 Transcribe Voice", type="primary"):
        if force_offline or not groq_api_key:
            st.warning("Voice transcription requires internet + Groq API Key.")
        else:
            with st.spinner("آواز کو تحریر میں بدلا جا رہا ہے..." if lang == "Urdu" else "Transcribing audio..."):
                try:
                    stt_res = transcribe_voice_note(groq_api_key, audio_note.getvalue(), stt_model=stt_model)
                    st.session_state.query_text = stt_res["transcribed_text"]
                    st.session_state.workflow_out = None
                    st.success(f"Transcribed: {st.session_state.query_text}")
                except Exception as e:
                    st.error(f"Voice error: {e}")

elif st.session_state.active_mode == "photo":
    st.info("📸 پتے، پھل یا سبزی کی تصویر اپ لوڈ کریں" if lang == "Urdu" else "📸 Upload a photo of the affected leaf, fruit, or crop:")
    photo_file = st.file_uploader("Upload Photo", type=["jpg", "jpeg", "png", "webp"])
    if photo_file is not None:
        p_col1, p_col2 = st.columns([1, 2])
        with p_col1:
            st.image(photo_file, use_container_width=True)
        with p_col2:
            if force_offline or not groq_api_key:
                st.warning("Photo inspection requires internet + Groq API Key.")
            elif st.button("🔍 تصویر چیک کریں" if lang == "Urdu" else "🔍 Analyze Photo", type="primary"):
                with st.spinner("تصویر کا معائنہ کیا جا رہا ہے..." if lang == "Urdu" else "Inspecting photo..."):
                    try:
                        vis_obs = analyze_crop_photo(groq_api_key, photo_file.getvalue(), vision_model=vision_model)
                        if "UNCLEAR_IMAGE" in vis_obs:
                            st.warning("تصویر واضح نہیں ہے، براہ کرم پتے یا فصل کی قریب سے صاف تصویر لگائیں۔" if lang == "Urdu" else "Image unclear. Please upload a closer leaf photo.")
                        else:
                            st.session_state.query_text = f"[Photo Observation]: {vis_obs}"
                            st.session_state.workflow_out = None
                            st.success("تصویر کی تشخیص مکمل!" if lang == "Urdu" else "Visual symptoms extracted!")
                    except Exception as e:
                        st.error(f"Vision error: {e}")

# 10. EDITABLE QUERY BOX & RUN BUTTON
edited_query = st.text_area(
    T["query_lbl"],
    value=st.session_state.query_text,
    height=90,
    placeholder=T["query_ph"],
)

class SilentTracker:
    def write(self, *args, **kwargs):
        pass
    def progress(self, *args, **kwargs):
        pass

def trigger_pipeline(input_str: str):
    st.session_state.query_text = input_str
    if force_offline or not groq_api_key:
        st.session_state.workflow_out = offline_fallback(input_str, weather_info, uploaded_pdfs=govt_pdfs)
    else:
        with st.spinner(T["spinner"]):
            if judge_mode:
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
            else:
                dummy = SilentTracker()
                out = run_5_stage_workflow(
                    api_key=groq_api_key,
                    query_text=input_str,
                    district=district,
                    weather_info=weather_info,
                    status_box=dummy,
                    progress_bar=dummy,
                    model_name=selected_model,
                    govt_pdfs=govt_pdfs,
                )
        st.session_state.workflow_out = out

if st.button(T["run_btn"], type="primary", use_container_width=True):
    if not edited_query.strip():
        st.warning("براہ کرم اوپر سے کوئی فصل اور مسئلہ منتخب کریں یا اپنا سوال لکھیں۔" if lang == "Urdu" else "Please select a crop and issue above or type your question first.")
    else:
        try:
            trigger_pipeline(edited_query.strip())
        except Exception as err:
            st.error(f"Execution error: {err}")

# 11. RENDER RESULTS OR CLARIFICATION RETURN LOOP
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
            "آپ کا جواب:" if lang == "Urdu" else "Your Answer:",
            placeholder="مثلاً: گندم کی فصل ہے اور پتوں پر پیلا پاؤڈر ہے..." if lang == "Urdu" else "e.g., It is wheat crop with yellow powder on leaves...",
        )
        if st.button(T["reply_btn"], type="primary"):
            if user_reply.strip():
                merged = f"{st.session_state.query_text} | Clarification Answer: {user_reply.strip()}"
                trigger_pipeline(merged)
                st.rerun()
            else:
                st.warning("براہ کرم پہلے اپنا جواب لکھیں۔" if lang == "Urdu" else "Please enter your answer first.")

    elif out.get("status") == "COMPLETE":
        sev = out.get("severity_level", "MODERATE").upper()
        if "HIGH" in sev:
            sev_badge = "🚨 فوری توجہ درکار (Urgent Action Needed)"
            sev_pill = "pill-incorrect"
        elif "MODERATE" in sev:
            sev_badge = "⚠️ درمیانہ خطرہ — بروقت احتیاط کریں (Moderate Risk)"
            sev_pill = "pill-ambiguous"
        else:
            sev_badge = "✅ معمول کی دیکھ بھال (Routine Care)"
            sev_pill = "pill-correct"

        if judge_mode:
            grade = out.get("retrieval_grade", "CORRECT").upper()
            pill = "pill-correct" if grade == "CORRECT" else ("pill-ambiguous" if grade == "AMBIGUOUS" else "pill-incorrect")
            st.markdown(
                f"""
                <div class="result-card">
                    <span class="{sev_pill}">{sev_badge}</span> &nbsp;
                    <span class="{pill}">CRAG GRADE: {grade}</span>
                    <p style="margin-top:10px; margin-bottom:0;"><strong>CRAG Verification:</strong> {out.get("correction_note", "")}</p>
                </div>
                """,
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                f"""
                <div class="result-card" style="text-align:center;">
                    <span class="{sev_pill}" style="font-size:0.95rem; padding:6px 16px;">{sev_badge}</span>
                </div>
                """,
                unsafe_allow_html=True,
            )

        left_col, right_col = st.columns(2)
        with left_col:
            st.subheader(T["brief_head"])
            st.markdown(f"<div class='result-card'>{out.get('extension_officer_brief_en', '')}</div>", unsafe_allow_html=True)

            chem_needed = out.get("chemical_needed", True)
            salt_str = str(out.get("generic_salt", "")).lower()
            if not chem_needed or "none" in salt_str or "do not buy" in salt_str:
                st.markdown(
                    f"""
                    <div class="urdu-panel" style="direction:ltr; text-align:left; font-size:1.0rem; line-height:1.6;">
                        <h4 style="color:#065f46; margin:0 0 6px 0;">{T["no_chem_head"]}</h4>
                        <p style="margin:4px 0;"><strong>Status:</strong> {out.get("generic_salt", "No chemical spray required.")}</p>
                        <p style="margin:4px 0;"><strong>Guidance:</strong> {out.get("dosage_note", "Follow non-chemical cultural / cooling steps above.")}</p>
                        <p style="margin:4px 0;"><strong>Official Helpline:</strong> 0800-17000 (Punjab Agriculture Dept)</p>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
            else:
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

            if judge_mode:
                with st.expander("📚 View Grounded VectorStore Evidence (Judge View)"):
                    st.code(out.get("raw_docs", ""), language="text")

        with right_col:
            st.subheader(T["urdu_head"])
            st.markdown(f"<div class='urdu-panel'>{out.get('farmer_advice_urdu', '')}</div>", unsafe_allow_html=True)
            st.markdown(
                f"""
                <div class="result-card">
                    <strong style="color:#b45309;">Roman Urdu (آسان رومن اردو):</strong><br><br>
                    {out.get("farmer_advice_roman_urdu", "")}
                </div>
                """,
                unsafe_allow_html=True,
            )
