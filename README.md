# DealMind AI

**An Adaptive AI Sales Intelligence Agent Powered by Persistent Memory**

DealMind AI is a hackathon starter application that helps sales representatives record customer interactions, recall customer history, prepare for meetings, draft follow-up emails, and learn from previous deal outcomes.

This repository is a working starter implementation, not a finished production CRM. It uses real Hindsight retain/recall calls; if Hindsight is offline, memory-dependent actions return an error instead of pretending memory was saved.

## Technology

- Frontend: React + Vite + Lucide icons
- Backend: Python + FastAPI
- LLM: Groq API (`openai/gpt-oss-20b` by default)
- Persistent agent memory: Hindsight OSS (`hindsight-api` + `hindsight-client`)
- Application records: SQLite via SQLAlchemy
- Local development: Windows batch scripts

## What is implemented

1. Prospect creation and customer list.
2. Call interaction notes saved in SQLite and retained in a per-customer Hindsight bank.
3. AI meeting preparation using Hindsight recall + Groq.
4. Personalized follow-up email generation using Hindsight recall + Groq.
5. Deal outcome recording (won/lost) saved in SQLite and retained in both customer and shared cross-deal Hindsight banks.
6. Cross-deal recommendations based on recalled historical deal evidence.
7. Demo-data seeding with an illustrative won deal and lost deal so the cross-deal flow can be tested.

## Important cost note

The project code and local database are free. Groq free-tier access is subject to its current model-specific rate limits and terms. Hindsight OSS is open-source, but running it uses your laptop's CPU, RAM, disk and electricity. No paid hosting is needed for a local hackathon demo. Never commit your `.env` file or API key to GitHub.

## Prerequisites (Windows)

Install:

- Python 3.11 (recommended for this starter)
- Node.js LTS (includes npm)
- Git (recommended)
- VS Code

Docker is not required for the included local Hindsight setup. Hindsight's current installation guide supports Windows with its embedded PostgreSQL/pg0 development database. See <https://hindsight.ai/oss/developer/installation>.

## First-time setup

1. Extract the ZIP to a simple path, for example `C:\Projects\dealmind-ai`.
2. Open the extracted `dealmind-ai` folder in VS Code.
3. Double-click `setup_windows.bat`. It creates `.venv`, installs the backend packages and Hindsight, installs frontend packages, and copies `.env.example` to `.env`.
4. Open <https://console.groq.com/>, create a Groq API key, then open the project's `.env` file and replace `replace_with_your_groq_api_key` with your key. Do not add quotes around the key.
5. Save `.env`.

If the automatic setup script cannot find Python 3.11, create the environment manually from the project root:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r backend\requirements.txt
pip install hindsight-api
cd frontend
npm install
cd ..
Copy-Item .env.example .env
```

If PowerShell blocks activation, you can skip activation and use the executable directly, or run this only in the current PowerShell window:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

## Start the application (three terminals)

Keep three terminals open. Start them from the project root unless stated otherwise.

### Terminal 1 — Hindsight memory server

Double-click `start_hindsight.bat`, or run:

```powershell
.\.venv\Scripts\Activate.ps1
$env:HINDSIGHT_API_LLM_PROVIDER = "groq"
$env:HINDSIGHT_API_LLM_API_KEY = "YOUR_GROQ_API_KEY"
$env:HINDSIGHT_API_LLM_MODEL = "openai/gpt-oss-20b"
$env:HINDSIGHT_API_LLM_BASE_URL = "https://api.groq.com/openai/v1"
hindsight-api
```

Wait for Hindsight to finish starting. Its API should be available at `http://localhost:8888`.

### Terminal 2 — DealMind backend

Double-click `backend\run_backend.bat`, or run:

