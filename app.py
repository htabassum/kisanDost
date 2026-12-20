import os
import re
import json
import streamlit as st
from tools import (
    PUNJAB_DISTRICTS,
    weather_function_tool,
    get_all_knowledge_chunks,
    extract_pdf_chunks,
)
from workflow import (
    transliterate_to_urdu,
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

def clean_urdu_text(text: str, allow_questions: bool = False) -> str:
    """Replaces dashes, °C, units, and stray '?'/'؟' (converting them to Urdu full stops '۔' in advice/parchi)."""
    if not text:
        return ""
    text = re.sub(r"(\d+)\s*[\u2010-\u2015\-\?؟]\s*(\d+)", r"\1 سے \2", text)
    text = re.sub(r"(\d+(?:\.\d+)?)\s*°\s*[Cc]", r"\1 ڈگری سینٹی گریڈ", text)
    text = text.replace("km/h", "کلومیٹر فی گھنٹہ").replace(">", "زیادہ از ").replace("<", "کم از ")
    text = text.replace("\ufffd", "")
    if not allow_questions:
        text = text.replace("؟", "۔").replace("?", "۔")
    return text

def format_steps_html(text: str, is_urdu: bool = False) -> str:
    """Formats numbered steps onto clean readable lines and cleans Urdu punctuation."""
    if not text:
        return ""
    if is_urdu:
        text = clean_urdu_text(text, allow_questions=False)
    cleaned = re.sub(r"\s+(?=(?:\d+|[١٢٣٤٥٦٧٨٩])\.\s)", "<br><br>• ", text.strip())
    if re.match(r"^(?:\d+|[١٢٣٤٥٦٧٨٩])\.\s", cleaned):
        cleaned = "• " + cleaned
    return cleaned

# 2. SEPARATE URDU & ENGLISH UI TEXT
UI = {
    "Urdu": {
        "title": "کسان دوست",
        "subtitle": "پنجاب محکمہ زراعت اور بعد از برداشت مشاورتی ایجنٹ • مستند اور محفوظ رہنمائی",
        "district_lbl": "📍 اپنا ضلع / زرعی زون منتخب کریں",
        "wind_lbl": "تیز ہوا",
        "rain_lbl": "متوقع بارش",
        "temp_lbl": "زیادہ درجہ حرارت",
        "step1_num": "١",
        "crop_col_head": "فصل منتخب کریں",
        "step2_num": "٢",
        "issue_col_head": "اس فصل کا مسئلہ منتخب کریں",
        "input_sec": "یا اپنا مسئلہ خود بتائیں (نیا سوال لکھیں، بولیں یا تصویر لگائیں)",
        "btn_text": "⌨️ نیا سوال لکھیں",
        "btn_voice": "🎙️ اردو / پنجابی آواز",
        "btn_photo": "📸 پتے / فصل کی تصویر",
        "query_lbl": "آپ کا سوال / منتخب کردہ مسئلہ:",
        "query_ph": "یہاں اپنی فصل کا مسئلہ لکھیں (رومن اردو یا اردو میں)...",
        "convert_ur_btn": "🔄 رومن اردو کو اردو رسم الخط میں بدلیں",
        "run_btn": "🌾 زرعی مشورہ حاصل کریں",
        "spinner": "موسم اور سرکاری ہدایات کے مطابق مشورہ تیار ہو رہا ہے...",
        "clarify_head": "⚠️ وضاحت درکار ہے: غلط اسپرے سے بچنے کے لیے ان سوالات کے جواب دیں",
        "clarify_sub": "آپ کی پچھلی معلومات محفوظ ہیں۔ نیچے جواب لکھ کر دوبارہ بٹن دبائیں:",
        "reply_btn": "🔄 جواب جمع کریں اور مشورہ دیکھیں",
        "urdu_head": "🌾 کسان کے لیے عملی ہدایات (اردو)",
        "roman_lbl": "📱 رومن اردو ہدایات (Roman Urdu)",
        "slip_head": "🧾 کھاد اور زرعی ادویات کی پرچی (اصل سالٹ کا نام)",
        "slip_dl": "📥 پرچی محفوظ / ڈاؤن لوڈ کریں",
        "no_chem_head": "✅ دوائی یا اسپرے خریدنے کی ضرورت نہیں",
        "vague_btn": "🧪 مبہم سوال ٹیسٹ (صرف ججز کے لیے)",
    },
    "English": {
        "title": "Kisan-Dost",
        "subtitle": "Grounded Punjab Agriculture Extension & Post-Harvest Advisor • Zero-Hallucination CRAG",
        "district_lbl": "📍 Select Punjab District / Zone",
        "wind_lbl": "Max Wind (72h)",
        "rain_lbl": "Expected Rain",
        "temp_lbl": "Max Temp (72h)",
        "step1_num": "1",
        "crop_col_head": "Select Crop",
        "step2_num": "2",
        "issue_col_head": "Select Issue for This Crop",
        "input_sec": "Or Describe Your Own Problem (Write, Speak, or Upload Photo)",
        "btn_text": "⌨️ Write New Question",
        "btn_voice": "🎙️ Speak Voice Note",
        "btn_photo": "📸 Upload Crop Photo",
        "query_lbl": "Your Question / Selected Crop Issue:",
        "query_ph": "Type your crop problem here or pick an issue above...",
        "run_btn": "🌾 Get Crop & Weather Advice",
        "spinner": "Preparing weather-aware advice from verified Punjab Agriculture guidelines...",
        "clarify_head": "⚠️ Quick Clarification Needed: Answer 2–3 Questions First",
        "clarify_sub": "Your previous message is saved. Answer below to get exact advice:",
        "reply_btn": "🔄 Submit Answers & Get Advice",
        "action_head": "🌾 Farmer Action Plan",
        "slip_head": "🧾 Khad-Shop Generic Salt Buying Slip (Stop Dealer Markups)",
        "slip_dl": "📥 Download Buying Slip (.txt)",
        "no_chem_head": "✅ No Chemical Spray Needed (Save Your Money)",
        "vague_btn": "🧪 Vague Query Test (For Judges Only)",
    },
}

# PURE URDU & PURE ENGLISH CROP CATALOGS (4 ISSUES PER CROP)
CROP_CATALOG = {
    "Urdu": {
        "🌾 گندم": {
            "١. پیلا کنگی (پتوں پر پیلی دھاریاں)": "میری گندم کی فصل کے پتوں پر پیلا پاؤڈر اور دھاریاں بن رہی ہیں۔",
            "٢. گندم کا تیلا (سِٹوں پر کیڑا)": "گندم کے سِٹوں اور پتوں پر سبز تیلا لگ گیا ہے۔",
            "٣. کانگیاری (کالا سِٹہ)": "گندم کے کچھ سِٹے کالے پاؤڈر میں بدل گئے ہیں۔",
            "٤. یوریا کھاد اور آبپاشی کا وقت": "گندم کی فصل میں یوریا کھاد اور پانی لگانے کا صحیح وقت اور موسم بتا دیں۔",
        },
        "🌿 کپاس": {
            "١. سفید مکھی کا حملہ (پتوں کے نیچے)": "کپاس کے پتوں کے نیچے سفید مکھی بہت زیادہ ہو گئی ہے۔",
            "٢. مروڑ روگ (پتے اوپر مڑنا)": "کپاس کے پتے اوپر کو مڑ رہے ہیں اور رگیں موٹی ہو رہی ہیں۔",
            "٣. گلابی سنڈی (ٹینڈے کی سنڈی)": "کپاس کے پھول اور ٹینڈوں میں گلابی سنڈی لگ گئی ہے۔",
            "٤. بارش سے ٹینڈوں کا گلنا": "بارش اور نمی کی وجہ سے کپاس کے ٹینڈے گل رہے ہیں اور گر رہے ہیں۔",
        },
        "🍚 چاول": {
            "١. دھان کی سنڈی (کونپل سوکھنا)": "دھان (چاول) کے پودوں کی درمیانی کونپل سوکھ رہی ہے اور سنڈی لگی ہے۔",
            "٢. پتا لپیٹ سنڈی": "چاول کے پتے مڑے ہوئے ہیں اور اندر سے سبز مادہ کھایا ہوا ہے۔",
            "٣. پتوں کا جھلساؤ": "چاول کے پتے کناروں سے پیلے اور خشک ہو کر جھلسا رہے ہیں۔",
            "٤. بارش سے پہلے کٹائی اور حفاظت": "اگلے دو دن میں بارش کا امکان ہے، چاول کی کٹائی اور صفائی کیسے کریں؟",
        },
        "🥭 پھل و سبزیاں": {
            "١. شدید گرمی میں پھل اور سبزی کی حفاظت": "گرمی بہت زیادہ ہے، ٹماٹر اور آم منڈی لے جاتے ہوئے خراب ہو رہے ہیں۔",
            "٢. پھل کی مکھی (آم، امرود، کریلا)": "پھلوں اور سبزیوں میں پھل کی مکھی کے سوراخ اور کیڑے پڑ رہے ہیں۔",
            "٣. آم کا انتھراکنوز (بیماری)": "ملتان کے چونسہ آم کے باغ میں انتھراکنوز اور پھل کی مکھی کا مسئلہ ہے۔",
            "٤. فصل کی بعد از برداشت پیکنگ": "پھل اور سبزیوں کو منڈی لے جانے کے لیے خراب ہونے سے کیسے بچایا جائے؟",
        },
    },
    "English": {
        "🌾 Wheat": {
            "1. Yellow Rust (Yellow Stripes on Leaves)": "My wheat crop leaves have yellow-orange powdery stripes.",
            "2. Wheat Aphid (Green Insects on Ears)": "Green aphids (tela) are attacking my wheat ears and upper leaves.",
            "3. Loose Smut (Black Powdery Ears)": "Some wheat ears have turned into a black powdery mass.",
            "4. Urea Fertilizer & Irrigation Timing": "What is the right weather and timing for urea fertilizer and irrigation in wheat?",
        },
        "🌿 Cotton": {
            "1. Whitefly Attack (Under Leaves)": "Heavy whitefly infestation is visible under my cotton leaves.",
            "2. Cotton Leaf Curl Virus (Upward Curling)": "My cotton leaves are curling upward with thickened veins.",
            "3. Pink Bollworm (Damaged Bolls)": "Pink bollworm larvae are damaging flowers and green cotton bolls.",
            "4. Boll Rot & Rain Management": "Cotton bolls are rotting and dropping due to humid weather and rain.",
        },
        "🍚 Rice": {
            "1. Rice Stem Borer (Dead Heart Shoot)": "Central shoots of my paddy plants are drying up due to stem borer.",
            "2. Rice Leaf Folder": "Rice leaves are folded into tubes with white scraped streaks.",
            "3. Bacterial Leaf Blight": "Rice leaves are turning yellow-orange from the margins and drying up.",
            "4. Pre-Rain Harvesting & Grain Safety": "Rain is expected in 48 hours; how should I harvest and protect paddy grain?",
        },
        "🥭 Fruits & Vegetables": {
            "1. Heatwave Post-Harvest Spoilage Protection": "Extreme heat is spoiling my harvested tomatoes and mangoes on the way to mandi.",
            "2. Fruit Fly Control (Mango, Guava, Gourds)": "Fruit flies are puncturing ripening mangoes and bitter gourds with maggots.",
            "3. Mango Anthracnose (Govt PDF Test)": "My Chaunsa mango orchard in Multan has anthracnose spots and fruit fly.",
            "4. Ventilated Crate Packing for Mandi": "How should I pack harvested fruits and vegetables to prevent bruising and rot?",
        },
    },
}

# BILINGUAL URDU OFFLINE POCKET CARDS (FOR ZERO-INTERNET VILLAGES)
URDU_OFFLINE_CARDS = [
    "🌾 گندم — پیلا کنگی (پتوں پر پیلی دھاریاں)\nعلامات: پتوں پر پیلا پاؤڈر اور دھاریاں۔\nغیر کیمیائی حل: یوریا کھاد فوری بند کریں اور کھیت کے کناروں سے جڑی بوٹیاں تلف کریں۔\nمستند زرعی سالٹ: پروپیکونازول (Propiconazole 25% EC) صرف 10% سے زیادہ حملہ ہونے پر اور تیز ہوا نہ ہو۔\nہیلپ لائن: 0800-17000",
    "🌾 گندم — گندم کا تیلا (سِٹوں پر کیڑا)\nعلامات: سِٹوں اور پتوں پر سبز یا کالا تیلا۔\nغیر کیمیائی حل: فوری زہر اسپرے نہ کریں، دوست کیڑے (لیڈی برڈ بھونڈی) محفوظ رکھیں اور کھیت کے کناروں پر سادہ پانی کا پریشر اسپرے کریں۔\nمستند زرعی سالٹ: امیڈاکلوپرڈ (Imidacloprid 20% SL) صرف شدید حملے کی صورت میں۔\nہیلپ لائن: 0800-17000",
    "🌾 گندم — کانگیاری (کالا سِٹہ)\nعلامات: سِٹے کالے پاؤڈر میں بدل جانا۔\nحل: کھڑی فصل پر کوئی اسپرے اثر نہیں کرتا۔ متاثرہ سِٹوں پر پلاسٹک تھیلی چڑھا کر پودا جڑ سمیت اکھاڑیں اور جلا دیں یا گہرا دبا دیں۔\nہیلپ لائن: 0800-17000",
    "🌿 کپاس — سفید مکھی اور مروڑ روگ\nعلامات: پتوں کا اوپر مڑنا اور نیچے سفید مکھی۔\nغیر کیمیائی حل: شروع میں متاثرہ پودے اکھاڑ کر دبا دیں، فی ایکڑ 8 سے 10 پیلے چپکنے والے کارڈ لگائیں۔\nمستند زرعی سالٹ: پائری پروکسی فن (Pyriproxyfen 10.8% EC) یا ایسیٹامیپرڈ (Acetamiprid 20% SP)۔\nہیلپ لائن: 0800-17000",
    "🌿 کپاس — گلابی سنڈی\nعلامات: پھولوں کا بند رہنا اور ٹینڈوں میں گلابی سنڈی۔\nغیر کیمیائی حل: فی ایکڑ 5 سے 6 جنسی پھندے لگائیں اور چنائی کے بعد چھڑیوں پر بھیڑ بکریاں چرائیں۔\nمستند زرعی سالٹ: ایمامیکٹن بینزویٹ (Emamectin Benzoate 1.9% EC)۔\nہیلپ لائن: 0800-17000",
    "🌿 کپاس — بارش سے ٹینڈوں کا گلنا\nعلامات: نمی اور بارش سے ٹینڈوں پر سیاہ دھبے اور گلنا۔\nغیر کیمیائی حل: کھیت سے فالتو بارش کا پانی فوری نکالیں اور یوریا کھاد روک دیں۔\nمستند زرعی سالٹ: کاپر آکسی کلورائیڈ (Copper Oxychloride 50% WP) بارش رکنے کے بعد۔\nہیلپ لائن: 0800-17000",
    "🍚 چاول — دھان کی سنڈی اور پتا لپیٹ سنڈی\nعلامات: درمیانی کونپل سوکھنا یا پتوں کا لپٹنا۔\nغیر کیمیائی حل: کھیت سے 3 سے 4 دن پانی خشک کریں، صبح کے وقت فصل پر رسی پھیریں اور یوریا کم رکھیں۔\nمستند زرعی سالٹ: کارٹاپ ہائیڈروکلورائیڈ (Cartap Hydrochloride)۔\nہیلپ لائن: 0800-17000",
    "🍚 چاول — پتوں کا جھلساؤ (BLB)\nعلامات: پتوں کے کناروں سے پیلا اور خشک ہونا۔\nحل: کیمیائی اسپرے بے اثر ہے۔ کھیت کا پانی 4 سے 5 دن کے لیے نکال دیں اور یوریا کھاد مکمل بند کر دیں۔\nہیلپ لائن: 0800-17000",
    "🥭 پھل و سبزیاں — پھل کی مکھی اور بعد از برداشت حفاظت\nعلامات: پھل میں سوراخ یا گرمی میں سبزیوں کا گلنا۔\nغیر کیمیائی حل: گرے ہوئے پھل روزانہ زمین میں دبائیں، میتھائل یوجینول پھندے لگائیں، صبح 9 بجے سے پہلے تڑائی کریں اور ہوا دار کریٹ استعمال کریں۔\nہیلپ لائن: 0800-17000",
]

# 3. SESSION STATE
for key, val in {
    "ui_lang": "Urdu",
    "district_key": "multan",
    "crop_idx": None,
    "issue_idx": None,
    "active_mode": None,
    "query_text": "",
    "workflow_out": None,
}.items():
    if key not in st.session_state:
        st.session_state[key] = val

lang = st.session_state.ui_lang
is_ur = lang == "Urdu"
T = UI[lang]

# 4. SIDEBAR
with st.sidebar:
    st.header("⚙️ ترتیبات" if is_ur else "⚙️ Settings")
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
    district_keys = list(PUNJAB_DISTRICTS.keys())
    st.selectbox(
        T["district_lbl"],
        options=district_keys,
        key="district_key",
        format_func=lambda k: PUNJAB_DISTRICTS[k]["ur" if is_ur else "en"],
    )
    chosen_dist_key = st.session_state.district_key
    district_display_name = PUNJAB_DISTRICTS[chosen_dist_key]["ur" if is_ur else "en"]

    force_offline = st.toggle("📡 آف لائن موڈ (بغیر انٹرنیٹ)" if is_ur else "📡 Village Offline Mode (No Internet)", value=False)
    judge_mode = st.toggle("👨‍⚖️ Judge Demo Mode (Technical RAG & Tests)", value=False)

    st.divider()
    st.subheader("📄 سرکاری PDF اپ لوڈ کریں" if is_ur else "📄 Upload Govt Crop PDF")
    govt_pdfs = st.file_uploader(
        "Upload Punjab / AARI Crop PDFs",
        type=["pdf"],
        accept_multiple_files=True,
    )

    kb_chunks = get_all_knowledge_chunks(govt_pdfs)
    pdf_extra = extract_pdf_chunks(govt_pdfs)
    offline_data = (URDU_OFFLINE_CARDS + pdf_extra) if is_ur else kb_chunks
    has_pdf = len(pdf_extra) > 0
    pdf_chip = (
        f"""<button class="chip" onclick="filterCrop('[OFFICIAL GOVT PDF', this)">{'📄 سرکاری PDF ہدایات' if is_ur else '📄 Uploaded Govt PDF'}</button>"""
        if has_pdf
        else ""
    )

    offline_html = f"""<!DOCTYPE html>
<html lang="{'ur' if is_ur else 'en'}" dir="{'rtl' if is_ur else 'ltr'}">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{'کسان دوست — آف لائن پاکٹ گائیڈ' if is_ur else 'Kisan-Dost Offline Pocket App'}</title>
<style>
body {{ font-family: sans-serif; background: #f6f3eb; color: #1b2e23; padding: 18px; line-height: 1.85; }}
h2 {{ color: #065f46; margin-bottom: 6px; }}
.chips {{ display: flex; flex-wrap: wrap; gap: 10px; margin: 14px 0 18px 0; }}
.chip {{ background: #ffffff; color: #065f46; border: 2px solid #047857; border-radius: 999px; padding: 9px 16px; font-size: 15px; font-weight: bold; cursor: pointer; }}
.chip.active, .chip:hover {{ background: #047857; color: #ffffff; }}
.card {{ background: #ffffff; border: 1.5px solid #059669; border-radius: 12px; padding: 15px; margin-bottom: 12px; white-space: pre-wrap; font-size: 16px; box-shadow: 0 2px 6px rgba(0,0,0,0.04); }}
</style>
</head>
<body>
<h2>🌾 {'کسان دوست — بغیر انٹرنیٹ دیہی گائیڈ' if is_ur else 'Kisan-Dost (کسان دوست) — Offline Village Guide'}</h2>
<p>{'سرکاری زرعی ہیلپ لائن:' if is_ur else 'Punjab Agriculture Helpline:'} <strong>0800-17000</strong></p>
<div class="chips">
  <button class="chip active" onclick="filterCrop('', this)">{'سب فصلیں' if is_ur else 'All Crops'}</button>
  <button class="chip" onclick="filterCrop('{'گندم' if is_ur else 'wheat'}', this)">{'🌾 گندم' if is_ur else '🌾 Wheat'}</button>
  <button class="chip" onclick="filterCrop('{'کپاس' if is_ur else 'cotton'}', this)">{'🌿 کپاس' if is_ur else '🌿 Cotton'}</button>
  <button class="chip" onclick="filterCrop('{'چاول' if is_ur else 'rice'}', this)">{'🍚 چاول' if is_ur else '🍚 Rice'}</button>
  <button class="chip" onclick="filterCrop('{'پھل' if is_ur else 'fruit'}', this)">{'🥭 پھل و سبزیاں' if is_ur else '🥭 Fruits & Veg'}</button>
  {pdf_chip}
</div>
<div id="out"></div>
<script>
const data = {json.dumps(offline_data, ensure_ascii=False)};
function render(list) {{
  document.getElementById('out').innerHTML = list.map(x => `<div class="card">${{x}}</div>`).join('');
}}
function filterCrop(keyword, btn) {{
  document.querySelectorAll('.chip').forEach(c => c.classList.remove('active'));
  btn.classList.add('active');
  if (!keyword) {{
    render(data);
  }} else {{
    const k = keyword.toLowerCase();
    render(data.filter(x => x.toLowerCase().includes(k)));
  }}
}}
render(data);
</script>
</body>
</html>"""
    st.download_button(
        "📥 آف لائن ایپ ڈاؤن لوڈ کریں" if is_ur else "📥 Download Offline HTML App",
        data=offline_html,
        file_name="Kisan_Dost_Offline_Pocket_UR.html" if is_ur else "Kisan_Dost_Offline_Pocket_EN.html",
        mime="text/html",
    )

# 5. TOP LANGUAGE PILL BUTTONS ("اردو" & "English")
lang_col1, lang_col2 = st.columns(2)
with lang_col1:
    if st.button(
        "اردو",
        type="primary" if is_ur else "secondary",
        use_container_width=True,
    ):
        st.session_state.ui_lang = "Urdu"
        st.session_state.issue_idx = None
        st.rerun()
with lang_col2:
    if st.button(
        "English",
        type="primary" if not is_ur else "secondary",
        use_container_width=True,
    ):
        st.session_state.ui_lang = "English"
        st.session_state.issue_idx = None
        st.rerun()

# Dynamic RTL/LTR alignment + soft highlight for selected masla
st.markdown(
    f"""
    <style>
    textarea, input {{
        direction: {'rtl' if is_ur else 'ltr'} !important;
        text-align: {'right' if is_ur else 'left'} !important;
        font-size: 1.05rem !important;
    }}
    .selected-masla-box {{
        background-color: #d1fae5;
        border: 2px solid #059669;
        color: #064e3b;
        border-radius: 999px;
        padding: 9px 18px;
        text-align: center;
        font-weight: 800;
        margin-bottom: 8px;
        box-shadow: 0 2px 4px rgba(5, 150, 105, 0.15);
    }}
    </style>
    """,
    unsafe_allow_html=True,
)

# 6. HERO BANNER
st.markdown(
    f"""
    <div class="hero-box" dir="{'rtl' if is_ur else 'ltr'}" style="text-align:{'right' if is_ur else 'left'};">
        <div class="hero-title">🌾 {T["title"]} <span class="hero-gold">• {district_display_name}</span></div>
        <div class="hero-sub">{T["subtitle"]}</div>
    </div>
    """,
    unsafe_allow_html=True,
)

# 7. 3-BLOCK WEATHER METRIC CARD + ADVISORY BANNER
weather_info = weather_function_tool(chosen_dist_key, offline=force_offline)
if is_ur:
    clean_alerts_ur = [clean_urdu_text(a, allow_questions=False) for a in weather_info["alerts_ur"]]
    alert_html = f"<div class='weather-advisory-ur'>⚠️ موسمی انتباہ: {' | '.join(clean_alerts_ur)}</div>"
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

# 8. CROP & ISSUES SECTION (STEP 2 STAYS COMPLETELY HIDDEN UNTIL A CROP IS SELECTED)
current_catalog = CROP_CATALOG[lang]
crop_names = list(current_catalog.keys())

if is_ur:
    issues_col, crops_col = st.columns([1.35, 1])
else:
    crops_col, issues_col = st.columns([1, 1.35])

with crops_col:
    st.markdown(
        f"""
        <div dir="{'rtl' if is_ur else 'ltr'}" style="display:flex; align-items:center; gap:10px; margin-bottom:12px;">
            <span style="background:#047857; color:#ffffff; font-weight:800; padding:3px 12px; border-radius:8px; font-size:1.05rem;">{T['step1_num']}</span>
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
            st.session_state.issue_idx = None
            st.rerun()

with issues_col:
    if st.session_state.crop_idx is not None:
        active_crop_name = crop_names[st.session_state.crop_idx]
        st.markdown(
            f"""
            <div dir="{'rtl' if is_ur else 'ltr'}" style="display:flex; align-items:center; gap:10px; margin-bottom:12px;">
                <span style="background:#b45309; color:#ffffff; font-weight:800; padding:3px 12px; border-radius:8px; font-size:1.05rem;">{T['step2_num']}</span>
                <span style="font-size:1.25rem; font-weight:800; color:#78350f;">{T['issue_col_head']} ({active_crop_name})</span>
            </div>
            """,
            unsafe_allow_html=True,
        )
        diseases = current_catalog[active_crop_name]
        for idx, (d_label, d_prompt) in enumerate(diseases.items()):
            if st.session_state.issue_idx == idx:
                st.markdown(f"<div class='selected-masla-box' dir='{'rtl' if is_ur else 'ltr'}'>✓ {d_label}</div>", unsafe_allow_html=True)
            else:
                if st.button(d_label, key=f"dis_{lang}_{st.session_state.crop_idx}_{idx}", type="secondary", use_container_width=True):
                    st.session_state.issue_idx = idx
                    st.session_state.active_mode = None
                    st.session_state.query_text = d_prompt
                    st.session_state.workflow_out = None
                    st.rerun()

    if judge_mode:
        if st.button(T["vague_btn"], key="judge_vague_btn", use_container_width=True):
            st.session_state.crop_idx = None
            st.session_state.issue_idx = None
            st.session_state.active_mode = "text"
            st.session_state.query_text = "میری فصل کے پتے عجیب ہو رہے ہیں۔" if is_ur else "My crop leaves look weird."
            st.session_state.workflow_out = None
            st.rerun()

st.markdown("---")

# 9. CUSTOM INPUT METHODS (NO BUTTON SELECTED BY DEFAULT ON LOAD)
st.markdown(
    f"<h3 dir='{'rtl' if is_ur else 'ltr'}' style='text-align:{'right' if is_ur else 'left'}; color:#1b2e23;'>{T['input_sec']}</h3>",
    unsafe_allow_html=True,
)
m1, m2, m3 = st.columns(3)
with m1:
    if st.button(
        T["btn_text"],
        type="primary" if st.session_state.active_mode == "text" else "secondary",
        use_container_width=True,
    ):
        st.session_state.active_mode = "text"
        st.session_state.crop_idx = None
        st.session_state.issue_idx = None
        st.session_state.query_text = ""
        st.session_state.workflow_out = None
        st.rerun()
with m2:
    if st.button(
        T["btn_voice"],
        type="primary" if st.session_state.active_mode == "voice" else "secondary",
        use_container_width=True,
    ):
        st.session_state.active_mode = "voice"
        st.session_state.crop_idx = None
        st.session_state.issue_idx = None
        st.session_state.query_text = ""
        st.session_state.workflow_out = None
        st.rerun()
with m3:
    if st.button(
        T["btn_photo"],
        type="primary" if st.session_state.active_mode == "photo" else "secondary",
        use_container_width=True,
    ):
        st.session_state.active_mode = "photo"
        st.session_state.crop_idx = None
        st.session_state.issue_idx = None
        st.session_state.query_text = ""
        st.session_state.workflow_out = None
        st.rerun()

if st.session_state.active_mode == "voice":
    st.info("🎙️ مائیکروفون بٹن دبا کر اردو میں بولیں، پھر نیچے 'آواز کو تحریر میں بدلیں' دبائیں" if is_ur else "🎙️ Tap the microphone below to speak, then click 'Transcribe Voice':")
    audio_note = st.audio_input("Record Voice Note")
    if audio_note is not None and st.button("🎧 آواز کو تحریر میں بدلیں" if is_ur else "🎧 Transcribe Voice", type="primary"):
        if force_offline or not groq_api_key:
            st.warning("Voice transcription requires internet + Groq API Key.")
        else:
            with st.spinner("آواز کو تحریر میں بدلا جا رہا ہے..." if is_ur else "Transcribing audio..."):
                try:
                    stt_res = transcribe_voice_note(groq_api_key, audio_note.getvalue(), stt_model=stt_model, ui_lang=lang)
                    st.session_state.query_text = stt_res["transcribed_text"]
                    st.session_state.workflow_out = None
                    st.success(stt_res["transcribed_text"])
                except Exception as e:
                    st.error(f"Voice error: {e}")

elif st.session_state.active_mode == "photo":
    st.info("📸 پتے، پھل یا سبزی کی تصویر اپ لوڈ کریں، پھر 'تصویر چیک کریں' دبائیں" if is_ur else "📸 Upload a photo of the affected leaf, fruit, or crop, then click 'Analyze Photo':")
    photo_file = st.file_uploader("Upload Photo", type=["jpg", "jpeg", "png", "webp"])
    if photo_file is not None:
        p_col1, p_col2 = st.columns([1, 2])
        with p_col1:
            st.image(photo_file, use_container_width=True)
        with p_col2:
            if force_offline or not groq_api_key:
                st.warning("Photo inspection requires internet + Groq API Key.")
            elif st.button("🔍 تصویر چیک کریں" if is_ur else "🔍 Analyze Photo", type="primary"):
                with st.spinner("تصویر کا معائنہ کیا جا رہا ہے..." if is_ur else "Inspecting photo..."):
                    try:
                        vis_obs = analyze_crop_photo(groq_api_key, photo_file.getvalue(), vision_model=vision_model, ui_lang=lang)
                        if "UNCLEAR_IMAGE" in vis_obs:
                            st.warning("تصویر واضح نہیں ہے، براہ کرم پتے یا فصل کی قریب سے صاف تصویر لگائیں۔" if is_ur else "Image unclear. Please upload a closer leaf photo.")
                        else:
                            prefix = "تصویر کا مشاہدہ: " if is_ur else "Photo Observation: "
                            st.session_state.query_text = f"{prefix}{vis_obs}"
                            st.session_state.workflow_out = None
                            st.success("تصویر کی تشخیص مکمل!" if is_ur else "Visual symptoms extracted!")
                    except Exception as e:
                        st.error(f"Vision error: {e}")

# 10. EDITABLE QUERY BOX, ROMAN-TO-URDU BUTTON & RUN BUTTON
st.markdown(
    f"<div dir='{'rtl' if is_ur else 'ltr'}' style='text-align:{'right' if is_ur else 'left'}; font-weight:700; margin-top:8px;'>{T['query_lbl']}</div>",
    unsafe_allow_html=True,
)
edited_query = st.text_area(
    T["query_lbl"],
    value=st.session_state.query_text,
    height=90,
    placeholder=T["query_ph"],
    label_visibility="collapsed",
)

if is_ur:
    if st.button(T["convert_ur_btn"], type="secondary"):
        if not edited_query.strip():
            st.warning("پہلے نیچے خانے میں رومن اردو میں اپنا مسئلہ لکھیں۔")
        elif force_offline or not groq_api_key:
            st.warning("اردو رسم الخط میں تبدیلی کے لیے انٹرنیٹ اور Groq API Key درکار ہے۔")
        else:
            with st.spinner("اردو میں تبدیل کیا جا رہا ہے..."):
                try:
                    urdu_converted = transliterate_to_urdu(groq_api_key, edited_query.strip(), model_name=selected_model)
                    st.session_state.query_text = urdu_converted
                    st.rerun()
                except Exception as e:
                    st.error(f"Conversion error: {e}")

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
        try:
            with st.spinner(T["spinner"]):
                if judge_mode:
                    progress = st.progress(5)
                    with st.status("Running 5-Stage Agentic & Corrective RAG Workflow...", expanded=True) as status_box:
                        out = run_5_stage_workflow(
                            api_key=groq_api_key,
                            query_text=input_str,
                            district=PUNJAB_DISTRICTS[chosen_dist_key]["en"],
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
                        district=PUNJAB_DISTRICTS[chosen_dist_key]["en"],
                        weather_info=weather_info,
                        status_box=dummy,
                        progress_bar=dummy,
                        model_name=selected_model,
                        govt_pdfs=govt_pdfs,
                    )
            st.session_state.workflow_out = out
        except Exception:
            st.session_state.workflow_out = offline_fallback(input_str, weather_info, uploaded_pdfs=govt_pdfs)

if st.button(T["run_btn"], type="primary", use_container_width=True):
    if not edited_query.strip():
        st.warning("براہ کرم اوپر سے کوئی فصل اور مسئلہ منتخب کریں یا اپنا سوال لکھیں۔" if is_ur else "Please select a crop and issue above or type your question first.")
    else:
        try:
            query_to_run = edited_query.strip()
            if is_ur and not force_offline and groq_api_key and re.search(r"[a-zA-Z]{3,}", query_to_run):
                try:
                    query_to_run = transliterate_to_urdu(groq_api_key, query_to_run, model_name=selected_model)
                except Exception:
                    pass
            trigger_pipeline(query_to_run)
            st.rerun()
        except Exception as err:
            st.error(f"Execution error: {err}")

# 11. VIBRANT PROFESSIONAL OUTPUT CARDS + DOWNLOADABLE PARCHI
out = st.session_state.workflow_out
if out:
    if out.get("status") == "NEEDS_CLARIFICATION":
        st.warning(T["clarify_head"])
        st.caption(T["clarify_sub"])
        if is_ur:
            urdu_list = "<br>".join([f"• {clean_urdu_text(q, allow_questions=True)}" for q in out.get("questions_urdu", [])])
            st.markdown(f"<div class='pro-card'><div class='pro-card-body-ur'>{urdu_list}</div></div>", unsafe_allow_html=True)
        else:
            en_list = "<br>".join([f"• {q}" for q in out.get("questions_en", [])])
            st.markdown(f"<div class='pro-card'><div class='pro-card-body-en'>{en_list}</div></div>", unsafe_allow_html=True)

        user_reply = st.text_input(
            "آپ کا جواب:" if is_ur else "Your Answer:",
            placeholder="مثلاً: گندم کی فصل ہے اور پتوں پر پیلا پاؤڈر ہے..." if is_ur else "e.g., It is wheat crop with yellow powder on leaves...",
        )
        if st.button(T["reply_btn"], type="primary"):
            if user_reply.strip():
                reply_clean = user_reply.strip()
                if is_ur and not force_offline and groq_api_key and re.search(r"[a-zA-Z]{3,}", reply_clean):
                    try:
                        reply_clean = transliterate_to_urdu(groq_api_key, reply_clean, model_name=selected_model)
                    except Exception:
                        pass
                merged = f"{st.session_state.query_text} | جواب: {reply_clean}"
                trigger_pipeline(merged)
                st.rerun()
            else:
                st.warning("براہ کرم پہلے اپنا جواب لکھیں۔" if is_ur else "Please enter your answer first.")

    elif out.get("status") == "COMPLETE":
        sev = out.get("severity_level", "MODERATE").upper()
        if "HIGH" in sev:
            sev_badge = "🚨 فوری توجہ درکار" if is_ur else "🚨 Urgent Action Needed"
            sev_pill = "pill-incorrect"
        elif "MODERATE" in sev:
            sev_badge = "⚠️ درمیانہ خطرہ — بروقت احتیاط کریں" if is_ur else "⚠️ Moderate Risk — Take Timely Action"
            sev_pill = "pill-ambiguous"
        else:
            sev_badge = "✅ معمول کی دیکھ بھال" if is_ur else "✅ Routine Crop Care"
            sev_pill = "pill-correct"

        if judge_mode:
            grade = out.get("retrieval_grade", "CORRECT").upper()
            pill = "pill-correct" if grade == "CORRECT" else ("pill-ambiguous" if grade == "AMBIGUOUS" else "pill-incorrect")
            st.markdown(
                f"""
                <div style="text-align:center; margin:12px 0;">
                    <span class="{sev_pill}">{sev_badge}</span> &nbsp;
                    <span class="{pill}">CRAG GRADE: {grade}</span>
                </div>
                """,
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                f"""
                <div style="text-align:center; margin:12px 0;">
                    <span class="{sev_pill}" style="font-size:0.98rem; padding:6px 18px;">{sev_badge}</span>
                </div>
                """,
                unsafe_allow_html=True,
            )

        chem_needed = out.get("chemical_needed", True)
        salt_str = str(out.get("generic_salt_en", "")).lower()
        no_chem = (not chem_needed) or ("none" in salt_str) or ("do not buy" in salt_str)

        if is_ur:
            col_roman, col_urdu = st.columns(2)
            with col_urdu:
                urdu_steps = format_steps_html(out.get("farmer_advice_urdu", ""), is_urdu=True)
                st.markdown(
                    f"""
                    <div class="pro-card">
                        <div class="pro-card-header-green" dir="rtl" style="text-align:right;">{T['urdu_head']}</div>
                        <div class="pro-card-body-ur">{urdu_steps}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

            with col_roman:
                roman_steps = format_steps_html(out.get("farmer_advice_roman_urdu", ""), is_urdu=False)
                st.markdown(
                    f"""
                    <div class="pro-card">
                        <div class="pro-card-header-amber" dir="rtl" style="text-align:right;">{T['roman_lbl']}</div>
                        <div class="pro-card-body-en">{roman_steps}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

            salt_ur = clean_urdu_text(out.get("generic_salt_ur", out.get("generic_salt_en", "")), allow_questions=False)
            note_ur = clean_urdu_text(out.get("dosage_note_ur", ""), allow_questions=False)

            if no_chem:
                st.markdown(
                    f"""
                    <div class="safe-voucher" dir="rtl" style="text-align:right;">
                        <div class="pro-card-header-green">{T["no_chem_head"]}</div>
                        <div class="safe-row"><strong>حیثیت:</strong> {salt_ur}</div>
                        <div class="safe-row"><strong>ہدایت:</strong> {note_ur}</div>
                        <div class="safe-row"><strong>سرکاری ہیلپ لائن:</strong> 17000-0800 (محکمہ زراعت پنجاب)</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
            else:
                st.markdown(
                    f"""
                    <div class="receipt-card" dir="rtl" style="text-align:right;">
                        <div class="pro-card-header-amber">{T["slip_head"]}</div>
                        <div class="receipt-row"><strong>ضلع:</strong> {district_display_name}</div>
                        <div class="receipt-row"><strong>مستند زرعی سالٹ:</strong> {salt_ur}</div>
                        <div class="receipt-row"><strong>موسم اور اسپرے کی احتیاط:</strong> {note_ur}</div>
                        <div class="receipt-row"><strong>سرکاری ہیلپ لائن:</strong> 17000-0800 (محکمہ زراعت پنجاب)</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
                parchi_txt = (
                    f"کسان دوست — مستند زرعی خریداری پرچی\n"
                    f"ضلع: {district_display_name}\n"
                    f"مستند زرعی سالٹ: {salt_ur}\n"
                    f"موسم اور اسپرے کی احتیاط: {note_ur}\n"
                    f"سرکاری ہیلپ لائن: 0800-17000 (محکمہ زراعت پنجاب)\n"
                )
                st.download_button(
                    T["slip_dl"],
                    data=parchi_txt,
                    file_name="Kisan_Dost_Parchi.txt",
                    mime="text/plain",
                )

        else:
            en_steps = format_steps_html(out.get("extension_officer_brief_en", ""), is_urdu=False)
            st.markdown(
                f"""
                <div class="pro-card">
                    <div class="pro-card-header-green">{T['action_head']}</div>
                    <div class="pro-card-body-en">{en_steps}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

            salt_en = out.get("generic_salt_en", "Consult 0800-17000")
            note_en = out.get("dosage_note_en", "")

            if no_chem:
                st.markdown(
                    f"""
                    <div class="safe-voucher">
                        <div class="pro-card-header-green">{T["no_chem_head"]}</div>
                        <div class="safe-row"><strong>Status:</strong> {salt_en}</div>
                        <div class="safe-row"><strong>Guidance:</strong> {note_en}</div>
                        <div class="safe-row"><strong>Official Helpline:</strong> 0800-17000 (Punjab Agriculture Dept)</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
            else:
                st.markdown(
                    f"""
                    <div class="receipt-card">
                        <div class="pro-card-header-amber">{T["slip_head"]}</div>
                        <div class="receipt-row"><strong>District:</strong> {district_display_name}</div>
                        <div class="receipt-row"><strong>Verified Generic Active Salt:</strong> {salt_en}</div>
                        <div class="receipt-row"><strong>Weather & Spray Timing Rule:</strong> {note_en}</div>
                        <div class="receipt-row"><strong>Official Helpline:</strong> 0800-17000 (Punjab Agriculture Dept)</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
                slip_txt = (
                    f"Kisan-Dost — Verified Generic Salt Buying Slip\n"
                    f"District: {district_display_name}\n"
                    f"Verified Generic Active Salt: {salt_en}\n"
                    f"Weather & Spray Timing Rule: {note_en}\n"
                    f"Official Helpline: 0800-17000 (Punjab Agriculture Dept)\n"
                )
                st.download_button(
                    T["slip_dl"],
                    data=slip_txt,
                    file_name="Kisan_Dost_Buying_Slip.txt",
                    mime="text/plain",
                )

        if judge_mode:
            with st.expander("📚 View Grounded VectorStore Evidence (Judge View)"):
                st.code(out.get("raw_docs", ""), language="text")
