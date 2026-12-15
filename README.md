# HEATMAP AI
### Understand the Heat. Engineer the Cool.

**An AI-powered Urban Heat Island analysis and cooling recommendation platform.**

HEATMAP AI helps users understand urban heat patterns, identify potentially vulnerable zones, and explore data-driven cooling interventions through an interactive web platform.

It combines geospatial environmental indicators, transparent rule-based risk scoring, and AI-assisted explanations to make urban heat analysis more accessible and actionable.

---

## 1. The Problem

Urban areas often experience higher temperatures than their surrounding rural environments due to dense construction, reduced vegetation, and heat-absorbing surfaces.

Understanding these patterns and identifying where cooling interventions may be useful requires environmental data, spatial analysis, and actionable insights.

HEATMAP AI aims to bring these capabilities together in one platform.

## 2. Our Solution

HEATMAP AI provides an integrated workflow to:

- Analyze environmental indicators associated with urban heat.
- Identify and classify potentially high-risk zones.
- Visualize spatial environmental information.
- Rank potential cooling interventions.
- Generate understandable explanations and recommendations.
- Present findings through an interactive dashboard.

## 3. Key Features

- **Geospatial Analysis:** Processes environmental measurements and returns spatial data in GeoJSON format.
- **Urban Heat Risk Assessment:** Uses transparent rule-based scoring to classify heat-related risk.
- **Environmental Indicators:** Supports Land Surface Temperature (LST), Normalized Difference Vegetation Index (NDVI), and Normalized Difference Built-up Index (NDBI).
- **Cooling Recommendations:** Ranks candidate cooling interventions based on environmental measurements.
- **AI-Assisted Explanations:** Supports optional Gemini-powered explanations.
- **Deterministic Fallback:** Maintains recommendation functionality when Gemini is unavailable.
- **Interactive Frontend:** Provides a centralized interface for exploring analysis results.

## 4. System Architecture

HEATMAP AI uses a modular three-service architecture.

```text
                 USER
                   |
                   v
        +----------------------+
        |    React + Vite      |
        |      Frontend        |
        |       Vercel         |
        +----------------------+
                   |
                   v
        +----------------------+
        |      ML & AI API     |
        |       FastAPI        |
        |       Render         |
        +----------------------+
                   |
                   v
        +----------------------+
        |   Geospatial API     |
        |       FastAPI        |
        |       Render         |
        +----------------------+
                   |
                   v
        +----------------------+
        | Environmental Data   |
        | Processing & GeoJSON|
        +----------------------+
```

### Service responsibilities

| Service | Responsibility | Technology |
|---|---|---|
| Frontend | User interface and visualization | React, Vite |
| ML & AI | Risk scoring and recommendations | Python, FastAPI |
| Geospatial | Environmental data processing | Python, FastAPI |

## 5. Technology Stack

**Frontend**
- React
- Vite
- Tailwind CSS

**Backend**
- Python
- FastAPI
- Uvicorn
- Pydantic

**Geospatial Processing**
- NumPy
- Pandas
- Shapely
- GeoJSON

**AI Integration**
- Google Gemini API (optional)
- Rule-based scoring
- Deterministic recommendation fallback

**Deployment**
- Vercel
- Render
- GitHub

## 6. Repository Structure

```text
Heatmap-AI/
│
├── frontend/
│   └── React + Vite application
│
├── geospatial/
│   ├── app/
│   │   ├── core/
│   │   ├── data/
│   │   ├── routes/
│   │   ├── schemas/
│   │   ├── services/
│   │   └── main.py
│   ├── tests/
│   └── requirements.txt
│
├── ml-ai/
│   ├── app/
│   │   ├── core/
│   │   ├── prompts/
│   │   ├── routes/
│   │   ├── schemas/
│   │   ├── services/
│   │   └── main.py
│   ├── tests/
│   ├── requirements.txt
│   └── .env.example
│
├── API_CONTRACT.md
├── README.md
└── .gitignore
```

## 7. Live Deployment

| Component | Deployment |
|---|---|
| Web Application | https://heatmap-ai-beta.vercel.app |
| ML & AI API | https://heatmap-ml-ai.onrender.com |
| Geospatial API | https://heatmap-geospatial.onrender.com |

### API Documentation

