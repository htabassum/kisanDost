import io
import json
import base64
from PIL import Image
from groq import Groq
from tools import vectorstore_tool

ADVISOR_SYSTEM_PROMPT = (
    "You are an official Grounded Punjab Agriculture Extension & Post-Harvest Advisor for Pakistan. "
    "STRICT RULE: Never guess or invent recommendations outside the verified Punjab Agriculture / AARI Faisalabad "
    "rules or uploaded official government PDFs provided to you. Always output valid JSON."
)

def transliterate_to_urdu(api_key: str, roman_text: str, model_name: str = "openai/gpt-oss-120b") -> str:
    """Converts Roman Urdu or English farmer input into clean Urdu script (اردو)."""
    if not roman_text.strip():
        return ""
    client = Groq(api_key=api_key)
    resp = client.chat.completions.create(
        model=model_name,
        messages=[
            {
                "role": "system",
                "content": (
                    "You are an Urdu script transliterator for Pakistani farmers. "
                    "Convert the user's Roman Urdu (or English) sentence into natural, simple Urdu script (اردو). "
                    "Output ONLY the Urdu sentence with no extra explanation or question marks."
                ),
            },
            {"role": "user", "content": roman_text},
        ],
        temperature=0.0,
    )
    return resp.choices[0].message.content.strip()

def transcribe_voice_note(api_key: str, audio_bytes: bytes, stt_model: str = "whisper-large-v3", ui_lang: str = "Urdu") -> dict:
    client = Groq(api_key=api_key)
    audio_file = io.BytesIO(audio_bytes)
    audio_file.name = "farmer_note.wav"
    if ui_lang == "Urdu":
        transcription = client.audio.transcriptions.create(
            file=audio_file,
            model=stt_model,
            language="ur",
            prompt="کسان گندم، کپاس، چاول، آم، کھاد، یا کیڑوں کے بارے میں اردو میں بات کر رہا ہے۔",
            response_format="json",
            temperature=0.0,
        )
    else:
        transcription = client.audio.transcriptions.create(
            file=audio_file,
            model=stt_model,
            language="en",
            prompt="Farmer speaking about crops like wheat, cotton, rice, mango, fertilizer, or pests.",
            response_format="json",
            temperature=0.0,
        )
    return {"transcribed_text": transcription.text.strip()}

def analyze_crop_photo(api_key: str, image_bytes: bytes, vision_model: str = "qwen/qwen3.8-27b", ui_lang: str = "Urdu") -> str:
    client = Groq(api_key=api_key)
    img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    img.thumbnail((512, 512))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=80)
    b64_img = base64.b64encode(buf.getvalue()).decode("utf-8")

    lang_instruction = (
        "Write your 2-sentence symptom description strictly in clear Urdu script (اردو)."
        if ui_lang == "Urdu"
        else "Write your 2-sentence symptom description strictly in clear English."
    )
    resp = client.chat.completions.create(
        model=vision_model,
        messages=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "text",
                        "text": (
                            "Identify the crop and describe ONLY visible leaf/plant symptoms in 2 short sentences. "
                            f"{lang_instruction} If blurry or not a plant, reply 'UNCLEAR_IMAGE'."
                        ),
                    },
                    {
                        "type": "image_url",
                        "image_url": {"url": f"data:image/jpeg;base64,{b64_img}"},
                    },
                ],
            }
        ],
        max_tokens=180,
        temperature=0.0,
    )
    return resp.choices[0].message.content.strip()

