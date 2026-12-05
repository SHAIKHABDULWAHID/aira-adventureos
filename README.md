# AIRA by AdventureOS

AIRA answers adventure activity enquiries in English, Hindi and Hinglish. The FastAPI backend uses Gemini to extract intent and Python rules to check prices, age and weight limits, and sample availability. The React chat widget uses the fictional RapidQuest Adventures catalog. A human operator must confirm bookings and review medical enquiries.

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

Open http://localhost:5173 for the chat widget. The API is at http://127.0.0.1:8000. Call `POST /session` with an empty JSON object to create a local demo session. Send its token as `X-AIRA-Session` on chat, history, voice token, and case-status requests. The widget handles this exchange automatically.

## Voice and operator demo

Set `ELEVENLABS_API_KEY` (the `sk_` secret with ElevenAgents Write access), `ELEVENLABS_AGENT_ID` and `OPERATOR_DEMO_KEY` in backend/.env. Restart Uvicorn. The private ElevenLabs agent needs the `check_enquiry` client tool with a required string `message` and Wait for response enabled.

1. Open [AIRA](http://127.0.0.1:5173/) and ask for a rafting quote for six people.
2. Choose **Talk to AIRA**, agree to the microphone notice and start the call. Ask to change the group to nine. End the call and open Chat to see both enquiries.
3. Ask in Hindi to move fictional booking AIRA-42 to Sunday morning or ask to cancel fictional booking AIRA-43. Follow up with the missing details and keep the case reference from AIRA’s reply.
4. Open the [operator dashboard](http://127.0.0.1:5173/operator), enter the operator key, and mark the case resolved with an internal note.
5. From the original chat, choose **Check case status** and look up the same reference.

The same session joins chat and voice in the current browser. The dashboard shows the original text, detected language and extracted request details. Resolution notes are visible to operators.

## Embed AIRA

Add this script to a demo host page.

```html
<script src="http://127.0.0.1:5173/aira-embed.js" defer></script>
```

For a hosted demo, use HTTPS for the frontend and API. Set `VITE_API_URL` at build time and `AIRA_ALLOWED_ORIGINS` on the API to the frontend origin. The host page must allow microphone access for the widget frame. Set `AIRA_PUBLIC_DEMO=true` to let visitors start a private browser session automatically. The Render deployment uses this setting. For an invitation-only deployment, disable this setting and configure `AIRA_DEMO_ACCESS_KEY`. Keep the key stable to preserve existing session tokens. The operator dashboard uses its own key in both modes. Chat and voice have per-session and per-address limits. Limits are in memory for the single-worker demo.

## Checks

From `backend/`, with the virtual environment active, run `python test_validation.py` for the validation examples, `python test_decision.py` for the decision rules, and `python -m unittest test_enquiry_flow` for session access and operator handoff. The live Gemini checks in `test_gemini.py` and `test_intent.py` require a working Gemini key and network access.

From `frontend/`, run `npm run lint` and `npm run build`.

## Collaboration

Use `main` for reviewed milestones and `develop` for integration. Start a short-lived branch from the latest `develop` for each change and open a pull request back to `develop`. Merge tested milestones into `main` through a pull request. Keep API keys, local configuration, and real customer records out of commits.
