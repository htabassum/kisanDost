import requests
from pypdf import PdfReader
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

PUNJAB_DISTRICTS = {
    "multan": {
        "en": "Multan (Cotton Belt)",
        "ur": "ملتان (کپاس اور آم زون)",
        "coords": (30.1575, 71.5249),
        "zone_en": "Multan Zone: Monitor cotton whitefly & mango orchards; irrigate early morning.",
        "zone_ur": "ملتان زون: کپاس پر سفید مکھی اور آم کے باغات کا صبح سویرے معائنہ کریں۔",
        "fallback": ("24.0°C", "0 mm", "10 km/h"),
    },
    "faisalabad": {
        "en": "Faisalabad (Central Mixed)",
        "ur": "فیصل آباد (وسطی نہری زون)",
        "coords": (31.4504, 73.1350),
        "zone_en": "Faisalabad Zone: Inspect wheat leaves early morning during dew/fog for Yellow Rust.",
        "zone_ur": "فیصل آباد زون: صبح سویرے شبنم اور دھند میں گندم کے پتوں پر پیلی کنگی کا معائنہ کریں۔",
        "fallback": ("21.0°C", "0 mm", "9 km/h"),
    },
    "gujranwala": {
        "en": "Gujranwala / Sialkot (Rice-Wheat)",
        "ur": "گوجرانوالہ / سیالکوٹ (چاول اور گندم زون)",
        "coords": (32.1877, 74.1945),
        "zone_en": "Gujranwala Zone: Avoid burning rice stubble; ensure proper drainage before wheat sowing.",
        "zone_ur": "گوجرانوالہ زون: دھان کی باقیات کو آگ نہ لگائیں اور گندم سے پہلے نکاسی آب یقینی بنائیں۔",
        "fallback": ("19.5°C", "1.2 mm", "8 km/h"),
    },
    "bahawalpur": {
        "en": "Bahawalpur (Southern Irrigated)",
        "ur": "بہاولپور (جنوبی نہری زون)",
        "coords": (29.3956, 71.6836),
        "zone_en": "Bahawalpur Zone: Conserve soil moisture and plan irrigation around canal closures.",
        "zone_ur": "بہاولپور زون: نہری بندش کے دنوں میں زمین کی نمی محفوظ رکھیں اور ہلکی آبپاشی کریں۔",
        "fallback": ("25.5°C", "0 mm", "12 km/h"),
    },
    "rawalpindi": {
        "en": "Rawalpindi / Chakwal (Barani Rain-fed)",
        "ur": "راولپنڈی / چکوال (بارانی زون)",
        "coords": (33.5651, 73.0169),
        "zone_en": "Rawalpindi Barani Zone: Time urea application strictly with expected rainfall.",
        "zone_ur": "راولپنڈی بارانی زون: یوریا کھاد کا استعمال بارش کی پیشگوئی کے مطابق کریں۔",
        "fallback": ("17.5°C", "4.0 mm", "9 km/h"),
    },
}