```powershell
.\.venv\Scripts\Activate.ps1
cd backend
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Backend API docs: <http://127.0.0.1:8000/docs>

### Terminal 3 — React frontend

Double-click `frontend\run_frontend.bat`, or run:

```powershell
cd frontend
npm run dev
```

Open the local Vite URL shown in the terminal, usually <http://localhost:5173>.

## First demo flow

1. Confirm all three services are running.
2. In DealMind AI, click **Load demo data**. This creates three sample prospects and stores their memories in Hindsight. It also adds one illustrative won deal and one illustrative lost deal to the shared cross-deal memory bank.
3. Open **Customers** and select Priya Sharma. Her Salesforce integration and implementation-cost concerns should appear in the interaction history.
4. Click **Prepare for next call** from Overview. The result should show retrieved Hindsight memories and an AI-generated briefing.
5. Try **Draft follow-up email**.
6. Open **Deal intelligence**. Keep the example pricing objection or type a new situation. Click **Find relevant deal evidence**. The shared Hindsight bank should retrieve the illustrative Arjun deal and its outcome where relevant.
7. Add another call note, then refresh the browser or restart the frontend. Customer records remain in SQLite and Hindsight memories remain in Hindsight's local data directory.

Demo data is fictional and should be presented as synthetic sample data, not real customer evidence.

## API endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/health` | Backend configuration status |
| GET | `/api/prospects` | List prospects |
| POST | `/api/prospects` | Create prospect |
| GET | `/api/prospects/{id}` | Get one prospect |
| POST | `/api/prospects/{id}/interactions` | Save interaction + Hindsight retain |
| POST | `/api/prospects/{id}/prepare` | Hindsight recall + meeting briefing |
| POST | `/api/prospects/{id}/followup` | Hindsight recall + follow-up draft |
| POST | `/api/prospects/{id}/outcome` | Save won/lost outcome + retain in shared memory |
| POST | `/api/intelligence/recommend` | Shared cross-deal recall + evidence-based recommendation |
| POST | `/api/demo/seed` | Add synthetic sample records and memories once |

## Project structure

```text
dealmind-ai/
├── backend/
│   ├── app/
│   │   ├── config.py
│   │   ├── database.py
│   │   ├── main.py
│   │   ├── models.py
│   │   ├── schemas.py
│   │   └── services.py
│   ├── requirements.txt
│   └── run_backend.bat
├── frontend/
│   ├── src/
│   │   ├── App.jsx
│   │   ├── main.jsx
│   │   └── styles.css
│   ├── index.html
│   ├── package.json
│   └── run_frontend.bat
├── scripts/
├── .env.example
├── .gitignore
├── setup_windows.bat
└── start_hindsight.bat
```

## Troubleshooting

### `GROQ_API_KEY is missing`

Make sure the root `.env` file exists and contains your actual key. Restart the backend terminal after editing `.env`.

### Hindsight connection or retain/recall error

Make sure Terminal 1 is still running and Hindsight is listening on port 8888. Wait for the first startup to finish; the initial startup can take longer while dependencies or models initialize. Check the Hindsight terminal for the underlying error.

### Groq rate limit or model error

The free tier has model-specific limits and availability can change. Check the current Groq console and documentation. If the configured model is not available to your key, change `GROQ_MODEL` in `.env` and `HINDSIGHT_API_LLM_MODEL` in `start_hindsight.bat` to a model currently supported by your Groq account and Hindsight's provider integration.

### Port already in use

- Frontend: Vite may offer another port such as 5174; open the URL it prints.
- Backend: change `--port 8000` in `run_backend.bat` and update `API` in `frontend/src/App.jsx`.
- Hindsight: keep port 8888 unless you also update `HINDSIGHT_BASE_URL` in `.env`.

### Reset local demo data

Stop the backend, delete `backend/dealmind.db`, then restart the backend. To reset Hindsight memories too, follow Hindsight's official instructions for its local data directory. Do not delete that directory unless you intentionally want to erase all local Hindsight memory.

## Security and hackathon readiness checklist

- Keep `.env` private; `.gitignore` excludes it.
- Use synthetic customer data in public demos.
- Do not claim that a strategy is statistically proven from one or two sample deals.
- Show the Hindsight-retrieved evidence in the demo, not only the final LLM answer.
- Explain that SQLite stores CRM records while Hindsight stores agent memories.
- Test the project on the actual demo laptop and internet connection before submission.

## Official references

- Hindsight installation: <https://hindsight.ai/oss/developer/installation>
- Hindsight Python client: <https://hindsight.ai/oss/sdks/python>
- Hindsight quickstart: <https://hindsight.ai/oss/developer/api/quickstart>
- Groq quickstart: <https://console.groq.com/docs/quickstart>
- FastAPI: <https://fastapi.tiangolo.com/>
- Vite: <https://vite.dev/>