- [ML & AI API Documentation](https://heatmap-ml-ai.onrender.com/docs)
- [Geospatial API Documentation](https://heatmap-geospatial.onrender.com/docs)

### Health Checks

- [ML & AI Health](https://heatmap-ml-ai.onrender.com/health)
- [Geospatial Health](https://heatmap-geospatial.onrender.com/health)

## 8. Local Development Setup

### Prerequisites

- Python 3.10 or newer
- Node.js and npm
- Git

### Clone the repository

```bash
git clone https://github.com/Akshatbhati31/Heatmap-AI.git

cd Heatmap-AI
```

### A. Start the Geospatial Backend

```bash
cd geospatial

pip install -r requirements.txt

uvicorn app.main:app --reload --host 0.0.0.0 --port 8001
```

Geospatial API:

```text
http://localhost:8001
```

Documentation:

```text
http://localhost:8001/docs
```

### B. Start the ML & AI Backend

Open another terminal:

```bash
cd ml-ai

pip install -r requirements.txt
```

Create a `.env` file inside `ml-ai/`:

```env
GEOSPATIAL_API_URL=http://localhost:8001
GEMINI_API_KEY=
GEMINI_MODEL=
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
```

Start the service:

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

ML & AI API:

```text
http://localhost:8000
```

Documentation:

```text
http://localhost:8000/docs
```

### C. Start the Frontend

Open another terminal:

```bash
cd frontend

npm install
```

Create a `.env` file:

```env
VITE_API_BASE_URL=http://localhost:8000
```

Start the frontend:

```bash
npm run dev
```

The frontend will normally be available at:

```text
http://localhost:5173
```

## 9. Environment Variables

### ML & AI Backend

| Variable | Description | Required |
|---|---|---|
| `GEOSPATIAL_API_URL` | Geospatial backend URL | Yes |
| `GEMINI_API_KEY` | Gemini API authentication key | No |
| `GEMINI_MODEL` | Gemini model identifier | No |
| `CORS_ORIGINS` | Comma-separated allowed frontend origins | Yes for deployed frontend |

### Frontend

| Variable | Description |
|---|---|
| `VITE_API_BASE_URL` | Base URL of the ML & AI API |

Never commit actual API keys or secrets to GitHub.

## 10. Data Methodology and Limitations

HEATMAP AI distinguishes between environmental indicators, analytical outputs, and observed measurements.

- **LST:** Land Surface Temperature, representing the temperature of the land surface rather than directly measuring human-level air temperature.
- **NDVI:** Normalized Difference Vegetation Index, an indicator associated with vegetation.
- **NDBI:** Normalized Difference Built-up Index, an indicator associated with built-up surfaces.

### Demo Data Transparency

The currently deployed geospatial service supports a synthetic demonstration dataset.

Synthetic measurements must not be interpreted as actual satellite observations or verified real-world temperature measurements.

Live satellite data providers are not currently configured in the deployed demonstration environment.

### Risk Assessment

The ML & AI service uses transparent rule-based scoring rather than claiming to use a trained predictive model without validated training data.

Gemini-powered explanations are optional. When Gemini is not configured, deterministic fallback functionality remains available.

Cooling recommendations should be interpreted as analytical suggestions, not guaranteed temperature reductions or validated financial estimates.

## 11. Deployment Architecture

The application is deployed as three independent services:

1. **Frontend:** Vercel, with `frontend/` as its root directory.
2. **ML & AI Backend:** Render, with `ml-ai/` as its root directory.
3. **Geospatial Backend:** Render, with `geospatial/` as its root directory.

The frontend communicates with the ML & AI service, which communicates with the Geospatial service.

For production deployment, configure the frontend's actual domain in `CORS_ORIGINS`.

Render free-tier services may sleep after inactivity, which can cause slower initial responses.

## 12. Future Scope

Potential future improvements include:

- Integration with real satellite-derived environmental datasets.
- Historical and temporal urban heat analysis.
- More detailed spatial risk mapping.
- Validation against ground-based temperature observations.
- Improved cooling intervention prioritization.
- Enhanced AI-assisted explanations.
- Additional cities and geographic coverage.

These are potential extensions and should not be considered completed features unless implemented and verified.

## 13. Contributing

Contributions are welcome.

1. Fork the repository.
2. Create a feature branch.
3. Implement and test your changes.
4. Submit a pull request describing the changes.

Keep service boundaries and the shared API contract consistent when modifying the architecture.

## 14. Team

**Project:** HEATMAP AI

**Tagline:** Understand the Heat. Engineer the Cool.

Developed as a collaborative hackathon project.

---

*HEATMAP AI — Turning environmental data into actionable urban cooling insights.*