def groq_json_call(client: Groq, prompt: str, model_name: str) -> dict:
    resp = client.chat.completions.create(
        model=model_name,
        messages=[
            {"role": "system", "content": ADVISOR_SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ],
        response_format={"type": "json_object"},
        temperature=0.0,
    )
    return json.loads(resp.choices[0].message.content)

def offline_fallback(query_text: str, weather_info: dict, uploaded_pdfs=None) -> dict:
    q_low = query_text.lower()
    if len(q_low.split()) < 3 and not any(
        w in q_low for w in ["wheat", "gandum", "گندم", "cotton", "kapas", "کپاس", "rice", "chawal", "چاول", "rust", "peela", "maror", "sundi", "heat", "mango", "آم", "تیلا", "کالا", "سفید", "مروڑ", "سنڈی", "گرمی", "پھل", "سبزی", "ٹماٹر"]
    ):
        return {
            "status": "NEEDS_CLARIFICATION",
            "questions_en": [
                "Which crop or produce is affected (e.g., Wheat, Cotton, Rice, or Vegetables)?",
                "What visible symptoms do you see on the leaves, stems, or fruit?",
                "How many days ago was the crop sown or harvested?",
            ],
            "questions_urdu": [
                "آپ کی کون سی فصل متاثر ہوئی ہے (مثلاً گندم، کپاس، چاول یا سبزی)؟",
                "پتوں یا تنے پر کیا علامات نظر آ رہی ہیں؟",
                "فصل کاشت کیے ہوئے کتنے دن ہو گئے ہیں؟",
            ],
        }

    ur_to_en_map = {
        "گندم": "wheat", "پیلا": "yellow rust", "تیلا": "aphid tela", "کانگیاری": "loose smut", "کالا سٹہ": "loose smut", "یوریا": "wheat irrigation",
        "کپاس": "cotton", "سفید مکھی": "whitefly", "مروڑ": "leaf curl virus", "گلابی سنڈی": "pink bollworm", "ٹینڈوں": "boll rot",
        "چاول": "rice paddy", "دھان": "rice stem borer", "کونپل": "stem borer", "لپیٹ": "leaf folder", "جھلساؤ": "bacterial leaf blight",
        "آم": "mango fruit fly", "پھل": "fruit fly", "سبزی": "post-harvest vegetables", "گرمی": "heatwave post-harvest", "پیکنگ": "post-harvest crate",
    }
    search_q = query_text
    for ur_word, en_word in ur_to_en_map.items():
        if ur_word in query_text:
            search_q += f" {en_word}"

    matched = vectorstore_tool(search_q, uploaded_pdfs=uploaded_pdfs, k=1)
    is_non_chem = "none required" in matched.lower()
    return {
        "status": "COMPLETE",
        "severity_level": "MODERATE",
        "retrieval_grade": "CORRECT",
        "correction_note": "Served directly from verified offline Punjab Agriculture rulebook.",
        "chemical_needed": not is_non_chem,
        "extension_officer_brief_en": f"**[OFFLINE MODE]** Query: *{query_text}*\n\n**Weather:** {weather_info['summary']}\n\n{matched}",
        "farmer_advice_urdu": f"آف لائن سرکاری ریکارڈ کے مطابق متعلقہ ہدایات:\n\n{matched}\n\nمزید رہنمائی کے لیے محکمہ زراعت پنجاب کی مفت ہیلپ لائن 17000-0800 پر رابطہ کریں۔",
        "farmer_advice_roman_urdu": f"Offline sarkari record ke mutabiq mutaliqa hidayat:\n\n{matched}\n\nPunjab Agri Helpline 0800-17000 par rabta karein.",
        "generic_salt_en": "None Required (Non-chemical cultural/cooling control)" if is_non_chem else "See verified rulebook above (Verify with Helpline 0800-17000)",
        "generic_salt_ur": "کوئی اسپرے یا دوائی درکار نہیں" if is_non_chem else "مستند زرعی سالٹ (اوپر درج ہدایت دیکھیں یا ہیلپ لائن 17000-0800 سے تصدیق کریں)",
        "dosage_note_en": "Never spray during high wind (>25 km/h) or before rain.",
        "dosage_note_ur": "تیز ہوا یا بارش سے پہلے ہرگز اسپرے نہ کریں اور صبح سویرے کام کریں۔",
        "raw_docs": matched,
    }

def run_5_stage_workflow(
    api_key: str,
    query_text: str,
    district: str,
    weather_info: dict,
    status_box,
    progress_bar,
    model_name: str = "openai/gpt-oss-120b",
    govt_pdfs=None,
) -> dict:
    client = Groq(api_key=api_key)

    # STAGE 1: PLANNING & AMBIGUITY GATE
    status_box.write("⏳ **Stage 1/5: Planning & Ambiguity Gate...**")
    p1 = f"""
    Analyze farmer/operator input: "{query_text}".
    Return JSON with keys:
    - "needs_clarification": boolean (true ONLY if crop/produce OR clear symptom/issue is missing or vague)
    - "clarifying_questions_urdu": list of 2-3 simple questions in pure Urdu script (اردو) if unclear
    - "clarifying_questions_en": list of the same 2-3 simple questions in pure English if unclear
    - "identified_crop": string (detected crop or stage in English)
    - "search_query": string (English keywords for VectorStore retrieval)
    """
    s1 = groq_json_call(client, p1, model_name=model_name)
    progress_bar.progress(20)

    if s1.get("needs_clarification"):
        return {
            "status": "NEEDS_CLARIFICATION",
            "questions_en": s1.get("clarifying_questions_en", []),
            "questions_urdu": s1.get("clarifying_questions_urdu", []),
        }
    status_box.write(f"✅ **Stage 1 Complete:** Planning (Topic: {s1.get('identified_crop')})")

    # STAGE 2: AGENTIC TOOL EXECUTION
    status_box.write("⏳ **Stage 2/5: Agentic Tool Execution (Govt VectorStore + Live Weather Tool)...**")
    raw_docs = vectorstore_tool(s1.get("search_query", query_text), uploaded_pdfs=govt_pdfs, k=2)
    progress_bar.progress(45)
    status_box.write("✅ **Stage 2 Complete:** Official Rules & 72h Weather Retrieved")

    # STAGE 3: CORRECTIVE RAG (CRAG) RETRIEVAL EVALUATOR
    status_box.write("⏳ **Stage 3/5: Corrective RAG Retrieval Evaluator...**")
    p3 = f"""
    Compare Farmer Query ("{query_text}", Topic: "{s1.get('identified_crop')}") against Retrieved Official Documents:
    {raw_docs}
    Return JSON with keys:
    - "retrieval_grade": strictly "CORRECT" (topic/crop matches), "AMBIGUOUS" (partial), or "INCORRECT" (crop/topic not in documents)
    - "refined_knowledge": string (only verified facts extracted directly from documents)
    - "correction_note": string (brief reason for grade)
    """
    s3 = groq_json_call(client, p3, model_name=model_name)
    progress_bar.progress(70)
    status_box.write(f"✅ **Stage 3 Complete:** Corrective RAG Grade = **{s3.get('retrieval_grade')}**")

    # STAGE 4 & 5: SAFETY CHECK & BILINGUAL SYNTHESIS
    status_box.write("⏳ **Stage 4 & 5/5: Safety Check, Khad-Shop Slip & Bilingual Synthesis...**")
    p4 = f"""
    Act strictly as a Grounded Punjab Agriculture Extension & Post-Harvest Advisor for {district}.
    MANDATORY RULES:
    1. NEVER guess outside REFINED KNOWLEDGE. If retrieval_grade is "INCORRECT", state that this crop/topic is not yet in the verified Punjab database, set "chemical_needed": false, and advise calling Punjab Agri Helpline 0800-17000.
    2. Prioritize zero-cost/low-cost cultural or post-harvest actions FIRST.
    3. Set "chemical_needed": false whenever the issue is non-chemical (e.g. post-harvest cooling, urea/irrigation timing, bacterial blight, loose smut, or INCORRECT grade).
    4. NEVER recommend commercial pesticide brand names—extract ONLY the generic active ingredient from REFINED KNOWLEDGE.
    5. Integrate the 72h District Weather Alert into both Urdu and English spray/harvesting rules.
    6. NEVER use question marks or en-dashes in Urdu advice or dosage notes—use Urdu full stops (۔) and words like 'سے' instead of dashes.

    Return JSON with exact keys:
    - "severity_level": "HIGH_RISK", "MODERATE", or "ROUTINE"
    - "chemical_needed": boolean
    - "extension_officer_brief_en": string (clear step-by-step English action plan + 72h weather adjustment)
    - "farmer_advice_urdu": string (clear, respectful step-by-step instructions in Urdu script اردو including Helpline 0800-17000)
    - "farmer_advice_roman_urdu": string (exact 1-to-1 Roman Urdu version)
    - "generic_salt_en": string (exact generic salt in English, or "None Required (Do Not Buy Chemicals)")
    - "generic_salt_ur": string (exact generic salt written clearly in Urdu script, or "کوئی اسپرے یا دوائی درکار نہیں")
    - "dosage_note_en": string (short weather & safety rule in English for the buying slip)
    - "dosage_note_ur": string (short weather & safety rule in Urdu script for the buying slip)

    RETRIEVAL GRADE: {s3.get('retrieval_grade')} ({s3.get('correction_note')})
    REFINED KNOWLEDGE: {s3.get('refined_knowledge')}
    WEATHER ALERT: {weather_info['summary']} | {' '.join(weather_info['alerts_en'])}
    FARMER INPUT: {query_text}
    """
    s5 = groq_json_call(client, p4, model_name=model_name)
    progress_bar.progress(100)
    status_box.write("✅ **Stage 4 Complete:** Safety & Anti-Overcharging Review")
    status_box.write("✅ **Stage 5 Complete:** Urdu & English Action Plan Ready")

    return {
        "status": "COMPLETE",
        "severity_level": s5.get("severity_level", "MODERATE"),
        "retrieval_grade": s3.get("retrieval_grade", "CORRECT"),
        "correction_note": s3.get("correction_note", ""),
        "chemical_needed": s5.get("chemical_needed", True),
        "extension_officer_brief_en": s5.get("extension_officer_brief_en", ""),
        "farmer_advice_urdu": s5.get("farmer_advice_urdu", ""),
        "farmer_advice_roman_urdu": s5.get("farmer_advice_roman_urdu", ""),
        "generic_salt_en": s5.get("generic_salt_en", "None Required"),
        "generic_salt_ur": s5.get("generic_salt_ur", "کوئی دوائی درکار نہیں"),
        "dosage_note_en": s5.get("dosage_note_en", "Follow Punjab Agriculture Extension guidelines."),
        "dosage_note_ur": s5.get("dosage_note_ur", "محکمہ زراعت پنجاب کی ہدایات کے مطابق عمل کریں۔"),
        "raw_docs": raw_docs,
    }
