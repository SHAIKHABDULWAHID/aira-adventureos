# AIRA by AdventureOS

AIRA answers adventure activity enquiries in English and Hinglish. The FastAPI backend uses Gemini to extract intent and Python rules to check prices, age and weight limits, and sample availability. The React chat widget uses the fictional RapidQuest Adventures catalog. A human operator must confirm bookings and review medical enquiries.

## Run locally

From the repository root, start the backend in one terminal. The backend was tested with Python 3.12.

```sh
cd backend
python3.12 -m venv venv
source venv/bin/activate
python -m pip install -r requirements.txt
```

Create a local `backend/.env` containing `GEMINI_API_KEY` set to your own Gemini API key. You can set `GEMINI_MODEL` in the same file to select a model available to your account. From the backend directory, start the API.

```sh
python -m uvicorn main:app --reload --port 8000
```

In a second terminal, start the frontend from the repository root.

```sh
cd frontend
npm ci
npm run dev -- --port 5173 --strictPort
```

Open http://localhost:5173 for the chat widget. The API exposes `GET /health`, `GET /activities`, and `POST /chat` at http://127.0.0.1:8000.

## Checks

From `backend/`, with the virtual environment active, run `python test_validation.py` to inspect the validation examples and `python test_decision.py` to check the decision rules. The scripts print their results. The two live checks, `python test_gemini.py` and `python test_intent.py`, require a working Gemini key and network access.

From `frontend/`, run `npm run lint` and `npm run build`.

## Collaboration

Use `main` for reviewed milestones and `develop` for integration. Start a short-lived branch from the latest `develop` for each change and open a pull request back to `develop`. Merge tested milestones into `main` through a pull request. Keep API keys, local configuration, and real customer records out of commits.