def weather_function_tool(district_key: str, offline: bool = False) -> dict:
    info = PUNJAB_DISTRICTS[district_key]
    fb_temp, fb_rain, fb_wind = info["fallback"]

    if offline:
        return {
            "status": "OFFLINE",
            "max_temp": fb_temp,
            "total_rain": fb_rain,
            "max_wind": fb_wind,
            "summary": f"Offline Mode — {info['en']}",
            "alerts_en": [f"Offline Seasonal Advisory: {info['zone_en']}"],
            "alerts_ur": [f"موسمی ہدایت (آف لائن): {info['zone_ur']}"],
        }

    lat, lon = info["coords"]
    url = (
        f"https://open-meteo.com{lat}&longitude={lon}"
        "&daily=temperature_2m_max,precipitation_sum,windspeed_10m_max&timezone=Asia%2FKarachi&forecast_days=3"
    )
    try:
        resp = requests.get(url, headers={"User-Agent": "KisanDostApp/1.0"}, timeout=8)
        resp.raise_for_status()
        data = resp.json()
        max_temp = round(max(data["daily"]["temperature_2m_max"]), 1)
        total_rain = round(sum(data["daily"]["precipitation_sum"]), 1)
        max_wind = round(max(data["daily"]["windspeed_10m_max"]), 1)

        alerts_en = [info["zone_en"]]
        alerts_ur = [info["zone_ur"]]

        if total_rain > 10:
            alerts_en.insert(0, "Heavy rain in next 72h — pause harvesting/spraying & cover grain.")
            alerts_ur.insert(0, "آئندہ 72 گھنٹوں میں تیز بارش کا امکان ہے — کٹائی اور اسپرے روک دیں۔")
        elif total_rain > 1:
            alerts_en.insert(0, "Light rain expected — avoid foliar spray or urea before rain.")
            alerts_ur.insert(0, "ہلکی بارش کا امکان ہے — بارش سے پہلے اسپرے یا یوریا کھاد نہ ڈالیں۔")

        if max_temp >= 38:
            alerts_en.insert(0, "High heat stress (>38°C) — avoid midday spraying; irrigate early morning.")
            alerts_ur.insert(0, "شدید گرمی: دوپہر میں اسپرے نہ کریں اور صبح سویرے آبپاشی کریں۔")

        if max_wind >= 25:
            alerts_en.insert(0, "High wind (>25 km/h) — avoid pesticide spraying due to wind drift.")
            alerts_ur.insert(0, "تیز ہوا چل رہی ہے — دوا کے ضیاع سے بچنے کے لیے اسپرے نہ کریں۔")

        return {
            "status": "LIVE",
            "max_temp": f"{max_temp}°C",
            "total_rain": f"{total_rain} mm",
            "max_wind": f"{max_wind} km/h",
            "summary": f"{info['en']} | 72h Max Temp: {max_temp}°C | Rain: {total_rain} mm | Wind: {max_wind} km/h",
            "alerts_en": alerts_en,
            "alerts_ur": alerts_ur,
        }
    except Exception:
        return {
            "status": "FALLBACK",
            "max_temp": fb_temp,
            "total_rain": fb_rain,
            "max_wind": fb_wind,
            "summary": f"Seasonal Advisory — {info['en']}",
            "alerts_en": [info["zone_en"]],
            "alerts_ur": [info["zone_ur"]],
        }

def extract_pdf_chunks(uploaded_pdfs) -> list[str]:
    pdf_chunks = []
    if not uploaded_pdfs:
        return pdf_chunks
    for pdf_file in uploaded_pdfs:
        pdf_file.seek(0)
        reader = PdfReader(pdf_file)
        full_text = "\n".join([page.extract_text() or "" for page in reader.pages])
        for i in range(0, len(full_text), 500):
            piece = full_text[i : i + 500].strip()
            if len(piece) > 40:
                pdf_chunks.append(f"[OFFICIAL GOVT PDF: {pdf_file.name}]\n{piece}")
    return pdf_chunks

def get_all_knowledge_chunks(uploaded_pdfs=None) -> list[str]:
    with open("crop_advisory.txt", "r", encoding="utf-8") as f:
        raw_text = f.read()
    chunks = ["ADVISORY " + c.strip() for c in raw_text.split("ADVISORY ") if c.strip()]
    if uploaded_pdfs:
        chunks.extend(extract_pdf_chunks(uploaded_pdfs))
    return chunks

def vectorstore_tool(query: str, uploaded_pdfs=None, k: int = 2) -> str:
    chunks = get_all_knowledge_chunks(uploaded_pdfs)
    if not chunks:
        return ""
    vectorizer = TfidfVectorizer(stop_words="english")
    matrix = vectorizer.fit_transform(chunks)
    q_vec = vectorizer.transform([query])
    scores = cosine_similarity(q_vec, matrix).flatten()
    top_indices = scores.argsort()[::-1][:k]
    return "\n\n".join([chunks[i] for i in top_indices])
