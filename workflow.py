import io
import json
import base64
from groq import Groq
from tools import vectorstore_tool

ADVISOR_SYSTEM_PROMPT = (
    "You are an official Grounded Punjab Agriculture Extension & Post-Harvest Advisor for Pakistan. "
    "STRICT RULE: Never guess or invent recommendations outside the verified Punjab Agriculture / AARI Faisalabad "
    "rules or uploaded official government PDFs provided to you. Always output valid JSON."
)

def transcribe_voice_note(api_key: str, audio_bytes: bytes, stt_model: str = "whisper-large-v3") -> dict:
    client = Groq(api_key=api_key)
    audio_file = io.BytesIO(audio_bytes)
    audio_file.name = "farmer_note.wav"
    transcription = client.audio.transcriptions.create(
        file=audio_file,
        model=stt_model,
        prompt="Farmer speaking in Urdu, Punjabi, or English about crops like wheat, cotton, rice, mango, fertilizer, or pests.",
        response_format="json",
        temperature=0.0,
    )
    return {"transcribed_text": transcription.text.strip()}

def analyze_crop_photo(api_key: str, image_bytes: bytes, vision_model: str = "qwen/qwen3.8-27b") -> str:
    client = Groq(api_key=api_key)
    b64_img = base64.b64encode(image_bytes).decode("utf-8")
    resp = client.chat.completions.create(
        model=vision_model,
        messages=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "text",
                        "text": (
                            "You are a Punjab Agriculture visual inspection assistant. Identify the crop or fruit/vegetable "
                            "and describe ONLY visible symptoms in 2 short sentences. If blurry or not a plant/produce, reply 'UNCLEAR_IMAGE'."
                        ),
                    },
                    {
                        "type": "image_url",
                        "image_url": {"url": f"data:image/jpeg;base64,{b64_img}"},
                    },
                ],
            }
        ],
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
        w in q_low for w in ["wheat", "gandum", "cotton", "kapas", "rice", "chawal", "rust", "peela", "maror", "sundi", "heat", "mango"]
    ):
        return {
            "status": "NEEDS_CLARIFICATION",
            "questions_roman": [
                "Aap ki kon si fasal mutasir hui hai (maslan Gandum, Kapas, Chawal ya Sabzi)?",
                "Patton ya tanay par kya alamat nazar aa rahi hain?",
                "Fasal kasht kiye huay kitne din ho gaye hain?",
            ],
            "questions_urdu": [
                "آپ کی کون سی فصل متاثر ہوئی ہے (مثلاً گندم، کپاس، چاول یا سبزی)؟",
                "پتوں یا تنے پر کیا علامات نظر آ رہی ہیں؟",
                "فصل کاشت کیے ہوئے کتنے دن ہو گئے ہیں؟",
            ],
        }

    matched = vectorstore_tool(query_text, uploaded_pdfs=uploaded_pdfs, k=1)
    return {
        "status": "COMPLETE",
        "severity_level": "MODERATE (OFFLINE CACHE)",
        "retrieval_grade": "CORRECT",
        "correction_note": "Served directly from verified offline Punjab Agriculture rulebook.",
        "extension_officer_brief_en": f"**[OFFLINE MODE]** Query: *{query_text}*\n\n**Weather:** {weather_info['summary']}\n\n{matched}",
        "farmer_advice_urdu": "انٹرنیٹ دستیاب نہیں ہے۔ محفوظ شدہ سرکاری محکمہ زراعت کی ہدایات کے مطابق پہلے غیر کیمیائی طریقے اپنائیں، مہنگے برانڈز کے بجائے صرف مستند زرعی سالٹ خریدیں، یا مفت ہیلپ لائن 17000-0800 پر رابطہ کریں۔",
        "farmer_advice_roman_urdu": "Internet dastiyab nahi hai. Mehfooz shuda sarkari hidayat par amal karein, mehnge brands ke bajaye sirf mustanad generic salt khareedein, ya Punjab Agri Helpline 0800-17000 par rabta karein.",
        "generic_salt": "See verified rulebook above (verify with Helpline 0800-17000)",
        "dosage_note": "Never spray during high wind (>25 km/h) or before rain.",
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
    - "clarifying_questions_urdu": list of 2-3 simple questions in Urdu script if unclear
    - "clarifying_questions_roman": list of same questions in Roman Urdu
    - "identified_crop": string (detected crop or stage like Irrigation/Post-Harvest in English)
    - "search_query": string (English keywords for VectorStore retrieval)
    """
    s1 = groq_json_call(client, p1, model_name=model_name)
    progress_bar.progress(20)

    if s1.get("needs_clarification"):
        return {
            "status": "NEEDS_CLARIFICATION",
            "questions_roman": s1.get("clarifying_questions_roman", []),
            "questions_urdu": s1.get("clarifying_questions_urdu", []),
        }
    status_box.write(f"✅ **Stage 1 Complete:** Planning (Topic: {s1.get('identified_crop')})")

    # STAGE 2: AGENTIC TOOL EXECUTION (VECTORSTORE + WEATHER FUNCTION)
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

    # STAGE 4 & 5: ANTI-OVERCHARGING SAFETY CHECK & BILINGUAL REFINEMENT
    status_box.write("⏳ **Stage 4 & 5/5: Safety Check, Khad-Shop Slip & Bilingual Synthesis...**")
    p4 = f"""
    Act strictly as a Grounded Punjab Agriculture Extension & Post-Harvest Advisor for {district}.
    MANDATORY RULES:
    1. NEVER guess outside the provided REFINED KNOWLEDGE. If retrieval_grade is "INCORRECT", state clearly that this crop/topic is not yet in the verified Punjab government database and advise calling Punjab Agri Helpline 0800-17000 or visiting the local Agriculture Field Assistant.
    2. Prioritize zero-cost/low-cost cultural or post-harvest actions FIRST (e.g., stopping excess urea, draining water, early morning harvest, sticky traps, Zero-Energy Evaporative Cool Chambers).
    3. NEVER recommend expensive pesticide brand names—extract ONLY the generic chemical salt name from REFINED KNOWLEDGE so Khad-shop dealers cannot overcharge farmers.
    4. Integrate the 72h District Weather Alert (irrigation, spray, or harvesting timing).

    Return JSON with keys:
    - "severity_level": "HIGH_RISK", "MODERATE", or "ROUTINE"
    - "extension_officer_brief_en": string (English summary combining verified rule + 72h weather adjustment)
    - "farmer_advice_urdu": string (clear, respectful steps in Urdu script اردو including Helpline 0800-17000)
    - "farmer_advice_roman_urdu": string (exact 1-to-1 Roman Urdu version)
    - "generic_salt": string (exact generic active ingredient from REFINED KNOWLEDGE, or "None / Consult Helpline 0800-17000")
    - "dosage_note": string (short weather & safety rule for the Khad-Shop slip)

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
        "extension_officer_brief_en": s5.get("extension_officer_brief_en", ""),
        "farmer_advice_urdu": s5.get("farmer_advice_urdu", ""),
        "farmer_advice_roman_urdu": s5.get("farmer_advice_roman_urdu", ""),
        "generic_salt": s5.get("generic_salt", "Consult Helpline 0800-17000"),
        "dosage_note": s5.get("dosage_note", "Follow Punjab Agriculture Extension guidelines."),
        "raw_docs": raw_docs,
    }
