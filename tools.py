import json
import urllib.request
from pypdf import PdfReader
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

PUNJAB_DISTRICTS = {
    "Multan (Cotton Belt)": {
        "coords": (30.1575, 71.5249),
        "zone_ur": "ملتان (کاٹن و آم بیلٹ): خشک سردی میں گندم کی پہلی آبپاشی بروقت کریں اور آم کے باغات میں صفائی رکھیں۔",
        "zone_en": "Multan (Cotton & Mango Zone): Ensure timely wheat irrigation and prune dead mango branches before spring.",
    },
    "Faisalabad (Central Mixed)": {
        "coords": (31.4504, 73.1350),
        "zone_ur": "فیصل آباد (وسطی نہری زون): صبح سویرے شبنم اور دھند میں گندم کے پتوں پر پیلی کنگی کا معائنہ کریں۔",
        "zone_en": "Faisalabad (Central Irrigated Zone): Inspect wheat leaves early morning during dew/fog for Yellow Rust stripes.",
    },
    "Gujranwala / Sialkot (Rice-Wheat)": {
        "coords": (32.1877, 74.1945),
        "zone_ur": "گوجرانوالہ / سیالکوٹ (دھان و گندم زون): دھان کی باقیات نہ جلائیں اور گندم میں یوریا کھاد متوازن رکھیں۔",
        "zone_en": "Gujranwala / Sialkot (Rice-Wheat Zone): Avoid burning rice stubble and balance urea on late-sown wheat.",
    },
    "Bahawalpur (Southern Irrigated)": {
        "coords": (29.3956, 71.6836),
        "zone_ur": "بہاولپور (جنوبی نہری زون): نہری پانی کی بندش سے پہلے سبزیوں اور گندم کو ہلکا پانی لگا لیں۔",
        "zone_en": "Bahawalpur (Southern Irrigated Zone): Apply light irrigation to wheat and winter vegetables ahead of canal closure.",
    },
    "Rawalpindi / Chakwal (Barani Rain-fed)": {
        "coords": (33.5651, 73.0169),
        "zone_ur": "راولپنڈی / چکوال (بارانی زون): زمین کی نمی محفوظ رکھنے کے لیے گوڈی کریں اور بارش سے پہلے اسپرے نہ کریں۔",
        "zone_en": "Rawalpindi / Chakwal (Barani Rain-Fed Zone): Conserve soil moisture with shallow hoeing; time sprays around rain.",
    },
}

def weather_function_tool(district_name: str, offline: bool = False) -> dict:
    info = PUNJAB_DISTRICTS[district_name]
    lat, lon = info["coords"]

    if offline:
        return {
            "status": "OFFLINE",
            "max_temp": "22°C*",
            "total_rain": "0 mm*",
            "max_wind": "11 km/h*",
            "summary": f"Offline Mode — Cached PMD Seasonal Calendar ({district_name})",
            "alerts_en": [f"📡 Offline Mode: {info['zone_en']}"],
            "alerts_ur": [f"📡 آف لائن موڈ: {info['zone_ur']}"],
        }

    host = "api.open-meteo.com"
    path = "/v1/forecast"
    url = (
        f"https://{host}{path}?latitude={lat}&longitude={lon}"
        "&daily=temperature_2m_max,precipitation_sum,windspeed_10m_max&timezone=Asia%2FKarachi&forecast_days=3"
    )
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "KisanDost-AgriApp/1.0"})
        with urllib.request.urlopen(req, timeout=6) as resp:
            data = json.loads(resp.read().decode())
        max_temp = round(max(data["daily"]["temperature_2m_max"]), 1)
        total_rain = round(sum(data["daily"]["precipitation_sum"]), 1)
        max_wind = round(max(data["daily"]["windspeed_10m_max"]), 1)

        alerts_en = [info["zone_en"]]
        alerts_ur = [info["zone_ur"]]

        if total_rain > 10:
            alerts_en.insert(0, "Heavy rain expected in next 72h — pause harvesting/spraying & cover grain.")
            alerts_ur.insert(0, "آئندہ 72 گھنٹوں میں تیز بارش کا امکان ہے — کٹائی اور اسپرے روک دیں اور اناج ڈھانپ دیں۔")
        elif total_rain > 1:
            alerts_en.insert(0, "Light rain expected — avoid foliar spray or urea before rain; cover harvested produce.")
            alerts_ur.insert(0, "ہلکی بارش کا امکان ہے — بارش سے پہلے اسپرے یا یوریا کھاد نہ ڈالیں۔")

        if max_temp >= 38:
            alerts_en.insert(0, "High heat stress (>38°C) — avoid midday spraying; irrigate early morning or evening only.")
            alerts_ur.insert(0, "شدید گرمی: دوپہر 12 سے 4 بجے شدید دھوپ میں اسپرے نہ کریں، صبح سویرے آبپاشی کریں۔")

        if max_wind >= 25:
            alerts_en.insert(0, "High wind (>25 km/h) — avoid pesticide spraying due to wind drift.")
            alerts_ur.insert(0, "تیز ہوا چل رہی ہے — دوا کے ضیاع سے بچنے کے لیے اسپرے نہ کریں۔")

        return {
            "status": "LIVE",
            "max_temp": f"{max_temp}°C",
            "total_rain": f"{total_rain} mm",
            "max_wind": f"{max_wind} km/h",
            "summary": f"72h Max Temp: {max_temp}°C | Expected Rain: {total_rain} mm | Max Wind: {max_wind} km/h",
            "alerts_en": alerts_en,
            "alerts_ur": alerts_ur,
        }
    except Exception:
        return {
            "status": "OFFLINE",
            "max_temp": "22°C*",
            "total_rain": "0 mm*",
            "max_wind": "11 km/h*",
            "summary": f"Offline Fallback — Cached PMD Advisory ({district_name})",
            "alerts_en": [f"📡 Cached Advisory: {info['zone_en']}"],
            "alerts_ur": [f"📡 محفوظ شدہ ہدایت: {info['zone_ur']}"],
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
