import json
import urllib.request
from pypdf import PdfReader
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

PUNJAB_DISTRICTS = {
    "Multan (Cotton Belt)": (30.1575, 71.5249),
    "Faisalabad (Central Mixed)": (31.4504, 73.1350),
    "Gujranwala / Sialkot (Rice-Wheat)": (32.1877, 74.1945),
    "Bahawalpur (Southern Irrigated)": (29.3956, 71.6836),
    "Rawalpindi / Chakwal (Barani Rain-fed)": (33.5651, 73.0169),
}

def weather_function_tool(district_name: str, offline: bool = False) -> dict:
    if offline:
        return {
            "status": "OFFLINE",
            "summary": f"Offline Mode — Cached PMD Seasonal Calendar for {district_name}",
            "alerts": ["📡 Live weather paused (offline). Follow seasonal PMD & Punjab Agriculture crop calendar."],
        }
    lat, lon = PUNJAB_DISTRICTS[district_name]
    base_url = "https://api.open-meteo.com/v1/forecast"
    url = (
        f"{base_url}?latitude={lat}&longitude={lon}"
        "&daily=temperature_2m_max,precipitation_sum,windspeed_10m_max&timezone=Asia%2FKarachi&forecast_days=3"
    )
    try:
        with urllib.request.urlopen(url, timeout=4) as resp:
            data = json.loads(resp.read().decode())
        max_temp = max(data["daily"]["temperature_2m_max"])
        total_rain = round(sum(data["daily"]["precipitation_sum"]), 1)
        max_wind = max(data["daily"]["windspeed_10m_max"])

        alerts = []
        if total_rain > 10:
            alerts.append("🌧️ STORM/RAIN ALERT: Heavy rain in next 72h — pause harvesting/spraying & cover grain.")
        elif total_rain > 1:
            alerts.append("🌦️ RAIN ADVISORY: Keep harvested grain covered; avoid foliar spray/urea before rain.")
        if max_temp >= 38:
            alerts.append("🔥 HEATWAVE ALERT: High heat stress — irrigate early morning or evening only; use Evaporative Cool Chamber for harvested produce.")
        if max_wind >= 25:
            alerts.append("💨 HIGH WIND WARNING: Avoid pesticide spraying due to wind drift.")
        if not alerts:
            alerts.append("☀️ FAVORABLE WINDOW: Dry, stable weather suitable for harvesting, sowing, or spraying.")

        return {
            "status": "LIVE",
            "summary": f"72h Max Temp: {max_temp}°C | Expected Rain: {total_rain} mm | Max Wind: {max_wind} km/h",
            "alerts": alerts,
        }
    except Exception:
        return {
            "status": "OFFLINE",
            "summary": f"Offline Fallback — Cached PMD Advisory for {district_name}",
            "alerts": ["📡 Network unreachable. Using local seasonal Punjab Agriculture guidelines."],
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
