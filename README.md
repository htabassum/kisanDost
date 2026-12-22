# Kisan-Dost (کسان دوست)

**Kisan-Dost** is a bilingual English and Urdu agriculture advisory assistant for Punjab farmers. It combines district-level weather data, grounded crop knowledge, and optional Groq AI capabilities to provide practical, step-by-step guidance for crop problems and post-harvest handling.

The app is built with Streamlit and runs as a simple web application.

## Features

- **Bilingual interface:** Switch between Urdu and English.
- **Punjab district selection:** Supports Multan, Faisalabad, Gujranwala/Sialkot, Bahawalpur, and Rawalpindi/Chakwal.
- **72-hour weather awareness:** Retrieves temperature, rainfall, and wind forecasts from Open-Meteo.
- **Crop issue catalog:** Covers common wheat, cotton, rice, fruit, and vegetable problems.
- **Text, voice, and image input:** Accepts typed questions, Urdu/English voice notes, and crop photos.
- **Grounded advisory workflow:** Uses a local crop advisory knowledge base and uploaded government PDFs.
- **Offline mode:** Provides local fallback advice and downloadable HTML pocket guides.
- **Buying slips:** Generates guidance for generic active ingredients and weather/safety precautions.
- **Clarification handling:** Requests additional information when a farmer's problem is unclear.

## Technology

- Python
- Streamlit
- Groq API for chat, speech-to-text, and vision models
- scikit-learn TF-IDF and cosine similarity for local retrieval
- pypdf for government PDF extraction
- Open-Meteo for district forecasts
- Pillow for image processing
- Requests for weather API calls

## Project Structure

```text
.
├── app.py                                  # Streamlit application and UI
├── workflow.py                             # AI workflow, voice, image, and offline logic
├── tools.py                                # Weather, PDF, and retrieval utilities
├── crop_advisory.txt                       # Local verified crop advisory data
├── Punjab_Sugarcane_Advisory_2026-Test.pdf # Sample uploaded advisory PDF
├── styles.css                              # Application styling
├── requirements.txt                        # Python dependencies
├── cotton yellow leaf.png                  # Sample crop image
└── cotton-field-blurry-picture.webp        # Sample crop image
```

## Getting Started

### 1. Clone the repository

```bash
git clone https://github.com/htabassum/kisanDost.git
cd kisanDost
```

### 2. Create a virtual environment

```bash
python -m venv .venv
source .venv/bin/activate
```

On Windows:

```powershell
python -m venv .venv
.venv\Scripts\activate
```

### 3. Install dependencies

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Configure Groq

Kisan-Dost can run in offline fallback mode without a Groq API key. To enable AI-generated advice, voice transcription, Roman Urdu conversion, and crop-photo analysis, enter a Groq API key in the app sidebar.

For a persistent Streamlit configuration, create `.streamlit/secrets.toml`:

```toml
GROQ_API_KEY = "your_groq_api_key"
```

Do not commit the secrets file or expose your API key in source control.

### 5. Run the app

```bash
streamlit run app.py
```

Open the local URL shown by Streamlit, usually `http://localhost:8501`.

## Using the App

1. Select **Urdu** or **English**.
2. Choose a Punjab district.
3. Optionally upload official crop-advisory PDF documents.
4. Select a crop and issue, or open one of the custom input modes.
5. Ask a question by typing, recording a voice note, or uploading a crop photo.
6. Review the bilingual action plan and any weather or safety warnings.
7. Download the buying slip or offline HTML guide when needed.

The **Village Offline Mode** toggle disables live AI features and uses fallback weather values and local advisory documents. Internet access is still required for live weather forecasts.

## Groq Models

The sidebar allows model selection for text generation, vision analysis, and speech-to-text:

- Default text model: `openai/gpt-oss-120b`
- Default vision model: `qwen/qwen3.8-27b`
- Default voice model: `whisper-large-v3`

Custom model names can also be entered in the app.

## Deploying with Streamlit Community Cloud

1. Push the repository to GitHub.
2. Create a Streamlit Community Cloud app with `app.py` as the main file.
3. Add `GROQ_API_KEY` in the app's **Secrets** settings.
4. Deploy.

The app also requires outbound access to:

- Open-Meteo for weather forecasts
- Groq for AI, transcription, and vision features

## Safety Notice

This project is intended as an agriculture decision-support tool, not a replacement for a qualified agriculture officer. Recommendations should be verified with Punjab Agriculture Department guidance or the Punjab Agriculture Helpline at **0800-17000**.

Never apply a pesticide or fertilizer that is not registered or approved for the crop and use case. Follow local label instructions, dosage limits, protective-equipment requirements, and weather conditions.

## License

No license is currently specified by the repository. Add a license before using or distributing the project outside the repository owner’s permissions.
