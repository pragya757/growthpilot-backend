# GrowthPilot AI — Backend

AI-native CRM backend built with **FastAPI** (Python). Powers opportunity detection, natural-language audience building, campaign simulation, live delivery tracking, analytics, and AI post-mortem analysis.

Built as part of the Xeno SDE Internship assignment.

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Framework | FastAPI 0.115+ |
| Language | Python 3.10+ |
| Validation | Pydantic v2 |
| Server | Uvicorn (ASGI) |
| HTTP Client | HTTPX |

---

## Project Structure

```
backend/
├── main.py               # FastAPI app entry point, CORS config
├── requirements.txt      # Python dependencies
├── routes/
│   └── api.py            # All API route definitions
├── schemas/
│   └── models.py         # Pydantic request/response models
├── services/
│   ├── ai_service.py     # AI audience + campaign simulation logic
│   └── campaign_service.py # Async campaign lifecycle state machine
└── data/
    └── mock_data.py      # In-memory campaign store + seed data
```

---

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/health` | Health check |
| `GET` | `/opportunities` | List AI-detected revenue opportunities |
| `POST` | `/generate-audience` | Build audience segment from natural language query |
| `POST` | `/simulate-campaign` | Generate Strategy A vs B comparison |
| `POST` | `/launch-campaign` | Launch campaign + start async lifecycle simulation |
| `GET` | `/campaign/{id}/analytics` | Live campaign analytics (poll-friendly) |
| `POST` | `/post-mortem` | AI post-mortem report after campaign completes |

Full interactive docs available at **`/docs`** (Swagger UI) and **`/redoc`**.

---

## Local Setup

### 1. Clone the repository

```bash
git clone https://github.com/<your-username>/growthpilot-backend.git
cd growthpilot-backend
```

### 2. Create and activate virtual environment

```bash
python3 -m venv venv
source venv/bin/activate        # macOS / Linux
# venv\Scripts\activate         # Windows
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Start the server

```bash
uvicorn main:app --reload --port 8000
```

The API will be live at **`http://localhost:8000`**.
Swagger docs at **`http://localhost:8000/docs`**.

---

## Environment Variables

No environment variables are required to run locally. The backend uses deterministic mock data.

To customize, create a `.env` file:

```env
# Optional overrides
# (none required for local development)
```

---

## Frontend

The companion Next.js frontend lives at:
👉 [growthpilot-frontend](https://github.com/<your-username>/growthpilot-frontend)

The frontend expects this backend running on `http://localhost:8000`.

---

## License

MIT
